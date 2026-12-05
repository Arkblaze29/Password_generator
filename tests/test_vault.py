import pytest
from pykeepass import PyKeePass

from password_vault.vault import LoginDraft, VaultError, VaultService

MASTER = "test only master passphrase"
NEW_MASTER = "new test only passphrase"


@pytest.fixture
def vault(tmp_path):
    service = VaultService()
    service.create(tmp_path / "test.kdbx", MASTER)
    yield service
    service.lock()


def test_roundtrip_crud_unicode_and_search(vault):
    item_id = vault.add(LoginDraft("郵件", "somebody", "dummy-秘密", "https://example.test"))
    assert vault.list_logins("郵件")[0].id == item_id
    assert vault.list_logins("SOMEBODY")[0].title == "郵件"
    assert vault.list_logins("秘密") == []
    assert vault.get(item_id).password == "dummy-秘密"
    vault.update(item_id, LoginDraft("Updated", "user", "dummy-new", ""))
    path = vault.path
    vault.lock()
    with pytest.raises(VaultError):
        vault.get(item_id)
    vault.unlock(path, MASTER)
    assert vault.get(item_id).title == "Updated"
    vault.delete(item_id)
    assert vault.list_logins() == []


def test_encryption_defaults_and_no_plaintext_on_disk(vault):
    vault.add(LoginDraft("sensitive dummy title", "dummy-user", "dummy-secret-123"))
    path = vault.path
    vault.lock()
    db = PyKeePass(str(path), password=MASTER)
    assert db.version == (4, 0)
    assert db.encryption_algorithm == "aes256"
    assert db.kdf_algorithm == "argon2id"
    params = db.kdbx.header.value.dynamic_header.kdf_parameters.data.dict
    assert params["M"].value == 64 * 1024 * 1024
    assert params["I"].value == 3
    assert params["P"].value == 2
    for file in path.parent.rglob("*"):
        if file.is_file():
            assert b"dummy-secret-123" not in file.read_bytes()
            assert b"sensitive dummy title" not in file.read_bytes()


def test_invalid_unlock_and_corrupt_files_are_non_destructive(vault):
    path = vault.path
    original = path.read_bytes()
    vault.lock()
    with pytest.raises(VaultError):
        vault.unlock(path, "wrong password")
    assert path.read_bytes() == original
    for data in [original[:25], original[:-20], b"not a vault", original[:-1] + b"x"]:
        path.write_bytes(data)
        with pytest.raises(VaultError):
            vault.unlock(path, MASTER)
        assert path.read_bytes() == data
    path.write_bytes(original)


def test_change_master_password_and_restore_old_backup(vault, tmp_path):
    item_id = vault.add(LoginDraft("Mail", "me", "dummy-password"))
    backup = tmp_path / "manual.kdbx"
    vault.backup(backup)
    with pytest.raises(VaultError):
        vault.change_master_password("incorrect", NEW_MASTER)
    vault.change_master_password(MASTER, NEW_MASTER)
    path = vault.path
    vault.lock()
    with pytest.raises(VaultError):
        vault.unlock(path, MASTER)
    vault.unlock(path, NEW_MASTER)
    assert vault.get(item_id).username == "me"
    restored = tmp_path / "restored.kdbx"
    vault.lock()
    vault.restore(backup, restored, MASTER)
    vault.unlock(restored, MASTER)
    assert vault.get(item_id).password == "dummy-password"
    with pytest.raises(VaultError):
        vault.restore(backup, restored, MASTER)


def test_reused_password_detection(vault):
    one = vault.add(LoginDraft("one", "", "same-dummy"))
    assert not vault.list_logins()[0].reused
    two = vault.add(LoginDraft("two", "", "same-dummy"))
    assert {x.id for x in vault.list_logins() if x.reused} == {one, two}


def test_pre_save_backups_are_bounded(vault):
    item_id = vault.add(LoginDraft("test", "", "dummy-0"))
    for i in range(7):
        vault.update(item_id, LoginDraft("test", "", f"dummy-{i}"))
    backups = list(vault.path.parent.glob("test.kdbx.backups/*.kdbx"))
    assert len(backups) == 5
    assert any(PyKeePass(str(p), password=MASTER).entries for p in backups)


def test_backup_pruning_preserves_unrelated_files(vault):
    folder = vault.path.parent / (vault.path.name + ".backups")
    folder.mkdir()
    unrelated = folder / "my-manual-backup.kdbx"
    unrelated.write_bytes(b"unrelated user file")
    item_id = vault.add(LoginDraft("test", "", "dummy-0"))
    for i in range(5):
        vault.update(item_id, LoginDraft("test", "", f"dummy-{i}"))
    assert unrelated.read_bytes() == b"unrelated user file"


def test_backup_rotation_uses_write_order_despite_future_mtimes(vault):
    import os
    import time

    item_id = vault.add(LoginDraft("test", "", "dummy-0"))
    folder = vault.path.parent / (vault.path.name + ".backups")
    for i in range(1, 7):
        vault.update(item_id, LoginDraft("test", "", f"dummy-{i}"))
    future = time.time() + 86400
    for file in folder.glob("*.kdbx"):
        os.utime(file, (future, future))
    for i in range(7, 12):
        vault.update(item_id, LoginDraft("test", "", f"dummy-{i}"))
    passwords = {
        PyKeePass(str(p), password=MASTER).entries[0].password for p in folder.glob("*.kdbx")
    }
    assert passwords == {"dummy-6", "dummy-7", "dummy-8", "dummy-9", "dummy-10"}


def test_second_service_cannot_open_same_vault(vault):
    other = VaultService()
    with pytest.raises(VaultError):
        other.unlock(vault.path, MASTER)
    other.lock()


def test_external_change_blocks_save_without_overwrite(vault):
    original = vault.path.read_bytes()
    vault.path.write_bytes(original + b"external")
    with pytest.raises(VaultError):
        vault.add(LoginDraft("no", "", "dummy"))
    assert vault.path.read_bytes() == original + b"external"


def test_failed_replace_preserves_original_and_rolls_back_memory(vault, monkeypatch):
    original = vault.path.read_bytes()

    def fail(*args):
        raise OSError("simulated disk failure")

    monkeypatch.setattr("password_vault.vault.os.replace", fail)
    with pytest.raises(VaultError):
        vault.add(LoginDraft("not saved", "", "dummy"))
    assert vault.path.read_bytes() == original
    assert vault.list_logins() == []
    assert list(vault.path.parent.glob("*.tmp")) == []


def test_failed_save_retries_preserve_history_until_success(vault, monkeypatch):
    item_id = vault.add(LoginDraft("test", "", "dummy-0"))
    for i in range(1, 6):
        vault.update(item_id, LoginDraft("test", "", f"dummy-{i}"))
    path = vault.path
    original = path.read_bytes()
    folder = path.parent / (path.name + ".backups")
    history = {file.name: file.read_bytes() for file in folder.glob("*.kdbx")}
    assert len(history) == 5

    def fail_replace(*args):
        raise OSError("simulated replacement failure")

    with monkeypatch.context() as patch:
        patch.setattr("password_vault.vault.os.replace", fail_replace)
        for attempt in range(5):
            with pytest.raises(VaultError, match="original vault was not replaced"):
                vault.update(item_id, LoginDraft("test", "", "not-saved"))
            assert path.read_bytes() == original
            assert vault.get(item_id).password == "dummy-5"
            assert all(
                (folder / name).exists() and (folder / name).read_bytes() == data
                for name, data in history.items()
            )
            # One pending snapshot is enough, even after restarting the service.
            assert len(list(folder.glob("*.kdbx"))) <= 6
            if attempt == 2:
                vault.lock()
                vault.unlock(path, MASTER)

    vault.update(item_id, LoginDraft("test", "", "dummy-6"))
    passwords = {
        PyKeePass(str(file), password=MASTER).entries[0].password for file in folder.glob("*.kdbx")
    }
    assert len(list(folder.glob("*.kdbx"))) == 5
    assert passwords == {"dummy-1", "dummy-2", "dummy-3", "dummy-4", "dummy-5"}
    assert vault.get(item_id).password == "dummy-6"


def test_post_commit_backup_cleanup_failure_requires_reopen(vault, monkeypatch):
    path = vault.path
    original = path.read_bytes()

    def fail_cleanup(*args):
        raise OSError("simulated backup cleanup failure")

    with monkeypatch.context() as patch:
        patch.setattr(vault, "_prune_backups", fail_cleanup, raising=False)
        with pytest.raises(VaultError, match="file was replaced"):
            vault.add(LoginDraft("installed", "", "dummy"))
    assert vault.path is None
    folder = path.parent / (path.name + ".backups")
    assert any(file.read_bytes() == original for file in folder.glob("*.kdbx"))
    vault.unlock(path, MASTER)
    assert vault.list_logins()[0].title == "installed"


def test_reused_pending_backup_must_confirm_durability_before_replace(vault, monkeypatch):
    from password_vault import vault as module

    path = vault.path
    original = path.read_bytes()
    folder = path.parent / (path.name + ".backups")
    original_sync = module._sync_directory

    def fail_backup_sync(directory):
        if directory == folder:
            raise OSError("simulated backup directory sync failure")
        original_sync(directory)

    with monkeypatch.context() as patch:
        patch.setattr(module, "_sync_directory", fail_backup_sync)
        for _ in range(2):
            with pytest.raises(VaultError, match="original vault was not replaced"):
                vault.add(LoginDraft("not saved", "", "dummy"))
            assert path.read_bytes() == original
            assert len(list(folder.glob("*.kdbx"))) == 1
    vault.add(LoginDraft("saved", "", "dummy"))
    assert vault.list_logins()[0].title == "saved"


def test_failed_backup_aborts_save(vault, monkeypatch):
    original = vault.path.read_bytes()

    def fail(*args, **kwargs):
        raise OSError("backup disk full")

    monkeypatch.setattr("password_vault.vault.VaultService._write_backup", fail)
    with pytest.raises(VaultError):
        vault.add(LoginDraft("not saved", "", "dummy"))
    assert vault.path.read_bytes() == original
    assert vault.list_logins() == []


def test_invalid_login_and_master_password_rejected(vault, tmp_path):
    for draft in [
        LoginDraft(" ", "", "dummy"),
        LoginDraft("test", "", ""),
        LoginDraft("title", "", "bad\x01control"),
    ]:
        with pytest.raises(VaultError):
            vault.add(draft)
    other = VaultService()
    with pytest.raises(VaultError):
        other.create(tmp_path / "weak.kdbx", "short")
    assert not (tmp_path / "weak.kdbx").exists()


def test_mutation_error_does_not_leak_partial_edits_into_later_save(vault, monkeypatch):
    item_id = vault.add(LoginDraft("original", "me", "dummy"))
    from pykeepass.entry import Entry

    original_property = Entry.password

    def fail_set(entry, value):
        raise ValueError("simulated failure after title/username changed")

    with monkeypatch.context() as patch:
        patch.setattr(Entry, "password", property(original_property.fget, fail_set))
        with pytest.raises(VaultError):
            vault.update(item_id, LoginDraft("not saved", "other", "dummy-new"))
    assert vault.get(item_id).title == "original"
    vault.add(LoginDraft("second", "", "dummy-second"))
    path = vault.path
    vault.lock()
    vault.unlock(path, MASTER)
    assert vault.get(item_id).username == "me"


def test_directory_sync_failure_after_replace_requires_reopen(vault, monkeypatch):
    from password_vault import vault as module

    path = vault.path
    original_sync = module._sync_directory

    def fail_for_vault(directory):
        if directory == path.parent:
            raise OSError("simulated durability failure")
        original_sync(directory)

    with monkeypatch.context() as patch:
        patch.setattr(module, "_sync_directory", fail_for_vault)
        with pytest.raises(VaultError, match="durability"):
            vault.add(LoginDraft("installed", "", "dummy"))
    assert vault.path is None
    vault.unlock(path, MASTER)
    assert vault.list_logins()[0].title == "installed"


def test_excessive_kdf_rejected_before_argon2_runs(vault, monkeypatch):

    from pykeepass.kdbx_parsing.kdbx import KDBX

    data = vault.path.read_bytes()
    header = KDBX.header.parse(data)
    header.value.dynamic_header.kdf_parameters.data.dict["M"].value = 2**40
    altered = KDBX.header.build(header) + data[header.length :]
    path = vault.path
    vault.lock()
    path.write_bytes(altered)

    def never_run(*args, **kwargs):
        pytest.fail("Untrusted excessive KDF parameters reached Argon2")

    monkeypatch.setattr("argon2.low_level.hash_secret_raw", never_run)
    with pytest.raises(VaultError, match="limits"):
        vault.unlock(path, MASTER)


def test_create_does_not_overwrite_existing_file(tmp_path):
    path = tmp_path / "existing.kdbx"
    path.write_bytes(b"existing data")
    with pytest.raises(VaultError):
        VaultService().create(path, MASTER)
    assert path.read_bytes() == b"existing data"


def test_failed_temp_validation_preserves_original(vault, monkeypatch):
    original = vault.path.read_bytes()
    monkeypatch.setattr(vault, "_serialize", lambda: b"invalid encrypted candidate")
    with pytest.raises(VaultError):
        vault.add(LoginDraft("not saved", "", "dummy"))
    assert vault.path.read_bytes() == original
    assert vault.list_logins() == []


def test_failed_rollback_validation_locks_service(vault, monkeypatch):
    path = vault.path
    original = path.read_bytes()

    def fail(*args, **kwargs):
        raise VaultError("simulated failure for both candidate and original validation")

    monkeypatch.setattr("password_vault.vault.VaultService._validate_encrypted", fail)
    with pytest.raises(VaultError):
        vault.add(LoginDraft("not saved", "", "dummy"))
    assert path.read_bytes() == original
    assert vault.path is None
    with pytest.raises(VaultError):
        vault.list_logins()
