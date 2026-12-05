from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QLineEdit

from password_vault.ui import MainWindow
from password_vault.vault import LoginDraft, VaultService


def wait_idle(qtbot, window):
    qtbot.waitUntil(lambda: not window.controller.busy, timeout=15000)


def test_startup_locked_and_login_lifecycle(qapp, qtbot, tmp_path):
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    assert not window.controller.is_unlocked
    assert not window.vault_page.isVisible()
    path = tmp_path / "ui.kdbx"
    window.controller.request("create", path, "dummy master password")
    qtbot.waitUntil(lambda: window.controller.is_unlocked, timeout=10000)
    wait_idle(qtbot, window)
    window.controller.request("add", LoginDraft("Example", "me", "dummy-only"))
    wait_idle(qtbot, window)
    qtbot.waitUntil(lambda: window.entries.count() == 1, timeout=5000)
    window.entries.setCurrentRow(0)
    wait_idle(qtbot, window)
    assert window.password.echoMode() == QLineEdit.EchoMode.Password
    assert window.password.text() == "dummy-only"
    qtbot.mouseClick(window.copy_password, Qt.MouseButton.LeftButton)
    assert qapp.clipboard().text() == "dummy-only"
    window.lock_vault()
    wait_idle(qtbot, window)
    assert window.password.text() == ""
    assert window.entries.count() == 0
    assert qapp.clipboard().text() == ""
    window.close()


def test_lock_destroys_unsaved_editor(qapp, qtbot, tmp_path):
    window = MainWindow()
    qtbot.addWidget(window)
    window.controller.request("create", tmp_path / "edit.kdbx", "dummy master password")
    qtbot.waitUntil(lambda: window.controller.is_unlocked, timeout=10000)
    wait_idle(qtbot, window)
    editor = window.open_editor()
    editor.fields["password"].setText("unsaved-dummy-secret")
    window.lock_vault()
    assert not editor.isVisible()
    assert editor.fields["password"].text() == ""
    assert editor.result() == QDialog.DialogCode.Rejected
    wait_idle(qtbot, window)
    window.close()


def test_minimize_locks(qapp, qtbot, tmp_path):
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    window.controller.request("create", tmp_path / "min.kdbx", "dummy master password")
    qtbot.waitUntil(lambda: window.controller.is_unlocked, timeout=10000)
    wait_idle(qtbot, window)
    window.showMinimized()
    qtbot.waitUntil(lambda: not window.controller.is_unlocked)
    wait_idle(qtbot, window)
    window.close()


def test_expired_session_cannot_copy_and_clears_revealed_secret(qapp, qtbot, tmp_path):
    window = MainWindow()
    qtbot.addWidget(window)
    window.controller.request("create", tmp_path / "timeout.kdbx", "dummy master password")
    qtbot.waitUntil(lambda: window.controller.is_unlocked, timeout=10000)
    wait_idle(qtbot, window)
    window.password.setText("expired dummy")
    window.password_field.reveal.setChecked(True)
    window.clipboard.copy("previous dummy")
    window.clock._last_wall -= 301
    window._copy("expired dummy")
    assert not window.controller.is_unlocked
    assert window.password.text() == ""
    assert window.password_field.visible_text.text() == ""
    assert qapp.clipboard().text() == ""
    wait_idle(qtbot, window)
    window.close()


def test_editor_and_generator_save_actual_login(qapp, qtbot, tmp_path):
    from password_vault.dialogs import GeneratorDialog

    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    path = tmp_path / "form.kdbx"
    window.controller.request("create", path, "dummy master password")
    qtbot.waitUntil(lambda: window.controller.is_unlocked, timeout=10000)
    wait_idle(qtbot, window)
    editor = window.open_editor()
    editor.fields["title"].setText("<b>Plain title</b>")
    editor.fields["username"].setText("dummy-user")
    window._generator(editor)
    generator = next(d for d in window._dialogs if isinstance(d, GeneratorDialog))
    generated = generator.output.edit.text()
    generator.use()
    assert editor.fields["password"].text() == generated
    editor.save()
    wait_idle(qtbot, window)
    assert window.entries.count() == 1
    window.lock_vault()
    wait_idle(qtbot, window)
    service = VaultService()
    service.unlock(path, "dummy master password")
    summary = service.list_logins()[0]
    assert summary.title == "<b>Plain title</b>"
    assert service.get(summary.id).password == generated
    service.lock()
    window.close()


def test_master_dialog_confirmation_and_scrub(qapp, qtbot):
    from password_vault.dialogs import MasterPasswordDialog

    dialog = MasterPasswordDialog()
    qtbot.addWidget(dialog)
    submitted = []
    dialog.submitted.connect(lambda old, new: submitted.append((old, new)))
    dialog.password.edit.setText("dummy master password")
    dialog.confirm.edit.setText("different dummy password")
    dialog.acknowledge.setChecked(True)
    dialog.submit()
    assert submitted == []
    dialog.confirm.edit.setText("dummy master password")
    dialog.submit()
    assert submitted == [("", "dummy master password")]
    assert dialog.password.edit.text() == ""
    assert dialog.confirm.edit.text() == ""


def test_sidebar_panels_keep_existing_security_workflow(qapp, qtbot, tmp_path):
    from password_vault.dialogs import BackupDialog, GeneratorDialog, VaultSettingsDialog

    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    window.controller.request("create", tmp_path / "sidebar.kdbx", "dummy master password")
    qtbot.waitUntil(lambda: window.controller.is_unlocked, timeout=10000)
    wait_idle(qtbot, window)
    qtbot.mouseClick(window.generator_button, Qt.MouseButton.LeftButton)
    generator = next(d for d in window._dialogs if isinstance(d, GeneratorDialog))
    generator.reject()
    qtbot.mouseClick(window.master_button, Qt.MouseButton.LeftButton)
    settings = next(d for d in window._dialogs if isinstance(d, VaultSettingsDialog))
    settings.reject()
    qtbot.mouseClick(window.backup_button, Qt.MouseButton.LeftButton)
    backup = next(d for d in window._dialogs if isinstance(d, BackupDialog))
    qtbot.mouseClick(backup.restore_button, Qt.MouseButton.LeftButton)
    assert not window.controller.is_unlocked
    assert not backup.isVisible()
    wait_idle(qtbot, window)
    assert window.stack.currentWidget() is window.locked_page
    assert not window.generator_button.isEnabled()
    window.close()


def test_generator_slider_and_category_changes_update_output(qapp, qtbot):
    from password_vault.dialogs import GeneratorDialog

    dialog = GeneratorDialog()
    qtbot.addWidget(dialog)
    dialog.length_slider.setValue(32)
    assert dialog.length.value() == 32
    assert len(dialog.output.edit.text()) == 32
    dialog.length.setValue(12)
    assert dialog.length_slider.value() == 12
    assert len(dialog.output.edit.text()) == 12
    for category in dialog.categories:
        category.setChecked(False)
    assert dialog.output.edit.text() == ""
    dialog.categories[2].setChecked(True)
    assert len(dialog.output.edit.text()) == 12
    assert set(dialog.output.edit.text()) <= set("0123456789")
    dialog.reject()


def test_editor_password_field_is_not_clipped_by_form_layout(qapp, qtbot):
    from password_vault.dialogs import EntryDialog

    dialog = EntryDialog()
    qtbot.addWidget(dialog)
    dialog.show()
    qapp.processEvents()
    field = dialog.secret
    assert field.edit.geometry().bottom() < field.height()
    dialog.reject()


def test_revealing_long_password_keeps_controls_inside_dialog(qapp, qtbot):
    from password_vault.dialogs import EntryDialog

    dialog = EntryDialog()
    qtbot.addWidget(dialog)
    dialog.show()
    dialog.fields["password"].setText("x" * 128)
    dialog.secret.reveal.setChecked(True)
    qapp.processEvents()
    field = dialog.secret
    right = field.mapTo(dialog, field.reveal.geometry().topRight()).x()
    assert right < dialog.width()
    assert field.edit.echoMode() == QLineEdit.EchoMode.Password
    dialog.reject()
