import difflib
import importlib.util
import os
from pathlib import Path
import re
import shutil
import ssl
import zipfile
import hashlib

from .common import ROOT, K11Error, check_backup, checked_file, profile, read_json, run, sha, write_json

JADX_SHA256 = '966d314282d95ff7c72f597bb9c744999856666a3b856575e3c035a9c12a0b65'
JADX_UPSTREAM_SHA256 = 'fe3e12c45acf75f92369685fd02d1d7a7323385dc725680a9b98a0dac0ea554b'


def load_module(path):
    spec = importlib.util.spec_from_file_location('k11_' + path.parent.name.replace('-', '_') + '_' + path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def features():
    result = {}
    for path in sorted((ROOT / 'features').glob('*/feature.json')):
        value = read_json(path)
        value['folder'] = path.parent
        result[value['name']] = value
    return result


class Tools:
    def __init__(self, path):
        path = Path(path).resolve()
        config = read_json(path)
        def find(name, fallback=None):
            value = config.get(name, fallback)
            if not value:
                raise K11Error('Set this tool path in the tool file: ' + name)
            value = os.path.expandvars(os.path.expanduser(str(value)))
            found = shutil.which(value)
            candidate = Path(found) if found else Path(value)
            if not candidate.is_absolute():
                candidate = path.parent / candidate
            if not candidate.is_file():
                raise K11Error('Tool file not found: ' + name)
            return candidate.resolve()
        java_home = os.environ.get('JAVA_HOME')
        self.java = find('java', str(Path(java_home) / 'bin/java') if java_home else 'java')
        self.javac = find('javac', str(Path(java_home) / 'bin/javac') if java_home else 'javac')
        for key in ['jadx_jar', 'android_jar', 'zipalign', 'apksigner_jar', 'signing_key', 'signing_cert']:
            setattr(self, key, find(key))
        self.vdex_extractor = find('vdex_extractor') if config.get('vdex_extractor') else None
        if sha(self.jadx_jar) not in [JADX_SHA256, JADX_UPSTREAM_SHA256]:
            raise K11Error('Use the pinned JADX 1.5.6 all-in-one JAR. Its hash does not match.')
        der = ssl.PEM_cert_to_DER_cert(self.signing_cert.read_text(encoding='ascii'))
        if hashlib.sha256(der).hexdigest() != profile()['certificate_sha256']:
            raise K11Error('The signing certificate does not match the stock apps.')

    def java_tool(self, name, *args, extra=None):
        cp = os.pathsep.join(str(p) for p in ([extra] if extra else []) + [self.jadx_jar])
        return run([self.java, '-cp', cp, name, *args])

    def verify(self, apk):
        text = run([self.java, '-jar', self.apksigner_jar, 'verify', '--verbose', '--print-certs', apk])
        if 'Signer #1 certificate SHA-256 digest: ' + profile()['certificate_sha256'] not in text:
            raise K11Error('The APK signing certificate does not match the supported profile.')
        return text


class Build:
    def __init__(self, backup_folder, output, tools, selected):
        self.backup = Path(backup_folder).resolve()
        self.output = Path(output).resolve()
        if self.output.exists() and any(self.output.iterdir()):
            raise K11Error('Use a new empty build directory.')
        self.manifest = check_backup(self.backup)
        self.tools = tools
        self.selected = selected
        self.packages = {}
        self.java_sources = {}
        self.edits = []
        self.output.mkdir(parents=True, exist_ok=True)
        self.tool_classes = self.output / 'work/tools'
        self.tool_classes.mkdir(parents=True, exist_ok=True)
        run([tools.javac, '-cp', tools.jadx_jar, '-d', self.tool_classes,
             ROOT / 'tools/RecoverDex.java', ROOT / 'tools/PatchClass.java'])

    def prepare(self, key):
        if key in self.packages:
            return self.packages[key]
        spec = profile()['packages'][key]
        source = checked_file(self.backup, self.manifest['packages'][key]['factory'])
        self.tools.verify(source)
        work = self.output / 'work' / key
        dex = work / 'dex'
        dex.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(source) as archive:
            names = [name for name in archive.namelist() if re.fullmatch(r'classes(?:[2-9]|[1-9]\d+)?\.dex', name)]
            for name in names:
                (dex / name).write_bytes(archive.read(name))
        if not names:
            if not self.tools.vdex_extractor:
                raise K11Error('Set vdex_extractor in the tool file. This APK has no DEX entries.')
            vdex = checked_file(self.backup, self.manifest['packages'][key]['vdex'])
            recovered = work / 'unquickened'
            recovered.mkdir()
            run([self.tools.vdex_extractor, '-i', vdex, '-o', recovered, '-f'])
            inputs = list(recovered.glob('*.cdex'))
            if len(inputs) != spec['dex_count']:
                raise K11Error('The number of recovered CompactDEX files does not match: ' + key)
            def index(p):
                match = re.search(r'_classes(\d*)\.cdex$', p.name)
                if not match:
                    raise K11Error('Unexpected CompactDEX file name.')
                return int(match[1] or '1')
            if sorted(index(p) for p in inputs) != list(range(1, spec['dex_count'] + 1)):
                raise K11Error('Recovered DEX indices are not complete.')
            for item in sorted(inputs, key=index):
                name = 'classes' + (str(index(item)) if index(item) > 1 else '') + '.dex'
                self.tools.java_tool('RecoverDex', item, dex / name, extra=self.tool_classes)
        expected = {'classes' + (str(i) if i > 1 else '') + '.dex' for i in range(1, spec['dex_count'] + 1)}
        if {p.name for p in dex.glob('*.dex')} != expected:
            raise K11Error('The original DEX set does not match: ' + key)
        value = {'source': source, 'work': work, 'dex': dex, 'spec': spec}
        self.packages[key] = value
        return value

    def patch_class(self, key, dex_index, descriptor, transform):
        package = self.prepare(key)
        name = 'classes' + (str(dex_index) if dex_index > 1 else '') + '.dex'
        dex = package['dex'] / name
        folder = package['work'] / ('smali-' + str(len(self.edits)))
        self.tools.java_tool('com.android.tools.smali.baksmali.Main', 'disassemble', '--api', '28',
                             '--classes', descriptor, '--output', folder, dex)
        source = folder / (descriptor[1:-1] + '.smali')
        old = source.read_text(encoding='utf-8')
        edited = transform(old)
        if old == edited:
            raise K11Error('A patch made no change: ' + descriptor)
        source.write_text(edited, encoding='utf-8')
        patch = ''.join(difflib.unified_diff(old.splitlines(True), edited.splitlines(True),
                                            fromfile='stock/' + descriptor, tofile='patched/' + descriptor))
        (package['work'] / ('change-' + str(len(self.edits)) + '.patch')).write_text(patch, encoding='utf-8')
        target = package['work'] / ('edited-' + name)
        self.tools.java_tool('PatchClass', dex, source, target, descriptor, extra=self.tool_classes)
        target.replace(dex)
        self.edits.append({'package': key, 'class': descriptor})

    def add_java(self, key, folder):
        self.prepare(key)
        self.java_sources.setdefault(key, []).extend(sorted(Path(folder).rglob('*.java')))

    def finish(self):
        report = {'schema': 1, 'profile': profile()['id'], 'features': self.selected,
                  'certificate_sha256': profile()['certificate_sha256'],
                  'jadx_jar_sha256': sha(self.tools.jadx_jar), 'packages': {}, 'edits': self.edits}
        for key, package in self.packages.items():
            if self.java_sources.get(key):
                classes, output = package['work'] / 'java-classes', package['work'] / 'java-dex'
                classes.mkdir()
                output.mkdir()
                run([self.tools.javac, '--release', '8', '-encoding', 'UTF-8', '-cp', self.tools.android_jar, '-d', classes,
                     *self.java_sources[key]])
                self.tools.java_tool('com.android.tools.r8.D8', '--release', '--min-api', '28',
                                     '--lib', self.tools.android_jar, '--output', output, *sorted(classes.rglob('*.class')))
                if sorted(p.name for p in output.glob('*.dex')) != ['classes.dex']:
                    raise K11Error('Expected one added DEX file for the patch code.')
                target = package['dex'] / ('classes' + str(package['spec']['dex_count'] + 1) + '.dex')
                shutil.copyfile(output / 'classes.dex', target)
            unsigned = package['work'] / 'unsigned.apk'
            expected_dex = {p.name: p for p in package['dex'].glob('*.dex')}
            def signature(name):
                upper = name.upper()
                return upper.startswith('META-INF/') and (upper.endswith(('.SF', '.RSA', '.DSA', '.EC')) or upper == 'META-INF/MANIFEST.MF')
            with zipfile.ZipFile(package['source']) as old, zipfile.ZipFile(unsigned, 'w') as new:
                if len(old.namelist()) != len(set(old.namelist())):
                    raise K11Error('Duplicate ZIP entry in the source APK.')
                for info in old.infolist():
                    if signature(info.filename):
                        continue
                    data = expected_dex[info.filename].read_bytes() if info.filename in expected_dex else old.read(info)
                    new.writestr(info, data)
                for name, path in expected_dex.items():
                    if name not in old.namelist():
                        new.write(path, name, compress_type=zipfile.ZIP_DEFLATED)
            aligned = package['work'] / 'aligned.apk'
            run([self.tools.zipalign, '-f', '-p', '4', unsigned, aligned])
            signed = self.output / (key + '.apk')
            run([self.tools.java, '-jar', self.tools.apksigner_jar, 'sign',
                 '--key', self.tools.signing_key, '--cert', self.tools.signing_cert,
                 '--min-sdk-version', str(package['spec']['min_sdk']),
                 '--v1-signing-enabled', 'true', '--v2-signing-enabled', 'true',
                 '--v3-signing-enabled', 'true', '--v4-signing-enabled', 'false', '--out', signed, aligned])
            verification = self.tools.verify(signed)
            (package['work'] / 'signature.txt').write_text(verification + '\n', encoding='utf-8')
            run([self.tools.zipalign, '-c', '-p', '4', signed])
            with zipfile.ZipFile(package['source']) as old, zipfile.ZipFile(signed) as new:
                expected_names = {n for n in old.namelist() if not signature(n)} | set(expected_dex)
                if expected_names != {n for n in new.namelist() if not signature(n)}:
                    raise K11Error('The final APK contains an unexpected entry set.')
                for name in expected_names:
                    expected = expected_dex[name].read_bytes() if name in expected_dex else old.read(name)
                    if new.read(name) != expected:
                        raise K11Error('The final APK content does not match: ' + name)
            report['packages'][key] = {'file': signed.name, 'sha256': sha(signed),
                                       'factory_sha256': package['spec']['apk_sha256']}
        write_json(self.output / 'build.json', report)
        return report


def build(backup_folder, output, tool_file, names):
    available = features()
    requested = list(dict.fromkeys(names))
    if not requested or any(name not in available for name in requested):
        raise K11Error('Select known features: ' + ', '.join(available))
    for name in requested:
        if available[name].get('kind') == 'bundled-apk':
            raise K11Error(name + ' uses a bundled APK and needs no build. Use: ' +
                           available[name]['install_command'])
    ordered = sorted(requested, key=lambda name: (available[name]['order'], name))
    context = Build(backup_folder, output, Tools(tool_file), ordered)
    for name in ordered:
        load_module(available[name]['folder'] / 'recipe.py').apply(context)
    return context.finish()
