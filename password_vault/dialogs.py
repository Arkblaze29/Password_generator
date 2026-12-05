"""Native dialogs. Reveal labels cannot be selected or copied to primary selection."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from .generator import GeneratorOptions, generate_password, password_feedback
from .vault import LoginDraft, VaultError


def plain_label(text=""):
    label = QLabel(text)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    label.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
    return label


class PasswordField(QWidget):
    def __init__(self, parent=None, read_only=False):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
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
        self.reveal = QCheckBox("Show")
        self.reveal.setAccessibleName("Show password in a non-selectable label")
        row.addWidget(self.edit, 1)
        row.addWidget(self.reveal)
        self.visible_text = plain_label()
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

    def clear(self):
        self.reveal.setChecked(False)
        self.edit.clear()
        self.visible_text.clear()


class SecretDialog(QDialog):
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
        self.setMinimumWidth(460)
        layout = QVBoxLayout(self)
        layout.addWidget(plain_label("Create a random password for a login."))
        form = QFormLayout()
        self.length = QSpinBox()
        self.length.setRange(12, 128)
        self.length.setValue(20)
        form.addRow("Length", self.length)
        self.categories = []
        for name in ["Lowercase (a–z)", "Uppercase (A–Z)", "Digits (0–9)", "Symbols"]:
            check = QCheckBox(name)
            check.setChecked(True)
            self.categories.append(check)
            form.addRow(check)
        self.output = PasswordField(read_only=True)
        form.addRow("Password", self.output)
        layout.addLayout(form)
        self.feedback = plain_label()
        layout.addWidget(self.feedback)
        controls = QHBoxLayout()
        regenerate = QPushButton("Generate")
        regenerate.clicked.connect(self.generate)
        copy = QPushButton("Copy for 20 seconds")
        copy.clicked.connect(lambda: self.copy_requested.emit(self.output.edit.text()))
        controls.addWidget(regenerate)
        controls.addWidget(copy)
        if allow_use:
            use = QPushButton("Use password")
            use.clicked.connect(self.use)
            controls.addWidget(use)
        layout.addLayout(controls)
        layout.addWidget(plain_label("Clipboard history tools may retain copied passwords."))
        close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        close.rejected.connect(self.reject)
        layout.addWidget(close)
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
        self.setMinimumWidth(480)
        layout = QVBoxLayout(self)
        form = QFormLayout()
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
        generator.clicked.connect(lambda: self.generator_requested.emit(self))
        layout.addWidget(generator)
        self.feedback = plain_label()
        self.fields["password"].textChanged.connect(
            lambda text: self.feedback.setText(password_feedback(text))
        )
        layout.addWidget(self.feedback)
        layout.addWidget(
            plain_label(
                "Save explicitly. Locking, minimizing or five minutes without interaction "
                "discards unsaved edits."
            )
        )
        self.error = plain_label()
        layout.addWidget(self.error)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.save)
        buttons.rejected.connect(self.reject)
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
        layout.addWidget(
            plain_label(
                "Use a long, unique master password (at least 15 characters). Spaces are allowed. "
                "There is no reset: losing it means losing access to the vault."
            )
        )
        form = QFormLayout()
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
                    "Changing this vault does not revoke access to old copies."
                )
            )
        self.error = plain_label()
        layout.addWidget(self.error)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.submit)
        buttons.rejected.connect(self.reject)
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
