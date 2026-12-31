# Copyright 2027 洛天
# SPDX-License-Identifier: Apache-2.0
"""Opt-in integration check. Only modifies and closes its own temporary documents."""
from pathlib import Path
import tempfile
import time
from unittest.mock import patch
from http.server import ThreadingHTTPServer
import threading

import win32com.client
import pythoncom
from PIL import Image
import photoshop
import engine
from jobs import Jobs
import profile_store
from tests.test_canvas import Fake


def check():
    def js(code):
        pythoncom.CoInitialize()
        try:
            return win32com.client.GetActiveObject("Photoshop.Application").DoJavaScript(code)
        finally:
            pythoncom.CoUninitialize()
    original = photoshop.current()
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "临时回贴.png"
        im = Image.new("RGBA", (120, 80), (235, 150, 20, 255))
        im.paste((0, 0, 0, 0), (0, 0, 10, 80))
        im.save(path)
        doc = int(js("""(function(){
            var d=app.documents.add(UnitValue(480,'px'),UnitValue(320,'px'),300,
                'CanvasAI-test',NewDocumentMode.RGB,DocumentFill.WHITE,1,BitsPerChannelType.SIXTEEN);
            return String(d.id);
        })()"""))
        try:
            js("""(function(){
                var u=app.preferences.rulerUnits;
                try {
                    app.preferences.rulerUnits=Units.PIXELS;
                    app.activeDocument.selection.select([[40,50],[280,50],[160,210]]);
                } finally {app.preferences.rulerUnits=u;}
            })()""")
            for mode in ("selection", "canvas"):
                source = Path(folder) / (mode + ".png")
                state = photoshop.invoke("capture", id=doc, path=str(source), mode=mode, edge=2048)
                print(mode, state)
                assert state == photoshop.invoke("status")
                with Image.open(source) as inp:
                    assert inp.size == ((240, 160) if mode == "selection" else (480, 320)), inp.size
                    assert inp.mode in ("RGB", "RGBA")
                layer = photoshop.invoke("place", id=doc, path=str(path), state=state,
                                         mode=mode, layer="测试 · AI")
                assert int(layer) > 0
                info = js("""(function(){
                    var r=new ActionReference(), s=stringIDToTypeID;
                    r.putEnumerated(s('layer'),s('ordinal'),s('targetEnum'));
                    var d=executeActionGet(r), f=d.getObjectValue(s('smartObjectMore')).getList(s('transform'));
                    return [f.getDouble(0),f.getDouble(1),f.getDouble(4),f.getDouble(5),
                            d.getBoolean(s('hasUserMask')),app.activeDocument.channels.length].join(',');
                })()""")
                print("placed", info)
                assert info == ("40,50,280,210,true,3" if mode == "selection" else "0,0,480,320,false,3"), info
                assert photoshop.current()["selection"] == [40,50,280,210]
                try:
                    photoshop.invoke("place", id=doc, path=str(path), state=state, mode=mode, layer="stale")
                except RuntimeError as exc:
                    assert "变更" in str(exc)
                else:
                    raise AssertionError("stale state accepted")
            with (
                ThreadingHTTPServer(("127.0.0.1", 0), Fake) as fake,
                patch.object(profile_store, "CONFIG", Path(folder) / "test.json"),
                patch.object(engine, "OUTPUT", Path(folder) / "test-output"),
            ):
                fake.calls = []
                threading.Thread(target=fake.serve_forever, daemon=True).start()
                try:
                    base = f"http://127.0.0.1:{fake.server_port}"
                    profile_store.save_profile("default", "images", base, "test-image", "test-only")
                    jobs = Jobs()
                    task = jobs.submit(prompt="测试选区重绘", document_id=doc, mode="selection")
                    for _ in range(240):
                        outcome = jobs.get(task["job_id"])
                        if outcome["state"] != "running":
                            break
                        time.sleep(0.1)
                    assert outcome["state"] == "done", outcome
                    assert outcome["result"]["placed"], outcome
                    assert outcome["result"]["document_id"] == doc
                    assert fake.calls[0][0] == "/v1/images/edits"
                    assert Path(outcome["result"]["file"]).is_file()
                    again = engine.place_saved(outcome["result"]["file"], doc)
                    assert again["layer_id"] != outcome["result"]["layer_id"]
                    assert len(fake.calls) == 1
                    print("Local API -> worker -> Photoshop layer OK")
                finally:
                    fake.shutdown()
        finally:
            js("if (app.activeDocument.id===" + str(doc) + ") app.activeDocument.close(SaveOptions.DONOTSAVECHANGES);")
    assert photoshop.current() == original
    print("Photoshop integration OK")


if __name__ == "__main__":
    check()
