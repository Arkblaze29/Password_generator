# Verification and readiness

Date: 2026-12-06. Host: Windows x64, Python 3.14.6. All credentials used in
verification are dummy data. No commits, pushes, releases or deployments made.

## Observed checks

- Final combined suite: **43 passed**, including independent KeePassXC testing,
  using `python -m pytest -q --basetemp=build/final-test-temp -p no:cacheprovider`
  with the trusted verifier configured through `KEEPASSXC_CLI`. GUI tests use
  `QT_QPA_PLATFORM=offscreen`.
- Automated generator, vault, session and real Qt widget tests pass. Core coverage
  includes CRUD/search, Unicode, KDF/cipher defaults, wrong passwords, damaged
  files, failed temp validation, failed replacement/backup, partial mutation
  rollback, post-replacement durability failure, outside edits, concurrent
  instances, master-password change, encrypted restore, reuse detection,
  clipboard ownership/expiry, stale worker results, minimize and inactivity locks.
- Regression verifies all five latest pre-save versions survive backup rotation
  even when earlier backups have future filesystem modification timestamps.
- Ruff lint/format and `pip check` passed.
- `pip_audit -r requirements.lock --no-deps --disable-pip` reported **no known
  vulnerabilities** in the pinned runtime packages. Audit databases are time
  dependent; this does not guarantee absence of vulnerabilities. The auditor
  recommended adding distribution hashes to the lock; versions are fully pinned,
  but the pip lock is not hash-locked.
- The Windows PyInstaller one-directory build and packaged `--self-test` passed.
  The packaged test covers create/save/lock/reopen/copy/backup/restore using
  temporary dummy vaults and an isolated offscreen Qt clipboard.
- Locked, populated vault and editor screens were rendered and visually inspected.
  The offscreen Windows backend has no font enumeration, so the capture helper
  explicitly loads the existing Segoe UI font; normal app fonts are unchanged.
- An independent read-only implementation review found one backup-rotation bug.
  It was reproduced with a failing test, fixed using write-sequence ordering, and
  rechecked by the reviewer with no remaining finding in that check. This is a
  focused code review, not a professional security audit or certification.

## Independent KeePassXC round trip

KeePassXC 2.8.0 portable x64 was downloaded only into the ignored build folder;
nothing was installed system-wide or added as an app dependency. The ZIP hash
matched the digest published by the official GitHub release API:

`48ff4f088e9ce70e241da1270e5081528dba77c38b17dae4aa6690ffc50fc828`

The optional `tests/test_interoperability.py` passed: KeePassXC reads an
app-generated login password, edits the username, the app reopens and saves the
vault, and KeePassXC reads the changed password. The service preserves the entry
identifier and supported KDBX settings. The CLI must run outside this host's
restricted sandbox; in-sandbox startup hung before opening any vault. Those
stuck verifier processes were stopped. This limitation did not affect app tests.

To reproduce with an already trusted CLI, set `KEEPASSXC_CLI` to its executable
path and run pytest. Otherwise this one optional interoperability test is skipped.

## Outstanding readiness gates

- Build and run the Linux package on native CachyOS KDE; test Wayland and X11
  clipboard/primary-selection behavior, theme, fonts, suspend/resume, minimize,
  keyboard navigation, backups/restore and multiple-instance locking.
- Exercise the Windows package interactively on the intended desktop, particularly
  native clipboard/history, native file dialogs, screen scaling and suspend/resume.
  Automated Windows widget/package tests used the offscreen platform.
- Keep using dummy data until those platform gates are completed. The code and
  Windows artifact are implemented; cross-platform real-credential readiness is
  **not yet established**. No Linux binary was built on this Windows host.
