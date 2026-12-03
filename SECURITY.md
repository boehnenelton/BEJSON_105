# Security Policy

## Supported Versions

| Version | Supported |
|---|---|
| `1.x` (Format 105 / MFDB v1.40) | Yes |

## Security Controls Built Into Core

`BEJSON_Core` includes baseline defensive controls across its runtimes:
- **Zero third-party runtime dependencies** (eliminates transitive supply-chain attack surface in Python, JS, and TS).
- **Path-traversal protection** (`bejson_path_guard` and `bejson_secure_zip`) blocking root-escaping paths.
- **Cryptographic row integrity** (Format 105 per-record SHA-256 verification gates `E90`–`E95`).
- **Atomic POSIX writes & stale-lock recovery** (`ResilientPIDLock`) preventing partial-write corruption.

## Reporting a Vulnerability

If you discover a security vulnerability (including parser DoS, path traversal, lock bypass, or digest validation flaws):

1. **Do not disclose it publicly** in GitHub Issues or pull requests.
2. Email **`boehnenelton2024@gmail.com`** with the subject `[SECURITY][BEJSON_Core] <Short Summary>`.
3. Include affected runtime(s), version, reproduction steps, and potential impact.

You will receive an acknowledgment within **3 business days** with a remediation timeline. Coordinated disclosure is appreciated once a fix is released.
