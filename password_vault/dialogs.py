"""Native dialogs. Reveal labels cannot be selected or copied to primary selection."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLayout,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .generator import GeneratorOptions, generate_password, password_feedback
from .theme import ACCENT, apply_theme, icon
from .vault import LoginDraft, VaultError


def plain_label(text="", role=None):
    label = QLabel(text)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    label.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
    if role:
        label.setProperty("role", role)
    if role in {"title", "detailTitle", "brand"}:
        label.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
    return label


def dialog_header(layout, title, subtitle):
    layout.setContentsMargins(28, 25, 28, 25)
    layout.setSpacing(14)
    layout.addWidget(plain_label(title, "detailTitle"))
    layout.addWidget(plain_label(subtitle, "muted"))


def form_layout():
    form = QFormLayout()
    form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
    form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
    form.setVerticalSpacing(9)
    return form


class PasswordField(QWidget):
    def __init__(self, parent=None, read_only=False):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)
        row = QHBoxLayout()
        row.setSpacing(6)
        self.edit = QLineEdit()
        self.edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.edit.setReadOnly(read_only)
        self.edit.setMaxLength(10000)
        self.edit.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        self.edit.setInputMethodHints(
            Qt.InputMethodHint.ImhHiddenText
            | Qt.InputMethodHint.ImhNoPredictiveText
            | Qt.InputMethodHint.ImhNoAutoUppercase
        )
        self.reveal = QToolButton()
        self.reveal.setCheckable(True)
        self.reveal.setProperty("variant", "icon")
        self.reveal.setFixedSize(34, 34)
        self.reveal.setIcon(icon("eye"))
        self.reveal.setToolTip("Show password")
        self.reveal.setAccessibleName("Show password in a non-selectable label")
        row.addWidget(self.edit, 1)
        row.addWidget(self.reveal)
        self.visible_text = plain_label("", "muted")
        # Unbroken secrets must wrap within the field instead of contributing
        # their full string width to the enclosing form's minimum size.
        self.visible_text.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.visible_text.hide()
        layout.addLayout(row)
        layout.addWidget(self.visible_text)
        self.reveal.toggled.connect(self._update)
        self.edit.textChanged.connect(self._update)
        self.setFocusProxy(self.edit)

    def _update(self):
        show = self.reveal.isChecked()
        self.visible_text.setText(self.edit.text() if show else "")
        self.visible_text.setVisible(show)
        self.reveal.setToolTip("Hide password" if show else "Show password")
        self.reveal.setAccessibleName(
            "Hide password" if show else "Show password in a non-selectable label"
        )

    def clear(self):
        self.reveal.setChecked(False)
        self.edit.clear()
        self.visible_text.clear()


class SecretDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        apply_theme(self)
        self.setWindowIcon(icon("shield", ACCENT))

    def scrub(self):
        for field in self.findChildren(PasswordField):
            field.clear()
        for edit in self.findChildren(QLineEdit):
            edit.clear()

    def done(self, result):
        super().done(result)
        self.scrub()


class GeneratorDialog(SecretDialog):
    password_chosen = Signal(str)
    copy_requested = Signal(str)

    def __init__(self, parent=None, allow_use=False):
        super().__init__(parent)
        self.setWindowTitle("Generate a password")
        self.setMinimumWidth(490)
        layout = QVBoxLayout(self)
        dialog_header(layout, "Password generator", "A fresh password for each login.")
        form = form_layout()
        self.length = QSpinBox()
        self.length.setRange(12, 128)
        self.length.setValue(20)
        self.length.setMaximumWidth(90)
        self.length_slider = QSlider(Qt.Orientation.Horizontal)
        self.length_slider.setRange(12, 128)
        self.length_slider.setValue(20)
        self.length_slider.setAccessibleName("Generated password length")
        self.length.setAccessibleName("Password length in characters")
        self.length_slider.valueChanged.connect(self.length.setValue)
        self.length.valueChanged.connect(self.length_slider.setValue)
        length_row = QHBoxLayout()
        length_row.addWidget(self.length_slider, 1)
        length_row.addWidget(self.length)
        form.addRow("Length", length_row)
        self.categories = []
        for name in ["Lowercase (a–z)", "Uppercase (A–Z)", "Digits (0–9)", "Symbols"]:
            check = QCheckBox(name)
            check.setChecked(True)
            self.categories.append(check)
            form.addRow(check)
        self.output = PasswordField(read_only=True)
        form.addRow("Password", self.output)
        layout.addLayout(form)
        self.feedback = plain_label("", "muted")
        layout.addWidget(self.feedback)
        controls = QHBoxLayout()
        regenerate = QPushButton("Generate")
        regenerate.setIcon(icon("generator"))
        regenerate.clicked.connect(self.generate)
        copy = QPushButton("Copy for 20 seconds")
        copy.setIcon(icon("copy"))
        copy.clicked.connect(lambda: self.copy_requested.emit(self.output.edit.text()))
        controls.addWidget(regenerate)
        controls.addWidget(copy)
        if allow_use:
            use = QPushButton("Use password")
            use.setProperty("variant", "primary")
            use.clicked.connect(self.use)
            controls.addWidget(use)
        layout.addLayout(controls)
        layout.addWidget(plain_label("Clipboard history tools may retain copies.", "caption"))
        close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        close.rejected.connect(self.reject)
        layout.addWidget(close)
        self.length.valueChanged.connect(self.generate)
        for check in self.categories:
            check.toggled.connect(self.generate)
        self.generate()

    def generate(self):
        try:
            options = GeneratorOptions(
                self.length.value(), *[c.isChecked() for c in self.categories]
            )
            self.output.edit.setText(generate_password(options))
            self.feedback.setText(password_feedback(self.output.edit.text()))
        except ValueError as error:
            self.output.clear()
            self.feedback.setText(str(error))

    def use(self):
        if self.output.edit.text():
            self.password_chosen.emit(self.output.edit.text())
            self.accept()


class EntryDialog(SecretDialog):
    save_requested = Signal(object)
    generator_requested = Signal(object)

    def __init__(self, parent=None, details=None):
        super().__init__(parent)
        self.setWindowTitle("Edit login" if details else "Add login")
        self.setMinimumWidth(490)
        layout = QVBoxLayout(self)
        dialog_header(
            layout, "Edit login" if details else "Add a login", "Keep the essentials together."
        )
        form = form_layout()
        self.fields = {}
        for key, label in [
            ("title", "Title *"),
            ("username", "Username"),
            ("password", "Password *"),
            ("url", "Website URL"),
        ]:
            if key == "password":
                self.secret = PasswordField()
                edit, widget = self.secret.edit, self.secret
            else:
                edit = QLineEdit()
                edit.setMaxLength(10000)
                widget = edit
            if details:
                edit.setText(getattr(details, key))
            form.addRow(label, widget)
            self.fields[key] = edit
        layout.addLayout(form)
        generator = QPushButton("Generate a password…")
        generator.setProperty("variant", "quiet")
        generator.setIcon(icon("generator", ACCENT))
        generator.clicked.connect(lambda: self.generator_requested.emit(self))
        layout.addWidget(generator)
        self.feedback = plain_label("", "caption")
        self.fields["password"].textChanged.connect(
            lambda text: self.feedback.setText(password_feedback(text))
        )
        layout.addWidget(self.feedback)
        layout.addWidget(
            plain_label(
                "Save explicitly. Locking, minimizing or five minutes without interaction "
                "discards unsaved edits.",
                "caption",
            )
        )
        self.error = plain_label("", "error")
        layout.addWidget(self.error)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.save)
        buttons.rejected.connect(self.reject)
        buttons.button(QDialogButtonBox.StandardButton.Save).setProperty("variant", "primary")
        layout.addWidget(buttons)

    def save(self):
        draft = LoginDraft(**{key: edit.text() for key, edit in self.fields.items()})
        try:
            draft.validate()
        except VaultError as error:
            self.error.setText(str(error))
            return
        self.save_requested.emit(draft)
        self.accept()


class MasterPasswordDialog(SecretDialog):
    submitted = Signal(str, str)

    def __init__(self, parent=None, change=False):
        super().__init__(parent)
        self.setWindowTitle("Change master password" if change else "Create encrypted vault")
        self.setMinimumWidth(500)
        layout = QVBoxLayout(self)
        dialog_header(
            layout,
            "Change master password" if change else "Create your vault",
            "One password to remember. Your vault stays on this device.",
        )
        layout.addWidget(
            plain_label(
                "Use a long, unique master password (at least 15 characters). Spaces are allowed. "
                "There is no reset: losing it means losing access to the vault.",
                "muted",
            )
        )
        form = form_layout()
        self.current = PasswordField(self)
        if change:
            form.addRow("Current password", self.current)
        else:
            self.current.hide()
        self.password = PasswordField()
        self.password.edit.setMaxLength(1024)
        self.confirm = PasswordField()
        self.confirm.edit.setMaxLength(1024)
        form.addRow("New master password", self.password)
        form.addRow("Confirm password", self.confirm)
        layout.addLayout(form)
        self.acknowledge = QCheckBox("I understand there is no master password reset.")
        layout.addWidget(self.acknowledge)
        if change:
            layout.addWidget(
                plain_label(
                    "Existing backups still require their old master password. "
                    "Changing this vault does not revoke access to old copies.",
                    "caption",
                )
            )
        self.error = plain_label("", "error")
        layout.addWidget(self.error)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.submit)
        buttons.rejected.connect(self.reject)
        primary = buttons.button(QDialogButtonBox.StandardButton.Ok)
        primary.setText("Change password" if change else "Create vault")
        primary.setProperty("variant", "primary")
        layout.addWidget(buttons)

    def submit(self):
        password = self.password.edit.text()
        if len(password) < 15 or "\x00" in password:
            self.error.setText("Use at least 15 characters without null characters.")
        elif password != self.confirm.edit.text():
            self.error.setText("The new master passwords do not match.")
        elif not self.acknowledge.isChecked():
            self.error.setText("Acknowledge the password loss risk to continue.")
        else:
            self.submitted.emit(self.current.edit.text(), password)
            self.accept()


class BackupDialog(SecretDialog):
    backup_requested = Signal()
    restore_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Backup & restore")
        self.setMinimumWidth(470)
        layout = QVBoxLayout(self)
        dialog_header(layout, "Backup & restore", "Keep an encrypted copy somewhere safe.")
        layout.addWidget(plain_label("Back up your current vault", "fieldLabel"))
        layout.addWidget(
            plain_label(
                "Save an encrypted copy to another device. Five previous versions are also "
                "kept beside your vault before saves.",
                "muted",
            )
        )
        backup = QPushButton("Save encrypted backup…")
        backup.setProperty("variant", "primary")
        backup.setIcon(icon("backup", "#ffffff"))
        backup.clicked.connect(lambda: self.backup_requested.emit())
        layout.addWidget(backup)
        layout.addSpacing(8)
        layout.addWidget(plain_label("Restore a previous version", "fieldLabel"))
        layout.addWidget(
            plain_label(
                "Lock this vault first, then choose Restore backup on the unlock screen. "
                "Restore always creates a new file and needs the password used for that backup.",
                "muted",
            )
        )
        self.restore_button = QPushButton("Lock vault to restore…")
        self.restore_button.setIcon(icon("lock"))
        self.restore_button.clicked.connect(lambda: self.restore_requested.emit())
        layout.addWidget(self.restore_button)
        close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        close.rejected.connect(self.reject)
        layout.addWidget(close)


class VaultSettingsDialog(SecretDialog):
    change_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Vault settings")
        self.setMinimumWidth(470)
        layout = QVBoxLayout(self)
        dialog_header(layout, "Vault settings", "A few essentials, kept simple.")
        form = form_layout()
        form.addRow(
            "Automatic lock", plain_label("After 5 minutes without interaction, or on minimize")
        )
        form.addRow("Clipboard", plain_label("Clear app-owned copies after 20 seconds or on lock"))
        form.addRow("Versioned backups", plain_label("Keep the 5 most recent pre-save versions"))
        layout.addLayout(form)
        layout.addSpacing(8)
        change = QPushButton("Change master password…")
        change.setProperty("variant", "primary")
        change.setIcon(icon("lock", "#ffffff"))
        change.clicked.connect(lambda: self.change_requested.emit())
        layout.addWidget(change)
        layout.addWidget(
            plain_label(
                "There is no password reset. Existing backups keep their original master password.",
                "caption",
            )
        )
        close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        close.rejected.connect(self.reject)
        layout.addWidget(close)
