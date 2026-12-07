"""Set up host dependencies through brew/apt and verified local archives."""
from datetime import datetime, timezone
import os
from pathlib import Path
import platform
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import zipfile

from .build import Tools
from .common import ROOT, K11Error, read_json, run, sha, write_json

LOCAL = ROOT / 'local'
STATE = LOCAL / 'bootstrap-state.json'
TOOL_FILE = LOCAL / 'tools.json'
DOWNLOADS = ROOT / 'profiles/bootstrap-downloads.json'


def plan(skip_system=False):
    system, machine = platform.system(), platform.machine().lower()
    if system == 'Darwin' and machine in ['arm64', 'aarch64', 'x86_64', 'amd64']:
        host = 'mac'
        packages = ['openjdk@17', 'git', 'make', 'zlib']
        if not shutil.which('clang'):
            packages.append('llvm')
        commands = [['brew', 'install', *packages]]
    elif system == 'Linux' and machine in ['x86_64', 'amd64']:
        host = 'linux'
        if not shutil.which('apt-get'):
            raise K11Error('Linux bootstrap requires Debian or an apt-based distribution.')
        prefix = [] if os.geteuid() == 0 else ['sudo']
        commands = [prefix + ['apt-get', 'update'], prefix + ['apt-get', 'install', '-y',
                    '--no-install-recommends', 'default-jdk', 'git', 'clang', 'build-essential',
                    'zlib1g-dev', 'ca-certificates']]
    else:
        raise K11Error('Bootstrap supports macOS Intel/Apple Silicon and Debian-based Linux x86_64 only.')
    source = read_json(DOWNLOADS)
    archives = [source['archives'][key] for key in ['jadx', 'platform', 'build-' + host, 'adb-' + host]]
    return {'host': host, 'system_commands': [] if skip_system else commands,
            'archives': archives, 'vdex_repository': source['vdex_repository'],
            'vdex_revision': source['vdex_revision'], 'android_license': source['android_license'],
            'tools_file': str(TOOL_FILE), 'projector_changes': False}


def ask(message):
    print(message + ' [y/N] ', file=sys.stderr, end='', flush=True)
    try:
        return input().strip().lower() in ['y', 'yes']
    except EOFError:
        return False


def execute(parts, env=None):
    print('+ ' + shlex.join(str(x) for x in parts), file=sys.stderr, flush=True)
    try:
        result = subprocess.run([str(x) for x in parts], env=env, stdout=sys.stderr, stderr=sys.stderr)
    except OSError as exc:
        raise K11Error('Cannot start ' + str(parts[0]) + ': ' + str(exc)) from exc
    if result.returncode:
        raise K11Error('Setup command failed: ' + str(parts[0]) + '. Fix the error and rerun bootstrap.')


def download(record):
    folder = LOCAL / 'downloads'
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / record['url'].rsplit('/', 1)[-1]
    if target.is_file() and sha(target) == record['sha256']:
        return target
    temporary = target.with_suffix(target.suffix + '.partial')
    print('Download ' + target.name, file=sys.stderr, flush=True)
    try:
        request = urllib.request.Request(record['url'], headers={'User-Agent': 'K11-Unleashed-bootstrap'})
        with urllib.request.urlopen(request, timeout=60) as response, temporary.open('wb') as stream:
            while chunk := response.read(1024 * 1024):
                stream.write(chunk)
        if sha(temporary) != record['sha256']:
            raise K11Error('Downloaded archive hash differs: ' + target.name)
        temporary.replace(target)
    except (OSError, urllib.error.URLError) as exc:
        raise K11Error('Download failed: ' + target.name + '. Rerun bootstrap to retry.') from exc
    finally:
        temporary.unlink(missing_ok=True)
    return target


def unpack(record):
    target = LOCAL / record['target']
    marker = target / '.k11-archive.json'
    if marker.is_file() and read_json(marker).get('sha256') == record['sha256']:
        return target
    if target.exists():
        raise K11Error('An unrecognized tool directory already exists: ' + str(target))
    archive = download(record)
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.k11-unpack-', dir=target.parent) as temp:
        stage = Path(temp).resolve()
        with zipfile.ZipFile(archive) as source:
            for entry in source.infolist():
                path = (stage / entry.filename).resolve()
                mode = entry.external_attr >> 16
                if (not path.is_relative_to(stage) or '\\' in entry.filename or
                        stat.S_ISLNK(mode)):
                    raise K11Error('Unsafe path in downloaded archive.')
                if entry.is_dir():
                    path.mkdir(parents=True, exist_ok=True)
                else:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    with source.open(entry) as incoming, path.open('wb') as outgoing:
                        shutil.copyfileobj(incoming, outgoing)
                    path.chmod(0o644 | (mode & 0o111))
        content = stage / record['prefix']
        if not content.is_dir():
            raise K11Error('The archive layout differs from the pinned package.')
        write_json(content / '.k11-archive.json', {'sha256': record['sha256'], 'url': record['url']})
        content.rename(target)
    return target


def native_environment(host, skip_system):
    env = dict(os.environ)
    java_roots = [Path(env['JAVA_HOME'])] if env.get('JAVA_HOME') else []
    if host == 'mac' and shutil.which('brew'):
        formulas = ['openjdk@17'] + (['openjdk'] if skip_system else [])
        for formula in formulas:
            try:
                prefix = Path(run(['brew', '--prefix', formula]))
                java_roots.append(prefix / 'libexec/openjdk.jdk/Contents/Home')
            except K11Error:
                pass
        for formula, suffix in [('git', 'bin'), ('make', 'libexec/gnubin'), ('llvm', 'bin')]:
            try:
                folder = Path(run(['brew', '--prefix', formula])) / suffix
                if folder.is_dir():
                    env['PATH'] = str(folder) + os.pathsep + env.get('PATH', '')
            except K11Error:
                pass
        zlib = Path(run(['brew', '--prefix', 'zlib']))
        for name, folder in [('CPATH', zlib / 'include'), ('LIBRARY_PATH', zlib / 'lib')]:
            if folder.is_dir():
                env[name] = str(folder) + (os.pathsep + env[name] if env.get(name) else '')
    javac = shutil.which('javac', path=env.get('PATH'))
    if javac:
        java_roots.append(Path(javac).resolve().parent.parent)
    if host == 'linux':
        java_roots.append(Path('/usr/lib/jvm/default-java'))
    chosen = None
    for candidate in java_roots:
        try:
            version = run([candidate / 'bin/javac', '-version'])
            if int(re.search(r'javac\s+(\d+)', version)[1]) >= 17:
                chosen = candidate
                break
        except (K11Error, TypeError):
            continue
    if not chosen:
        raise K11Error('JDK 17 or later was not found after setup. Set JAVA_HOME and rerun bootstrap.')
    env['JAVA_HOME'] = str(chosen)
    env['PATH'] = str(chosen / 'bin') + os.pathsep + env.get('PATH', '')
    for name in ['git', 'clang', 'make']:
        if not shutil.which(name, path=env['PATH']):
            raise K11Error('Required native tool is missing: ' + name)
    probe = LOCAL / 'bootstrap-check'
    probe.mkdir(parents=True, exist_ok=True)
    source = probe / 'zlib.c'
    source.write_text('#include <zlib.h>\nint main(void) { return zlibVersion() == 0; }\n')
    execute(['clang', source, '-lz', '-o', probe / 'zlib-check'], env)
    execute([probe / 'zlib-check'], env)
    return env


def prepare_vdex(setup, env):
    source = LOCAL / 'vdexExtractor'
    if not source.exists():
        execute(['git', 'clone', '--no-checkout', setup['vdex_repository'], source], env)
        execute(['git', '-C', source, 'checkout', '--detach', setup['vdex_revision']], env)
    revision = run(['git', '-C', source, 'rev-parse', 'HEAD'])
    changed = run(['git', '-C', source, 'status', '--porcelain', '--untracked-files=no'])
    if revision != setup['vdex_revision'] or changed:
        raise K11Error('The local vdexExtractor source differs from the pinned unchanged revision.')
    execute([sys.executable, ROOT / 'tools/build_vdex.py', '--source', source], env)


def bootstrap(yes=False, dry_run=False, skip_system=False, accept_android_license=False):
    setup = plan(skip_system)
    if dry_run:
        return dict(setup, dry_run=True, host_writes=False)
    if setup['host'] == 'mac' and not skip_system and not shutil.which('brew'):
        raise K11Error('Install Homebrew first, then rerun bootstrap. See https://brew.sh/')
    if not yes:
        print('Bootstrap installs host packages and verified tools under local/.', file=sys.stderr)
        for command in setup['system_commands']:
            print('  ' + shlex.join(command), file=sys.stderr)
        if not sys.stdin.isatty() or not ask('Run local dependency setup?'):
            raise K11Error('Setup was not started. Use bootstrap --yes for noninteractive confirmation.')
    if not accept_android_license:
        print('Review the Android SDK licence: ' + setup['android_license'], file=sys.stderr)
        if not sys.stdin.isatty() or not ask('Do you accept the Android SDK licence for these components?'):
            raise K11Error('Android SDK licence was not accepted. No dependencies were installed.')
    env = dict(os.environ, HOMEBREW_NO_AUTO_UPDATE='1', HOMEBREW_NO_INSTALL_UPGRADE='1')
    for command in setup['system_commands']:
        execute(command, env)
    env = native_environment(setup['host'], skip_system)
    for record in setup['archives']:
        unpack(record)
    prepare_vdex(setup, env)
    jdk = Path(env['JAVA_HOME'])
    sdk = LOCAL / 'android-sdk'
    tools = {'java': str(jdk / 'bin/java'), 'javac': str(jdk / 'bin/javac'),
             'jadx_jar': str(LOCAL / 'jadx-1.5.6/lib/jadx-1.5.6-all.jar'),
             'android_jar': str(sdk / 'platforms/android-28/android.jar'),
             'zipalign': str(sdk / 'build-tools/34.0.0/zipalign'),
             'apksigner_jar': str(sdk / 'build-tools/34.0.0/lib/apksigner.jar'),
             'vdex_extractor': str(LOCAL / 'vdexExtractor/bin/vdexExtractor'),
             'signing_key': str(ROOT / 'signing/proculus/platform.pk8'),
             'signing_cert': str(ROOT / 'signing/proculus/platform.x509.pem'),
             'adb': str(sdk / 'platform-tools/adb')}
    candidate = LOCAL / 'bootstrap-tools.json'
    write_json(candidate, tools)
    checked = Tools(candidate)
    run([tools['adb'], 'version'])
    checked.java_tool('com.android.tools.smali.baksmali.Main', '--version')
    run([checked.java, '-jar', checked.apksigner_jar, 'verify', ROOT / 'third_party/aptoide-tv/aptoide-tv-5.1.3.apk'])
    if TOOL_FILE.exists() and read_json(TOOL_FILE) != tools:
        stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        saved = LOCAL / ('tools.before-bootstrap-' + stamp + '.json')
        shutil.copyfile(TOOL_FILE, saved)
        print('Saved previous tool configuration: ' + saved.name, file=sys.stderr)
    write_json(TOOL_FILE, tools)
    write_json(STATE, {'schema': 1, 'status': 'ready', 'host': setup['host'],
                       'android_license_accepted': True})
    return {'status': 'ready', 'tools_file': str(TOOL_FILE), 'adb': tools['adb'],
            'projector_changes': False}


def offer():
    """Offer once per checkout. Keep scripts, help, and dry runs free of prompts."""
    if (STATE.exists() or TOOL_FILE.exists() or not sys.stdin.isatty() or not sys.stdout.isatty() or
            platform.system() not in ['Darwin', 'Linux']):
        return
    try:
        setup = plan()
    except K11Error:
        return
    print('Setup installs host packages and saves downloaded tools under local/.', file=sys.stderr)
    for command in setup['system_commands']:
        print('  ' + shlex.join(command), file=sys.stderr)
    agreed = ask('First run: set up the local build dependencies with k11.py bootstrap?')
    write_json(STATE, {'schema': 1, 'status': 'offered', 'accepted': agreed})
    if agreed:
        bootstrap(yes=True)
    else:
        print('Setup skipped. Run python k11.py bootstrap when ready.', file=sys.stderr)


def default_adb():
    local = LOCAL / 'android-sdk/platform-tools/adb'
    return str(local) if local.is_file() else 'adb'
