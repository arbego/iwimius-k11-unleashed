"""Install the bundled Aptoide TV APK as an ordinary user app."""
import re

from .common import ROOT, K11Error, sha

PACKAGE = 'cm.aptoidetv.pt'
VERSION_CODE = 542
APK = ROOT / 'third_party/aptoide-tv/aptoide-tv-5.1.3.apk'
APK_SHA = '9118ef8d92dec8629ce8e3440b536c2975dcfdc068ae220b504304ad9da2c74d'
APK_BYTES = 12055830
OPERATION = 'REQUEST_INSTALL_PACKAGES'


def bundled_apk():
    if not APK.is_file() or APK.stat().st_size != APK_BYTES or sha(APK) != APK_SHA:
        raise K11Error('The bundled Aptoide APK is missing or has a different hash.')
    return APK


def status(device):
    # This user app needs no su command or system-app signing tools.
    device.check_identity()
    packages = device.shell('pm', 'list', 'packages', '--user', '0', PACKAGE).splitlines()
    installed = 'package:' + PACKAGE in packages
    result = {'package': PACKAGE, 'bundled_version': '5.1.3', 'installed': installed,
              'bundled_version_installed': False, 'install_permission': None}
    if installed:
        current = device.current(PACKAGE)
        result['version_code'] = current['version_code']
        result['bundled_version_installed'] = (current['sha256'] == APK_SHA and
                                               current['version_code'] == VERSION_CODE)
        operation = device.shell('appops', 'get', PACKAGE, OPERATION)
        mode = re.search(r'\bREQUEST_INSTALL_PACKAGES:\s*(\w+)', operation)
        default = re.search(r'\bDefault mode:\s*(\w+)', operation)
        result['install_permission'] = mode[1] if mode else default[1] if default else 'unknown'
    return result


def install(device, dry_run=False):
    apk = bundled_apk()
    before = status(device)
    if before['installed'] and not before['bundled_version_installed']:
        raise K11Error('A different Aptoide build is installed. No changes were made. '
                       'Review that installation before replacing it with version 5.1.3.')
    if dry_run:
        return {'dry_run': True, 'package': PACKAGE, 'version': '5.1.3',
                'apk_install_required': not before['installed'],
                'install_permission_target': 'allow', 'device_writes': False}
    if not before['installed']:
        device.install(apk)
    current = device.current(PACKAGE)
    if current['sha256'] != APK_SHA or current['version_code'] != VERSION_CODE:
        raise K11Error('The installed Aptoide APK does not match the bundled build.')
    device.shell('appops', 'set', PACKAGE, OPERATION, 'allow')
    after = status(device)
    if not after['bundled_version_installed'] or after['install_permission'] != 'allow':
        raise K11Error('Aptoide is installed, but its installation permission could not be verified. '
                       'Run aptoide status, then retry aptoide install.')
    after['already_installed'] = before['installed']
    return after
