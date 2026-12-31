# Copyright 2027 洛天
# SPDX-License-Identifier: Apache-2.0
"""Windows Photoshop bridge. Each COM call stays on its calling thread."""
import json
from pathlib import Path
from urllib.parse import unquote

import pythoncom
import win32com.client

SCRIPT = Path(__file__).with_suffix(".jsx").read_text(encoding="utf-8")


def invoke(op, **params):
    pythoncom.CoInitialize()
    try:
        try:
            app = win32com.client.GetActiveObject("Photoshop.Application")
        except pythoncom.com_error as exc:
            raise RuntimeError("无法连接 Photoshop，请先启动 Photoshop。") from exc
        try:
            body = json.dumps(dict(op=op, **params), ensure_ascii=True, allow_nan=False)
            result = str(app.DoJavaScript(SCRIPT.replace("__JOB__", "(" + body + ")")))
        except pythoncom.com_error as exc:
            raise RuntimeError("Photoshop 忙或脚本执行失败，请退出模态对话框后重试。") from exc
        finally:
            del app
    finally:
        pythoncom.CoUninitialize()
    if result.startswith("error|"):
        raise RuntimeError(result[6:])
    if result == "none" and op != "status":
        raise RuntimeError("请先打开目标文档。")
    return result


def describe(state):
    if state == "none":
        return None
    doc_id, w, h, history, box, name = state.split("|")
    return dict(id=int(doc_id), name=unquote(name), width=int(w), height=int(h),
                history=int(history), selection=list(map(int, box.split(","))) if box else None)


def current():
    return describe(invoke("status"))
