# Signing

The modified apps are normal signed updates of stock system apps.
They keep their original package names and system UID.

Android requires the stock signing certificate for these updates.
A new personal signing key cannot replace it.
The tools do not disable Android signature checks.

The development device's certificate matches a Proculus developer certificate.
A matching key pair was found in the vendor's published development bundle.

Upstream references:

- [Proculus Android development guide](https://www.proculustech.com/uploads/file/android-lcm-development-guide-v5.4.pdf)
- [Vendor development bundle](https://cloud.proculustech.com/index.php/s/PtBk343rzWmD6ob)

Get signing material from a source you trust.
Keep that material outside Git.
Set its local paths in `local/tools.json`.

The builder checks the certificate fingerprint before it makes an APK.
Android `apksigner` then checks the signed APK.
The output must match the certificate in the supported profile.

This repository includes no private key or vendor key bundle.
