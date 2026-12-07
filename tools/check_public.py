#!/usr/bin/env python3
"""Check tracked public files for local artifacts and common private data."""
from pathlib import Path
import hashlib
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
# Only these exact, already public upstream files are allowed as binary/key data.
PUBLIC_FILES = {
    'signing/proculus/platform.pk8': 'f24056fe406bc0b609e34b8ca2b23f9bef52401712f212ad438bba976791945b',
    'signing/proculus/platform.x509.pem': '29873cf3837dd45d61cd0e7bcb37c75306f4f2e63d7e46956c8a5640e70019e6',
    'third_party/widevine/bullhead/libwvdrmengine.so': '77f9a0218aac547cbf6d88b19508671d97aa5e36ab7cf15c881026c13489073a',
    'third_party/aptoide-tv/aptoide-tv-5.1.3.apk': '9118ef8d92dec8629ce8e3440b536c2975dcfdc068ae220b504304ad9da2c74d'
}
BLOCKED = {'.apk', '.apks', '.xapk', '.img', '.gz', '.zip', '.jar', '.dex', '.vdex',
           '.odex', '.so', '.class', '.pk8', '.pem', '.p12', '.jks', '.keystore'}
PATTERNS = [
    re.compile(rb'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----'),
    re.compile(rb'/' + rb'Users/[^/\s]+/'),
    re.compile(rb'192\.168\.\d{1,3}\.\d{1,3}'),
    re.compile(rb'(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}')
]


def main():
    names = subprocess.check_output(['git', 'ls-files', '-z'], cwd=ROOT).decode().split('\0')
    problems = []
    for name in filter(None, names):
        path = ROOT / name
        if name in PUBLIC_FILES:
            if hashlib.sha256(path.read_bytes()).hexdigest() != PUBLIC_FILES[name]:
                problems.append(name + ': public upstream file hash differs')
            continue
        if Path(name).parts[0] in ['local', 'build', 'dist', 'firmware', 'evidence'] or path.suffix.lower() in BLOCKED or path.name.startswith('.env'):
            problems.append(name + ': local artifact')
            continue
        data = path.read_bytes()
        if b'\x00' in data or any(pattern.search(data) for pattern in PATTERNS):
            problems.append(name + ': binary or private data pattern')
    if problems:
        print('\n'.join(problems), file=sys.stderr)
        return 1
    print('Public source check passed.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
