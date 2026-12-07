#!/usr/bin/env python3
"""Build and install app changes for the supported K11 firmware."""
import argparse
import json
from pathlib import Path
import sys

from k11tools.build import build, features
from k11tools.common import K11Error
from k11tools.device import Device, backup, install, rollback, status


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('features', help='Show the available source patches.')
    build_parser = commands.add_parser('build', help='Build and sign app updates from a local backup.')
    build_parser.add_argument('--backup', required=True, type=Path)
    build_parser.add_argument('--output', required=True, type=Path)
    build_parser.add_argument('--tools', required=True, type=Path)
    build_parser.add_argument('--features', required=True, help='Feature names, separated by commas.')
    for name in ['status', 'backup', 'install', 'rollback']:
        item = commands.add_parser(name)
        item.add_argument('--serial', required=True, help='The exact ADB serial. Connect with adb first.')
        item.add_argument('--adb', default='adb')
        item.add_argument('--adb-port', default=5037, type=int)
        if name == 'backup':
            item.add_argument('--output', required=True, type=Path)
        if name == 'install':
            item.add_argument('--backup', required=True, type=Path)
            item.add_argument('--build', required=True, type=Path)
        if name in ['install', 'rollback']:
            item.add_argument('--state', required=True, type=Path)
            item.add_argument('--dry-run', action='store_true')
    args = parser.parse_args(argv)
    try:
        if args.command == 'features':
            result = [{k: v for k, v in feature.items() if k != 'folder'} for feature in features().values()]
        elif args.command == 'build':
            result = build(args.backup, args.output, args.tools, args.features.split(','))
        else:
            device = Device(args.serial, args.adb, args.adb_port)
            if args.command == 'status':
                result = status(device)
            elif args.command == 'backup':
                result = backup(device, args.output)
            elif args.command == 'install':
                result = install(device, args.backup, args.build, args.state, args.dry_run)
            else:
                result = rollback(device, args.state, args.dry_run)
        print(json.dumps(result, indent=2))
        return 0
    except (K11Error, OSError, ValueError, KeyError) as exc:
        print('Error: ' + str(exc), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
