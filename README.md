# iWimius K11 Unleashed

> **Already unlocked:** The iWimius K11 on firmware **V1.0.0.94** already provides full root access through ADB with `su 0`.
> No root exploit or additional unlocking step is required for the changes in this project.

Add functions to the stock iWimius K11 apps and enable Widevine L3.
App updates keep the factory APK files intact. The optional L3 installation adds one vendor library.

This project supplies patch source, local tools, Aptoide TV, and the tested Widevine library.
It also includes the published Proculus development signing pair.
It does not supply firmware images, stock system APKs, or device provisioning data.

## Features

- [Stock launcher app row](docs/launcher.md)
- [Split-APK installation repair](docs/installer.md)
- [Persistent Quiet Mode](docs/quiet-mode.md)
- [Native HDMI Game Mode with keystone correction](docs/game-mode.md)
- [Widevine L3 support](docs/widevine.md)
- [Aptoide TV app store](docs/aptoide-tv.md)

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
python k11.py bootstrap
python k11.py features
python k11.py status --serial PROJECTOR_IP:5555
python k11.py aptoide install --serial PROJECTOR_IP:5555
```

Bootstrap uses brew on macOS and apt on Debian-based Linux.
It installs the local tools and writes their paths to `local/tools.json`.
The first interactive run offers setup if no local tool configuration exists.
Use `bootstrap --dry-run` to review the plan.

The `status` and `backup` commands do not change the device.
The `build` command works on local files.
The `install`, `rollback`, and `aptoide install` commands can change installed apps.
`aptoide install` uses the bundled APK and sets its normal installation permission.
The separate `widevine install` and `widevine rollback` commands change the vendor partition.

Keep backups, tool files, personal keys, and build results in `local/`. Git excludes this directory.
The public development signing pair and the tested L3 library are already included.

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
