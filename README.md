# iWimius K11 Unleashed

Add functions to the stock iWimius K11 apps. Keep the factory system files intact.

This project supplies patch source, local tools, and the published Proculus development signing pair.
It does not supply firmware, vendor APKs, or DRM libraries.

## Features

- [Stock launcher app row](docs/launcher.md)
- [Split-APK installation repair](docs/installer.md)
- [Persistent Quiet Mode](docs/quiet-mode.md)
- [Native HDMI Game Mode with keystone correction](docs/game-mode.md)

See [Widevine L3 findings](docs/widevine.md) for the separate DRM research result.

## Supported device

| Item | Supported value |
| --- | --- |
| Projector | iWimius K11 |
| Firmware | V1.0.0.94 |
| Android | Android 9, API 28 |
| Board | KKHi3751V352FPC |
| Access | ADB and the existing `su 0` command |

The tool checks the device identity, factory file hashes, and signing certificate. A matching chip name alone is not sufficient.

Yaber T2, K2s, and K3 names occur in the shared software. This project does not support those models.

See [Compatibility](docs/compatibility.md) for the exact limits.

## Use the tools

Read [Setup](docs/setup.md) first. Then read [Build and install](docs/install.md).

```sh
python k11.py features
python k11.py status --serial PROJECTOR_IP:5555
```

The `status` and `backup` commands do not change the device.
The `build` command works on local files.
Only `install` and `rollback` change installed apps.

Keep backups, tool files, signing keys, and build results in `local/`. Git excludes this directory.

## Development

```sh
python -m unittest discover -s tests -v
python tools/check_public.py
```

The guides use short sentences, active verbs, and one instruction per step.
They aim to follow ASD-STE100 where practical.
Technical names and command syntax remain unchanged.
This is not a certified STE translation.

See [Verification](docs/verification.md) for completed checks and test limits.
