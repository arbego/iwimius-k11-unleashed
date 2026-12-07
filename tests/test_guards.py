import copy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from k11tools.common import K11Error, checked_file, sha, write_json
from k11tools.device import Device, CHECK_KEYS, install, rollback


class FakeDevice:
    serial = 'test-device'

    def __init__(self, spec):
        self.spec = spec
        self.writes = []
        self.props = {key: 'true' for key in CHECK_KEYS}
        self.current_state = {'path': '/system/app/test.apk', 'sha256': spec['packages']['test']['apk_sha256'],
                              'uid': 1000, 'version_code': 7, 'updated_system_app': False}

    def check(self):
        return {}, 'test'

    def current(self, package):
        return copy.deepcopy(self.current_state)

    def properties(self):
        return dict(self.props)

    def setprop(self, key, value):
        self.writes.append(('setprop', key, value))
        self.props[key] = value

    def install(self, apk):
        self.writes.append(('install', str(apk)))
        self.current_state.update(path='/data/app/test.apk', sha256=sha(apk), updated_system_app=True)

    def shell(self, *args):
        self.writes.append(args)
        if args[:2] == ('pm', 'uninstall'):
            self.current_state.update(path='/system/app/test.apk', sha256=self.spec['packages']['test']['apk_sha256'], updated_system_app=False)
            return 'Success'
        raise AssertionError(args)


class DeploymentGuards(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.backup = self.root / 'backup'
        self.build = self.root / 'build'
        self.backup.mkdir()
        self.build.mkdir()
        (self.backup / 'original.apk').write_bytes(b'owner factory app')
        (self.build / 'test.apk').write_bytes(b'new local app')
        self.spec = {'id': 'test', 'firmware': 'test', 'identity': {}, 'certificate_sha256': 'test-cert',
                     'packages': {'test': {'package': 'test.package', 'factory_path': '/system/app/test.apk',
                                           'apk_sha256': sha(self.backup / 'original.apk'), 'uid': 1000, 'version_code': 7}}}
        saved = {'file': 'original.apk', 'path': '/system/app/test.apk', 'sha256': self.spec['packages']['test']['apk_sha256']}
        write_json(self.backup / 'backup.json', {'profile': 'test', 'identity': {}, 'firmware': 'test',
                   'serial': 'test-device', 'packages': {'test': {'factory': saved, 'current': saved}}})
        write_json(self.build / 'build.json', {'profile': 'test', 'certificate_sha256': 'test-cert', 'features': ['test'],
                   'packages': {'test': {'file': 'test.apk', 'sha256': sha(self.build / 'test.apk')}}})
        self.device = FakeDevice(self.spec)
        self.state = self.root / 'state.json'
        for module in ['k11tools.common', 'k11tools.device']:
            handle = patch(module + '.profile', return_value=self.spec)
            handle.start()
            self.addCleanup(handle.stop)

    def test_dry_run_has_no_device_or_state_writes(self):
        result = install(self.device, self.backup, self.build, self.state, True)
        self.assertTrue(result['dry_run'])
        self.assertFalse(self.device.writes)
        self.assertFalse(self.state.exists())

    def test_changed_backup_stops_before_device_write(self):
        (self.backup / 'original.apk').write_bytes(b'changed')
        with self.assertRaises(K11Error):
            install(self.device, self.backup, self.build, self.state)
        self.assertFalse(self.device.writes)

    def test_changed_installed_app_stops_before_device_write(self):
        self.device.current_state['sha256'] = 'another update'
        with self.assertRaises(K11Error):
            install(self.device, self.backup, self.build, self.state)
        self.assertFalse(self.device.writes)

    def test_changed_build_stops_before_device_write(self):
        (self.build / 'test.apk').write_bytes(b'changed')
        with self.assertRaises(K11Error):
            install(self.device, self.backup, self.build, self.state)
        self.assertFalse(self.device.writes)

    def test_install_then_targeted_rollback(self):
        install(self.device, self.backup, self.build, self.state)
        result = rollback(self.device, self.state)
        self.assertEqual(result['phase'], 'rolled_back')
        removal = self.device.writes[-1]
        self.assertEqual(removal, ('pm', 'uninstall', '-k', '--versionCode', '7', 'test.package'))

    def test_rollback_refuses_another_update(self):
        install(self.device, self.backup, self.build, self.state)
        self.device.current_state['sha256'] = 'unrelated update'
        previous = list(self.device.writes)
        with self.assertRaises(K11Error):
            rollback(self.device, self.state)
        self.assertEqual(self.device.writes, previous)

    def test_checked_file_cannot_escape_its_directory(self):
        outside = self.root / 'outside'
        outside.write_bytes(b'outside')
        with self.assertRaises(K11Error):
            checked_file(self.backup, {'file': '../outside', 'sha256': sha(outside)})

    def test_device_helper_cannot_write_keystone(self):
        device = Device('test-device')
        with self.assertRaises(K11Error):
            device.setprop('persist.sys.keystone.enable', 'false')

    def test_backup_from_another_device_is_refused(self):
        self.device.serial = 'another-device'
        with self.assertRaises(K11Error):
            install(self.device, self.backup, self.build, self.state)
        self.assertFalse(self.device.writes)

    def test_wrong_signing_profile_is_refused(self):
        from k11tools.common import read_json
        report = read_json(self.build / 'build.json')
        report['certificate_sha256'] = 'another-certificate'
        write_json(self.build / 'build.json', report)
        with self.assertRaises(K11Error):
            install(self.device, self.backup, self.build, self.state)
        self.assertFalse(self.device.writes)

    def test_rollback_restores_an_existing_app_update(self):
        from k11tools.common import read_json
        previous = self.backup / 'previous.apk'
        previous.write_bytes(b'previous installed update')
        manifest = read_json(self.backup / 'backup.json')
        manifest['packages']['test']['current'] = {'file': 'previous.apk', 'path': '/data/app/previous.apk',
                                                   'sha256': sha(previous)}
        write_json(self.backup / 'backup.json', manifest)
        self.device.current_state.update(path='/data/app/previous.apk', sha256=sha(previous), updated_system_app=True)
        install(self.device, self.backup, self.build, self.state)
        rollback(self.device, self.state)
        self.assertEqual(self.device.writes[-1], ('install', str(previous.resolve())))
        self.assertEqual(self.device.current_state['sha256'], sha(previous))

    def test_lost_install_reply_can_be_rolled_back(self):
        from k11tools.common import read_json
        real_install = self.device.install
        def lost_reply(apk):
            real_install(apk)
            raise K11Error('The ADB reply was lost.')
        self.device.install = lost_reply
        with self.assertRaises(K11Error):
            install(self.device, self.backup, self.build, self.state)
        self.assertEqual(read_json(self.state)['phase'], 'review_required')
        rollback(self.device, self.state)
        self.assertEqual(self.device.current_state['sha256'], self.spec['packages']['test']['apk_sha256'])

    def test_quiet_metadata_is_seeded_without_changing_runtime(self):
        from k11tools.common import read_json
        report = read_json(self.build / 'build.json')
        report['features'] = ['quiet-mode']
        write_json(self.build / 'build.json', report)
        self.device.props.update({'persist.sys.k11.quiet_mode': '', 'sys.k11.quiet.restore_done': '',
                                  'yaber.silent.mode': '0'})
        original = dict(self.device.props)
        install(self.device, self.backup, self.build, self.state)
        self.assertEqual(self.device.props['persist.sys.k11.quiet_mode'], '0')
        self.assertEqual(self.device.props['sys.k11.quiet.restore_done'], '1')
        self.assertEqual(self.device.props['yaber.silent.mode'], '0')
        rollback(self.device, self.state)
        self.assertEqual(self.device.props, original)


if __name__ == '__main__':
    unittest.main()
