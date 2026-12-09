# Security Policy

## Supported versions

Only the latest release (and the current `main` branch) receives
security fixes. Please update to the latest release before reporting
a problem.

## Reporting a vulnerability

Please report vulnerabilities privately through GitHub Security
Advisories:

<https://github.com/erffanhub-00/KeyLayoutFixer-Ultimate/security/advisories/new>

Do not open a public issue for a security problem, and do not include
real secrets, passwords, or personal text in a report — a minimal
reproduction with placeholder data is enough.

This is a small personal project maintained on a best-effort basis:
reports are read and acted on as time allows, but no response-time
guarantee is made. Please allow reasonable time for a fix before
public disclosure.

## Notes for users

- Conversion history is **off by default**. If you enable it
  (`"keep_history": true` in `config.json`), conversions are stored
  as **plaintext JSON** in the platform data directory. On POSIX the
  directory is created `0700` and the file `0600`, but anyone with
  access to your user account can read it. Do not enable history if
  you convert passwords or other secrets, and use `--no-history` for
  sensitive one-off conversions.
- Release assets include a `SHA256SUMS.txt` file; verify downloads
  with `sha256sum -c SHA256SUMS.txt` before running a binary.
