"""Application entry point, also used by the packaged executable."""

import os
import sys

from PySide6.QtWidgets import QApplication

from .ui import MainWindow


def main():
    if sys.argv[1:] == ["--self-test"]:
        # Isolate test clipboard/preferences and avoid creating visible windows.
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        from .self_test import run_self_test

        return run_self_test()
    app = QApplication(sys.argv)
    app.setApplicationName("Password Vault")
    app.setOrganizationName("PersonalPasswordVault")
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
