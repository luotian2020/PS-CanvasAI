# Copyright 2027 洛天
# SPDX-License-Identifier: Apache-2.0
"""Local service profiles. Only this module handles Windows DPAPI and stored secrets."""
import base64
import json
import os
import re
from pathlib import Path
from urllib.parse import urlsplit

import win32crypt

import providers

ROOT = Path(os.environ["LOCALAPPDATA"]) / "PS-CanvasAI"
CONFIG = ROOT / "profiles.json"


def load():
    if not CONFIG.exists():
        return {}
    return json.loads(CONFIG.read_text(encoding="utf-8"))


def save_profile(name, kind, base, model, key):
    if not re.fullmatch(r"[\w.-]{1,48}", name):
        raise ValueError("配置名请使用 1–48 个汉字、字母、数字、点、横线或下划线。")
    cfg = dict(kind=kind, base=base.rstrip("/"), model=model)
    providers.validate(cfg)
    items = load()
    if key:
        encrypted = win32crypt.CryptProtectData(key.encode(), "CanvasAI", None, None, None, 1)
        cfg["secret"] = base64.b64encode(encrypted).decode()
    elif name in items and "secret" in items[name]:
        if items[name]["base"] != cfg["base"]:
            raise ValueError("地址有变动，请重新填写密钥或使用新的配置名。")
        cfg["secret"] = items[name]["secret"]
    elif urlsplit(base).scheme != "http":
        raise ValueError("请在本机填写服务商的 API Key。")
    items[name] = cfg
    CONFIG.parent.mkdir(exist_ok=True, parents=True)
    tmp = CONFIG.with_suffix(".tmp")
    tmp.write_text(json.dumps(items, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(CONFIG)


def public_profiles():
    """Only this subset may be returned over MCP or the panel connection."""
    return {
        name: {field: cfg[field] for field in ("kind", "base", "model")}
        for name, cfg in load().items()
    }


def api_key(cfg):
    if not cfg.get("secret"):
        return ""
    encrypted = base64.b64decode(cfg["secret"])
    return win32crypt.CryptUnprotectData(encrypted, None, None, None, 1)[1].decode()
