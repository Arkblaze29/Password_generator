# Approved design and implementation record

Goal: a local personal password manager for Windows and CachyOS Linux, with a
PySide6 desktop UI, PyKeePass-backed KDBX 4 storage, and native desktop packages.
The approved design is the implementation plan in this chat, recorded here for
continuity. No sync, autofill, network requests, imports, standalone notes, TOTP,
passphrases, reset mechanism, commits, pushes, or publishing are included.

## Tasks

- [x] Secure configurable generator and factual password feedback.
- [x] Encrypted vault, safe saves, conflict detection, backups and restore.
- [x] Desktop interface, serialized workers, locking and clipboard protection.
- [x] Windows tests, packaging, documentation and independent final review.
- [x] Independent KeePassXC 2.8.0 KDBX read/edit/app-save round-trip verification.
- [ ] Linux native build/testing and native desktop clipboard/suspend checks.

## Interfaces

The generator is pure Python. VaultService owns all PyKeePass objects and returns
immutable login summaries/details. A single UI worker queue serializes vault
operations. Locking hides UI immediately and invalidates pending UI results;
the actual service lock queues behind any active write.

## Defaults

20-character generated passwords (12–128), KDBX 4 AES-256 with Argon2id
(64 MiB, 3 iterations, 2 lanes), 15-character minimum master password without
composition rules, five-minute app inactivity lock, immediate minimize lock,
20-second clipboard expiry, five encrypted pre-save backups.

Unsaved editors are discarded on lock. Saved changes use unique encrypted
temporary files, validation before replacement, backup before replacement,
and atomic same-directory replacement. Restore always creates a new file.
Old backups still require the master password active when they were made.

## Rulings

- Work in the current clean checkout: sandbox metadata permissions prevent
  branch/worktree changes; no commits are authorized.
- Use PySide6-Essentials: only Qt Core, GUI, Widgets and test support are needed;
  there is no browser engine or network integration in the application.
- No existing tests or dependency conventions exist. Use pytest/pytest-qt,
  Ruff and PyInstaller with project-local dependencies.
- Parse only the KDBX header before validating resource costs. Library inspection
  and a failing regression demonstrated `PyKeePass(decrypt=False)` still runs the
  KDF. Validate resource costs before authenticated parsing/decryption.
- Roll back library field-mutation failures as well as save failures; an injected
  setter failure reproduced partial in-memory updates before this fix.
- Order backup rotation by a filename sequence rather than filesystem mtime.
  Independent review reproduced deletion of the immediate pre-save backup after
  clock corrections. A regression checks that the five most recent write
  versions survive even when older backups have future modification timestamps.

## Verification record

See VERIFICATION.md for the test/build/audit evidence and remaining native
platform gates. No real credentials used. Full Linux packaging/native execution
remains unverified; Windows package smoke uses offscreen Qt.

## Quiet light refresh

The user subsequently selected and approved the Quiet light mockup. See
QUIET_LIGHT_DESIGN.md for the visual scope and implementation decisions, and
VERIFICATION.md for the 47-test verification and independent review. The refresh
uses the same dependencies and preserves encryption, persistence and session
handling. New work remains uncommitted unless separately authorized.
