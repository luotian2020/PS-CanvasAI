# Copyright 2027 洛天
# SPDX-License-Identifier: Apache-2.0
"""Shared local settings and an optional desktop control panel."""
import os
import secrets
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import engine
import local_panel
import photoshop
import profile_store
import providers
from jobs import Jobs


def launch():
    root = tk.Tk()
    root.title("Canvas AI   /   Photoshop 生图")
    root.resizable(False, False)
    root.option_add("*Font", "{Microsoft YaHei UI} 10")
    style = ttk.Style(root)
    style.configure(".", font=("Microsoft YaHei UI", 10))
    style.configure("TNotebook.Tab", padding=(18, 7))
    box = ttk.Frame(root, padding=18)
    box.pack(fill="both", expand=True)
    ttk.Label(box, text="Canvas AI", font=("Segoe UI", 20, "bold")).pack(anchor="w")
    jobs = Jobs()
    code = secrets.token_hex(10)
    try:
        httpd = local_panel.start(jobs, code)
    except OSError:
        httpd = None
    header = ttk.Frame(box)
    header.pack(fill="x", pady=(4, 12))

    def copy_code():
        root.clipboard_clear()
        root.clipboard_append(code)
        notice.set("连接码已复制，粘贴到 PS 面板即可。")

    ttk.Label(header, text="本机服务已启动   ·   可连接 PS 面板" if httpd else
              "连接端口被占用，仅桌面模式可用").pack(side="left")
    if httpd:
        ttk.Button(header, text="复制连接码", command=copy_code).pack(side="right")
    tabs = ttk.Notebook(box)
    tabs.pack(fill="x")
    form, create = (ttk.Frame(tabs, padding=12) for _ in range(2))
    tabs.add(form, text="接口设置")
    tabs.add(create, text="生成图片")

    def row(frame, label, initial="", values=None, editable=False, secret=False):
        ttk.Label(frame, text=label).pack(anchor="w", pady=(5, 2))
        var = tk.StringVar(value=initial)
        if values is not None:
            widget = ttk.Combobox(frame, textvariable=var, values=values, width=46,
                                  state="normal" if editable else "readonly")
        else:
            widget = ttk.Entry(frame, textvariable=var, width=49, show="*" if secret else "")
        widget.pack(fill="x", pady=(0, 4))
        return var, widget

    names = list(profile_store.public_profiles()) or ["default"]
    name, name_box = row(form, "配置名   ·   输入新名称可增加服务", names[0], names, True)
    kind, _ = row(form, "协议   ·   images 为 OpenAI Images 兼容格式", "images", providers.KINDS)
    base, _ = row(form, "API 根地址   ·   例如 https://服务商域名/v1")
    model, _ = row(form, "模型 ID   ·   按服务商提供的名称填写")
    key, _ = row(form, "API Key   ·   已保存的密钥留空可沿用", secret=True)
    ttk.Label(form, text="密钥由当前 Windows 用户加密保存。请核对域名。\n"
              "GRS 使用 Nano Banana 或 gpt-image-2 的接口格式。", foreground="#506079").pack(anchor="w", pady=10)
    profile, choices = row(create, "使用配置", names[0], names)
    modes = {"选区重绘": "selection", "整张画布": "canvas", "文生图 / 参考图": "text"}
    targets = {"自动": "auto", "仅保存 PNG": "file", "新建文档": "new", "智能对象图层": "layer"}
    mode, _ = row(create, "图源   ·   选区将发送外接矩形内的可见内容", "选区重绘", list(modes))
    target, _ = row(create, "输出   ·   自动模式文生图新开，其余贴回", "自动", list(targets))
    ttk.Label(create, text="提示词").pack(anchor="w", pady=(6, 3))
    prompt = tk.Text(create, height=5, width=44, wrap="word", relief="solid", borderwidth=1)
    prompt.pack(fill="x")
    refs = []
    ref_label = tk.StringVar(value="添加参考图（最多 4 张）")

    def pick():
        selected = filedialog.askopenfilenames(filetypes=[("Images", "*.png *.jpg *.jpeg *.webp")])
        if len(selected) > 4:
            return notice.set("最多选择 4 张参考图。")
        refs[:] = selected
        ref_label.set(f"已选 {len(refs)} 张，点此重选或取消清空" if refs else "添加参考图（最多 4 张）")

    ttk.Button(create, textvariable=ref_label, command=pick).pack(fill="x", pady=6)
    notice = tk.StringVar(value="请先保存配置。AI 命令行和 MCP 可独立运行。")
    ttk.Label(box, textvariable=notice, wraplength=410, foreground="#245890").pack(anchor="w", pady=10)

    def load(event=None):
        item = profile_store.public_profiles().get(name.get())
        if item:
            kind.set(item["kind"])
            base.set(item["base"])
            model.set(item["model"])
            key.set("")

    def save():
        try:
            profile_store.save_profile(*(v.get().strip() for v in (name, kind, base, model, key)))
            key.set("")
            choices["values"] = name_box["values"] = list(profile_store.public_profiles())
            profile.set(name.get().strip())
            notice.set("已在本机保存。现在可通过 AI 或生成图片页调用。")
            tabs.select(create)
        except Exception as exc:
            notice.set(str(exc))

    def poll(job):
        info = jobs.get(job)
        if info["state"] == "running":
            notice.set(info["stage"] + "…")
            root.after(1000, lambda: poll(job))
        else:
            button.config(state="normal")
            result = info.get("result", {})
            notice.set(info.get("error") or result.get("warning") or "已完成   ·   " + result["file"])

    def submit():
        try:
            source = modes[mode.get()]
            output = targets[target.get()]
            if profile.get() not in profile_store.public_profiles():
                raise ValueError("请先在接口设置页保存服务配置。")
            doc = photoshop_doc = None
            if source != "text" or output == "layer":
                doc = photoshop.current()
                if not doc:
                    raise ValueError("请先在 PS 中打开文档。")
                photoshop_doc = doc["id"]
            text = prompt.get("1.0", "end").strip()
            if not text:
                raise ValueError("请先填写提示词。")
            if not messagebox.askokcancel("确认提交", f"将向 {profile.get()} 提交{mode.get()}，"
                    f"附带 {len(refs)} 张参考图，可能产生费用。\n"
                    + (doc["name"] if doc else "") + "\n" + profile_store.public_profiles()[profile.get()]["base"]):
                return
            job = jobs.submit(prompt=text, profile=profile.get(), mode=source,
                              target=output, document_id=photoshop_doc, references=list(refs))
            button.config(state="disabled")
            poll(job["job_id"])
        except Exception as exc:
            notice.set(str(exc))

    name_box.bind("<<ComboboxSelected>>", load)
    load()
    ttk.Button(form, text="保存配置", command=save).pack(fill="x", ipady=4)
    button = ttk.Button(create, text="提交生成", command=submit)
    button.pack(fill="x", ipady=4)

    def open_output():
        engine.OUTPUT.mkdir(parents=True, exist_ok=True)
        os.startfile(engine.OUTPUT)

    ttk.Button(box, text="打开返图目录", command=open_output).pack(anchor="e")
    if profile_store.public_profiles():
        tabs.select(create)
        notice.set("可直接生成，或复制连接码到 Photoshop 面板。")
    root.mainloop()
    if httpd:
        httpd.shutdown()
        httpd.server_close()
