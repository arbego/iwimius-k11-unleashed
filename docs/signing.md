# Signing

The modified apps are normal signed updates of stock system apps.
They keep their original package names and system UID.

Android requires the stock signing certificate for these updates.
A new personal signing key cannot replace it.
The tools do not disable Android signature checks.

The development device's certificate matches a Proculus developer certificate.
This repository includes that publicly distributed key pair in
[`signing/proculus/`](../signing/proculus/README.md).
The example tool file selects these files.

This pair differs from the standard AOSP platform and test keys.
An Android certificate name alone does not establish a match.
The certificate SHA-256 must equal this value:

```text
2d370c21f5dfd553d2a796314b70925fb38adeef90864c920bbbbb12887d3522
```

Upstream references:

- [Proculus Android development guide](https://www.proculustech.com/uploads/file/android-lcm-development-guide-v5.4.pdf)
- [Vendor development bundle](https://cloud.proculustech.com/index.php/s/PtBk343rzWmD6ob)

The files were compared with a fresh download of the public bundle.
The private key's public component also matches the certificate.
See the [source record](../signing/proculus/source.json) for file hashes and archive paths.

The builder checks the certificate fingerprint before it makes an APK.
Android `apksigner` then checks the signed APK.
The output must match the certificate in the supported profile.

This is a public development key. It is not a secret production key.
Do not use it to protect a new product or a personal application.
Keep all other private signing keys outside Git.
The public source check allows only the two exact published files.
