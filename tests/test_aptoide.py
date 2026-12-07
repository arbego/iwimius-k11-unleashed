from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import k11
from k11tools import aptoide
from k11tools.build import build, features
from k11tools.common import K11Error, profile
from k11tools.device import Device


class StoreDevice:
    def __init__(self):
        self.installed = False
        self.digest = aptoide.APK_SHA
        self.permission = 'default'
        self.permission_fails = False
        self.writes = []

    def check_identity(self):
        return {}, 'V1.0.0.94'

    def current(self, package):
        assert self.installed and package == aptoide.PACKAGE
        return {'sha256': self.digest, 'version_code': aptoide.VERSION_CODE}

    def install(self, apk):
        self.writes.append(('install', apk))
        self.installed = True

    def shell(self, *args, **kwargs):
        assert not kwargs.get('root'), 'Aptoide must not use root.'
        if args[:3] == ('pm', 'list', 'packages'):
            return 'package:' + aptoide.PACKAGE if self.installed else ''
        if args[:2] == ('appops', 'set'):
            self.writes.append(args)
            if not self.permission_fails:
                self.permission = args[-1]
            return ''
        if args[:2] == ('appops', 'get'):
            return 'REQUEST_INSTALL_PACKAGES: ' + self.permission
        raise AssertionError(args)


class AptoideFeature(unittest.TestCase):
    def setUp(self):
        self.device = StoreDevice()

    def test_install_verifies_apk_and_allows_normal_install_requests(self):
        result = aptoide.install(self.device)
        self.assertTrue(result['bundled_version_installed'])
        self.assertEqual(result['install_permission'], 'allow')
        self.assertEqual(self.device.writes, [('install', aptoide.APK),
                         ('appops', 'set', aptoide.PACKAGE, 'REQUEST_INSTALL_PACKAGES', 'allow')])

    def test_dry_run_does_not_install_or_change_permissions(self):
        result = aptoide.install(self.device, dry_run=True)
        self.assertTrue(result['apk_install_required'])
        self.assertFalse(result['device_writes'])
        self.assertFalse(self.device.writes)

    def test_existing_bundled_build_is_not_reinstalled(self):
        self.device.installed = True
        result = aptoide.install(self.device)
        self.assertTrue(result['already_installed'])
        self.assertEqual(len(self.device.writes), 1)
        self.assertEqual(self.device.writes[0][:2], ('appops', 'set'))

    def test_another_installed_build_is_not_replaced(self):
        self.device.installed = True
        self.device.digest = 'another build'
        with self.assertRaises(K11Error):
            aptoide.install(self.device)
        self.assertFalse(self.device.writes)

    def test_changed_bundled_apk_stops_before_device_write(self):
        with tempfile.TemporaryDirectory() as folder:
            changed = Path(folder) / 'changed.apk'
            changed.write_bytes(b'changed')
            with patch.object(aptoide, 'APK', changed), self.assertRaises(K11Error):
                aptoide.install(self.device)
        self.assertFalse(self.device.writes)

    def test_permission_failure_can_be_retried_without_reinstalling(self):
        self.device.permission_fails = True
        with self.assertRaises(K11Error):
            aptoide.install(self.device)
        self.assertTrue(self.device.installed)
        self.device.permission_fails = False
        aptoide.install(self.device)
        self.assertEqual(sum(call[0] == 'install' for call in self.device.writes), 1)
        self.assertEqual(self.device.permission, 'allow')

    def test_cli_routes_custom_adb_and_dry_run(self):
        with patch.object(k11, 'Device', return_value=self.device) as device, redirect_stdout(StringIO()):
            result = k11.main(['aptoide', 'install', '--serial', 'test-device', '--adb', 'my-adb',
                              '--adb-port', '5038', '--dry-run'])
        self.assertEqual(result, 0)
        device.assert_called_once_with('test-device', 'my-adb', 5038)
        self.assertFalse(self.device.writes)

    def test_bundled_feature_is_listed_and_build_gives_install_command(self):
        self.assertEqual(features()['aptoide']['kind'], 'bundled-apk')
        with patch('k11tools.build.Tools') as tools, self.assertRaisesRegex(K11Error, 'aptoide install'):
            build(Path('unused'), Path('unused'), Path('unused'), ['aptoide'])
        tools.assert_not_called()

    def test_identity_check_uses_no_root_and_full_check_keeps_factory_guards(self):
        spec = profile()
        device = Device('test-device')
        hashes = {}
        for item in spec['packages'].values():
            hashes[item['factory_path']] = item['apk_sha256']
            if item.get('vdex_path'):
                hashes[item['vdex_path']] = item['vdex_sha256']
        def shell(*args, **kwargs):
            if args == ('cat', '/kkmain/main_info.ini'):
                return 'VERSION=' + spec['firmware']
            if args == ('id',) and kwargs.get('root'):
                return 'uid=0(root)'
            raise AssertionError(args)
        with patch.object(device, 'prop', side_effect=spec['identity'].__getitem__), \
                patch.object(device, 'shell', side_effect=shell) as remote, \
                patch.object(device, 'digest', side_effect=hashes.__getitem__) as digest:
            self.assertEqual(device.check_identity(), (spec['identity'], spec['firmware']))
            digest.assert_not_called()
            self.assertFalse(any(call.kwargs.get('root') for call in remote.call_args_list))
            device.check()
            remote.assert_any_call('id', root=True)
            self.assertEqual(digest.call_count, len(hashes))
            digest.side_effect = lambda path: 'changed'
            with self.assertRaises(K11Error):
                device.check()


if __name__ == '__main__':
    unittest.main()
