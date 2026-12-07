# Aptoide TV

The development K11 used Aptoide TV 5.1.3, version code 542.
Its package name is `cm.aptoidetv.pt`.
The user confirmed that the store worked.

The [APK is included in Git](../third_party/aptoide-tv/aptoide-tv-5.1.3.apk).
Installation uses this local file. No download step is required.
The app retains its original Aptoide signature.
Do not sign it with the Proculus key used for stock app updates.

This is a normal user app. No root grant or firmware change is required.
It needs Android API 17 or later and includes 32-bit ARM libraries.
The recorded installation used the K11's Android 9 system.

## Install

Run the commands from the repository root.
Replace `PROJECTOR_IP` with the projector address.

```sh
adb connect PROJECTOR_IP:5555
python k11.py aptoide install --serial PROJECTOR_IP:5555 --dry-run
python k11.py aptoide install --serial PROJECTOR_IP:5555
python k11.py aptoide status --serial PROJECTOR_IP:5555
```

The dry run checks the device and bundled file without device writes.
The install command installs the single APK through ADB.
It then allows Aptoide to request normal Android app installations.
The status command reports the installed build and permission mode.
Use `--adb PATH` or `--adb-port PORT` if your ADB setup requires them.

The tool checks the supported device identity and firmware before installation.
It verifies the bundled file's size and SHA-256 before any device write.
It also verifies the installed APK and permission result.
It does not grant silent installation or privileged system access.
Android still asks for installation confirmation.

These commands reproduce the original installation method.
They do not grant root access or add an autostart hook.
Handle runtime permission requests through the app's normal prompts.

If the exact bundled build is already installed, the command keeps it and sets its installation permission.
It preserves the app's local data.
If another Aptoide build is installed, the command stops before it writes.
Review that installation before you replace it with this historical version.
If installation succeeds but the permission step fails, run status, then retry install.

Aptoide appears in `python k11.py features` as a bundled APK feature.
It uses `k11.py aptoide install` and needs no APK build step or signing key.

For reference, the original manual commands were:

```sh
adb -s PROJECTOR_IP:5555 install -r third_party/aptoide-tv/aptoide-tv-5.1.3.apk
adb -s PROJECTOR_IP:5555 shell appops set cm.aptoidetv.pt REQUEST_INSTALL_PACKAGES allow
```

## Open

Open Aptoide TV from the launcher's app list, or use ADB:

```sh
adb -s PROJECTOR_IP:5555 shell am start -n cm.aptoidetv.pt/.activity.MainActivity
```

## Split-APK installation

The original stock installer crashed when Aptoide requested confirmation for a split-APK session.
The store could show `Installing... 99%`, then offer the Install button again.
The requested app was not installed.

The [stock installer patch](installer.md) repairs this confirmation path.
Use that patch for split-APK downloads through the store.
The bundled Aptoide APK itself is one file and can be installed directly through ADB.

The original workaround used `adb install-multiple` with the base APK and all required split files.
Extra store permissions did not repair the stock installer's exception.

## Remove

```sh
adb -s PROJECTOR_IP:5555 uninstall cm.aptoidetv.pt
```

This removes Aptoide, its local data, and its app-specific installation permission.
Apps installed through Aptoide remain installed.
Remove those apps separately if required.

## File checks

The APK size is 12055830 bytes. Its SHA-256 is:

```text
9118ef8d92dec8629ce8e3440b536c2975dcfdc068ae220b504304ad9da2c74d
```

The original signature was checked again with Android `apksigner`.
The public source scan accepts only this exact APK hash.
The [source record](../third_party/aptoide-tv/source.json) contains the original API and download URLs.

The bundled copy was not reinstalled on the projector during publication.
No device settings or account data were copied into the repository.
