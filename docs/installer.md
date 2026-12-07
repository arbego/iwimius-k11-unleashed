# Split-APK installation repair

Select the `installer` feature to repair the stock package installer.

Some stores stage an app as several APK files.
Android calls this group an installation session.
The stock K11 installer can fail when it reads that session.
The store can then show an incomplete installation.

The patch repairs the session reader.
It also sends the user's decision to the original Android installation session.

The installer checks that the session is sealed and has a readable base APK.
The enabled OK button approves that session.
Cancel or Back rejects it.
Normal installation from one APK keeps its original path.

This feature does not add a store or allow silent app installation.

## Build

```sh
python k11.py build --backup local/backup --tools local/tools.json --features installer --output local/build-installer
```

You can combine this feature with the other patches.
See [Build and install](install.md).

## Test status

The patched APK passed signature, content, and installation checks on the supported K11.
Full split-session confirmation and cancellation tests remain with the user.
