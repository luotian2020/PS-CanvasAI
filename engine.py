# Copyright 2027 洛天
# SPDX-License-Identifier: Apache-2.0
"""Shared generation and placement operations for CLI, MCP and the panel."""
import json
import tempfile
import uuid
from datetime import datetime
from pathlib import Path

import photoshop
import profile_store
import providers

OUTPUT = Path(__file__).resolve().parent / "output"


def status():
    out = dict(profiles=profile_store.public_profiles(), output=str(OUTPUT))
    try:
        out["document"] = photoshop.current()
    except RuntimeError as err:
        out.update(document=None, photoshop_error=str(err))
    return out


def place_saved(file, document_id, mode="selection", layer=""):
    """Explicitly re-target one saved PNG to the current selection or canvas."""
    path = Path(file).resolve(strict=True)
    if (path.parent != OUTPUT.resolve() or path.suffix.lower() != ".png" or not path.is_file()
            or mode not in ("selection", "canvas")):
        raise ValueError("请选择返图目录中的 PNG 和有效的回贴模式。")
    state = photoshop.invoke("status")
    doc = photoshop.describe(state)
    if not doc or type(document_id) is not int or doc["id"] != document_id:
        raise ValueError("请先激活目标文档并确认文档 ID。")
    if mode == "selection" and not doc["selection"]:
        raise ValueError("请先建立选区，或指定 canvas 贴满画布。")
    lid = photoshop.invoke("place", state=state, id=document_id, path=str(path),
                           layer=layer.strip() or "AI · " + path.stem, mode=mode)
    return dict(file=str(path), placed=True, document_id=document_id, layer_id=int(lid))


def run(prompt, profile="default", mode="text", target="auto", document_id=None,
        references=None, ratio="auto", size="auto", layer="", dry_run=False, progress=lambda _: None):
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 16000:
        raise ValueError("请输入 1–16000 字的提示词。")
    if mode not in ("text", "canvas", "selection") or target not in ("auto", "file", "new", "layer"):
        raise ValueError("未知的来源或输出方式。")
    if ratio not in providers.RATIOS or size not in providers.SIZES:
        raise ValueError("不支持的比例或分辨率。")
    if document_id is not None and (type(document_id) is not int or document_id < 1):
        raise ValueError("文档 ID 必须是正整数。")
    if (mode != "text" or target == "layer") and document_id is None:
        raise ValueError("请先查询 status 并指定当前文档 ID。")
    if target == "auto":
        target = "new" if mode == "text" else "layer"
    if not isinstance(layer, str) or len(layer) > 180:
        raise ValueError("图层名请控制在 180 字以内。")
    refs = references or []
    if not isinstance(refs, list) or len(refs) > 4:
        raise ValueError("最多附加 4 张本地参考图。")
    cfg = profile_store.load().get(profile)
    if not cfg and not dry_run:
        raise ValueError("未找到服务配置，请双击 启动配置.cmd 保存服务商、模型和密钥。")
    if cfg:
        providers.validate(cfg)
    edge = {"auto": 2048, "1K": 1024, "2K": 2048, "4K": 4096}[size]
    progress("正在检查图源")
    images = []
    for ref in refs:
        path = Path(ref)
        if not path.is_absolute() or str(path).startswith("\\\\") or not path.is_file():
            raise ValueError("参考图需使用存在的本地文件绝对路径。")
        images.append(providers.as_png(path, edge))
    state, doc = None, None
    if mode != "text" or target == "layer":
        if mode == "text":
            state = photoshop.invoke("status")
        else:
            with tempfile.TemporaryDirectory(prefix="CanvasAI-") as temp:
                source = Path(temp) / "source.png"
                state = photoshop.invoke("capture", mode=mode, id=document_id, path=str(source), edge=edge)
                images.insert(0, providers.as_png(source, edge))
        doc = photoshop.describe(state)
        if not doc or (document_id is not None and document_id != doc["id"]):
            raise RuntimeError("未找到对应的活动文档。")
    plan = dict(mode=mode, target=target, document=doc, profile=profile,
                configured=bool(cfg), inputs=len(images), input_bytes=sum(map(len, images)))
    if dry_run:
        return dict(plan, dry_run=True)
    key = profile_store.api_key(cfg)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    name = datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:10]
    path = OUTPUT / (name + ".png")
    progress("等待第三方生成")
    try:
        data = providers.generate(cfg, key, prompt.strip(), images, ratio, size)
    except (KeyError, IndexError, AttributeError, TypeError, json.JSONDecodeError, OSError) as exc:
        raise RuntimeError("接口未返回可用的图片，请核对接口协议和服务商任务记录。") from exc
    with path.open("xb") as f:
        f.write(data)
    result = dict(file=str(path), target=target, profile=profile, model=cfg["model"], placed=False)
    if target != "file":
        progress("正在置入 Photoshop")
        try:
            if target == "new":
                result["document_id"] = int(photoshop.invoke("open", path=str(path)))
            else:
                result["document_id"] = doc["id"]
                result["layer_id"] = int(photoshop.invoke("place", state=state, id=doc["id"], path=str(path),
                    layer=layer.strip() or "AI · " + cfg["model"] + " · " + name, mode=mode))
            result["placed"] = True
        except Exception as exc:
            result["warning"] = "已保存 PNG，回贴失败，无需重新生成。" + str(exc)
    return result
