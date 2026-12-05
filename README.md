# Password Vault

A local Python desktop password manager with a PySide6 interface and encrypted
KeePass-compatible KDBX storage. This replaces the original terminal practice
script; `Password_generator.py` remains the entry point.

**Validation status:** see [verification](docs/VERIFICATION.md). Use dummy data
until the outstanding real-credential readiness checks are complete. This is a
personal project, not an independently audited password manager.

## What it does

- Quiet light desktop layout with sidebar navigation, inline copy controls and
  coordinated dialogs. Press `Ctrl+K` to focus search.
- Creates and unlocks a local encrypted vault with one master password.
- Adds, edits, deletes and searches logins; passwords are hidden by default.
- Generates 12–128 character random passwords with configurable categories.
- Flags passwords reused between entries in the unlocked vault.
- Copies usernames/passwords, clearing app-owned copies after 20 seconds.
- Locks manually (`Ctrl+L`), on minimize, or after five minutes without interaction.
- Makes five rotating encrypted pre-save backups and supports manual backup/restore.
- Changes the master password after checking the current one.

No cloud account, sync, browser autofill, import/export to plaintext, telemetry,
password reset, or runtime internet access is implemented.

## Run on Windows

For a built package, extract the entire ZIP and double-click
`PasswordVault\PasswordVault.exe`. Keep its `_internal` folder beside it.
Store vaults in a private local folder outside the application bundle/repository.
Packages are unsigned; this project does not configure operating system trust.

From source, use Python 3.12–3.14. These commands create an isolated environment,
install the pinned libraries, and launch the app:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe Password_generator.py
```

## Run on Linux

Use the system's Python 3.12–3.14 and venv support. These commands work in fish
and Bash without activating the environment:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python Password_generator.py
```

A native Linux package must be built on Linux. Extract its tar archive and run
`PasswordVault/PasswordVault`. Native Wayland/X11 plugins may require OS Qt/xcb
system libraries; install missing platform libraries through your OS package
manager after inspecting the error. The Windows package does not run on Linux.

## First vault and daily use

1. Choose **Create vault**, select a new `.kdbx` filename, and confirm a long,
   unique master password. There is no reset. Keep it somewhere safe offline.
2. Choose **Add login**. Enter a title, username, password and optional website.
   Generate a new password when needed, then **Save**.
3. Select a login to reveal or copy it. The website field does not open a browser.
4. Lock before leaving the computer. Locking closes editors and discards unsaved
   changes. A save already in progress finishes while the interface stays locked.
5. Choose **Backup & restore → Save encrypted backup** to keep a copy on another device.
   Use **Vault settings** to change the master password or see the security defaults. Backups next to
   the vault protect against editing mistakes, not disk failure.

Clipboard managers, Windows clipboard history/cloud clipboard, KDE Klipper,
remote desktop, and other apps can retain copied secrets after this app clears
the clipboard. Reveal text cannot be selected; use explicit copy buttons.

## Backups and recovery

Automatic backups live in `<vault filename>.backups` beside the vault. The five
most recent app-generated versions are retained. A write fails safely if its
required backup cannot be created. Do not put unrelated files in this folder.
History is pruned only after the updated vault is durably saved. A failed replacement
can leave an additional encrypted snapshot; retries reuse it so existing
history is preserved instead of being replaced by duplicate backups.

To restore, lock the app, choose **Restore backup**, select the encrypted source,
choose a **new destination filename**, and enter the password used for that
backup. Unlock the restored file and verify it before replacing any other copy.
Restore and manual backup refuse to overwrite existing files.

Older backups and entry history can contain older passwords. Changing the
master password only protects the current vault with the new password; existing
backups still need the old one. Losing a required password makes those copies
unrecoverable. Deleting a login does not securely erase old filesystem copies.

Do not edit the same vault simultaneously in different managers, through
hard-link aliases, on network filesystems, or using sync software. The app uses
an OS-held advisory lock plus change detection, not a cross-product sync protocol.
Lock files can remain after closing; OS locks are released automatically.
Use a local filesystem supporting atomic replacement and hard links (for example,
NTFS on Windows or your normal Linux home filesystem); FAT/exFAT is not supported
for direct vault writes. Copy encrypted backups to removable media separately.

The app creates KDBX 4.0/AES-256/Argon2id vaults. It accepts that format within
documented resource limits; it is not a general importer for every KeePass feature.
If opening a copy in KeePassXC, preserve those settings and verify a round trip
with dummy data first. See [security](docs/SECURITY.md) for limitations.

## Development and verification

Windows commands below use the project interpreter. On Linux replace
`.\.venv\Scripts\python.exe` with `.venv/bin/python`.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pip_audit -r requirements.lock --no-deps --disable-pip
.\.venv\Scripts\python.exe Password_generator.py --self-test
.\.venv\Scripts\python.exe scripts/build.py
```

Tests use temporary dummy vaults and isolated preference files. The self-test
uses an offscreen Qt clipboard and checks create/save/lock/reopen/backup/restore.
The build command runs that same test inside the packaged executable, then
produces an archive and SHA-256 checksum under `dist/`. It neither installs nor
publishes the app. Build/test each target OS separately.

Runtime dependencies are pinned in `requirements.lock`; development tools are
pinned in `requirements-dev.txt`. Revalidate dependency updates and run a
vulnerability audit before future releases. PySide6 uses the Essentials package;
no embedded browser engine is needed. Distribution archives include runtime
third-party license files alongside the dynamically linked libraries.
