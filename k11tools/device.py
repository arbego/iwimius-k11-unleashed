from pathlib import Path
import re
import shlex

from .common import K11Error, check_backup, checked_file, profile, read_json, run, sha, write_json

KEYSTONE_KEYS = ['persist.' + prefix + '.keystone.' + suffix
                 for prefix in ['sys', 'hisi']
                 for suffix in ['enable', 'lt', 'rt', 'lb', 'rb', 'alias.edge', 'alias.scale']]
QUIET_KEYS = ['persist.sys.k11.quiet_mode', 'sys.k11.quiet.restore_done']
CHECK_KEYS = KEYSTONE_KEYS + QUIET_KEYS + ['yaber.silent.mode', 'persist.sys.BootAutoKeystone']


class Device:
    def __init__(self, serial, adb='adb', port=5037):
        if not serial or serial.startswith('-'):
            raise K11Error('Supply one ADB device serial.')
        self.serial = serial
        self.adb = [adb, '-P', str(port), '-s', serial]

    def shell(self, *parts, root=False, timeout=60):
        command = shlex.join(str(x) for x in parts)
        if root:
            command = shlex.join(['su', '0', 'sh', '-c', command])
        return run(self.adb + ['shell', command], timeout=timeout)

    def prop(self, key):
        return self.shell('getprop', key)

    def setprop(self, key, value):
        if key not in QUIET_KEYS:
            raise K11Error('Only the two Quiet Mode metadata properties can be written.')
        self.shell('setprop', key, value, root=True)
        if self.prop(key) != value:
            raise K11Error('The Quiet Mode metadata write did not complete.')

    def digest(self, path):
        output = self.shell('sha256sum', path).split()
        if not output or not re.fullmatch('[a-f0-9]{64}', output[0]):
            raise K11Error('The device did not return a valid file hash.')
        return output[0]

    def current(self, package):
        paths = self.shell('pm', 'path', package).splitlines()
        if len(paths) != 1 or not paths[0].startswith('package:'):
            raise K11Error('Expected one installed APK for ' + package)
        path = paths[0][8:]
        info = self.shell('dumpsys', 'package', package)
        uid = re.search(r'\buserId=(\d+)', info)
        version = re.search(r'\bversionCode=(\d+)', info)
        if not uid or not version:
            raise K11Error('Cannot read the package UID or version.')
        return {'path': path, 'sha256': self.digest(path), 'uid': int(uid[1]),
                'version_code': int(version[1]), 'updated_system_app': 'UPDATED_SYSTEM_APP' in info}

    def check_identity(self):
        spec = profile()
        identity = {key: self.prop(key) for key in spec['identity']}
        info = self.shell('cat', '/kkmain/main_info.ini')
        version = re.search(r'^\s*VERSION\s*=\s*([^;\r\n]+)', info, re.M)
        firmware = version[1].strip() if version else ''
        if identity != spec['identity'] or firmware != spec['firmware']:
            raise K11Error('This device or firmware does not match the supported K11 profile.')
        return identity, firmware

    def check(self):
        spec = profile()
        identity, firmware = self.check_identity()
        if 'uid=0(' not in self.shell('id', root=True):
            raise K11Error('Root access is required for this K11 profile.')
        for key, entry in spec['packages'].items():
            if self.digest(entry['factory_path']) != entry['apk_sha256']:
                raise K11Error('The factory APK does not match: ' + key)
            if entry.get('vdex_path') and self.digest(entry['vdex_path']) != entry['vdex_sha256']:
                raise K11Error('The factory VDEX does not match: ' + key)
        return identity, firmware

    def properties(self):
        return {key: self.prop(key) for key in CHECK_KEYS}

    def pull(self, remote, destination):
        destination = Path(destination)
        destination.parent.mkdir(parents=True, exist_ok=True)
        run(self.adb + ['pull', remote, destination])
        digest = sha(destination)
        if self.digest(remote) != digest:
            raise K11Error('A file changed during backup. Make a new backup.')
        return digest

    def install(self, apk):
        output = run(self.adb + ['install', '-r', apk], timeout=180)
        if 'Success' not in output:
            raise K11Error('Android did not report a successful APK installation.')

    def restart_settings(self):
        result = self.shell('am', 'start-foreground-service', '-n', 'com.yaber.tvsettings/.FloatWindowService')
        if 'Error' in result or 'Exception' in result:
            raise K11Error('The stock settings service did not start.')


def status(device):
    identity, firmware = device.check()
    return {'profile': profile()['id'], 'identity': identity, 'firmware': firmware,
            'packages': {key: device.current(spec['package'])
                         for key, spec in profile()['packages'].items()}}


def backup(device, folder):
    folder = Path(folder)
    if folder.exists() and any(folder.iterdir()):
        raise K11Error('Use a new empty backup directory.')
    identity, firmware = device.check()
    folder.mkdir(parents=True, exist_ok=True)
    manifest = {'schema': 1, 'profile': profile()['id'], 'serial': device.serial,
                'identity': identity, 'firmware': firmware, 'packages': {},
                'properties': device.properties()}
    for key, spec in profile()['packages'].items():
        current = device.current(spec['package'])
        entry = {'package': spec['package']}
        for name, remote in [('factory', spec['factory_path']), ('current', current['path'])]:
            filename = key + '/' + name + '.apk'
            digest = device.pull(remote, folder / filename)
            entry[name] = {'file': filename, 'sha256': digest, 'path': remote}
        entry['current'].update({k: current[k] for k in ['uid', 'version_code', 'updated_system_app']})
        if spec.get('vdex_path'):
            filename = key + '/factory.vdex'
            digest = device.pull(spec['vdex_path'], folder / filename)
            entry['vdex'] = {'file': filename, 'sha256': digest}
        manifest['packages'][key] = entry
    write_json(folder / 'backup.json', manifest)
    check_backup(folder)
    return {'backup': str(folder), 'profile': manifest['profile'], 'verified': True}


def install(device, backup_folder, build_folder, state_path, dry_run=False):
    backup_folder, build_folder, state_path = Path(backup_folder), Path(build_folder), Path(state_path)
    if state_path.exists():
        raise K11Error('Use a new deployment state file. Keep the previous state for rollback.')
    manifest = check_backup(backup_folder)
    build = read_json(build_folder / 'build.json')
    if build.get('profile') != profile()['id'] or build.get('certificate_sha256') != profile()['certificate_sha256']:
        raise K11Error('The build profile or signing certificate does not match.')
    if manifest['serial'] != device.serial:
        raise K11Error('The backup belongs to a different ADB serial.')
    device.check()
    plan = []
    for key, entry in build['packages'].items():
        if key not in profile()['packages']:
            raise K11Error('Unknown package in the build report.')
        apk = checked_file(build_folder, entry)
        current = device.current(profile()['packages'][key]['package'])
        saved = manifest['packages'][key]['current']
        spec = profile()['packages'][key]
        if (current['sha256'] != saved['sha256'] or current['uid'] != spec['uid'] or
                current['version_code'] != spec['version_code']):
            raise K11Error('The installed package changed after backup: ' + key)
        plan.append((key, apk, current, entry['sha256']))
    if not plan:
        raise K11Error('The build contains no app updates.')
    if dry_run:
        return {'dry_run': True, 'packages': [x[0] for x in plan], 'device_writes': False}
    state = {'schema': 1, 'serial': device.serial, 'profile': profile()['id'],
             'backup': str(backup_folder.resolve()), 'build': str(build_folder.resolve()),
             'properties_before': device.properties(), 'packages': {}, 'phase': 'prepared'}
    for key, apk, current, target in plan:
        state['packages'][key] = {'before': current, 'target_sha256': target, 'phase': 'pending'}
    write_json(state_path, state)
    if 'quiet-mode' in build['features']:
        saved = state['properties_before']['persist.sys.k11.quiet_mode']
        runtime = state['properties_before']['yaber.silent.mode']
        if saved not in ['0', '1'] and runtime not in ['0', '1']:
            raise K11Error('Cannot read the current Quiet Mode value. No APK was installed.')
        state['quiet_metadata_written'] = True
        write_json(state_path, state)
        device.setprop('sys.k11.quiet.restore_done', '1')
        device.setprop('persist.sys.k11.quiet_mode', saved if saved in ['0', '1'] else runtime)
    try:
        for key, apk, current, target in plan:
            state['packages'][key]['phase'] = 'install_requested'
            write_json(state_path, state)
            device.install(apk)
            result = device.current(profile()['packages'][key]['package'])
            if result['sha256'] != target or result['uid'] != profile()['packages'][key]['uid'] or not result['updated_system_app']:
                raise K11Error('The installed APK or system identity does not match: ' + key)
            state['packages'][key]['phase'] = 'installed'
            write_json(state_path, state)
        if 'settings' in state['packages']:
            device.restart_settings()
        device.check()
        after = device.properties()
        keep = KEYSTONE_KEYS + ['yaber.silent.mode', 'persist.sys.BootAutoKeystone']
        if any(after[key] != state['properties_before'][key] for key in keep):
            raise K11Error('A native setting changed during installation. Keep the state file for review.')
        state['phase'] = 'installed'
        state['properties_after'] = after
        write_json(state_path, state)
    except Exception:
        state['phase'] = 'review_required'
        write_json(state_path, state)
        raise
    return {'phase': state['phase'], 'packages': list(state['packages']), 'state': str(state_path)}


def rollback(device, state_path, dry_run=False):
    state_path = Path(state_path)
    state = read_json(state_path)
    if state['serial'] != device.serial or state['profile'] != profile()['id']:
        raise K11Error('The deployment record belongs to a different device or profile.')
    device.check()
    backup_folder = Path(state['backup'])
    saved = check_backup(backup_folder)
    plan = []
    for key, entry in reversed(list(state['packages'].items())):
        spec = profile()['packages'][key]
        current = device.current(spec['package'])
        original = saved['packages'][key]['current']
        apk = checked_file(backup_folder, original)
        if current['sha256'] not in [original['sha256'], entry['target_sha256']]:
            raise K11Error('Another app update is installed. Rollback stopped: ' + key)
        plan.append((key, spec, original, current, apk))
    if dry_run:
        return {'dry_run': True, 'packages': [x[0] for x in plan], 'device_writes': False}
    state['phase'] = 'rollback_requested'
    write_json(state_path, state)
    if state.get('quiet_metadata_written'):
        device.setprop('sys.k11.quiet.restore_done', '1')
    for key, spec, original, current, apk in plan:
        if current['sha256'] != original['sha256']:
            if original['path'] == spec['factory_path']:
                # The K11 command removes this package's update. -k retains its data.
                output = device.shell('pm', 'uninstall', '-k', '--versionCode', str(spec['version_code']), spec['package'])
                if output != 'Success':
                    raise K11Error('Android did not restore the factory app: ' + key)
            else:
                device.install(apk)
        if device.current(spec['package'])['sha256'] != original['sha256']:
            raise K11Error('The restored app does not match its saved hash: ' + key)
        state['packages'][key]['phase'] = 'restored'
        write_json(state_path, state)
    if 'settings' in state['packages']:
        device.restart_settings()
    if state.get('quiet_metadata_written'):
        for key in QUIET_KEYS:
            device.setprop(key, state['properties_before'][key])
    device.check()
    state['phase'] = 'rolled_back'
    write_json(state_path, state)
    return {'phase': state['phase'], 'app_data_retained': True}
