import threading

from PySide6.QtCore import QMimeData

from password_vault.session import ClipboardGuard, SessionClock, VaultController
from password_vault.vault import VaultService


def test_session_expiry_checked_before_activity_extends_session():
    now = [1000.0]
    clock = SessionClock(timeout=300, wall=lambda: now[0], monotonic=lambda: now[0])
    clock.touch()
    now[0] = 1301.0
    assert clock.expired()


def test_suspend_and_backwards_clock_fail_closed():
    wall = [1000]
    mono = [1000]
    clock = SessionClock(wall=lambda: wall[0], monotonic=lambda: mono[0])
    wall[0] = 1400
    assert clock.expired()
    clock.reset()
    wall[0] = 1399
    assert clock.expired()
    assert not clock.touch()
    assert clock.expired()


def test_clipboard_clears_owned_content_but_preserves_new_content(qapp, qtbot):
    guard = ClipboardGuard(qapp.clipboard(), timeout_ms=30)
    guard.copy("dummy-password")
    assert qapp.clipboard().text() == "dummy-password"
    qtbot.waitUntil(lambda: qapp.clipboard().text() == "", timeout=1000)
    guard.copy("dummy-password")
    qapp.clipboard().setText("new unrelated clipboard")
    guard.clear()
    assert qapp.clipboard().text() == "new unrelated clipboard"
    qapp.clipboard().clear()


def test_clipboard_does_not_clear_external_copy_of_same_text(qapp):
    guard = ClipboardGuard(qapp.clipboard())
    guard.copy("same dummy text")
    data = QMimeData()
    data.setText("same dummy text")
    qapp.clipboard().setMimeData(data)
    guard.clear()
    assert qapp.clipboard().text() == "same dummy text"
    qapp.clipboard().clear()


def test_controller_lock_invalidates_pending_unlock_result(qapp, qtbot, tmp_path, monkeypatch):
    service = VaultService()
    original = service.create
    started, release = threading.Event(), threading.Event()

    def delayed(*args):
        started.set()
        assert release.wait(5)
        original(*args)

    monkeypatch.setattr(service, "create", delayed)
    controller = VaultController(service)
    seen = []
    controller.result.connect(lambda op, value: seen.append(op))
    controller.request("create", tmp_path / "late.kdbx", "dummy master password")
    qtbot.waitUntil(started.is_set)
    controller.lock()
    assert not controller.is_unlocked
    release.set()
    qtbot.waitUntil(lambda: not controller.busy, timeout=10000)
    assert not controller.is_unlocked
    assert "create" not in seen
    assert service.path is None
    controller.shutdown()


def test_controller_save_finishes_without_reopening_locked_ui(qapp, qtbot, tmp_path):
    from password_vault.vault import LoginDraft

    controller = VaultController()
    path = tmp_path / "active.kdbx"
    controller.request("create", path, "dummy master password")
    qtbot.waitUntil(lambda: controller.is_unlocked and not controller.busy, timeout=10000)
    controller.request("add", LoginDraft("Saved", "me", "dummy"))
    controller.lock()
    qtbot.waitUntil(lambda: not controller.busy, timeout=10000)
    assert not controller.is_unlocked
    check = VaultService()
    check.unlock(path, "dummy master password")
    assert check.list_logins()[0].title == "Saved"
    check.lock()
    controller.shutdown()


def test_unexpected_worker_errors_do_not_expose_exception_contents(qapp, qtbot, monkeypatch):
    service = VaultService()

    def fail(*args):
        raise RuntimeError("VERY SENSITIVE DUMMY SECRET")

    monkeypatch.setattr(service, "unlock", fail)
    controller = VaultController(service)
    errors = []
    controller.error.connect(errors.append)
    controller.request("unlock", "missing.kdbx", "dummy")
    qtbot.waitUntil(lambda: bool(errors))
    assert "VERY SENSITIVE" not in errors[0]
    controller.shutdown()
