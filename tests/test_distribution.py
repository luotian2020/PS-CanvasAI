# Copyright 2027 洛天
# SPDX-License-Identifier: Apache-2.0
"""Check portable client configuration and source-only distribution."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

import canvas
from scripts import build_source


class Distribution(unittest.TestCase):
    def test_mcp_config_uses_running_installation(self):
        config = canvas.mcp_config()["mcpServers"]["canvas_ai"]
        self.assertEqual(config["command"], sys.executable)
        self.assertEqual(config["args"], ["-X", "utf8", str(Path(canvas.__file__).resolve()), "mcp"])
        example = json.loads((build_source.ROOT / "mcp.example.json").read_text(encoding="utf-8"))
        self.assertEqual(set(example["mcpServers"]["canvas_ai"]), set(config))

    def test_source_archive(self):
        with tempfile.TemporaryDirectory() as folder:
            package = build_source.build(Path(folder))
            first = package.read_bytes()
            self.assertEqual(build_source.build(Path(folder)).read_bytes(), first)
            with ZipFile(package) as archive:
                self.assertIsNone(archive.testzip())
                names = set(archive.namelist())
                self.assertEqual(len(names), len(build_source.FILES))
                for name in ("LICENSE", "NOTICE", "README.md", "canvas.py", "panel/manifest.json"):
                    self.assertIn("PS-CanvasAI/" + name, names)
                for path in names:
                    self.assertNotRegex(path, r"(?i)/output/|/\.venv/|__pycache__|\.uxprc|profiles\.json|\.(png|psd|pyc)$")

    def test_private_content_guard(self):
        self.assertTrue(build_source.PRIVATE.search("sk-" + "a" * 24))
        self.assertTrue(build_source.PRIVATE.search("C:" + "/Users/example/test.py"))
        self.assertFalse(build_source.PRIVATE.search("C:/Tools/PS-CanvasAI/canvas.py"))
