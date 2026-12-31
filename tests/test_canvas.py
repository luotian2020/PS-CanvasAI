# Copyright 2027 洛天
# SPDX-License-Identifier: Apache-2.0
"""Offline tests. No existing keys, documents or external APIs are used."""
import base64
import io
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

import requests
from PIL import Image

import engine
import local_panel
import profile_store
import providers
from jobs import Jobs


def sample():
    buf = io.BytesIO()
    Image.new("RGB", (32, 24), "orange").save(buf, "PNG")
    return buf.getvalue()


class Fake(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        data = self.rfile.read(int(self.headers["Content-Length"]))
        self.server.calls.append((self.path, data, self.headers.get("Authorization")))
        b64 = base64.b64encode(sample()).decode()
        if self.path.endswith(":generateContent"):
            body = {"candidates": [{"content": {"parts": [{"inline_data": {"data": b64}}]}}]}
        elif "/draw/" in self.path:
            body = {"data": {"results": [{"image": "data:image/png;base64," + b64}]}}
        else:
            body = {"data": [{"b64_json": b64}]}
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(body).encode())


class Offline(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.enterContext(patch.object(profile_store, "CONFIG", Path(tmp.name) / "profiles.json"))
        self.enterContext(patch.object(engine, "OUTPUT", Path(tmp.name) / "out"))
        self.http = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
        self.http.calls = []
        self.addCleanup(self.http.server_close)
        self.addCleanup(self.http.shutdown)
        threading.Thread(target=self.http.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.http.server_port}"
        profile_store.save_profile("default", "images", self.base + "/v1", "test-image", "fake-key")

    def test_images(self):
        first = engine.run("生成测试", target="file")
        self.assertEqual(self.http.calls[0][0], "/v1/images/generations")
        self.assertEqual(self.http.calls[0][2], "Bearer fake-key")
        self.assertEqual(json.loads(self.http.calls[0][1])["prompt"], "生成测试")
        self.assertEqual(Path(first["file"]).read_bytes(), sample())
        engine.run("参考图", target="file", references=[first["file"], first["file"]])
        path, data, _ = self.http.calls[1]
        self.assertEqual(path, "/v1/images/edits")
        self.assertEqual(data.count(b'name="image[]"'), 2)

    def test_protocols(self):
        profile_store.save_profile("gem", "gemini", self.base, "gem-test", "key2")
        img = engine.run("测试", profile="gem", target="file", size="2K")
        engine.run("编辑", profile="gem", references=[img["file"]], target="file")
        path, data, _ = self.http.calls[-1]
        self.assertEqual(path, "/v1beta/models/gem-test:generateContent")
        self.assertTrue(json.loads(data)["contents"][0]["parts"][1]["inlineData"]["data"])
        for model, suffix in [("nano-banana-pro", "nano-banana"), ("gpt-image-2", "completions")]:
            profile_store.save_profile("grs", "grs", self.base, model, "key3")
            engine.run("测试", profile="grs", target="file")
            self.assertEqual(self.http.calls[-1][0], "/v1/draw/" + suffix)
        self.assertEqual(providers.parse_grs(b'data: {"progress":10}\ndata: {"results":["ok"]}\ndata: [DONE]'), "ok")
        with self.assertRaises(RuntimeError):
            providers.parse_grs(b'{"status":"failed"}')

    def test_gemini_official_headers(self):
        cfg = dict(kind="gemini", base="https://generativelanguage.googleapis.com", model="test")
        part = {"inlineData": {"data": base64.b64encode(sample()).decode()}}
        reply = {"candidates": [{"content": {"parts": [part]}}]}
        with patch("providers.request", return_value=json.dumps(reply)) as http:
            result = providers.generate(cfg, "test-only", "check", [], "auto", "auto")
            self.assertEqual(result, sample())
            self.assertEqual(http.call_args.kwargs["headers"], {"x-goog-api-key": "test-only"})

    def test_grs_upload(self):
        token = {"data": {"url": "https://upload.example", "domain": "https://cdn.example",
                          "token": "signed", "key": "asset.png"}}
        raw = json.dumps({"results": ["https://cdn.example/output.png"]}).encode()
        with patch("providers.safe_remote"), patch("providers.request",
                side_effect=[json.dumps(token), b"ok", raw, sample()]) as http:
            cfg = dict(kind="grs", base="https://service.example", model="nano-banana-pro")
            result = providers.generate(cfg, "private", "edit", [sample()], "1:1", "1K")
            self.assertEqual(result, sample())
            calls = http.call_args_list
            self.assertNotIn("headers", calls[1].kwargs)
            self.assertNotIn("headers", calls[3].kwargs)
            self.assertEqual(calls[2].kwargs["json"]["urls"], ["https://cdn.example/asset.png"])

    def test_guards(self):
        self.assertNotIn("fake-key", profile_store.CONFIG.read_text())
        with patch("photoshop.current", return_value=None):
            self.assertNotIn("secret", json.dumps(engine.status()))
        with self.assertRaises(ValueError):
            profile_store.save_profile("default", "images", "https://other.example", "model", "")
        with self.assertRaises(ValueError):
            providers.safe_remote("https://127.0.0.1/secret")
        with self.assertRaises(ValueError):
            engine.run("", target="file")
        self.assertTrue(engine.run("check", dry_run=True)["dry_run"])
        self.assertFalse(self.http.calls)

    def test_document_required_before_capture_or_generation(self):
        with patch("photoshop.invoke") as invoke:
            for args in ({"mode": "selection"}, {"mode": "canvas"}, {"target": "layer"}):
                with self.assertRaisesRegex(ValueError, "文档 ID"):
                    engine.run("检查目标", **args)
            invoke.assert_not_called()
        self.assertFalse(self.http.calls)

    def test_dry_run_does_not_decrypt_or_submit(self):
        with patch("profile_store.api_key") as decrypt:
            self.assertTrue(engine.run("检查", dry_run=True)["configured"])
            decrypt.assert_not_called()
        self.assertFalse(self.http.calls)

    def test_panel(self):
        server = local_panel.start(Jobs(), "pair", 0)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        endpoint = f"http://127.0.0.1:{server.server_port}"
        self.assertEqual(requests.post(endpoint + "/status", json={}).status_code, 403)
        headers = {"X-Canvas-Code": "pair"}
        with patch("photoshop.current", return_value=None):
            res = requests.post(endpoint + "/status", headers=headers, json={})
            self.assertIn("default", res.json()["profiles"])
        res = requests.post(endpoint + "/generate", headers=headers, json={"references": ["x"]})
        self.assertEqual(res.status_code, 400)
        self.assertFalse(self.http.calls)

    def test_file_survives_placement_failure(self):
        with patch("photoshop.invoke", side_effect=RuntimeError("已关闭")):
            out = engine.run("测试", target="new")
        self.assertTrue(Path(out["file"]).exists())
        self.assertIn("已关闭", out["warning"])
        self.assertFalse(out["placed"])


if __name__ == "__main__":
    unittest.main()
