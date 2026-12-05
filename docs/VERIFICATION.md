# Verification and readiness

Date: 2026-12-06. Host: Windows x64, Python 3.14.6. All credentials used in
verification are dummy data. No commits, pushes, releases or deployments made.

## Backup history preservation on failed saves

- Reproduced the review finding with a real temporary vault: pruning before
  replacement deleted a historical snapshot even when replacement failed.
- Retention now advances only after the vault replacement and directory sync
  succeed. Failed attempts keep existing history; an identical encrypted pending
  snapshot is reused on retry, including after service restart. Reused snapshots
  reconfirm backup-directory durability before replacing the current file.
- Regression coverage checks five failed replacements against the unchanged
  original history, a retry after reopening, eventual five-version retention,
  pending-snapshot sync failure and post-commit pruning failure/reopen behavior.
- **50 tests passed**, including the configured KeePassXC round trip, using
  `python -m pytest -q --basetemp=build/backup-retry-test-temp -p no:cacheprovider`
  with `KEEPASSXC_CLI` configured and Qt offscreen. Ruff lint/format, `pip check`
  and whitespace checks passed.
- A focused independent source review found no concrete introduced defect.
  Native filesystem/platform durability limitations documented below still apply.
- Rebuilt the Windows bundle and passed its packaged self-test. Updated
  executable/ZIP/checksum are under `dist/`; build log:
  `build/packaging-backup-retry-fix.log`.

## Quiet light UI refresh

The user approved the Quiet light direction, implemented with the existing
PySide6 dependencies. Vault encryption, storage and session-controller code were
not changed. The UI now has sidebar navigation, coordinated dialogs, inline
copy/reveal controls, meaningful empty states and a 900×680 minimum layout.

- Final combined suite: **47 passed**, including the configured KeePassXC
  interoperability test. Additional UI regressions cover sidebar utility flows,
  generator slider/category synchronization, composite field clipping and
  long-password reveal bounds. Command: `python -m pytest -q
  --basetemp=build/quiet-light-test-temp -p no:cacheprovider`, with `KEEPASSXC_CLI`
  configured and `QT_QPA_PLATFORM=offscreen`.
- Ruff lint/format, dependency consistency (`pip check`) and diff whitespace
  checks passed. No dependencies were added or changed.
- The refreshed Windows package rebuilt successfully and its packaged
  create/save/lock/reopen/copy/backup/restore self-test passed. Updated executable,
  ZIP and checksum are under `dist/`; log: `build/packaging-quiet-light.log`.
- Rendered and visually inspected locked, empty/populated vault, 900×680 vault,
  entry editor, generator, master-password, backup and settings screens using
  temporary dummy data.
- Focused independent review found a long-password reveal layout overflow. A
  failing regression reproduced it; the reveal label's horizontal size policy
  was constrained while preserving field height. The reviewer confirmed 128- and
  10,000-character inputs stay within the dialog and password inputs remain
  masked. No remaining issue was found in the focused recheck.
- Native platform readiness limitations below still apply; offscreen checks do
  not establish native Linux theme, font, clipboard or suspend/resume behavior.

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
