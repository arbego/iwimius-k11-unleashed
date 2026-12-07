#!/usr/bin/env python3
"""Check tracked public files for local artifacts and common private data."""
from pathlib import Path
import hashlib
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
# Only these exact, already public developer files are allowed as signing data.
PUBLIC_SIGNING = {
    'signing/proculus/platform.pk8': 'f24056fe406bc0b609e34b8ca2b23f9bef52401712f212ad438bba976791945b',
    'signing/proculus/platform.x509.pem': '29873cf3837dd45d61cd0e7bcb37c75306f4f2e63d7e46956c8a5640e70019e6'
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
        if name in PUBLIC_SIGNING:
            if hashlib.sha256(path.read_bytes()).hexdigest() != PUBLIC_SIGNING[name]:
                problems.append(name + ': public developer file hash differs')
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
