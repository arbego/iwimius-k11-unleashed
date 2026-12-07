#!/usr/bin/env python3
"""Build and install app changes, Aptoide TV, and L3 support for the supported K11 firmware."""
import argparse
import json
from pathlib import Path
import sys

from k11tools.build import build, features
from k11tools.common import ROOT, K11Error
from k11tools.device import Device, backup, install, rollback, status
from k11tools import aptoide, bootstrap, widevine


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command')
    commands.add_parser('features', help='Show the available patches and bundled app features.')
    setup = commands.add_parser('bootstrap', help='Set up dependencies with brew on macOS or apt on Linux.')
    setup.add_argument('--dry-run', action='store_true', help='Show the plan without host changes.')
    setup.add_argument('--yes', action='store_true', help='Confirm the host package and local tool installation.')
    setup.add_argument('--skip-system', action='store_true', help='Use existing native dependencies; do not run brew or apt.')
    setup.add_argument('--accept-android-license', action='store_true', help='Accept the linked Android SDK licence for these components.')
    build_parser = commands.add_parser('build', help='Build and sign app updates from a local backup.')
    build_parser.add_argument('--backup', required=True, type=Path)
    build_parser.add_argument('--output', required=True, type=Path)
    build_parser.add_argument('--tools', default=ROOT / 'local/tools.json', type=Path)
    build_parser.add_argument('--features', required=True, help='Feature names, separated by commas.')
    store = commands.add_parser('aptoide', help='Install the bundled Aptoide TV app store.')
    store_commands = store.add_subparsers(dest='aptoide_command', required=True)
    for name in ['status', 'install']:
        item = store_commands.add_parser(name)
        item.add_argument('--serial', required=True)
        item.add_argument('--adb')
        item.add_argument('--adb-port', default=5037, type=int)
        if name == 'install':
            item.add_argument('--dry-run', action='store_true')
    drm = commands.add_parser('widevine', help='Install or remove the bundled Widevine L3 plugin.')
    drm_commands = drm.add_subparsers(dest='widevine_command', required=True)
    for name in ['status', 'backup', 'install', 'rollback']:
        item = drm_commands.add_parser(name)
        item.add_argument('--serial', required=True)
        item.add_argument('--adb')
        item.add_argument('--adb-port', default=5037, type=int)
        if name == 'backup':
            item.add_argument('--output', required=True, type=Path)
        if name == 'install':
            item.add_argument('--backup', required=True, type=Path)
        if name in ['install', 'rollback']:
            item.add_argument('--state', required=True, type=Path)
            item.add_argument('--dry-run', action='store_true')
    for name in ['status', 'backup', 'install', 'rollback']:
        item = commands.add_parser(name)
        item.add_argument('--serial', required=True, help='The exact ADB serial. Connect with adb first.')
        item.add_argument('--adb')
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
        if args.command != 'bootstrap' and not getattr(args, 'dry_run', False):
            bootstrap.offer()
        if not args.command:
            parser.print_help()
            return 0
        if args.command == 'bootstrap':
            result = bootstrap.bootstrap(yes=args.yes, dry_run=args.dry_run, skip_system=args.skip_system,
                                         accept_android_license=args.accept_android_license)
        elif args.command == 'features':
            result = [{k: v for k, v in feature.items() if k != 'folder'} for feature in features().values()]
        elif args.command == 'build':
            result = build(args.backup, args.output, args.tools, args.features.split(','))
        elif args.command == 'aptoide':
            device = Device(args.serial, args.adb or bootstrap.default_adb(), args.adb_port)
            if args.aptoide_command == 'install':
                result = aptoide.install(device, args.dry_run)
            else:
                result = aptoide.status(device)
        elif args.command == 'widevine':
            device = Device(args.serial, args.adb or bootstrap.default_adb(), args.adb_port)
            if args.widevine_command == 'status':
                result = widevine.status(device)
            elif args.widevine_command == 'backup':
                result = widevine.backup(device, args.output)
            elif args.widevine_command == 'install':
                result = widevine.install(device, args.backup, args.state, args.dry_run)
            else:
                result = widevine.rollback(device, args.state, args.dry_run)
        else:
            device = Device(args.serial, args.adb or bootstrap.default_adb(), args.adb_port)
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
