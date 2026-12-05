"""Local desktop UI; vault objects and encryption stay in the worker service."""

from PySide6.QtCore import QEvent, QSettings, Qt, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QInputDialog,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSplitter,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .dialogs import (
    EntryDialog,
    GeneratorDialog,
    MasterPasswordDialog,
    PasswordField,
    plain_label,
)
from .session import ClipboardGuard, SessionClock, VaultController


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Password Vault")
        self.resize(1000, 660)
        self.setMinimumSize(760, 520)
        self.controller = VaultController(parent=self)
        self.clipboard = ClipboardGuard(QApplication.clipboard(), parent=self)
        self.clock = SessionClock()
        self.settings = QSettings("PersonalPasswordVault", "PasswordVault")
        self._dialogs = []
        self._selected_id = self._requested_id = None
        self._closing = False
        self.stack = QStackedWidget()
        self.setCentralWidget(self.stack)
        self._build_locked()
        self._build_vault()
        self.stack.setCurrentWidget(self.locked_page)
        self.controller.result.connect(self._result)
        self.controller.error.connect(self._set_status)
        self.controller.state_changed.connect(self._state_changed)
        self.controller.busy_changed.connect(self._busy_changed)
        self.timer = QTimer(self)
        self.timer.setInterval(500)
        self.timer.timeout.connect(self._check_timeout)
        self.timer.start()
        QApplication.instance().installEventFilter(self)
        self.lock_shortcut = QShortcut(QKeySequence("Ctrl+L"), self)
        self.lock_shortcut.setContext(Qt.ShortcutContext.ApplicationShortcut)
        self.lock_shortcut.activated.connect(self.lock_vault)

    def _build_locked(self):
        self.locked_page = QWidget()
        layout = QVBoxLayout(self.locked_page)
        layout.setContentsMargins(80, 40, 80, 40)
        layout.addStretch()
        title = plain_label("Your passwords. On your computer.")
        title.setStyleSheet("font-size: 26px; font-weight: 600;")
        layout.addWidget(title)
        layout.addWidget(
            plain_label("Open your encrypted local vault, or create one to get started.")
        )
        layout.addSpacing(20)
        form = QFormLayout()
        row = QHBoxLayout()
        self.vault_path = QLineEdit(str(self.settings.value("last_vault", "")))
        self.vault_path.setPlaceholderText("Choose a .kdbx vault")
        self.browse_button = QPushButton("Browse…")
        self.browse_button.clicked.connect(self._browse)
        row.addWidget(self.vault_path, 1)
        row.addWidget(self.browse_button)
        form.addRow("Vault file", row)
        self.unlock_password = PasswordField()
        self.unlock_password.edit.setMaxLength(1024)
        self.unlock_password.edit.returnPressed.connect(self._unlock)
        form.addRow("Master password", self.unlock_password)
        layout.addLayout(form)
        actions = QHBoxLayout()
        self.unlock_button = QPushButton("Unlock vault")
        self.unlock_button.setDefault(True)
        self.unlock_button.clicked.connect(self._unlock)
        self.create_button = QPushButton("Create vault…")
        self.create_button.clicked.connect(self._create)
        self.restore_button = QPushButton("Restore backup…")
        self.restore_button.clicked.connect(self._restore)
        for button in [self.unlock_button, self.create_button, self.restore_button]:
            actions.addWidget(button)
        layout.addLayout(actions)
        self.locked_status = plain_label("Locked · master password required")
        layout.addWidget(self.locked_status)
        layout.addSpacing(16)
        layout.addWidget(
            plain_label(
                "Local storage • No cloud account • No password reset\n"
                "Keep an encrypted backup on another device."
            )
        )
        layout.addStretch()
        self.stack.addWidget(self.locked_page)

    def _build_vault(self):
        self.vault_page = QWidget()
        layout = QVBoxLayout(self.vault_page)
        layout.setContentsMargins(24, 20, 24, 20)
        top = QHBoxLayout()
        title = plain_label("Password Vault")
        title.setStyleSheet("font-size: 24px; font-weight: 600;")
        top.addWidget(title)
        top.addStretch()
        lock = QPushButton("Lock  ·  Ctrl+L")
        lock.clicked.connect(self.lock_vault)
        top.addWidget(lock)
        layout.addLayout(top)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search title, username or website")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._filter_entries)
        layout.addWidget(self.search)
        splitter = QSplitter()
        self.entries = QListWidget()
        self.entries.currentItemChanged.connect(self._selection_changed)
        splitter.addWidget(self.entries)
        details = QWidget()
        details_layout = QVBoxLayout(details)
        self.detail_heading = plain_label("Select a login")
        self.detail_heading.setStyleSheet("font-size: 20px; font-weight: 600;")
        details_layout.addWidget(self.detail_heading)
        form = QFormLayout()
        self.username = QLineEdit()
        self.username.setReadOnly(True)
        self.website = QLineEdit()
        self.website.setReadOnly(True)
        self.password_field = PasswordField(read_only=True)
        self.password = self.password_field.edit
        form.addRow("Username", self.username)
        form.addRow("Password", self.password_field)
        form.addRow("Website", self.website)
        details_layout.addLayout(form)
        self.reuse_message = plain_label()
        details_layout.addWidget(self.reuse_message)
        row = QHBoxLayout()
        self.copy_username = QPushButton("Copy username")
        self.copy_username.clicked.connect(lambda: self._copy(self.username.text()))
        self.copy_password = QPushButton("Copy password")
        self.copy_password.clicked.connect(lambda: self._copy(self.password.text()))
        row.addWidget(self.copy_username)
        row.addWidget(self.copy_password)
        details_layout.addLayout(row)
        edit_row = QHBoxLayout()
        self.edit_button = QPushButton("Edit…")
        self.edit_button.clicked.connect(self._edit)
        self.delete_button = QPushButton("Delete…")
        self.delete_button.clicked.connect(self._delete)
        edit_row.addWidget(self.edit_button)
        edit_row.addWidget(self.delete_button)
        details_layout.addLayout(edit_row)
        details_layout.addStretch()
        details_layout.addWidget(
            plain_label(
                "Copies expire after 20 seconds. Clipboard history may retain them.\n"
                "Locks on minimize or after 5 minutes without interaction."
            )
        )
        splitter.addWidget(details)
        splitter.setSizes([340, 600])
        layout.addWidget(splitter, 1)
        actions = QHBoxLayout()
        self.add_button = QPushButton("Add login…")
        self.add_button.clicked.connect(lambda: self.open_editor())
        self.generator_button = QPushButton("Generate password…")
        self.generator_button.clicked.connect(lambda: self._generator())
        self.backup_button = QPushButton("Back up…")
        self.backup_button.clicked.connect(self._backup)
        self.master_button = QPushButton("Change master password…")
        self.master_button.clicked.connect(self._change_master)
        for button in [
            self.add_button,
            self.generator_button,
            self.backup_button,
            self.master_button,
        ]:
            actions.addWidget(button)
        layout.addLayout(actions)
        self.status = plain_label()
        layout.addWidget(self.status)
        self.stack.addWidget(self.vault_page)
        self._summaries = []
        self._clear_details()

    def _set_status(self, message):
        (self.status if self.controller.is_unlocked else self.locked_status).setText(message)

    def _browse(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open vault", "", "Encrypted vault (*.kdbx)")
        if path:
            self.vault_path.setText(path)

    def _remember_path(self, path):
        self.vault_path.setText(str(path))
        self.settings.setValue("last_vault", str(path))

    def _unlock(self):
        if self.controller.busy:
            return
        path = self.vault_path.text().strip()
        if not path:
            self._set_status("Choose a vault file first.")
            return
        password = self.unlock_password.edit.text()
        self.unlock_password.clear()
        self.controller.request("unlock", path, password)

    def _track_dialog(self, dialog):
        self._dialogs.append(dialog)

        def finished():
            if dialog in self._dialogs:
                self._dialogs.remove(dialog)
            dialog.deleteLater()

        dialog.finished.connect(finished)
        dialog.setWindowModality(Qt.WindowModality.ApplicationModal)
        dialog.open()
        return dialog

    def _create(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Create vault", "My passwords.kdbx", "Encrypted vault (*.kdbx)"
        )
        if path:
            dialog = MasterPasswordDialog(self)

            def submit(_current, password):
                self._remember_path(path)
                self.controller.request("create", path, password)

            dialog.submitted.connect(submit)
            self._track_dialog(dialog)

    def _restore(self):
        source, _ = QFileDialog.getOpenFileName(
            self, "Select encrypted backup", "", "Encrypted vault (*.kdbx)"
        )
        if not source:
            return
        destination, _ = QFileDialog.getSaveFileName(
            self, "Restore to a NEW file", "Restored passwords.kdbx", "Encrypted vault (*.kdbx)"
        )
        if not destination:
            return
        password, ok = QInputDialog.getText(
            self,
            "Unlock backup",
            "Master password used for this backup:",
            QLineEdit.EchoMode.Password,
        )
        if ok:
            self._remember_path(destination)
            self.controller.request("restore", source, destination, password)

    def _backup(self):
        if not self._can_use():
            return
        destination, _ = QFileDialog.getSaveFileName(
            self,
            "Save encrypted backup to a NEW file",
            "Passwords backup.kdbx",
            "Encrypted vault (*.kdbx)",
        )
        if destination and self._can_use():
            self.controller.request("backup", destination)

    def _change_master(self):
        if self._can_use():
            dialog = MasterPasswordDialog(self, change=True)
            dialog.submitted.connect(
                lambda old, new: (
                    self.controller.request("change_master_password", old, new)
                    if self._can_use()
                    else None
                )
            )
            self._track_dialog(dialog)

    def open_editor(self, details=None):
        if not self._can_use():
            return None
        dialog = EntryDialog(self, details)
        item_id = details.id if details else None

        def save(draft):
            if self._can_use():
                if item_id:
                    self.controller.request("update", item_id, draft)
                else:
                    self.controller.request("add", draft)

        dialog.save_requested.connect(save)
        dialog.generator_requested.connect(self._generator)
        return self._track_dialog(dialog)

    def _generator(self, editor=None):
        if self._can_use():
            dialog = GeneratorDialog(editor or self, allow_use=editor is not None)
            dialog.copy_requested.connect(self._copy)
            if editor is not None:
                dialog.password_chosen.connect(
                    lambda password: (
                        editor.fields["password"].setText(password) if self._can_use() else None
                    )
                )
            self._track_dialog(dialog)

    def _edit(self):
        if self._can_use() and self._selected_id:
            self._requested_id = self._selected_id
            self._edit_requested = True
            self.controller.request("get", self._selected_id)

    def _delete(self):
        if not self._can_use() or not self._selected_id:
            return
        item_id = self._selected_id
        answer = QMessageBox.question(
            self,
            "Delete login?",
            "Delete this login? Encrypted backups may still contain it.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes and self._can_use():
            self.controller.request("delete", item_id)

    def _copy(self, text):
        if self._can_use() and text:
            self.clipboard.copy(text)
            self._set_status("Copied · cleared in 20 seconds or when you lock")

    def _can_use(self):
        self._check_timeout()
        return self.controller.is_unlocked and not self.controller.busy

    def _check_timeout(self):
        if self.controller.is_unlocked and self.clock.expired():
            self.lock_vault("Locked after inactivity. Unsaved edits were discarded.")

    def eventFilter(self, watched, event):
        if self.controller.is_unlocked:
            if event.type() in {
                QEvent.Type.KeyPress,
                QEvent.Type.MouseButtonPress,
                QEvent.Type.Wheel,
                QEvent.Type.TouchBegin,
            }:
                if not self.clock.touch():
                    self.lock_vault("Locked after inactivity. Unsaved edits were discarded.")
                    return True
            elif event.type() in {QEvent.Type.ApplicationActivate, QEvent.Type.WindowActivate}:
                self._check_timeout()
        return super().eventFilter(watched, event)

    def changeEvent(self, event):
        if event.type() == QEvent.Type.WindowStateChange and self.isMinimized():
            self.lock_vault("Locked on minimize. Unsaved edits were discarded.")
        super().changeEvent(event)

    def _state_changed(self, unlocked):
        if unlocked:
            self.clock.reset()
            self.stack.setCurrentWidget(self.vault_page)
            self.search.setFocus()
            self._remember_path(self.vault_path.text())
        else:
            self.clipboard.clear()
            for dialog in reversed(self._dialogs.copy()):
                dialog.reject()
            self.unlock_password.clear()
            self._summaries = []
            self.search.clear()
            self.entries.clear()
            self._clear_details()
            self.status.clear()
            self.stack.setCurrentWidget(self.locked_page)
        self._busy_changed(self.controller.busy)

    def lock_vault(self, reason="Locked · master password required"):
        if not isinstance(reason, str):
            reason = "Locked · master password required"
        self.controller.lock()
        self.locked_status.setText(reason)

    def _busy_changed(self, busy):
        for widget in [
            self.unlock_button,
            self.create_button,
            self.restore_button,
            self.browse_button,
            self.vault_path,
            self.unlock_password,
        ]:
            widget.setEnabled(not busy)
        for widget in [
            self.add_button,
            self.generator_button,
            self.backup_button,
            self.master_button,
        ]:
            widget.setEnabled(self.controller.is_unlocked and not busy)
        self.entries.setEnabled(not busy)
        self._update_detail_buttons(busy)
        if busy:
            self._set_status("Working… A save already in progress will finish if you lock.")

    def _update_detail_buttons(self, busy=False):
        enabled = self.controller.is_unlocked and not busy and self._selected_id is not None
        for button in [
            self.copy_username,
            self.copy_password,
            self.edit_button,
            self.delete_button,
        ]:
            button.setEnabled(enabled)

    def _clear_details(self):
        self._selected_id = self._requested_id = None
        self._edit_requested = False
        self.detail_heading.setText("Select a login")
        self.username.clear()
        self.password_field.clear()
        self.website.clear()
        self.reuse_message.clear()
        self._update_detail_buttons(self.controller.busy)

    def _filter_entries(self):
        selected = self._selected_id
        self.entries.blockSignals(True)
        self.entries.clear()
        term = self.search.text().casefold()
        for entry in self._summaries:
            if any(term in value.casefold() for value in [entry.title, entry.username, entry.url]):
                label = f"{entry.title}\n{entry.username}" if entry.username else entry.title
                if entry.reused:
                    label += "  ·  reused password"
                item = QListWidgetItem(label)
                item.setData(Qt.ItemDataRole.UserRole, entry.id)
                self.entries.addItem(item)
                if entry.id == selected:
                    self.entries.setCurrentItem(item)
        self.entries.blockSignals(False)
        if self.entries.currentItem() is None:
            self._clear_details()

    def _selection_changed(self, item, previous):
        self._clear_details()
        if item is not None and self._can_use():
            self._requested_id = item.data(Qt.ItemDataRole.UserRole)
            self.controller.request("get", self._requested_id)

    def _result(self, operation, value):
        self._check_timeout()
        if operation != "restore" and not self.controller.is_unlocked:
            return
        if operation in {"create", "unlock", "add", "update", "delete"}:
            self._clear_details()
            self.controller.request("list_logins")
        elif operation == "list_logins":
            self._summaries = value
            self._filter_entries()
            self._set_status(f"{len(value)} logins · local encrypted vault")
        elif operation == "get" and value.id == self._requested_id:
            if self._edit_requested:
                self._edit_requested = False
                self.open_editor(value)
            else:
                self._selected_id = value.id
                self.detail_heading.setText(value.title)
                self.username.setText(value.username)
                self.password.setText(value.password)
                self.website.setText(value.url)
                reused = any(e.id == value.id and e.reused for e in self._summaries)
                self.reuse_message.setText(
                    "This password is reused by another login. Generate a unique one."
                    if reused
                    else ""
                )
                self._update_detail_buttons()
                self._set_status("Passwords stay hidden until you reveal or copy them.")
        elif operation == "backup":
            self._set_status("Encrypted backup saved. Keep a copy on another device.")
        elif operation == "restore":
            self._set_status("Backup restored to a new file. Enter its master password to unlock.")
        elif operation == "change_master_password":
            self.lock_vault("Master password changed. Unlock with the new password.")

    def closeEvent(self, event):
        if not self._closing:
            self._closing = True
            self.timer.stop()
            QApplication.instance().removeEventFilter(self)
            self._state_changed(False)
            self.controller.shutdown()
        event.accept()
