// Copyright 2027 洛天
// SPDX-License-Identifier: Apache-2.0
const el = id => document.getElementById(id);
function value(id) {
    const field = el(id);
    const options = field.querySelectorAll("sp-menu-item");
    if (options.length && field.selectedIndex >= 0 && field.selectedIndex < options.length)
        return options[field.selectedIndex].getAttribute("value");
    return field.value || "";
}
let active = null, profiles = {}, busy = false, connected = false;
let editing = false;
function toggleOptions() {
    editing = !editing;
    el("compose").style.display = editing ? "none" : "block";
    el("options").style.display = editing ? "block" : "none";
    el("toggle").textContent = editing ? "生图" : "参数";
    update();
}
function show(text) { el("message").textContent = text; }
function fill(id, items, selected) {
    const menu = el(id);
    while (menu.firstChild) menu.removeChild(menu.firstChild);
    for (const item of items) {
        const entry = document.createElement("sp-menu-item");
        entry.setAttribute("value", item);
        entry.textContent = item === "auto" ? "自动" : item;
        if (item === selected) entry.setAttribute("selected", "");
        menu.appendChild(entry);
    }
    menu.parentNode.selectedIndex = items.indexOf(selected);
}
function update() {
    const cfg = profiles[value("profile")];
    el("workspace").style.display = connected ? "block" : "none";
    const opts = [value("ratio"), value("size")].filter(v => v && v !== "auto");
    el("model").textContent = cfg ? [cfg.model, ...opts].join(" · ") : "请配置服务";
    el("destination").textContent = cfg ? cfg.model + "  ·  " + cfg.base : "请先在桌面端保存配置，再刷新。";
    el("run").disabled = busy || !connected || !cfg;
    const mode = value("mode");
    el("hint").textContent = (mode === "selection" ? "发送选区外接矩形内的可见内容。" :
        mode === "canvas" ? "发送整张可见画布。" : "仅发送提示词。") + "可能收费。";
}
async function api(path, data = {}) {
    let res;
    try {
        res = await fetch("http://localhost:37651/" + path, {
            method: "POST", headers: { "Content-Type": "application/json", "X-Canvas-Code": value("code").trim() },
            body: JSON.stringify(data)
        });
    } catch (_) { throw Error("本机服务未连接，请运行「启动配置」并重新配对。"); }
    const body = await res.json();
    if (!res.ok) throw Error(body.error || "请求失败");
    return body;
}
async function refresh() {
    try {
        const state = await api("status");
        const previous = value("profile");
        profiles = state.profiles;
        active = state.document;
        connected = true;
        fill("profiles", Object.keys(profiles), profiles[previous] ? previous : Object.keys(profiles)[0]);
        const docName = active && active.name.length > 16 ? active.name.slice(0, 7) + "…" + active.name.slice(-7) : active && active.name;
        el("status").textContent = active ? docName + " · " + active.width + "×" + active.height +
            (active.selection ? " · 有选区" : " · 无选区") : "已连接，未打开文档";
        el("status").title = active ? active.name : "";
        el("connection").style.display = "none";
        if (!busy) show("");
    } catch (e) {
        connected = false;
        el("connection").style.display = "flex";
        el("connection").style.flexDirection = "column";
        el("status").textContent = "等待连接";
        show(e.message);
    }
    update();
}
async function run() {
    if (busy || !connected) return;
    const prompt = value("prompt").trim();
    if (!prompt) return show("请先输入提示词。");
    const mode = value("mode"), target = value("target");
    if (mode === "selection" && (!active || !active.selection)) return show("请在 PS 建立选区后点刷新。");
    if ((!active && mode !== "text") || (!active && target === "layer")) return show("请打开文档后刷新。");
    busy = true;
    update();
    show("正在提交…");
    let job;
    try {
        job = await api("generate", { prompt, mode, target, profile: value("profile"),
            ratio: value("ratio"), size: value("size"), document_id: active ? active.id : null });
        while (true) {
            await new Promise(resolve => setTimeout(resolve, 1300));
            const info = await api("result", job);
            if (info.state === "failed") { show(info.error); break; }
            if (info.state === "done") {
                const r = info.result;
                if (r.placed) await refresh();
                show((r.warning || (r.placed ? "已置入 Photoshop" : "已保存")) + "\n" + r.file);
                break;
            }
            show(info.stage + "…");
        }
    } catch (e) {
        show(e.message + (job ? " 请检查返图目录，避免重复提交。" : ""));
    } finally { busy = false; update(); }
}
fill("ratios", ["auto", "1:1", "2:3", "3:2", "3:4", "4:3", "9:16", "16:9"], "auto");
fill("sizes", ["auto", "1K", "2K", "4K"], "auto");
for (const id of ["connect", "refresh"]) el(id).addEventListener("click", refresh);
for (const id of ["profile", "mode", "ratio", "size"]) el(id).addEventListener("change", update);
for (const id of ["toggle", "back"]) el(id).addEventListener("click", toggleOptions);
el("run").addEventListener("click", run);
update();
