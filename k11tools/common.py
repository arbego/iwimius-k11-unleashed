import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parent.parent
PROFILE = ROOT / 'profiles/k11-v1.0.0.94.json'


class K11Error(RuntimeError):
    """An operation cannot continue with the supplied files or device state."""


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + '.partial')
    temporary.write_text(json.dumps(value, indent=2) + '\n', encoding='utf-8')
    temporary.replace(path)


def run(parts, timeout=120):
    try:
        result = subprocess.run([str(x) for x in parts], capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise K11Error('Command failed: ' + str(parts[0]) + '. ' + str(exc)) from exc
    if result.returncode:
        # Do not print command arguments: a tool configuration can contain local paths.
        raise K11Error(result.stdout.strip() + '\n' + result.stderr.strip())
    return result.stdout.strip()


def profile():
    return read_json(PROFILE)


def checked_file(folder, record):
    folder = Path(folder).resolve()
    path = (folder / record['file']).resolve()
    if not path.is_relative_to(folder) or not path.is_file() or sha(path) != record['sha256']:
        raise K11Error('A saved file is missing or has a different hash.')
    return path


def check_backup(folder, selected=None):
    folder = Path(folder)
    manifest = read_json(folder / 'backup.json')
    spec = profile()
    if manifest.get('profile') != spec['id'] or manifest.get('identity') != spec['identity']:
        raise K11Error('The backup does not match the supported K11 profile.')
    if manifest.get('firmware') != spec['firmware']:
        raise K11Error('The backup firmware version does not match.')
    for key in selected or spec['packages']:
        entry = manifest['packages'][key]
        expected = spec['packages'][key]
        if entry['factory']['sha256'] != expected['apk_sha256']:
            raise K11Error('The factory APK does not match: ' + key)
        checked_file(folder, entry['factory'])
        checked_file(folder, entry['current'])
        if expected.get('vdex_sha256'):
            if entry['vdex']['sha256'] != expected['vdex_sha256']:
                raise K11Error('The factory VDEX does not match: ' + key)
            checked_file(folder, entry['vdex'])
    return manifest
