# Setup

Bootstrap supports macOS on Intel or Apple Silicon and Debian-based Linux on x86_64.
It uses Homebrew on macOS and apt on Linux.
Windows and Linux ARM hosts are not supported by bootstrap.
The full build was checked on macOS. Debian installation still needs a native host check.

## Automatic setup

Install Python 3.10 or later first.
On macOS, install [Homebrew](https://brew.sh/) first.
On Debian-based Linux, apt must be available.
You need administrator access for apt package installation.

Run the command from the repository root:

```sh
python k11.py bootstrap
```

The tool shows the package commands and asks before setup.
It also links the Android SDK licence and asks for acceptance before installation.
It does not accept that licence from a setup confirmation alone.

To inspect the plan without host changes:

```sh
python k11.py bootstrap --dry-run
```

### Installed tools

| Source | Dependencies |
| --- | --- |
| Homebrew on macOS | OpenJDK 17, Git, Make, zlib; LLVM if Clang is absent |
| apt on Debian-based Linux | Default JDK, Git, Clang, build-essential, zlib headers, CA certificates |
| Official local archives | ADB 37.0.3, Android platform 28, build tools 34.0.0, JADX 1.5.6 |
| Pinned Git source | vdexExtractor with VDEX 019 support |

Native packages use the package manager's normal installation paths.
Downloaded tools, source, and build files stay under `local/`.
Every downloaded archive must match the pinned SHA-256.
See [the download record](../profiles/bootstrap-downloads.json) for URLs and hashes.
The tool preserves the upstream notices in each archive.

Bootstrap builds vdexExtractor and checks Java, ADB, and APK signature verification.
It then writes `local/tools.json`.
If that file already has different settings, bootstrap saves a dated copy before it replaces the file.
A failed tool check leaves the previous tool configuration in place.

`k11.py build` uses `local/tools.json` by default.
Device commands use the local ADB by default.
The `--tools`, `--adb`, and `--adb-port` options can select other paths.

For manual `adb` commands in the guides, add the local directory to your terminal's path:

```sh
export PATH="$PWD/local/android-sdk/platform-tools:$PATH"
```

### First run

On the first interactive run, `k11.py` offers to run bootstrap.
The offer also appears when you run `python k11.py` without a command.
It is saved once per checkout in `local/bootstrap-state.json`.
If you decline, the requested command continues.
Run `python k11.py bootstrap` later to start setup.

Help, dry runs, scripts, and piped output do not trigger this offer.
An existing `local/tools.json` also suppresses the offer.
Bootstrap does not connect to or change the projector.

### Other options

Use the existing native dependencies without a brew or apt command:

```sh
python k11.py bootstrap --skip-system
```

The tool still checks the JDK, compiler, Make, Git, and zlib.
It still installs the local Android and JADX tools and builds vdexExtractor.

For unattended setup, confirm installation and SDK licence acceptance explicitly:

```sh
python k11.py bootstrap --yes --accept-android-license
```

Read the [Android SDK licence](https://developer.android.com/studio/terms) before you use that acceptance flag.
`--yes` alone does not accept the SDK licence.

## Manual setup

The steps below remain available if you prefer to set tool paths yourself.

## Get the tools

1. Install Python 3.10 or later.
2. Install JDK 17 or later.
3. Install Android ADB.
4. Install Android platform 28 and build tools 34.0.0.
5. Get the JADX 1.5.6 all-in-one JAR.
6. Install Clang, Make, and zlib development files.
7. Build vdexExtractor with support for VDEX 019.

Use the instructions from each upstream project:

- [Android SDK tools](https://developer.android.com/tools)
- [JADX 1.5.6](https://github.com/skylot/jadx/releases/tag/v1.5.6)
- [vdexExtractor](https://github.com/anestisb/vdexExtractor)

With Android `sdkmanager`, install these packages:

```sh
sdkmanager "platform-tools" "platforms;android-28" "build-tools;34.0.0"
```

The official JADX 1.5.6 release JAR has this SHA-256 value:

```text
fe3e12c45acf75f92369685fd02d1d7a7323385dc725680a9b98a0dac0ea554b
```

The checked Homebrew build of the same version is also accepted:

```text
966d314282d95ff7c72f597bb9c744999856666a3b856575e3c035a9c12a0b65
```

These checked JARs supply the smali tools, dexlib2, and D8 used by the build.
The builder rejects other JAR hashes.

## Build vdexExtractor

Use the source revision checked during development:

```sh
git clone https://github.com/anestisb/vdexExtractor.git local/vdexExtractor
git -C local/vdexExtractor checkout 78f283b60ab6991fa27eeaff7d7be16409401c08
python tools/build_vdex.py --source local/vdexExtractor
```

The helper keeps the upstream source unchanged.
It allows one known prototype warning with current Clang.
It keeps other compiler warnings as errors.

## Set the local paths

1. Create a `local/` directory.
2. Copy [the example tool file](../examples/tools.json) to `local/tools.json`.
3. Set each path to your installed tool.
4. Keep the included Proculus signing paths for the supported firmware.

Relative paths start at the tool file's directory.
Environment variables and `~` are supported.
Java and `javac` can also come from `JAVA_HOME` or `PATH`.

Read [Signing](signing.md) before you build.
