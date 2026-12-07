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
6. Build vdexExtractor with support for VDEX 019.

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

## Set the local paths

1. Create a `local/` directory.
2. Copy [the example tool file](../examples/tools.json) to `local/tools.json`.
3. Set each path to your installed tool.
4. Set the signing key and certificate paths.

Relative paths start at the tool file's directory.
Environment variables and `~` are supported.
Java and `javac` can also come from `JAVA_HOME` or `PATH`.

Read [Signing](signing.md) before you build.
