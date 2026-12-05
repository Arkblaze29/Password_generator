"""Offline packaged-app smoke check. Only temporary dummy vaults are used."""

import tempfile
import time
from pathlib import Path

from PySide6.QtCore import QSettings
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from .ui import MainWindow
from .vault import LoginDraft


def run_self_test() -> int:
    app = QApplication(["PasswordVault", "--self-test"])
    app.setQuitOnLastWindowClosed(False)
    previous = QSettings.defaultFormat()
    window = None
    errors = []
    with tempfile.TemporaryDirectory(prefix="password-vault-self-test-") as directory:
        root = Path(directory)
        QSettings.setDefaultFormat(QSettings.Format.IniFormat)
        QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, directory)
        try:
            window = MainWindow()
            window.controller.error.connect(errors.append)

            def perform(operation, *args):
                if not window.controller.request(operation, *args):
                    raise RuntimeError("Could not start operation")
                wait()

            def wait():
                deadline = time.monotonic() + 30
                while window.controller.busy:
                    if time.monotonic() > deadline:
                        raise RuntimeError("Operation timed out")
                    QTest.qWait(10)
                if errors:
                    raise RuntimeError("Vault operation failed")

            path = root / "dummy.kdbx"
            password = "self test dummy master password"
            perform("create", path, password)
            perform("add", LoginDraft("Dummy login", "dummy-user", "dummy-password"))
            if window.entries.count() != 1:
                raise RuntimeError("Login was not listed")
            window.entries.setCurrentRow(0)
            wait()
            if window.password.text() != "dummy-password":
                raise RuntimeError("Login was not loaded")
            window._copy(window.password.text())
            if app.clipboard().text() != "dummy-password":
                raise RuntimeError("Clipboard copy failed")
            backup = root / "backup.kdbx"
            perform("backup", backup)
            window.lock_vault()
            wait()
            if window.password.text() or app.clipboard().text():
                raise RuntimeError("Lock did not clear UI/clipboard")
            perform("unlock", path, password)
            window.lock_vault()
            wait()
            restored = root / "restored.kdbx"
            perform("restore", backup, restored, password)
            perform("unlock", restored, password)
            if window.entries.count() != 1:
                raise RuntimeError("Restore lost login")
            return 0
        except Exception:
            return 1
        finally:
            if window is not None:
                window.close()
                app.processEvents()
            QSettings.setDefaultFormat(previous)
