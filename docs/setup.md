# Setup

Use Linux or macOS. On Windows, use Linux tools in WSL 2.
The Python tools do not require Homebrew or a fixed home directory.
The full build was checked on macOS. Linux and WSL builds still need user checks.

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

The supported JADX JAR has this SHA-256 value:

```text
966d314282d95ff7c72f597bb9c744999856666a3b856575e3c035a9c12a0b65
```

This exact JAR supplies the smali tools, dexlib2, and D8 used by the build.
The builder rejects a different JAR.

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
