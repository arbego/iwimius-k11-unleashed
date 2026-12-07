# Verification

The public port was checked with the owner's saved factory files.
Those files remain outside Git.

| Check | Result |
| --- | --- |
| Python deployment and rollback checks | 13 passed |
| Full build with all four feature names | Passed on macOS |
| Installer, launcher, and settings APK signatures | Passed |
| Signing certificate match | Passed |
| ZIP alignment | Passed |
| Original resources, manifest, and native library content | Retained |
| Public source scan | Passed |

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
It does not replace physical remote tests.

The GitHub workflow runs source checks and Python tests.
It does not have signing keys or a connected projector.
