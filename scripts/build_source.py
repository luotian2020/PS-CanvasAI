# Copyright 2027 洛天
# SPDX-License-Identifier: Apache-2.0
"""Build a source-only ZIP from a reviewed list, independent of Git state."""
import hashlib
import json
import re
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
FILES = (
    ".gitattributes", ".gitignore", "CONTRIBUTING.md", "LICENSE", "NOTICE",
    "README.md", "SECURITY.md", "mcp.example.json", "requirements.txt",
    "canvas.py", "engine.py", "jobs.py", "local_panel.py", "photoshop.jsx",
    "photoshop.py", "profile_store.py", "providers.py", "server.py", "setup_ui.py",
    "panel/index.html", "panel/manifest.json", "panel/panel.js",
    "scripts/build_source.py", "scripts/install-panel.ps1",
    "tests/__init__.py", "tests/test_canvas.py", "tests/test_mcp.py",
    "tests/test_photoshop.py", "tests/test_distribution.py",
    "启动配置.cmd", "更新PS面板.cmd",
)
# A last check for common accidental inclusions, not a substitute for review.
PRIVATE = re.compile(
    r"(?i)\bsk-[a-z0-9_-]{16,}|[a-z]:[/\\]+users[/\\]+[^/\\\s]+|"
    r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"
)


def source_bytes(name):
    path = ROOT / name
    if path.resolve(strict=True) != path or not path.is_file():
        raise ValueError(f"Not a regular project source file: {name}")
    text = path.read_text(encoding="utf-8")
    if "\0" in text or PRIVATE.search(text):
        raise ValueError(f"Review potentially private content in {name}")
    if path.suffix in (".cmd", ".ps1"):
        text = text.replace("\n", "\r\n")
    return text.encode("utf-8")


def build(destination):
    files = {name: source_bytes(name) for name in sorted(FILES)}
    version = json.loads(files["panel/manifest.json"])["version"]
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise ValueError("Invalid manifest version")
    destination.mkdir(parents=True, exist_ok=True)
    output = destination / f"PS-CanvasAI-{version}-source.zip"
    with ZipFile(output, "w") as archive:
        for name, data in files.items():
            entry = ZipInfo("PS-CanvasAI/" + name)
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, data, compress_type=ZIP_DEFLATED)
    return output


if __name__ == "__main__":
    package = build(ROOT / "dist")
    print(package)
    print("SHA256:", hashlib.sha256(package.read_bytes()).hexdigest())
