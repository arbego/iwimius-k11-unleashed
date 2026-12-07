"""Install the bundled, exact L3 plugin with a checked vendor backup."""
import gzip
import hashlib
from pathlib import Path
import re
import secrets
import subprocess

from .common import ROOT, K11Error, checked_file, profile, read_json, run, sha, write_json

PLUGIN = '/vendor/lib/mediadrm/libwvdrmengine.so'
LIBRARY = ROOT / 'third_party/widevine/bullhead/libwvdrmengine.so'
PLUGIN_SHA = '77f9a0218aac547cbf6d88b19508671d97aa5e36ab7cf15c881026c13489073a'
PLUGIN_BYTES = 1917188
PARTITION = '/dev/block/mmcblk0p24'
PARTITION_BYTES = 104857600
CLEAR = '/vendor/lib/mediadrm/libdrmclearkeyplugin.so'
HAL = '/vendor/lib/hw/android.hardware.drm@1.0-impl.so'
FACTORY = {
    CLEAR: 'de3954eaa97abbddfc137715a05c7fc6b48c99a0f9c5f6e023b1463c34cb3c63',
    HAL: 'c57a4aaeed4e42a3696aa7619c8c1a382d21b8371938812324dafa410426ac37'
}


def library():
    if not LIBRARY.is_file() or LIBRARY.stat().st_size != PLUGIN_BYTES or sha(LIBRARY) != PLUGIN_SHA:
        raise K11Error('The bundled Widevine library is missing or has a different hash.')
    return LIBRARY


def snapshot(device):
    """Read the exact direct vendor mount and all regular vendor-file hashes."""
    device.check()
    mounts = [line.split() for line in device.shell('cat', '/proc/mounts', root=True).splitlines()]
    vendor = [row for row in mounts if row[1] == '/vendor']
    if len(vendor) != 1 or vendor[0][2] != 'ext4' or 'ro' not in vendor[0][3].split(','):
        raise K11Error('Expected one read-only ext4 vendor mount.')
    if any(row[1].startswith('/vendor/') for row in mounts):
        raise K11Error('Remove all temporary vendor overlays before this operation.')
    if device.shell('readlink', '-f', vendor[0][0], root=True) != PARTITION:
        raise K11Error('The vendor mount does not use the supported physical partition.')
    if device.shell('blockdev', '--getsize64', PARTITION, root=True) != str(PARTITION_BYTES):
        raise K11Error('The vendor partition size does not match.')
    output = device.shell('find', '/vendor', '-type', 'f', '-exec', 'sha256sum', '{}', '+',
                          root=True, timeout=120)
    files = {}
    for line in output.splitlines():
        match = re.fullmatch(r'([a-f0-9]{64})\s+(/vendor/[^\r\n]+)', line)
        if not match or match[2] in files:
            raise K11Error('Cannot read an unambiguous vendor file list.')
        files[match[2]] = match[1]
    if any(files.get(path) != digest for path, digest in FACTORY.items()):
        raise K11Error('The stock DRM libraries do not match the supported profile.')
    # Refuse symlinks, directories, or special files at the destination as well.
    kind = device.shell('sh', '-c',
                        'if [ -L ' + PLUGIN + ' ]; then echo other; '
                        'elif [ -f ' + PLUGIN + ' ]; then echo file; '
                        'elif [ -e ' + PLUGIN + ' ]; then echo other; else echo absent; fi', root=True)
    if kind not in ['file', 'absent'] or (kind == 'file') != (PLUGIN in files):
        raise K11Error('The Widevine destination is not an ordinary file or an empty path.')
    return {'files': files, 'mount_source': vendor[0][0], 'vendor_read_only': True}


def status(device):
    current = snapshot(device)
    digest = current['files'].get(PLUGIN)
    return {'profile': profile()['id'], 'vendor_read_only': True,
            'plugin': PLUGIN, 'plugin_sha256': digest, 'bundled_plugin_installed': digest == PLUGIN_SHA,
            'mediadrm_service': device.prop('init.svc.mediadrm'),
            'playback_tested_by_this_command': False}


def backup(device, folder):
    folder = Path(folder)
    if folder.exists() and any(folder.iterdir()):
        raise K11Error('Use a new empty Widevine backup directory.')
    before = snapshot(device)
    if PLUGIN in before['files']:
        raise K11Error('Widevine is already present. This backup must precede its installation.')
    original = device.digest(PARTITION)
    folder.mkdir(parents=True, exist_ok=True)
    raw = folder / 'vendor.img.partial'
    packed = folder / 'vendor.img.gz'
    try:
        with raw.open('xb') as stream:
            raw.chmod(0o600)
            result = subprocess.run(device.adb + ['exec-out', 'su', '0', 'dd',
                                    'if=' + PARTITION, 'bs=1048576'],
                                    stdout=stream, stderr=subprocess.PIPE, timeout=180)
        if result.returncode or raw.stat().st_size != PARTITION_BYTES or sha(raw) != original:
            raise K11Error('The vendor image capture did not match the live partition.')
        with raw.open('rb') as source, gzip.open(packed, 'xb') as target:
            packed.chmod(0o600)
            while chunk := source.read(1024 * 1024):
                target.write(chunk)
        after = snapshot(device)
        if before != after or device.digest(PARTITION) != original:
            raise K11Error('The vendor partition changed during backup. Make a new backup.')
        record = {'schema': 1, 'profile': profile()['id'], 'serial': device.serial,
                  'partition': PARTITION, 'bytes': PARTITION_BYTES, 'raw_sha256': original,
                  'image': {'file': packed.name, 'sha256': sha(packed)}, 'before': before}
        write_json(folder / 'widevine-backup.json', record)
        return {'backup': str(folder), 'image_verified': True, 'device_writes': False}
    except (subprocess.TimeoutExpired, OSError) as exc:
        raise K11Error('The vendor backup failed. Use a new backup directory.') from exc
    finally:
        raw.unlink(missing_ok=True)


def checked_backup(device, folder):
    folder = Path(folder)
    saved = read_json(folder / 'widevine-backup.json')
    if (saved.get('schema') != 1 or saved.get('serial') != device.serial or
            saved.get('profile') != profile()['id'] or saved.get('partition') != PARTITION or
            saved.get('bytes') != PARTITION_BYTES):
        raise K11Error('The Widevine backup belongs to a different device or profile.')
    image = checked_file(folder, saved['image'])
    digest, size = hashlib.sha256(), 0
    try:
        with gzip.open(image, 'rb') as stream:
            while chunk := stream.read(1024 * 1024):
                size += len(chunk)
                if size > PARTITION_BYTES:
                    raise K11Error('The vendor backup image is too large.')
                digest.update(chunk)
    except (OSError, EOFError) as exc:
        raise K11Error('Cannot read the compressed vendor backup.') from exc
    if size != PARTITION_BYTES or digest.hexdigest() != saved['raw_sha256']:
        raise K11Error('The uncompressed vendor backup hash or size differs.')
    files = saved['before']['files']
    if PLUGIN in files or any(files.get(p) != value for p, value in FACTORY.items()):
        raise K11Error('The backup does not describe the original DRM file state.')
    return saved


def operate(device, action, saved, state, state_path):
    """Stage files under a unique path, then run the constrained device script."""
    remote = '/data/local/tmp/k11-unleashed-widevine-' + secrets.token_hex(8)
    script = ROOT / 'tools/widevine-vendor.sh'
    # The state is durable before any device write. Rollback also handles a lost reply.
    state['phase'] = action + '_requested'
    write_json(state_path, state)
    try:
        device.shell('mkdir', '-m', '700', remote)
        run(device.adb + ['push', script, remote + '/operate.sh'])
        if action == 'install':
            run(device.adb + ['push', library(), remote + '/candidate.so'])
        device.shell('sh', remote + '/operate.sh', action, remote + '/candidate.so', root=True,
                     timeout=120)
        current = snapshot(device)
        expected = dict(saved['before']['files'])
        if action == 'install':
            expected[PLUGIN] = PLUGIN_SHA
        if current['files'] != expected:
            raise K11Error('Unexpected vendor file changes. Keep the backup and deployment record for review.')
        state['phase'] = 'installed' if action == 'install' else 'rolled_back'
        state['vendor_read_only'] = True
        state['other_vendor_files_unchanged'] = True
        write_json(state_path, state)
    except Exception:
        state['phase'] = 'review_required'
        write_json(state_path, state)
        raise
    finally:
        # This generated path contains only our two staged files. Never remove other stages.
        try:
            device.shell('rm', '-rf', remote)
        except K11Error:
            pass
    return {'phase': state['phase'], 'state': str(state_path), 'vendor_read_only': True,
            'other_vendor_files_unchanged': True, 'playback_tested_by_this_command': False}


def install(device, folder, state_path, dry_run=False):
    state_path = Path(state_path)
    if state_path.exists():
        raise K11Error('Use a new Widevine deployment state file.')
    library()
    saved = checked_backup(device, folder)
    current = snapshot(device)
    if current != saved['before'] or device.digest(PARTITION) != saved['raw_sha256']:
        raise K11Error('The vendor partition changed after backup. Make a new backup.')
    if dry_run:
        return {'dry_run': True, 'plugin': PLUGIN, 'device_writes': False}
    state = {'schema': 1, 'profile': profile()['id'], 'serial': device.serial,
             'backup': str(Path(folder).resolve()), 'plugin_sha256': PLUGIN_SHA}
    return operate(device, 'install', saved, state, state_path)


def rollback(device, state_path, dry_run=False):
    state_path = Path(state_path)
    state = read_json(state_path)
    if (state.get('schema') != 1 or state.get('serial') != device.serial or
            state.get('profile') != profile()['id'] or state.get('plugin_sha256') != PLUGIN_SHA):
        raise K11Error('The Widevine deployment record does not match this device and plugin.')
    saved = checked_backup(device, state['backup'])
    current = snapshot(device)
    expected = dict(saved['before']['files'])
    expected[PLUGIN] = PLUGIN_SHA
    if current['files'] not in [saved['before']['files'], expected]:
        raise K11Error('Another vendor file changed. Automatic rollback stopped.')
    if dry_run:
        return {'dry_run': True, 'plugin': PLUGIN, 'device_writes': False}
    if PLUGIN not in current['files']:
        # Nothing was added, or removal completed before an ADB reply was lost.
        state.update(phase='rolled_back', vendor_read_only=True, other_vendor_files_unchanged=True)
        write_json(state_path, state)
        return {'phase': 'rolled_back', 'vendor_read_only': True, 'device_writes': False}
    return operate(device, 'rollback', saved, state, state_path)
