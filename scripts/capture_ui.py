"""Render screenshots of temporary dummy data for visual review, without real credentials."""

import os
import sys
import tempfile
import time
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PySide6.QtCore import QSettings  # noqa: E402
from PySide6.QtGui import QFont, QFontDatabase  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from password_vault.dialogs import MasterPasswordDialog  # noqa: E402
from password_vault.ui import MainWindow  # noqa: E402
from password_vault.vault import LoginDraft  # noqa: E402


def main():
    app = QApplication(["UI review"])
    # Windows' offscreen plugin has no system font enumeration. Load an existing
    # local font for capture only; the normal Windows platform uses native fonts.
    font_path = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "segoeui.ttf"
    if not QFontDatabase.families() and font_path.is_file():
        font_id = QFontDatabase.addApplicationFont(str(font_path))
        families = QFontDatabase.applicationFontFamilies(font_id)
        if families:
            app.setFont(QFont(families[0], 10))
    output = Path(__file__).resolve().parents[1] / "build" / "screenshots"
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as directory:
        QSettings.setDefaultFormat(QSettings.Format.IniFormat)
        QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, directory)
        window = MainWindow()
        window.show()
        app.processEvents()
        window.grab().save(str(output / "locked.png"))

        def wait():
            deadline = time.monotonic() + 15
            while window.controller.busy:
                if time.monotonic() > deadline:
                    raise RuntimeError("UI capture timed out")
                QTest.qWait(10)

        window.controller.request("create", Path(directory) / "dummy.kdbx", "dummy master password")
        wait()
        app.processEvents()
        window.grab().save(str(output / "empty-vault.png"))
        for title, user in [
            ("Personal email", "alex@example.test"),
            ("Code hosting", "alex-dev"),
            ("Online shopping", "alex"),
        ]:
            window.controller.request("add", LoginDraft(title, user, title + " dummy password"))
            wait()
        window.entries.setCurrentRow(0)
        wait()
        app.processEvents()
        window.grab().save(str(output / "vault.png"))
        window.resize(900, 680)
        app.processEvents()
        window.grab().save(str(output / "vault-minimum.png"))
        window.resize(1120, 720)
        dialog = window.open_editor()
        app.processEvents()
        dialog.grab().save(str(output / "editor.png"))
        dialog.reject()
        for name, open_dialog in [
            ("generator", window._generator),
            ("backup", window._backup_tools),
            ("settings", window._settings),
        ]:
            open_dialog()
            app.processEvents()
            dialog = window._dialogs[-1]
            dialog.grab().save(str(output / f"{name}.png"))
            dialog.reject()
        dialog = window._track_dialog(MasterPasswordDialog(window))
        app.processEvents()
        dialog.grab().save(str(output / "master.png"))
        dialog.reject()
        window.lock_vault()
        wait()
        window.close()


if __name__ == "__main__":
    main()
