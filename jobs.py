# Copyright 2027 洛天
# SPDX-License-Identifier: Apache-2.0
"""One job at a time per process. The API never retries billable calls."""
import threading
import uuid

import engine


class Jobs:
    def __init__(self):
        self.lock = threading.Lock()
        self.items = {}

    def submit(self, **kwargs):
        job = uuid.uuid4().hex
        with self.lock:
            if any(i["state"] == "running" for i in self.items.values()):
                raise ValueError("已有任务正在执行，请等待它完成。")
            if len(self.items) >= 100:
                del self.items[next(iter(self.items))]
            self.items[job] = dict(state="running", stage="准备中")
        threading.Thread(target=self._run, args=(job, kwargs), daemon=False).start()
        return {"job_id": job}

    def _run(self, job, kwargs):
        def change(**params):
            with self.lock:
                self.items[job].update(params)
        try:
            result = engine.run(progress=lambda stage: change(stage=stage), **kwargs)
            change(state="done", stage="已完成", result=result)
        except Exception as exc:
            change(state="failed", stage="失败", error=str(exc))

    def get(self, job):
        with self.lock:
            if job not in self.items:
                raise ValueError("任务不存在或服务已重启。")
            return dict(self.items[job])
