from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import k11
from k11tools import bootstrap as b
from k11tools.common import K11Error, sha


class BootstrapChecks(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.local = Path(self.temp.name) / 'local'
        self.state = self.local / 'bootstrap-state.json'
        self.tools = self.local / 'tools.json'
        for name, value in [('LOCAL', self.local), ('STATE', self.state), ('TOOL_FILE', self.tools)]:
            handle = patch.object(b, name, value)
            handle.start()
            self.addCleanup(handle.stop)
        for stream in ['stdout', 'stderr']:
            handle = redirect_stdout(StringIO()) if stream == 'stdout' else redirect_stderr(StringIO())
            handle.__enter__()
            self.addCleanup(handle.__exit__, None, None, None)

    def mac(self):
        for name, value in [('system', 'Darwin'), ('machine', 'arm64')]:
            handle = patch.object(b.platform, name, return_value=value)
            handle.start()
            self.addCleanup(handle.stop)

    def interactive(self):
        for stream in [b.sys.stdin, b.sys.stdout]:
            handle = patch.object(stream, 'isatty', return_value=True)
            handle.start()
            self.addCleanup(handle.stop)

    def test_mac_and_debian_plans_select_the_expected_package_manager(self):
        with patch.object(b.platform, 'system', return_value='Darwin'), \
                patch.object(b.platform, 'machine', return_value='arm64'):
            self.assertEqual(b.plan()['system_commands'][0][:2], ['brew', 'install'])
        with patch.object(b.platform, 'system', return_value='Linux'), \
                patch.object(b.platform, 'machine', return_value='x86_64'), \
                patch.object(b.shutil, 'which', return_value='/bin/apt-get'), \
                patch.object(b.os, 'geteuid', return_value=1000):
            setup = b.plan()
            self.assertEqual(setup['system_commands'][0], ['sudo', 'apt-get', 'update'])
            self.assertIn('default-jdk', setup['system_commands'][1])
            self.assertTrue(any('build-tools_r34-linux.zip' in r['url'] for r in setup['archives']))

    def test_unsupported_hosts_stop_before_setup(self):
        for system, machine in [('Windows', 'AMD64'), ('Linux', 'aarch64')]:
            with self.subTest(system=system), patch.object(b.platform, 'system', return_value=system), \
                    patch.object(b.platform, 'machine', return_value=machine), \
                    self.assertRaises(K11Error):
                b.plan()
        self.assertFalse(self.local.exists())

    def test_dry_run_does_not_create_files_or_execute_package_commands(self):
        self.mac()
        with patch.object(b, 'execute') as execute:
            result = b.bootstrap(dry_run=True)
        self.assertFalse(result['host_writes'])
        execute.assert_not_called()
        self.assertFalse(self.local.exists())

    def test_first_run_decline_is_saved_and_not_repeated(self):
        self.mac()
        self.interactive()
        with patch('builtins.input', return_value='n') as answer, patch.object(b, 'bootstrap') as setup:
            b.offer()
            b.offer()
        answer.assert_called_once()
        setup.assert_not_called()
        self.assertFalse(json.loads(self.state.read_text())['accepted'])

    def test_first_run_accept_starts_setup(self):
        self.mac()
        self.interactive()
        with patch('builtins.input', return_value='yes'), patch.object(b, 'bootstrap') as setup:
            b.offer()
        setup.assert_called_once_with(yes=True)

    def test_noninteractive_runs_and_existing_configuration_do_not_prompt(self):
        with patch.object(b.sys.stdin, 'isatty', return_value=False), patch.object(b, 'ask') as ask:
            b.offer()
        ask.assert_not_called()
        self.assertFalse(self.local.exists())
        self.local.mkdir()
        self.tools.write_text('{}')
        self.interactive()
        with patch.object(b, 'ask') as ask:
            b.offer()
        ask.assert_not_called()

    def test_cli_help_and_device_dry_run_never_offer_setup(self):
        with patch.object(b, 'offer') as offer:
            with self.assertRaises(SystemExit) as result:
                k11.main(['--help'])
            self.assertEqual(result.exception.code, 0)
            with patch.object(k11, 'Device'), patch.object(k11.aptoide, 'install', return_value={}):
                self.assertEqual(k11.main(['aptoide', 'install', '--serial', 'test', '--dry-run']), 0)
        offer.assert_not_called()

    def test_sdk_licence_refusal_stops_before_package_installation(self):
        self.mac()
        with patch.object(b.sys.stdin, 'isatty', return_value=False), \
                patch.object(b.shutil, 'which', return_value='/bin/brew'), \
                patch.object(b, 'execute') as execute, self.assertRaises(K11Error):
            b.bootstrap(yes=True)
        execute.assert_not_called()
        self.assertFalse(self.local.exists())

    def test_wrong_download_hash_does_not_publish_cached_file(self):
        record = {'url': 'https://example.com/tool.zip', 'sha256': '0' * 64}
        from io import BytesIO
        with patch.object(b.urllib.request, 'urlopen', return_value=BytesIO(b'wrong bytes')), \
                self.assertRaises(K11Error):
            b.download(record)
        self.assertFalse((self.local / 'downloads/tool.zip').exists())
        self.assertFalse((self.local / 'downloads/tool.zip.partial').exists())

    def test_archive_cannot_write_outside_its_directory_or_create_symlinks(self):
        for name, mode in [('../outside', stat.S_IFREG | 0o644), ('link', stat.S_IFLNK | 0o777)]:
            with self.subTest(name=name):
                archive = Path(self.temp.name) / 'unsafe.zip'
                with zipfile.ZipFile(archive, 'w') as stream:
                    entry = zipfile.ZipInfo(name)
                    entry.external_attr = mode << 16
                    stream.writestr(entry, b'target')
                record = {'target': 'tools', 'prefix': '', 'sha256': sha(archive), 'url': 'https://example.com/unsafe.zip'}
                with patch.object(b, 'download', return_value=archive), self.assertRaises(K11Error):
                    b.unpack(record)
                self.assertFalse((self.local / 'tools').exists())
                self.assertFalse((self.local / 'outside').exists())

    def test_archive_executable_modes_and_verified_repeat_are_preserved(self):
        archive = Path(self.temp.name) / 'tool.zip'
        with zipfile.ZipFile(archive, 'w') as stream:
            entry = zipfile.ZipInfo('upstream/bin/tool')
            entry.external_attr = (stat.S_IFREG | 0o755) << 16
            stream.writestr(entry, b'example tool')
        record = {'target': 'tools', 'prefix': 'upstream', 'sha256': sha(archive), 'url': 'https://example.com/tool.zip'}
        with patch.object(b, 'download', return_value=archive) as download:
            target = b.unpack(record)
            self.assertTrue((target / 'bin/tool').stat().st_mode & 0o111)
            self.assertEqual(b.unpack(record), target)
            download.assert_called_once()

    def test_tool_config_is_only_replaced_after_validation_and_old_copy_is_kept(self):
        self.mac()
        self.local.mkdir()
        previous = {'java': 'previous-tool'}
        self.tools.write_text(json.dumps(previous))
        with patch.object(b, 'native_environment', return_value={'JAVA_HOME': '/test/jdk'}), \
                patch.object(b, 'unpack'), patch.object(b, 'prepare_vdex'), \
                patch.object(b, 'run', return_value='verified'), patch.object(b, 'Tools') as tools:
            result = b.bootstrap(yes=True, skip_system=True, accept_android_license=True)
        self.assertEqual(result['status'], 'ready')
        self.assertTrue(json.loads(self.tools.read_text())['java'].endswith('/bin/java'))
        backups = list(self.local.glob('tools.before-bootstrap-*.json'))
        self.assertEqual(len(backups), 1)
        self.assertEqual(json.loads(backups[0].read_text()), previous)
        tools.assert_called_once()
        self.assertEqual(json.loads(self.state.read_text())['status'], 'ready')

    def test_failed_tool_validation_preserves_existing_configuration(self):
        self.mac()
        self.local.mkdir()
        previous = {'java': 'previous-tool'}
        self.tools.write_text(json.dumps(previous))
        with patch.object(b, 'native_environment', return_value={'JAVA_HOME': '/test/jdk'}), \
                patch.object(b, 'unpack'), patch.object(b, 'prepare_vdex'), \
                patch.object(b, 'Tools', side_effect=K11Error('tool check failed')), self.assertRaises(K11Error):
            b.bootstrap(yes=True, skip_system=True, accept_android_license=True)
        self.assertEqual(json.loads(self.tools.read_text()), previous)
        self.assertFalse(self.state.exists())


if __name__ == '__main__':
    unittest.main()
