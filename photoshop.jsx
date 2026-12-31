// Copyright 2027 洛天
// SPDX-License-Identifier: Apache-2.0
// The caller injects only JSON literals. No jobs can supply executable code.
(function (job) {
    var c = charIDToTypeID, s = stringIDToTypeID;
    var oldUnits = app.preferences.rulerUnits, oldDialogs = app.displayDialogs;
    function px(v) { return Math.round(v.as("px")); }
    function selection(doc) {
        try {
            var b = doc.selection.bounds;
            return [px(b[0]), px(b[1]), px(b[2]), px(b[3])];
        } catch (_) { return []; }
    }
    function historyId() {
        var ref = new ActionReference();
        ref.putEnumerated(c("HstS"), c("Ordn"), c("Trgt"));
        return executeActionGet(ref).getInteger(s("ID"));
    }
    function state(doc) {
        return [doc.id, px(doc.width), px(doc.height), historyId(), selection(doc).join(","),
                encodeURIComponent(doc.name)].join("|");
    }
    function capture(doc, box) {
        var tmp = doc.duplicate("CanvasAI Input", true);
        try {
            tmp.selection.deselect();
            if (job.mode === "selection") tmp.crop(box);
            if (tmp.mode !== DocumentMode.RGB) tmp.changeMode(ChangeMode.RGB);
            if (tmp.bitsPerChannel !== BitsPerChannelType.EIGHT)
                tmp.bitsPerChannel = BitsPerChannelType.EIGHT;
            try { tmp.convertProfile("sRGB IEC61966-2.1", Intent.RELATIVECOLORIMETRIC, true, false); }
            catch (_) {}
            var scale = job.edge / Math.max(px(tmp.width), px(tmp.height));
            if (scale < 1) tmp.resizeImage(UnitValue(Math.max(1, Math.round(px(tmp.width)*scale)), "px"),
                UnitValue(Math.max(1, Math.round(px(tmp.height)*scale)), "px"), null, ResampleMethod.BICUBIC);
            var opts = new PNGSaveOptions();
            opts.compression = 3;
            tmp.saveAs(new File(job.path), opts, true, Extension.LOWERCASE);
        } finally {
            tmp.close(SaveOptions.DONOTSAVECHANGES);
            app.activeDocument = doc;
        }
    }
    // Use the smart object's corners. Pixel bounds can exclude transparent margins.
    function frame() {
        var ref = new ActionReference();
        ref.putEnumerated(c("Lyr "), c("Ordn"), c("Trgt"));
        var corners = executeActionGet(ref).getObjectValue(s("smartObjectMore")).getList(s("transform"));
        return [corners.getDouble(0), corners.getDouble(1), corners.getDouble(4), corners.getDouble(5)];
    }
    function place(doc, box) {
        var saved = null;
        if (selection(doc).length) {
            saved = doc.channels.add();
            doc.selection.store(saved);
            doc.activeChannels = doc.componentChannels;
            doc.selection.deselect();
        }
        doc.activeLayer = doc.layers[0];
        var first = doc.activeLayer;
        var desc = new ActionDescriptor();
        desc.putPath(c("null"), new File(job.path));
        desc.putEnumerated(c("FTcs"), c("QCSt"), c("Qcsa"));
        executeAction(c("Plc "), desc, DialogModes.NO);
        var layer = doc.activeLayer;
        if (layer.id === first.id || layer.kind !== LayerKind.SMARTOBJECT)
            throw Error("未创建智能对象");
        if (doc.layers[0].id !== layer.id) layer.move(first, ElementPlacement.PLACEBEFORE);
        layer.name = job.layer;
        var f = frame();
        layer.resize(100*(box[2]-box[0])/(f[2]-f[0]), 100*(box[3]-box[1])/(f[3]-f[1]), AnchorPosition.MIDDLECENTER);
        f = frame();
        layer.translate(UnitValue(box[0]-f[0],"px"),UnitValue(box[1]-f[1],"px"));
        if (saved) {
            doc.selection.load(saved);
            if (job.mode === "selection") {
                var mask = new ActionDescriptor(), at = new ActionReference();
                mask.putClass(c("Nw  "), c("Chnl"));
                at.putEnumerated(c("Chnl"), c("Chnl"), c("Msk "));
                mask.putReference(c("At  "), at);
                mask.putEnumerated(c("Usng"), c("UsrM"), c("RvlS"));
                executeAction(c("Mk  "), mask, DialogModes.NO);
                doc.selection.load(saved);
            }
            saved.remove();
            doc.activeChannels = doc.componentChannels;
        }
        return layer.id;
    }
    try {
        app.preferences.rulerUnits = Units.PIXELS;
        app.displayDialogs = DialogModes.NO;
        if (job.op === "open") return String(app.open(new File(job.path)).id);
        if (!app.documents.length) return "none";
        var doc = app.activeDocument, before = state(doc);
        if (job.op === "status") return before;
        if (job.id && doc.id !== job.id) throw Error("当前文档已切换，请重新确认目标");
        var box = job.mode === "selection" ? selection(doc) : [0,0,px(doc.width),px(doc.height)];
        if (!box.length) throw Error("请先在 Photoshop 中建立选区");
        if (job.op === "capture") {
            capture(doc, box);
            return before;
        }
        if (job.op !== "place" || before !== job.state)
            throw Error("文档或选区已变更，已暂停回贴");
        var start = doc.activeHistoryState, result, problem;
        function commit() {
            try { result = place(doc, box); }
            catch (e) { problem = e; }
        }
        doc.suspendHistory("Canvas AI · 置入生成图", "commit()");
        if (problem || !result) {
            doc.activeHistoryState = start;
            throw problem || Error("置入未完成");
        }
        return String(result);
    } catch (e) {
        return "error|" + e.message + " (JSX " + e.line + ")";
    } finally {
        app.preferences.rulerUnits = oldUnits;
        app.displayDialogs = oldDialogs;
    }
})(__JOB__)
