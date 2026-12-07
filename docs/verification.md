# Verification

The public port was checked with the owner's saved factory files.
Those files remain outside Git.

| Check | Result |
| --- | --- |
| Python deployment, bootstrap, and rollback checks | 48 passed |
| Full build with all four source patch names | Passed on macOS |
| Installer, launcher, and settings APK signatures | Passed |
| Signing certificate match | Passed |
| ZIP alignment | Passed |
| Original resources, manifest, and native library content | Retained |
| Public source scan | Passed |
| Bundled development signing pair against fresh public source | Exact match |
| Bundled Widevine library against fresh public source | Exact match |
| Bundled library SHA-256 and ARM32 ELF header | Passed |
| Widevine vendor script syntax | Passed |
| Bundled Aptoide TV APK against saved download hash | Exact match |
| Bundled Aptoide TV original Android signature | Passed |
| Bootstrap archive extraction and vdexExtractor build | Passed on macOS with existing native tools |
| Full build with the official JADX release JAR | Passed for all three APKs |
| macOS brew and Debian apt plans | Checked with fake package commands |

The [local validation record](../checks/local-validation.json) contains no device identifiers or local paths.

The build used the pinned JADX JAR and vdexExtractor source revision.
The source tools can build the three app updates from factory APKs and VDEX files.
No prebuilt vendor APK is required from this repository.

The public port was not installed on the projector during this check.
Feature guides describe the earlier device checks.
They also state which user tests remain.

The test suite uses generated local data and a fake ADB device.
It checks changed files, wrong profiles, dry runs, and rollback.
It also checks recovery after a lost installation reply.
Widevine checks include compressed backups, live partition hashes, mount restrictions, and targeted rollback.
It does not replace physical remote tests.

The 13 app tests remain unchanged. The suite adds 13 Widevine checks and 9 Aptoide checks.
Aptoide checks cover dry runs, existing builds, changed APKs, CLI routing, and installation permission recovery.
The shared device checks retain the root and factory-file checks for stock app changes.
The source scan permits only the exact public signing pair, Widevine library, and Aptoide TV APK hashes.
Other keys, libraries, device backups, and private records remain excluded.
The public Widevine installer was not run on the development projector.
That projector already has the working library from the original installation.
The bundled Aptoide APK is the original saved build, with its original signer.
It was not reinstalled during publication.
The new Aptoide CLI was checked with a fake device. No projector changes were made.

The suite also includes 13 bootstrap checks.
They cover first-run choices, dry runs, host selection, archive paths, checksums, and configuration backups.
Help and device dry runs do not trigger setup.
Failed tool validation preserves the previous tool configuration.

Bootstrap's local archive and compiler stages were checked on macOS with existing native dependencies.
No brew or apt package installation was performed during this check.
The official upstream JADX JAR built all three app updates successfully.
Both its hash and the earlier Homebrew JAR hash are allowed explicitly.
Linux archives were downloaded and checked against the pinned values.
Debian package installation and a native Linux build still need user checks.
