# Build and install

Use the [setup guide](setup.md) before you start.

## Connect

1. Find the projector's network address.
2. Replace `PROJECTOR_IP` in the commands below.
3. Connect ADB.

```sh
adb connect PROJECTOR_IP:5555
python k11.py status --serial PROJECTOR_IP:5555
```

For USB ADB, use the exact serial from `adb devices`.
For another ADB server port, add `--adb-port PORT` to each device command.

## Make a backup

```sh
python k11.py backup --serial PROJECTOR_IP:5555 --output local/backup
```

Use a new empty directory.
The backup contains factory APKs, factory VDEX files, and current APKs.
It also contains local state for compatibility checks and rollback.
It does not copy account data or a full firmware image.

Keep the backup until you remove the app updates.
Do not upload it to GitHub.

## Build

Show the available feature names:

```sh
python k11.py features
```

Select the required features. Separate the names with commas.
Select source patches for this build step.
Bundled APK features such as Aptoide use their own installation command.
See [Aptoide TV](aptoide-tv.md) for that command.

```sh
python k11.py build --backup local/backup --tools local/tools.json --features FEATURE_NAMES --output local/build
```

Use a new empty output directory.
After bootstrap, `--tools local/tools.json` is optional.
The builder always starts from the verified factory files.
It combines the selected features in a fixed order.
It does not patch an unknown installed update.

Select all features that you want to keep in each app.
A new build replaces the selected app's previous update.

Build results stay on your computer.
This repository does not distribute modified vendor APKs.

## Install

Check the plan first:

```sh
python k11.py install --serial PROJECTOR_IP:5555 --backup local/backup --build local/build --state local/deployment.json --dry-run
```

Remove `--dry-run` to install:

```sh
python k11.py install --serial PROJECTOR_IP:5555 --backup local/backup --build local/build --state local/deployment.json
```

The tool checks every selected app before the first APK update.
It uses `adb install -r` to keep app data.
It does not remount or write the system partition.

The settings overlay can close during its app update.
The tool starts the normal settings service again.
Open the menu to check the new controls.

Do not reboot during installation.
If installation stops, keep the deployment state file.
Use the rollback command to inspect and restore recorded changes.

## Rollback

Check the rollback plan:

```sh
python k11.py rollback --serial PROJECTOR_IP:5555 --state local/deployment.json --dry-run
```

Remove `--dry-run` to restore the saved app versions:

```sh
python k11.py rollback --serial PROJECTOR_IP:5555 --state local/deployment.json
```

The tool retains app data.
It restores a saved app update when one existed before installation.
Otherwise, it removes only the recorded system-app update.
It stops if another app update is present.

Rollback restores app packages. It does not undo later native Game Mode selections.
