"""Build, smoke-test and archive on the target OS. Does not install or publish."""

import hashlib
import importlib.metadata
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    if sys.platform not in {"win32", "linux"}:
        raise SystemExit("Build on Windows or Linux.")
    subprocess.run(
        [sys.executable, "-m", "PyInstaller", "--noconfirm", "PasswordVault.spec"],
        cwd=ROOT,
        check=True,
    )
    bundle = ROOT / "dist" / "PasswordVault"
    executable = bundle / ("PasswordVault.exe" if os.name == "nt" else "PasswordVault")
    subprocess.run([str(executable), "--self-test"], cwd=bundle, check=True, timeout=90)
    shutil.copy2(ROOT / "README.md", bundle)
    shutil.copy2(ROOT / "docs" / "SECURITY.md", bundle)
    # Include installed runtime license files without downloading anything.
    license_root = bundle / "third-party-licenses"
    packages = [
        line.split("==")[0]
        for line in (ROOT / "requirements.lock").read_text().splitlines()
        if line and not line.startswith("#")
    ]
    for package in packages:
        distribution = importlib.metadata.distribution(package)
        for file in distribution.files or []:
            if "license" in str(file).lower() or "copying" in str(file).lower():
                source = Path(distribution.locate_file(file))
                if source.is_file():
                    # Flatten under each distribution; filenames gain a digest to avoid collisions.
                    suffix = hashlib.sha256(str(file).encode()).hexdigest()[:8]
                    destination = license_root / package / f"{source.name}-{suffix}"
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(source, destination)
    archive_base = ROOT / "dist" / f"PasswordVault-{sys.platform}-{platform.machine().lower()}"
    archive = shutil.make_archive(
        str(archive_base),
        "zip" if os.name == "nt" else "gztar",
        root_dir=ROOT / "dist",
        base_dir="PasswordVault",
    )
    checksum = hashlib.sha256(Path(archive).read_bytes()).hexdigest()
    Path(archive + ".sha256").write_text(f"{checksum}  {Path(archive).name}\n", encoding="ascii")
    print(f"Built and smoke-tested: {archive}")


if __name__ == "__main__":
    main()
