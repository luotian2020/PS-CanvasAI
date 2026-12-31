# Copyright 2027 洛天
# SPDX-License-Identifier: Apache-2.0
"""Image provider adapters and shared HTTP/image validation."""
import base64
import io
import ipaddress
import json
import re
import socket
from urllib.parse import urlsplit

import requests
from PIL import Image, ImageOps

RATIOS = ("auto", "1:1", "2:3", "3:2", "3:4", "4:3", "9:16", "16:9")
SIZES = ("auto", "1K", "2K", "4K")
LIMIT = 64 * 1024 * 1024


def validate(cfg):
    url = urlsplit(cfg["base"])
    if (cfg["kind"] not in KINDS or not url.hostname or url.username is not None
            or url.query or url.fragment or "\\" in cfg["base"] or any(x.isspace() for x in cfg["base"])):
        raise ValueError("检查协议和 API 根地址，不要填写密钥、参数或完整接口路径。")
    if url.scheme != "https" and not (url.scheme == "http" and url.hostname in ("localhost", "127.0.0.1", "::1")):
        raise ValueError("远程接口必须使用 HTTPS。本机接口支持 HTTP。")
    if not re.fullmatch(r"[\w.:-]+(?:/[\w.:-]+)*", cfg["model"]) or ".." in cfg["model"]:
        raise ValueError("模型 ID 无效。")
    if cfg["kind"] == "gemini" and "/" in cfg["model"]:
        raise ValueError("Gemini 仅填写模型 ID，去掉 models/ 前缀。")


def as_png(source, edge=None):
    with Image.open(source, formats=["PNG", "JPEG", "WEBP"]) as im:
        if im.width * im.height > 40_000_000:
            raise ValueError("图片超过 4000 万像素。")
        im = ImageOps.exif_transpose(im)
        if edge:
            im.thumbnail((edge, edge), Image.Resampling.LANCZOS)
        im = im.convert("RGBA" if "A" in im.getbands() or "transparency" in im.info else "RGB")
        im.info.clear()
        buf = io.BytesIO()
        im.save(buf, format="PNG")
        return buf.getvalue()


def safe_remote(url):
    u = urlsplit(url)
    if u.scheme != "https" or not u.hostname or u.username is not None or "\\" in url:
        raise ValueError("服务返回的图片或上传地址不是有效的 HTTPS 地址。")
    ips = socket.getaddrinfo(u.hostname, u.port or 443, type=socket.SOCK_STREAM)
    if any(not ipaddress.ip_address(i[4][0]).is_global for i in ips):
        raise ValueError("拒绝访问服务返回的内网地址。")


def request(method, url, **kw):
    try:
        with requests.Session() as client:
            client.trust_env = False
            with client.request(method, url, stream=True, timeout=(15, 300), allow_redirects=False, **kw) as res:
                if not 200 <= res.status_code < 300:
                    hint = {400: "检查模型和参数", 401: "检查密钥", 403: "检查接口权限",
                            404: "检查服务地址与模型", 429: "检查余额或请求频率"}.get(res.status_code, "检查服务状态")
                    raise RuntimeError(f"HTTP {res.status_code}，{hint}。")
                raw = bytearray()
                for chunk in res.iter_content(65536):
                    raw.extend(chunk)
                    if len(raw) > LIMIT:
                        raise ValueError("响应超过 64 MiB。")
                return bytes(raw)
    except requests.RequestException as exc:
        raise RuntimeError(f"网络请求失败 ({type(exc).__name__})，请检查网络和任务状态，避免重复扣费。") from None


def extract_image(value):
    if not isinstance(value, str) or not value:
        raise ValueError("未收到图片，请核对模型是否支持生图。")
    if value.startswith(("https:", "http:")):
        safe_remote(value)
        raw = request("GET", value)
    else:
        if value.startswith("data:"):
            value = value.partition(",")[2]
        raw = base64.b64decode("".join(value.split()), validate=True)
    return as_png(io.BytesIO(raw))


def parse_grs(raw):
    try:
        obj = json.loads(raw)
    except json.JSONDecodeError:
        obj = {}
        for line in raw.decode("utf-8").splitlines():
            try:
                item = json.loads(line.strip().removeprefix("data:").strip())
                if isinstance(item, dict):
                    obj = item
            except ValueError:
                continue
    for _ in range(3):
        if obj.get("code", 0) != 0 or obj.get("status") == "failed":
            raise RuntimeError("GRS 任务失败，请在服务后台检查模型权限、额度和输入内容。")
        if not isinstance(obj.get("data"), dict):
            break
        obj = obj["data"]
    result = obj.get("results") or obj.get("result") or obj
    if isinstance(result, list):
        result = result[0]
    return result if isinstance(result, str) else result.get("url") or result.get("image")


def _post(base, headers, path, **kwargs):
    return request("POST", base + path, headers=headers, **kwargs)


def _images(base, model, headers, prompt, images, ratio, size):
    base = base.removesuffix("/v1") + "/v1"
    pixels = "auto"
    if ratio != "auto":
        x, y = map(int, ratio.split(":"))
        pixels = "1024x1024" if x == y else ("1536x1024" if x > y else "1024x1536")
    body = dict(model=model, prompt=prompt, size=pixels)
    if images:
        files = [("image[]", (f"input{i}.png", img, "image/png")) for i, img in enumerate(images)]
        raw = _post(base, headers, "/images/edits", data=body, files=files)
    else:
        raw = _post(base, headers, "/images/generations", json={**body, "n": 1})
    item = json.loads(raw)["data"][0]
    return item.get("b64_json") or item.get("url")


def _gemini(base, model, headers, prompt, images, ratio, size):
    base = base.removesuffix("/v1beta")
    parts = [{"text": prompt}]
    for img in images:
        parts.append({"inlineData": {"mimeType": "image/png", "data": base64.b64encode(img).decode()}})
    options = {}
    if ratio != "auto":
        options["aspectRatio"] = ratio
    if size != "auto":
        options["imageSize"] = size
    config = {"responseModalities": ["TEXT", "IMAGE"]}
    if options:
        config["imageConfig"] = options
    raw = _post(base, headers, f"/v1beta/models/{model}:generateContent",
               json={"contents": [{"role": "user", "parts": parts}], "generationConfig": config})
    value = None
    for candidate in json.loads(raw).get("candidates", []):
        for part in candidate.get("content", {}).get("parts", []):
            data = part.get("inlineData") or part.get("inline_data") or {}
            value = value or data.get("data")
    return value


def _grs(base, model, headers, prompt, images, ratio, size):
    base = base.removesuffix("/v1")
    urls = []
    for img in images:
        token = json.loads(_post(base, headers, "/client/resource/newUploadTokenZH", json={"sux": "png"}))["data"]
        safe_remote(token["url"])
        request("POST", token["url"], data={"token": token["token"], "key": token["key"]},
                files={"file": ("image.png", img, "image/png")})
        urls.append(token["domain"].rstrip("/") + "/" + token["key"])
    body = dict(model=model, prompt=prompt, urls=urls, shutProgress=True)
    if model == "gpt-image-2":
        body["size"] = ratio if ratio not in ("3:4", "4:3") else "auto"
        path = "/v1/draw/completions"
    else:
        body["cdn"] = "zh"
        if ratio != "auto":
            body["aspectRatio"] = ratio
        if size != "auto":
            body["imageSize"] = size
        path = "/v1/draw/nano-banana"
    return parse_grs(_post(base, headers, path, json=body))


_ADAPTERS = {"images": _images, "gemini": _gemini, "grs": _grs}
KINDS = tuple(_ADAPTERS)


def generate(cfg, key, prompt, images, ratio, size):
    validate(cfg)
    if cfg["kind"] == "gemini" and urlsplit(cfg["base"]).hostname == "generativelanguage.googleapis.com":
        headers = {"x-goog-api-key": key}
    else:
        headers = {"Authorization": "Bearer " + key} if key else {}
    adapter = _ADAPTERS[cfg["kind"]]
    value = adapter(cfg["base"].rstrip("/"), cfg["model"], headers, prompt, images, ratio, size)
    return extract_image(value)
