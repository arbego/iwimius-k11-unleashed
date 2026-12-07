# Widevine L3

The stock K11 reported no Widevine support during the initial check.
The bundled ARM32 library enabled Widevine L3 on the development device.
The user confirmed playback in the mobile Netflix app after installation.

## Included files

The tested library is kept in Git at
[`third_party/widevine/bullhead/libwvdrmengine.so`](../third_party/widevine/bullhead/libwvdrmengine.so).
The installer uses this local file. It does not download DRM libraries.

The library came from the Nexus 5X vendor archive.
It is unmodified. Its native imports matched the stock K11 libraries.
The [source record](../third_party/widevine/bullhead/source.json) gives the upstream revision, size, and hash.

The runtime reported Google, `v5.1.0-android`, and security level `L3`.
The SHA-256 is:

```text
77f9a0218aac547cbf6d88b19508671d97aa5e36ab7cf15c881026c13489073a
```

## Installation limits

Use only the supported K11 firmware, V1.0.0.94.
ADB and the existing `su 0` command are required.
No APK build, signing step, or helper app is required for L3 installation.

This operation changes `/vendor`. It differs from the app-only patches.
Keep power and ADB connected until the operation completes.
Close media apps before installation or rollback.

The tool checks these conditions before it writes:

- The device and factory app files match the supported profile.
- The vendor mount is read-only ext4 on `/dev/block/mmcblk0p24`.
- The partition size is 104857600 bytes.
- No temporary vendor overlay is present.
- The stock ClearKey and DRM HAL hashes match.
- No Widevine plugin is already present.
- A verified vendor image backup belongs to this device.
- The live vendor partition still matches that backup.

An existing Widevine plugin is never overwritten, even if its hash matches.
The owner's development projector already has this plugin.
It does not need another installation.

## Check and back up

Connect ADB first. Replace `PROJECTOR_IP` with your projector address.

```sh
adb connect PROJECTOR_IP:5555
python k11.py widevine status --serial PROJECTOR_IP:5555
python k11.py widevine backup --serial PROJECTOR_IP:5555 --output local/widevine-backup
```

Status and backup do not write to the device.
The backup command saves a compressed image of the 100 MiB vendor partition.
It checks the captured image against the live partition hash.
It also saves a list of vendor file hashes.
The backup contains local device files. Keep it outside public Git history.

This is a separate backup from the app backup made by `k11.py backup`.
Use a new empty directory for each capture.

## Install

First check the full plan without device writes:

```sh
python k11.py widevine install --serial PROJECTOR_IP:5555 --backup local/widevine-backup --state local/widevine-state.json --dry-run
```

Then run the same command without `--dry-run`:

```sh
python k11.py widevine install --serial PROJECTOR_IP:5555 --backup local/widevine-backup --state local/widevine-state.json
python k11.py widevine status --serial PROJECTOR_IP:5555
```

The installer briefly remounts `/vendor` with write access.
It adds only `/vendor/lib/mediadrm/libwvdrmengine.so`.
It sets owner `root:root`, mode `0644`, and the stock library SELinux label.
It then restores read-only access and restarts only Android's `mediadrm` service.
It checks that all other regular vendor file contents remain unchanged.

The installation needs no boot hook. The file remains after shutdown.
The command does not start Netflix, provision Widevine, or request a playback licence.
An app must use the normal MediaDrm provisioning and licence flow.

Keep the backup and state file. Use a new state file for a new installation.
If ADB fails, read the state file and run status before any recovery action.
Rollback can recover when the plugin was installed but the ADB reply was lost.

## Roll back

```sh
python k11.py widevine rollback --serial PROJECTOR_IP:5555 --state local/widevine-state.json --dry-run
python k11.py widevine rollback --serial PROJECTOR_IP:5555 --state local/widevine-state.json
```

Rollback removes only the exact bundled plugin from that deployment.
It restores read-only access and restarts `mediadrm`.
It preserves ClearKey, account data, and normal provisioning data.
It stops if another vendor file changed.
It does not flash the saved partition image.
Filesystem journal metadata can differ after installation and rollback.

The public tool requires its own deployment record for rollback.
It does not adopt or remove an installation made by the older private tools.

## Verified result

The original trial completed normal Widevine provisioning.
It obtained a licence for an authorized public AndroidX demo stream.
It queued 385 encrypted video samples after the clear lead.
The decoder produced 372 output frames and 55 frame-render callbacks.
The user later confirmed mobile Netflix playback.

This verifies the tested L3 playback path.
It does not provide L1 certification, prove HD playback, or ensure TV Netflix compatibility.
The TV app has separate device acceptance checks.

The public port's backup and rollback guards were checked with a fake device.
The bundled library matches a fresh upstream copy and the original working file.
The public installer was not run on the projector during publication.
Physical playback and reboot checks remain with the user.

No provisioning data, device key, account credential, or content key is included.
See the [component notice](../third_party/widevine/bullhead/README.md) for upstream terms.

Upstream references:

- [Pinned library source](https://github.com/TheMuppets/proprietary_vendor_lge/blob/55da620cdee6eec27215e9e1ba499dc57856fe2b/bullhead/proprietary/vendor/lib/mediadrm/libwvdrmengine.so)
- [AndroidX demo definitions](https://github.com/androidx/media/blob/release/demos/main/src/main/assets/media.exolist.json)
