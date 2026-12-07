import gzip
import hashlib
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from k11tools.common import K11Error, profile, read_json, sha, write_json
from k11tools import widevine as wv


class VendorDevice:
    serial = 'test-device'
    adb = ['fake-adb', '-s', serial]

    def __init__(self):
        self.files = dict(wv.FACTORY)
        self.files['/vendor/keep'] = 'a' * 64
        self.image = b'test read-only vendor partition'
        self.mount = '/dev/block/by-name/vendor /vendor ext4 ro,seclabel 0 0'
        self.writes = []
        self.lose_reply = False

    def check(self):
        return profile()['identity'], profile()['firmware']

    def digest(self, path):
        if path != wv.PARTITION:
            raise AssertionError(path)
        return hashlib.sha256(self.image).hexdigest()

    def prop(self, key):
        return 'running'

    def shell(self, *parts, **kwargs):
        if parts == ('cat', '/proc/mounts'):
            return self.mount
        if parts[:2] == ('readlink', '-f'):
            return wv.PARTITION
        if parts[:2] == ('blockdev', '--getsize64'):
            return str(len(self.image))
        if parts[0] == 'find':
            return '\n'.join(digest + '  ' + path for path, digest in self.files.items())
        if parts[:2] == ('sh', '-c'):
            return 'file' if wv.PLUGIN in self.files else 'absent'
        if parts[0] == 'sh' and parts[1].endswith('/operate.sh'):
            self.writes.append(parts)
            if parts[2] == 'install':
                self.files[wv.PLUGIN] = wv.PLUGIN_SHA
            else:
                del self.files[wv.PLUGIN]
            if self.lose_reply:
                self.lose_reply = False
                raise K11Error('Lost ADB reply')
            return 'complete'
        if parts[0] in ['mkdir', 'rm']:
            self.writes.append(parts)
            return ''
        raise AssertionError(parts)


class WidevineGuards(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.backup = self.root / 'backup'
        self.state = self.root / 'state.json'
        self.device = VendorDevice()
        handle = patch.object(wv, 'PARTITION_BYTES', len(self.device.image))
        handle.start()
        self.addCleanup(handle.stop)
        before = wv.snapshot(self.device)
        self.backup.mkdir()
        self.image = self.backup / 'vendor.img.gz'
        with gzip.open(self.image, 'wb') as stream:
            stream.write(self.device.image)
        self.saved = {'schema': 1, 'profile': profile()['id'], 'serial': self.device.serial,
                      'partition': wv.PARTITION, 'bytes': len(self.device.image),
                      'raw_sha256': self.device.digest(wv.PARTITION), 'before': before,
                      'image': {'file': self.image.name, 'sha256': sha(self.image)}}
        write_json(self.backup / 'widevine-backup.json', self.saved)
        # The command runner would push files. No real process or device is used here.
        self.runner = patch.object(wv, 'run', return_value='')
        self.runner.start()
        self.addCleanup(self.runner.stop)

    def test_bundled_library_matches_recorded_hash_and_arm32_header(self):
        data = wv.library().read_bytes()
        self.assertEqual(data[:6], b'\x7fELF\x01\x01')
        self.assertEqual(int.from_bytes(data[18:20], 'little'), 40)

    def test_dry_run_does_not_stage_or_write_state(self):
        result = wv.install(self.device, self.backup, self.state, dry_run=True)
        self.assertFalse(result['device_writes'])
        self.assertFalse(self.device.writes)
        self.assertFalse(self.state.exists())

    def test_changed_compressed_backup_is_refused(self):
        self.image.write_bytes(b'changed')
        with self.assertRaises(K11Error):
            wv.install(self.device, self.backup, self.state)
        self.assertFalse(self.device.writes)

    def test_wrong_uncompressed_backup_is_refused_even_with_new_compressed_hash(self):
        with gzip.open(self.image, 'wb') as stream:
            stream.write(b'x' * len(self.device.image))
        self.saved['image']['sha256'] = sha(self.image)
        write_json(self.backup / 'widevine-backup.json', self.saved)
        with self.assertRaises(K11Error):
            wv.install(self.device, self.backup, self.state)
        self.assertFalse(self.device.writes)

    def test_changed_partition_is_refused(self):
        self.device.image = b'x' * len(self.device.image)
        with self.assertRaises(K11Error):
            wv.install(self.device, self.backup, self.state)
        self.assertFalse(self.device.writes)

    def test_existing_plugin_is_never_overwritten(self):
        self.device.files[wv.PLUGIN] = wv.PLUGIN_SHA
        with self.assertRaises(K11Error):
            wv.install(self.device, self.backup, self.state)
        self.assertFalse(self.device.writes)

    def test_backup_from_another_device_is_refused(self):
        self.device.serial = 'other-device'
        with self.assertRaises(K11Error):
            wv.install(self.device, self.backup, self.state)
        self.assertFalse(self.device.writes)

    def test_mount_overlay_and_writable_vendor_are_refused(self):
        for mount in [self.device.mount.replace('ro,', 'rw,'),
                      self.device.mount + '\nnone /vendor/lib/mediadrm tmpfs rw 0 0']:
            with self.subTest(mount=mount):
                self.device.mount = mount
                with self.assertRaises(K11Error):
                    wv.snapshot(self.device)
        self.assertFalse(self.device.writes)

    def test_wrong_physical_partition_is_refused(self):
        old_shell = self.device.shell
        def shell(*args, **kwargs):
            return '/dev/block/dm-0' if args[:2] == ('readlink', '-f') else old_shell(*args, **kwargs)
        self.device.shell = shell
        with self.assertRaises(K11Error):
            wv.snapshot(self.device)
        self.assertFalse(self.device.writes)

    def test_install_then_rollback_preserves_other_files(self):
        before = dict(self.device.files)
        wv.install(self.device, self.backup, self.state)
        self.assertEqual(self.device.files[wv.PLUGIN], wv.PLUGIN_SHA)
        wv.rollback(self.device, self.state)
        self.assertEqual(self.device.files, before)
        self.assertEqual(read_json(self.state)['phase'], 'rolled_back')

    def test_lost_install_reply_can_be_rolled_back(self):
        self.device.lose_reply = True
        with self.assertRaises(K11Error):
            wv.install(self.device, self.backup, self.state)
        self.assertEqual(read_json(self.state)['phase'], 'review_required')
        wv.rollback(self.device, self.state)
        self.assertNotIn(wv.PLUGIN, self.device.files)

    def test_rollback_refuses_an_unrelated_vendor_change(self):
        wv.install(self.device, self.backup, self.state)
        self.device.files['/vendor/keep'] = 'b' * 64
        before = list(self.device.writes)
        with self.assertRaises(K11Error):
            wv.rollback(self.device, self.state)
        self.assertEqual(self.device.writes, before)

    def test_backup_stream_is_checked_and_raw_capture_is_removed(self):
        output = self.root / 'new-backup'
        def capture(parts, stdout, **kwargs):
            self.assertEqual(parts[-2:], ['if=' + wv.PARTITION, 'bs=1048576'])
            stdout.write(self.device.image)
            return subprocess.CompletedProcess(parts, 0)
        with patch.object(wv.subprocess, 'run', side_effect=capture):
            result = wv.backup(self.device, output)
        self.assertTrue(result['image_verified'])
        self.assertFalse((output / 'vendor.img.partial').exists())
        wv.checked_backup(self.device, output)
        self.assertFalse(self.device.writes)


if __name__ == '__main__':
    unittest.main()
