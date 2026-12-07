# Public Proculus development key

These are the signing files used for the supported K11 app updates.
They are byte-for-byte copies from the vendor's public development bundle.
They differ from the standard AOSP platform key.

| File | Purpose |
| --- | --- |
| `platform.pk8` | Publicly distributed private development key, PKCS#8 DER |
| `platform.x509.pem` | Matching X.509 certificate |
| `source.json` | Source, archive path, and SHA-256 values |

The pair was checked against a fresh public download.
The private key's public component matches the certificate.
The certificate matches the stock K11 apps.

The bundle's ZIP metadata can change between downloads.
Use the hashes of the extracted files to check a copy.

The vendor guide links the development download under System Signature.
Only the matching pair is included here.
The vendor's full development bundle is not included.
The files retain their upstream form. No separate licence grant is asserted.

This key is public. Do not use it to protect new software.
Keep personal keys and device credentials outside Git.

See [Signing](../../docs/signing.md) for the build instructions.
