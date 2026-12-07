#!/usr/bin/env python3
"""Build the pinned upstream VDEX recovery tool in its own source directory."""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys

REVISION = '78f283b60ab6991fa27eeaff7d7be16409401c08'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    args = parser.parse_args()
    source = args.source.resolve()
    revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=source, text=True).strip()
    changed = subprocess.check_output(['git', 'status', '--porcelain', '--untracked-files=no'], cwd=source, text=True).strip()
    if revision != REVISION or changed:
        raise SystemExit('Use the pinned, unchanged vdexExtractor source revision.')
    clang = shutil.which('clang')
    if not clang:
        raise SystemExit('Install Clang before you build vdexExtractor.')
    # Current Clang flags an old prototype mismatch. Keep other warnings fatal.
    flags = '-c -std=c11 -D_GNU_SOURCE -Wall -Wextra -Werror -Wno-error=array-parameter -DVERSION=\\"dev-78f283b\\"'
    subprocess.run(['make', '-C', str(source / 'src'), 'clean'], check=True)
    subprocess.run(['make', '-C', str(source / 'src'), 'CC=' + clang, 'CFLAGS=' + flags], check=True)
    print(source / 'bin/vdexExtractor')
    return 0


if __name__ == '__main__':
    sys.exit(main())
