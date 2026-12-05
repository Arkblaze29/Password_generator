"""Quiet light desktop UI; vault objects and encryption stay in the worker service."""

from pathlib import Path

from PySide6.QtCore import QEvent, QSettings, QSize, Qt, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLayout,
    QLineEdit,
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
    BackupDialog,
    EntryDialog,
    GeneratorDialog,
    MasterPasswordDialog,
    PasswordField,
    VaultSettingsDialog,
    plain_label,
)
from .session import ClipboardGuard, SessionClock, VaultController
from .theme import ACCENT, SUMMARY_ROLE, LoginList, apply_theme, icon


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        apply_theme(self)
        self.setWindowTitle("Password Vault")
        self.setWindowIcon(icon("shield", ACCENT))
        self.resize(1120, 720)
        self.setMinimumSize(900, 680)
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
        self.controller.error.connect(self._show_error)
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
        self.search_shortcut = QShortcut(QKeySequence("Ctrl+K"), self)
        self.search_shortcut.activated.connect(self._focus_search)

    def _button(self, text, action, name=None, variant=None):
        button = QPushButton(text.replace("&", "&&"))
        if variant:
            button.setProperty("variant", variant)
        if name:
            button.setIcon(
                icon(
                    name,
                    "#ffffff"
                    if variant == "primary"
                    else ACCENT
                    if variant == "nav" and text == "All logins"
                    else "#68768e",
                )
            )
            button.setIconSize(QSize(18, 18))
        button.clicked.connect(action)
        return button

    def _build_locked(self):
        self.locked_page = QWidget()
        layout = QVBoxLayout(self.locked_page)
        layout.setContentsMargins(30, 22, 30, 22)
        layout.addStretch()
        card = QFrame()
        card.setObjectName("unlockCard")
        card.setMaximumWidth(560)
        form = QVBoxLayout(card)
        form.setContentsMargins(34, 30, 34, 28)
        form.setSpacing(12)
        logo = plain_label()
        logo.setPixmap(icon("shield", ACCENT).pixmap(32, 32))
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        form.addWidget(logo)
        title = plain_label("Welcome back.", "title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        form.addWidget(title)
        subtitle = plain_label("Your passwords. On your computer.", "muted")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        form.addWidget(subtitle)
        form.addSpacing(12)
        form.addWidget(plain_label("Vault file", "fieldLabel"))
        row = QHBoxLayout()
        row.setSpacing(8)
        self.vault_path = QLineEdit(str(self.settings.value("last_vault", "")))
        self.vault_path.setPlaceholderText("Choose a .kdbx vault")
        self.vault_path.setAccessibleName("Vault file")
        self.browse_button = self._button("Browse…", self._browse)
        row.addWidget(self.vault_path, 1)
        row.addWidget(self.browse_button)
        form.addLayout(row)
        form.addWidget(plain_label("Master password", "fieldLabel"))
        self.unlock_password = PasswordField()
        self.unlock_password.edit.setMaxLength(1024)
        self.unlock_password.edit.setPlaceholderText("Enter your master password")
        self.unlock_password.edit.setAccessibleName("Master password")
        self.unlock_password.edit.returnPressed.connect(self._unlock)
        form.addWidget(self.unlock_password)
        self.unlock_button = self._button("Unlock vault", self._unlock, "lock", "primary")
        self.unlock_button.setDefault(True)
        form.addWidget(self.unlock_button)
        self.locked_status = plain_label("Locked · master password required", "muted")
        self.locked_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        form.addWidget(self.locked_status)
        secondary = QHBoxLayout()
        self.create_button = self._button("Create a new vault", self._create, variant="quiet")
        self.restore_button = self._button("Restore backup…", self._restore, variant="quiet")
        secondary.addWidget(self.create_button)
        secondary.addWidget(self.restore_button)
        form.addLayout(secondary)
        center = QHBoxLayout()
        center.addStretch()
        center.addWidget(card, 1)
        center.addStretch()
        layout.addLayout(center)
        footer = plain_label(
            "Local encrypted storage  ·  No cloud account  ·  No password reset", "caption"
        )
        footer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addSpacing(16)
        layout.addWidget(footer)
        layout.addStretch()
        self.stack.addWidget(self.locked_page)

    def _build_vault(self):
        self.vault_page = QWidget()
        self.vault_page.setObjectName("vaultRoot")
        root = QHBoxLayout(self.vault_page)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(192)
        nav = QVBoxLayout(sidebar)
        nav.setContentsMargins(14, 27, 14, 18)
        nav.setSpacing(5)
        brand = QHBoxLayout()
        brand.setContentsMargins(8, 0, 0, 24)
        logo = plain_label()
        logo.setPixmap(icon("shield", ACCENT).pixmap(30, 30))
        brand.addWidget(logo)
        brand.addWidget(plain_label("Vault", "brand"))
        brand.addStretch()
        nav.addLayout(brand)
        nav.addWidget(plain_label("  WORKSPACE", "eyebrow"))
        nav.addSpacing(5)
        self.all_button = self._button("All logins", self._focus_search, "logins", "nav")
        self.all_button.setCheckable(True)
        self.all_button.setChecked(True)
        self.generator_button = self._button(
            "Generator", lambda: self._generator(), "generator", "nav"
        )
        self.backup_button = self._button("Backup & restore", self._backup_tools, "backup", "nav")
        self.master_button = self._button("Vault settings", self._settings, "settings", "nav")
        for button in [
            self.all_button,
            self.generator_button,
            self.backup_button,
            self.master_button,
        ]:
            nav.addWidget(button)
        nav.addStretch()
        self.vault_name = plain_label("Personal vault", "fieldLabel")
        nav.addWidget(self.vault_name)
        nav.addWidget(plain_label("Stored on this device", "caption"))
        root.addWidget(sidebar)
        main = QWidget()
        main.setObjectName("mainPanel")
        main_layout = QVBoxLayout(main)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        toolbar = QFrame()
        toolbar.setObjectName("toolbar")
        header = QVBoxLayout(toolbar)
        header.setContentsMargins(26, 25, 26, 21)
        header.setSpacing(19)
        heading_row = QHBoxLayout()
        heading_text = QVBoxLayout()
        heading_text.setSpacing(4)
        heading_text.addWidget(plain_label("All logins", "title"))
        heading_text.addWidget(plain_label("A little less to remember.", "muted"))
        heading_row.addLayout(heading_text, 1)
        lock = self._button("Lock vault", self.lock_vault, "lock")
        lock.setToolTip("Lock vault (Ctrl+L)")
        self.add_button = self._button("Add login", lambda: self.open_editor(), "plus", "primary")
        heading_row.addWidget(lock)
        heading_row.addWidget(self.add_button)
        header.addLayout(heading_row)
        self.search = QLineEdit()
        self.search.setObjectName("searchInput")
        self.search.setPlaceholderText("Search your logins")
        self.search.setAccessibleName("Search title, username or website")
        self.search.addAction(icon("search"), QLineEdit.ActionPosition.LeadingPosition)
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._filter_entries)
        self.search.setToolTip("Search title, username or website (Ctrl+K)")
        header.addWidget(self.search)
        main_layout.addWidget(toolbar)
        splitter = QSplitter()
        splitter.setHandleWidth(1)
        splitter.setChildrenCollapsible(False)
        list_panel = QFrame()
        list_panel.setObjectName("listPanel")
        list_panel.setMinimumWidth(250)
        list_panel.setMaximumWidth(380)
        list_layout = QVBoxLayout(list_panel)
        list_layout.setContentsMargins(9, 18, 9, 9)
        list_layout.setSpacing(8)
        list_header = QHBoxLayout()
        list_header.setContentsMargins(10, 0, 10, 0)
        self.login_count = plain_label("0 LOGINS", "eyebrow")
        list_header.addWidget(self.login_count)
        list_header.addStretch()
        list_header.addWidget(plain_label("A–Z", "caption"))
        list_layout.addLayout(list_header)
        self.entries = LoginList()
        self.entries.setAccessibleName("Saved logins")
        self.entries.currentItemChanged.connect(self._selection_changed)
        list_layout.addWidget(self.entries, 1)
        splitter.addWidget(list_panel)
        self.detail_stack = QStackedWidget()
        self.detail_stack.setMinimumWidth(300)
        empty = QWidget()
        empty_layout = QVBoxLayout(empty)
        empty_layout.setContentsMargins(35, 30, 35, 30)
        empty_layout.addStretch()
        empty_icon = plain_label()
        empty_icon.setPixmap(icon("shield", ACCENT).pixmap(42, 42))
        empty_layout.addWidget(empty_icon)
        self.empty_heading = plain_label("Your vault, ready for you.", "detailTitle")
        self.empty_hint = plain_label("Add your first login to get started.", "muted")
        empty_layout.addWidget(self.empty_heading)
        empty_layout.addWidget(self.empty_hint)
        empty_layout.addStretch()
        self.detail_stack.addWidget(empty)
        details = QWidget()
        details_layout = QVBoxLayout(details)
        details_layout.setContentsMargins(26, 28, 26, 21)
        details_layout.setSpacing(8)
        detail_top = QHBoxLayout()
        detail_top.setSpacing(12)
        self.detail_avatar = plain_label("", "avatar")
        self.detail_avatar.setFixedSize(45, 45)
        self.detail_avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        detail_top.addWidget(self.detail_avatar)
        detail_titles = QVBoxLayout()
        detail_titles.setSpacing(3)
        self.detail_heading = plain_label("Select a login", "detailTitle")
        detail_titles.addWidget(self.detail_heading)
        detail_titles.addWidget(plain_label("Login details", "muted"))
        detail_top.addLayout(detail_titles, 1)
        details_layout.addLayout(detail_top)
        details_layout.addSpacing(13)
        self.username = QLineEdit()
        self.username.setReadOnly(True)
        self.username.setAccessibleName("Username")
        self.website = QLineEdit()
        self.website.setObjectName("websiteValue")
        self.website.setReadOnly(True)
        self.website.setAccessibleName("Website")
        self.password_field = PasswordField(read_only=True)
        self.password = self.password_field.edit
        self.password.setAccessibleName("Saved password")
        self.copy_username = self._button(
            "", lambda: self._copy(self.username.text()), "copy", "icon"
        )
        self.copy_password = self._button(
            "", lambda: self._copy(self.password.text()), "copy", "icon"
        )
        for button, label in [
            (self.copy_username, "Copy username"),
            (self.copy_password, "Copy password"),
        ]:
            button.setFixedSize(34, 34)
            button.setAccessibleName(label)
            button.setToolTip(label + " (clears after 20 seconds)")
        for label, value, copy in [
            ("Username", self.username, self.copy_username),
            ("Password", self.password_field, self.copy_password),
            ("Website", self.website, None),
        ]:
            edit = value.edit if isinstance(value, PasswordField) else value
            edit.setProperty("embedded", True)
            details_layout.addWidget(plain_label(label, "fieldLabel"))
            field = QFrame()
            field.setObjectName("fieldCard")
            field_layout = QHBoxLayout(field)
            field_layout.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)
            field_layout.setContentsMargins(9, 7, 9, 7)
            field_layout.setSpacing(5)
            field_layout.addWidget(value, 1)
            if copy:
                field_layout.addWidget(copy, 0, Qt.AlignmentFlag.AlignTop)
            details_layout.addWidget(field)
        self.reuse_message = plain_label("", "error")
        details_layout.addWidget(self.reuse_message)
        edit_row = QHBoxLayout()
        self.edit_button = self._button("Edit login", self._edit, "edit")
        self.delete_button = self._button("Delete login", self._delete, variant="danger")
        edit_row.addWidget(self.edit_button)
        edit_row.addStretch()
        edit_row.addWidget(self.delete_button)
        details_layout.addLayout(edit_row)
        details_layout.addStretch()
        details_layout.addWidget(
            plain_label(
                "Copies clear after 20 seconds or when you lock.\n"
                "Clipboard history may retain copies.",
                "caption",
            )
        )
        self.detail_stack.addWidget(details)
        splitter.addWidget(self.detail_stack)
        splitter.setSizes([290, 630])
        main_layout.addWidget(splitter, 1)
        footer = QFrame()
        footer.setObjectName("statusBar")
        footer_layout = QHBoxLayout(footer)
        footer_layout.setContentsMargins(19, 10, 19, 10)
        self.status = plain_label("Local encrypted vault", "success")
        footer_layout.addWidget(self.status, 1)
        lock_hint = plain_label("5 min auto-lock · Ctrl+L to lock", "caption")
        lock_hint.setWordWrap(False)
        footer_layout.addWidget(lock_hint)
        main_layout.addWidget(footer)
        root.addWidget(main, 1)
        self.stack.addWidget(self.vault_page)
        self._summaries = []
        self._clear_details()

    def _focus_search(self):
        if self._can_use():
            self.all_button.setChecked(True)
            self.search.setFocus()

    def _backup_tools(self):
        if not self._can_use():
            return
        dialog = BackupDialog(self)

        def backup():
            dialog.accept()
            self._backup()

        def restore():
            dialog.reject()
            self.lock_vault("Vault locked. Choose Restore backup to continue.")

        dialog.backup_requested.connect(backup)
        dialog.restore_requested.connect(restore)
        self._track_dialog(dialog)

    def _settings(self):
        if not self._can_use():
            return
        dialog = VaultSettingsDialog(self)

        def change():
            dialog.accept()
            self._change_master()

        dialog.change_requested.connect(change)
        self._track_dialog(dialog)

    def _set_status(self, message):
        label = self.status if self.controller.is_unlocked else self.locked_status
        label.setText(message)
        label.setProperty("role", "muted")
        label.style().unpolish(label)
        label.style().polish(label)

    def _show_error(self, message):
        self._set_status(message)
        label = self.status if self.controller.is_unlocked else self.locked_status
        label.setProperty("role", "error")
        label.style().unpolish(label)
        label.style().polish(label)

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
            name = Path(self.vault_path.text()).stem or "Personal vault"
            self.vault_name.setText(
                self.vault_name.fontMetrics().elidedText(name, Qt.TextElideMode.ElideMiddle, 160)
            )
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
            self.vault_name.setText("Personal vault")
            self.stack.setCurrentWidget(self.locked_page)
        self._busy_changed(self.controller.busy)

    def lock_vault(self, reason="Locked · master password required"):
        if not isinstance(reason, str):
            reason = "Locked · master password required"
        self.controller.lock()
        self._set_status(reason)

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
            self.all_button,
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
        self.detail_avatar.clear()
        self.detail_stack.setCurrentIndex(0)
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
                item.setData(SUMMARY_ROLE, entry)
                self.entries.addItem(item)
                if entry.id == selected:
                    self.entries.setCurrentItem(item)
        self.entries.blockSignals(False)
        count = self.entries.count()
        self.login_count.setText(f"{count} LOGIN" + ("S" if count != 1 else ""))
        self.entries.empty_text = (
            "No matching logins.\nTry a different search."
            if term
            else "No logins yet.\nAdd your first login to get started."
        )
        self.entries.viewport().update()
        self.empty_heading.setText(
            "Select a login" if self._summaries else "Your vault, ready for you."
        )
        self.empty_hint.setText(
            "Choose a login to view its details."
            if self._summaries
            else "Add your first login to get started."
        )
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
                self.detail_avatar.setText(value.title[:1].upper())
                self.detail_stack.setCurrentIndex(1)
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
