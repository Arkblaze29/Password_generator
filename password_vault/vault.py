"""Owns decrypted data and all filesystem writes. No UI or runtime network access.

Use one serialized worker queue per instance. The additional RLock protects the
service if a caller makes a mistake; it does not make concurrent UI actions safe.
"""

import hashlib
import hmac
import io
import os
import re
import tempfile
import threading
import uuid
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from pykeepass import PyKeePass, create_database
from pykeepass.kdbx_parsing.kdbx import KDBX
from pykeepass.kdbx_parsing.kdbx4 import kdf_uuids

MAX_VAULT_BYTES = 32 * 1024 * 1024


class VaultError(Exception):
    """Safe, user-facing error. Never include dependency exceptions or secrets."""


@dataclass(frozen=True)
class LoginDraft:
    title: str
    username: str
    password: str
    url: str = ""

    def validate(self):
        if any(not isinstance(value, str) for value in vars(self).values()):
            raise VaultError("Login fields must be text.")
        if not self.title.strip() or not self.password:
            raise VaultError("A title and password are required.")
        if any(
            not (
                c in "\t\r\n"
                or " " <= c <= "\ud7ff"
                or "\ue000" <= c <= "\ufffd"
                or "\U00010000" <= c <= "\U0010ffff"
            )
            for value in vars(self).values()
            for c in value
        ):
            raise VaultError("Fields contain unsupported control or Unicode characters.")
        if any(len(value) > 10000 for value in vars(self).values()):
            raise VaultError("Each field must contain at most 10,000 characters.")


@dataclass(frozen=True)
class LoginSummary:
    id: str
    title: str
    username: str
    url: str
    reused: bool


@dataclass(frozen=True)
class LoginDetails:
    id: str
    title: str
    username: str
    password: str
    url: str


class _VaultFileLock:
    """OS-held advisory lock, automatically released on process termination.

    Keep the lock file on disk: unlinking it on release introduces inode races.
    Other managers do not necessarily honor our lock; digest checks also apply.
    """

    def __init__(self, path: Path):
        self._file = None
        lock_path = Path(str(path) + ".lock")
        if lock_path.is_symlink():
            raise VaultError("The vault lock path cannot be a symbolic link.")
        try:
            fd = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o600)
            self._file = os.fdopen(fd, "r+b", buffering=0)
            if os.name == "nt":
                import msvcrt

                if os.fstat(fd).st_size == 0:
                    self._file.write(b"\0")
                self._file.seek(0)
                msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            self.release()
            raise VaultError("Vault is in use, or its lock file is not writable.") from None

    def release(self):
        if self._file is not None:
            self._file.close()
            self._file = None


def _path(value: Path | str) -> Path:
    path = Path(value).expanduser().absolute()
    if path.is_symlink():
        raise VaultError("Choose a regular vault file, not a symbolic link.")
    return path.resolve()


def _read_bytes(path: Path) -> bytes:
    # Bounded reads protect against accidental oversized files or growing files.
    with path.open("rb") as stream:
        data = stream.read(MAX_VAULT_BYTES + 1)
    if len(data) > MAX_VAULT_BYTES:
        raise VaultError("Vaults larger than 32 MiB are not supported in this version.")
    return data


def _digest(data: bytes) -> bytes:
    return hashlib.sha256(data).digest()


def _sync_directory(directory: Path):
    # Windows has no portable directory fsync; file fsync still applies there.
    if os.name != "nt":
        fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def _check_master(password: str):
    if len(password) < 15 or len(password) > 1024 or "\x00" in password:
        raise VaultError("Use a master password of 15–1,024 characters without null characters.")


class VaultService:
    def __init__(self):
        self._mutex = threading.RLock()
        self._db = None
        self._path = None
        self._fingerprint = None
        self._file_lock = None

    @property
    def path(self) -> Path | None:
        return self._path

    def _require_open(self):
        if self._db is None:
            raise VaultError("Unlock a vault first.")

    def lock(self):
        with self._mutex:
            self._db = None
            self._fingerprint = None
            self._path = None
            if self._file_lock is not None:
                self._file_lock.release()
                self._file_lock = None

    @staticmethod
    def _validate_encrypted(data: bytes, password: str) -> PyKeePass:
        if len(data) > MAX_VAULT_BYTES:
            raise VaultError("Vault exceeds the 32 MiB size limit.")
        try:
            # Inspect unauthenticated cost parameters BEFORE performing a KDF.
            # PyKeePass(decrypt=False) STILL runs the KDF. Parse only the header.
            # Also bound header parsing independently of the total file limit.
            header = KDBX.header.parse(data[:65536]).value
            if (header.major_version, header.minor_version) != (4, 0):
                raise VaultError("This version supports KDBX 4.0 vaults using AES-256.")
            if header.dynamic_header.cipher_id.data != "aes256":
                raise VaultError("This version supports AES-256 KDBX vaults.")
            params = header.dynamic_header.kdf_parameters.data.dict
            if params["$UUID"].value != kdf_uuids["argon2id"]:
                raise VaultError("This version requires an Argon2id KDBX vault.")
            if not (
                8 * 1024 * 1024 <= params["M"].value <= 256 * 1024 * 1024
                and 1 <= params["I"].value <= 10
                and 1 <= params["P"].value <= 8
                and params["V"].value == 19
            ):
                raise VaultError("Vault key derivation settings exceed this version's limits.")
            return PyKeePass(io.BytesIO(data), password=password)
        except VaultError:
            raise
        except Exception:
            raise VaultError(
                "Cannot unlock or validate vault. Check the password and file."
            ) from None

    def create(self, path: Path | str, password: str):
        with self._mutex:
            self.lock()
            _check_master(password)
            try:
                target = _path(path)
                if target.exists():
                    raise VaultError("A file already exists at that location.")
                self._file_lock = _VaultFileLock(target)
                db = create_database(io.BytesIO(), password=password)
                params = db.kdbx.header.value.dynamic_header.kdf_parameters.data.dict
                params["$UUID"].value = kdf_uuids["argon2id"]
                params["M"].value = 64 * 1024 * 1024
                params["I"].value = 3
                params["P"].value = 2
                params["V"].value = 19
                self._db = db
                self._path = target
                data = self._serialize()
                self._write_new(target, data, password)
                self._fingerprint = _digest(data)
            except Exception as error:
                self.lock()
                if isinstance(error, VaultError):
                    raise
                raise VaultError(
                    "Could not create vault. Check the folder and free space."
                ) from None

    def unlock(self, path: Path | str, password: str):
        with self._mutex:
            self.lock()
            try:
                target = _path(path)
                self._file_lock = _VaultFileLock(target)
                data = _read_bytes(target)
                self._db = self._validate_encrypted(data, password)
                self._path = target
                self._fingerprint = _digest(data)
            except Exception as error:
                self.lock()
                if isinstance(error, VaultError):
                    raise
                raise VaultError("Could not open vault. Check the file and permissions.") from None

    def _current_bytes(self) -> bytes:
        self._require_open()
        if self._path.is_symlink():
            raise VaultError("Vault path changed. Lock and reopen the vault.")
        data = _read_bytes(self._path)
        if not hmac.compare_digest(_digest(data), self._fingerprint):
            raise VaultError("Vault changed outside this app. Lock and reopen before editing.")
        return data

    def _serialize(self) -> bytes:
        output = io.BytesIO()
        self._db.save(output)
        data = output.getvalue()
        if len(data) > MAX_VAULT_BYTES:
            raise VaultError("Vault exceeds the 32 MiB size limit.")
        return data

    def _prepare_temp(self, target: Path, data: bytes, password: str) -> Path:
        # mkstemp uses exclusive creation with owner-only POSIX permissions.
        fd, name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".tmp", dir=target.parent)
        temp = Path(name)
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            self._validate_encrypted(_read_bytes(temp), password)
            return temp
        except BaseException:
            temp.unlink(missing_ok=True)
            raise

    def _write_new(self, target: Path, data: bytes, password: str):
        temp = self._prepare_temp(target, data, password)
        try:
            # Atomic exclusive publication; never overwrite an existing file.
            os.link(temp, target)
            _sync_directory(target.parent)
        finally:
            temp.unlink(missing_ok=True)

    @staticmethod
    def _backup_versions(folder: Path) -> list[tuple[int, Path]]:
        if folder.is_symlink():
            raise VaultError("The backup folder cannot be a symbolic link.")
        # Sequence numbers encode write order independently of wall-clock changes.
        # Match only our own names; unrelated user files are never pruned.
        backups = []
        for file in folder.glob("*.kdbx"):
            match = re.fullmatch(r"([0-9]{20})-[0-9a-f]{32}\.kdbx", file.name)
            if match:
                if file.is_symlink():
                    raise VaultError("Automatic backup files cannot be symbolic links.")
                backups.append((int(match[1]), file))
        return sorted(backups, key=lambda item: item[0], reverse=True)

    def _write_backup(self, data: bytes, password: str) -> Path:
        folder = self._path.parent / (self._path.name + ".backups")
        if folder.is_symlink():
            raise VaultError("The backup folder cannot be a symbolic link.")
        folder.mkdir(mode=0o700, exist_ok=True)
        backups = self._backup_versions(folder)
        if backups and _read_bytes(backups[0][1]) == data:
            # A previous attempt may have saved this snapshot before replacement
            # failed. Reuse its exact encrypted bytes, including across restarts.
            # Confirm directory durability again in case the prior fsync failed.
            _sync_directory(folder)
            return backups[0][1]
        sequence = backups[0][0] + 1 if backups else 1
        if sequence >= 10**20:
            raise VaultError("Backup sequence exhausted. Choose a new vault location.")
        target = folder / f"{sequence:020d}-{uuid.uuid4().hex}.kdbx"
        self._write_new(target, data, password)
        return target

    def _prune_backups(self, folder: Path):
        # Retention advances only after the vault replacement is durable.
        for _, old in self._backup_versions(folder)[5:]:
            old.unlink()
        _sync_directory(folder)

    def _save(self, original: bytes, old_password: str):
        temp = None
        installed = False
        try:
            data = self._serialize()
            temp = self._prepare_temp(self._path, data, self._db.password)
            self._current_bytes()
            backup = self._write_backup(original, old_password)
            self._current_bytes()
            os.replace(temp, self._path)
            installed = True
            self._fingerprint = _digest(data)
            _sync_directory(self._path.parent)
            self._prune_backups(backup.parent)
        except Exception:
            if installed:
                self.lock()
                raise VaultError(
                    "The file was replaced, but backup cleanup or durability confirmation failed. "
                    "Reopen the vault and check the last change before continuing."
                ) from None
            # Reload only the original bytes we verified, never a concurrently changed file.
            try:
                self._db = self._validate_encrypted(original, old_password)
            except Exception:
                self.lock()
            raise VaultError(
                "Save failed; the original vault was not replaced. "
                "Check free space, backups and permissions, then lock and reopen."
            ) from None
        finally:
            if temp is not None:
                temp.unlink(missing_ok=True)

    def list_logins(self, query: str = "") -> list[LoginSummary]:
        with self._mutex:
            self._require_open()
            entries = self._db.entries
            counts = Counter(entry.password for entry in entries if entry.password)
            term = query.casefold()
            return sorted(
                [
                    LoginSummary(
                        str(entry.uuid),
                        entry.title or "",
                        entry.username or "",
                        entry.url or "",
                        bool(entry.password and counts[entry.password] > 1),
                    )
                    for entry in entries
                    if any(
                        term in (v or "").casefold()
                        for v in (entry.title, entry.username, entry.url)
                    )
                ],
                key=lambda entry: (entry.title.casefold(), entry.id),
            )

    def _entry(self, item_id: str):
        self._require_open()
        try:
            entry = self._db.find_entries(uuid=uuid.UUID(item_id), first=True)
        except ValueError:
            entry = None
        if entry is None:
            raise VaultError("Login no longer exists. Refresh the list.")
        return entry

    def get(self, item_id: str) -> LoginDetails:
        with self._mutex:
            entry = self._entry(item_id)
            return LoginDetails(
                str(entry.uuid),
                entry.title or "",
                entry.username or "",
                entry.password or "",
                entry.url or "",
            )

    def _apply(self, mutation):
        original = self._current_bytes()
        password = self._db.password
        try:
            value = mutation()
        except Exception:
            try:
                self._db = self._validate_encrypted(original, password)
            except Exception:
                self.lock()
            raise VaultError("Edit failed. Partial changes were discarded.") from None
        self._save(original, password)
        return value

    def add(self, draft: LoginDraft) -> str:
        with self._mutex:
            draft.validate()

            def add_entry():
                entry = self._db.add_entry(
                    self._db.root_group,
                    draft.title,
                    draft.username,
                    draft.password,
                    url=draft.url,
                    force_creation=True,
                )
                return str(entry.uuid)

            return self._apply(add_entry)

    def update(self, item_id: str, draft: LoginDraft):
        with self._mutex:
            draft.validate()

            def update_entry():
                entry = self._entry(item_id)
                entry.save_history()
                entry.title, entry.username = draft.title, draft.username
                entry.password, entry.url = draft.password, draft.url

            self._apply(update_entry)

    def delete(self, item_id: str):
        with self._mutex:
            self._apply(lambda: self._db.delete_entry(self._entry(item_id)))

    def change_master_password(self, current: str, new: str):
        with self._mutex:
            _check_master(new)
            original = self._current_bytes()
            if not hmac.compare_digest(current.encode("utf-8"), self._db.password.encode("utf-8")):
                raise VaultError("Current master password is incorrect.")
            self._db.password = new
            self._save(original, current)

    def backup(self, destination: Path | str):
        with self._mutex:
            try:
                original = self._current_bytes()
                self._write_new(_path(destination), original, self._db.password)
            except VaultError:
                raise
            except Exception:
                raise VaultError("Backup failed. Choose a new writable filename.") from None

    def restore(self, source: Path | str, destination: Path | str, password: str):
        with self._mutex:
            if self._db is not None:
                raise VaultError("Lock the current vault before restoring a backup.")
            try:
                data = _read_bytes(_path(source))
                self._validate_encrypted(data, password)
                target = _path(destination)
                file_lock = _VaultFileLock(target)
                try:
                    self._write_new(target, data, password)
                finally:
                    file_lock.release()
            except VaultError:
                raise
            except Exception:
                raise VaultError(
                    "Restore failed. Choose a new writable destination filename."
                ) from None
