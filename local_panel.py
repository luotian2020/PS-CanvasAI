# Copyright 2027 洛天
# SPDX-License-Identifier: Apache-2.0
"""Optional UXP transport. No endpoint accepts paths, credentials or scripts."""
import json
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import engine

PORT = 37651


def start(jobs, code, port=PORT):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def reply(self, status, data):
            raw = json.dumps(data, ensure_ascii=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_POST(self):
            if (self.headers.get("Host") not in (f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}")
                    or not secrets.compare_digest(self.headers.get("X-Canvas-Code", "").encode(), code.encode())):
                return self.reply(403, {"error": "配对码无效，请重新复制当前连接码。"})
            try:
                n = int(self.headers.get("Content-Length", 0))
                if n <= 0 or n > 100000:
                    raise ValueError("请求长度无效。")
                data = json.loads(self.rfile.read(n))
                if not isinstance(data, dict):
                    raise ValueError("无效的面板请求。")
                if self.path == "/status":
                    result = engine.status()
                elif self.path == "/generate":
                    if set(data) - {"mode", "target", "profile", "ratio", "size", "prompt", "document_id", "layer"}:
                        raise ValueError("请求参数无效。")
                    if (data.get("mode") != "text" or data.get("target") == "layer") and not data.get("document_id"):
                        raise ValueError("请先打开文档再刷新。")
                    result = jobs.submit(**data)
                elif self.path == "/result":
                    result = jobs.get(data["job_id"])
                else:
                    return self.reply(404, {"error": "未知请求。"})
                self.reply(200, result)
            except Exception as exc:
                self.reply(400, {"error": str(exc)})

    httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd
