# Security design and limits

## Assets and trust boundaries

Assets: master password, unlocked credentials, vault integrity and recoverable
encrypted backups. Boundaries: user input, chosen files and paths, unauthenticated
KDBX headers, third-party parsing/cryptography, worker/UI results, clipboard and
filesystem writes. Only app-created vaults and supported round-trip copies are
intended inputs in v1. A malformed or unexpected file must fail without overwrite.

Protection targets a stolen **locked** vault and backups, accidental corruption,
and casual access to an unattended UI. It does not protect an unlocked process
from malware, administrators, keyloggers, memory inspection, screenshots,
clipboard history, compromised dependencies, or a compromised OS. Python/Qt do
not guarantee memory zeroization. OS swap, crash dumps and filesystem history
can retain copies. Use normal OS account protection and disk encryption.

## Cryptography and file safety

- Password generation uses Python `secrets` with rejection sampling to satisfy
  selected categories; factual character feedback is not an entropy guarantee.
- PyKeePass owns KDBX cryptography. New vaults use KDBX 4.0, AES-256, and Argon2id
  v19 with 64 MiB, 3 iterations, 2 lanes. Fresh library seeds/IVs are used on saves.
  No custom cipher, key file, persistent derived key, or reset credential is added.
- Master passwords have a 15-character creation/change minimum, accept spaces,
  are not trimmed, and are not persisted outside the encrypted vault. A repeated
  or predictable password can still be weak regardless of its length.
- Read limits: 32 MiB encrypted file, 64 KiB outer header; supported Argon2id
  settings are 8–256 MiB, 1–10 iterations, 1–8 lanes, version 19. Header-only
  parsing checks these limits **before** invoking the KDF. Payload authentication
  and decryption then use the library. These bounds are not a general sandbox for
  attacker-created, correctly encrypted payloads; open only trusted copies.
- Writes serialize encrypted data to an exclusively created same-directory
  temporary file, flush/fsync it, reopen it for verification, create a validated
  encrypted pre-save backup, check for outside changes and atomically replace the
  current vault. New files use exclusive hard-link publication to avoid clobbering.
- Backup pruning happens only after replacement and directory durability
  confirmation. Failed attempts preserve existing history and reuse an exact
  encrypted pending snapshot on retry, including after restarting. A failed save
  can therefore temporarily leave more than five versions. Reused snapshots must
  confirm backup-directory durability before the current vault is replaced.
- Directory fsync is performed on Linux. Windows file fsync is used, but Python
  does not supply the same portable directory-fsync guarantee there. Hardware,
  filesystem and power loss behavior still matter; backups remain necessary.
- Failure before replacement preserves the original and rolls back in-memory
  edits. Failure after replacement during durability confirmation or backup
  cleanup locks the service and requires reopening to inspect the installed file.
  Create/restore may leave a complete installed file if later durability confirmation fails;
  they never overwrite an existing destination. Inspect it before retrying.
- Temporary files and backups are encrypted. POSIX files use private creation
  permissions. Windows inherits the chosen folder's ACL; choose a private folder.
  No password, login title, username, or URL is written to logs or preferences.

## Session and clipboard

The UI starts locked. A five-minute inactivity deadline, minimize, explicit lock
or close clears visible fields, reveal labels, editors and app-owned clipboard
contents. Inactivity counts app interaction rather than mouse movement or general
OS activity. Clock checks run before secret actions/results; forward sleep time
counts and backwards wall-clock changes fail closed.

The worker queue serializes all vault operations. Lock invalidates pending result
generations immediately, queues the service lock behind any active operation,
and never kills a write thread. An active operation can retain secrets until it
finishes. No stale result may redisplay a secret after lock.

Explicit copies use the normal clipboard only, with an ownership token and text
digest. Expiry/lock clears only matching contents, preserving newer external
copies. Password inputs always remain in password echo mode; reveal uses plain,
non-selectable labels to avoid implicit Linux primary-selection copies.
Clipboard managers/history can capture both text and ownership metadata and may
restore old copies later; the app cannot revoke those captures.

App-inactivity locking is not an OS security boundary. This v1 does not register
every Windows/KDE screen-lock/session event. Lock explicitly or minimize before
leaving the workstation. Native suspend/Wayland/clipboard behavior needs testing
on each intended desktop.

## Recovery and compatibility

No master-password reset exists. Automatic backups are previous encrypted vault
versions, not recovery keys or off-device disaster recovery. Keep manual backups
on a separate device and verify restoration. Older backups require older master
passwords; history can retain old login passwords.

The lock protocol coordinates instances of this app. Digest checks detect changes
by other software before saves, but cannot promise atomic coordination with an
uncooperative external manager or aliases to the same file. Concurrent editing,
network storage and automatic file sync are outside v1's supported usage.

This project is not security certified. Passing tests and adopting the
[KDBX format](https://keepass.info/help/kb/kdbx.html) do not replace independent
review or native-platform/interoperability verification. See VERIFICATION.md for
the actual evidence and outstanding checks.
