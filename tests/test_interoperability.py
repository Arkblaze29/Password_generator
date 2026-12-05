"""Optional independent KDBX round trip. Point KEEPASSXC_CLI at a trusted CLI."""

import os
import subprocess

import pytest

from password_vault.vault import LoginDraft, VaultService


@pytest.mark.skipif(not os.environ.get("KEEPASSXC_CLI"), reason="KeePassXC CLI not configured")
def test_keepassxc_reads_and_edits_app_created_vault(tmp_path):
    cli = os.environ["KEEPASSXC_CLI"]
    path = tmp_path / "independent-roundtrip.kdbx"
    password = "dummy interoperability master"
    service = VaultService()
    try:
        service.create(path, password)
        item_id = service.add(LoginDraft("Dummy email", "original-user", "dummy-login-password"))
        service.lock()
        shown = subprocess.run(
            [cli, "show", "-q", "-s", "-a", "Password", str(path), "Dummy email"],
            input=password + "\n",
            capture_output=True,
            text=True,
            timeout=30,
        )
        assert shown.returncode == 0, shown.stderr
        assert shown.stdout.strip() == "dummy-login-password"
        edited = subprocess.run(
            [cli, "edit", "-q", "-u", "cli-roundtrip-user", str(path), "Dummy email"],
            input=password + "\n",
            capture_output=True,
            text=True,
            timeout=30,
        )
        assert edited.returncode == 0, edited.stderr
        service.unlock(path, password)
        details = service.get(item_id)
        assert details.username == "cli-roundtrip-user"
        assert details.password == "dummy-login-password"
        service.update(item_id, LoginDraft("Dummy email", details.username, "app-roundtrip-dummy"))
        service.lock()
        shown_again = subprocess.run(
            [cli, "show", "-q", "-s", "-a", "Password", str(path), "Dummy email"],
            input=password + "\n",
            capture_output=True,
            text=True,
            timeout=30,
        )
        assert shown_again.returncode == 0, shown_again.stderr
        assert shown_again.stdout.strip() == "app-roundtrip-dummy"
    finally:
        service.lock()
