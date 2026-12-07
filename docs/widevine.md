# Widevine L3 findings

The stock K11 reported no Widevine support during the initial check.
An ARM32 Widevine L3 plugin later worked on the development device.

The checked plugin came from a Nexus 5X vendor archive.
Its native imports matched the K11 libraries.
Other candidate plugins had missing imports and were rejected.

The trial completed normal Widevine provisioning.
It also obtained a licence for an authorized public test stream.
The test decoded encrypted samples and recorded rendered video frames.
The user later confirmed playback in the mobile Netflix app.

Working L3 does not prove that a TV app will accept the device.
It also does not provide L1 certification or prove HD playback support.

The permanent installation added a plugin in `/vendor/lib/mediadrm/`.
That operation required a verified vendor backup and a temporary writable mount.
It differs from the app-only changes in this repository.

This document records the result only.
The public tools do not install DRM plugins or write the vendor partition.
No DRM library, provisioning data, device key, or content key is included.

Upstream reference:

- [Pinned vendor archive](https://github.com/TheMuppets/proprietary_vendor_lge/tree/55da620cdee6eec27215e9e1ba499dc57856fe2b/bullhead)
