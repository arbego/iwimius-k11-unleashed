# Compatibility

Use only the [supported profile](../profiles/k11-v1.0.0.94.json).

The tools check these items before an app update:

1. Android API version and board name.
2. Main and panel software codes.
3. Firmware version from `/kkmain/main_info.ini`.
4. Factory APK and VDEX hashes.
5. Current app version, UID, and saved APK hash.
6. The build certificate and signed output hashes.

The factory APK hashes are common software values. They are not device serial numbers.

The [Widevine tools](widevine.md) also check the vendor partition and original DRM libraries.
They require a separate verified image backup before the one-file vendor change.

The supported signing certificate has this SHA-256 value:

```text
2d370c21f5dfd553d2a796314b70925fb38adeef90864c920bbbbb12887d3522
```

The tools stop when a check fails. Do not remove a check to install on another firmware version.

The K11 uses Konka and HiSilicon software. It also uses Yaber app names and a T2 picture profile.
These names do not prove that another projector has the same hardware.

## Device state

Make a new backup before each deployment.
The tool must use the same ADB serial for backup, installation, and rollback.
If the network address changes, review the local records before you continue.

The apps must have the expected version codes.
A later vendor update can change these values.
That update requires a new compatibility review.

## Test limits

Development used one K11 with firmware V1.0.0.94.
This project does not claim support for other firmware versions.
Each feature guide states which device checks were completed.
