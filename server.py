# Copyright 2027 洛天
# SPDX-License-Identifier: Apache-2.0
from typing import Literal

import engine
from jobs import Jobs


def serve():
    try:
        from mcp.server.mcpserver import MCPServer
    except ImportError:
        from mcp.server.fastmcp import FastMCP as MCPServer
    mcp = MCPServer("PS-CanvasAI")
    jobs = Jobs()

    @mcp.tool()
    def canvas_status() -> dict:
        """查看当前 Photoshop 文档 ID、选区以及本机已配服务档案。不读取密钥。"""
        return engine.status()

    @mcp.tool()
    def canvas_generate(prompt: str, profile: str = "default",
                        mode: Literal["text", "canvas", "selection"] = "text",
                        target: Literal["auto", "new", "layer", "file"] = "auto",
                        document_id: int | None = None, references: list[str] | None = None,
                        ratio: Literal["auto", "1:1", "2:3", "3:2", "3:4", "4:3", "9:16", "16:9"] = "auto",
                        size: Literal["auto", "1K", "2K", "4K"] = "auto",
                        layer: str = "", dry_run: bool = False) -> dict:
        """提交第三方生图任务，可能收费。先用 canvas_status 确认服务与文档。
        text 文生图，canvas 发送可见画布，selection 发送选区外接矩形并按原选区蒙版回贴。
        仅在用户授权后上传。参考图需为本机绝对路径。auto 默认文生图新开，其他新建智能对象。
        dry_run 只检查图源。返回 job_id，用 canvas_result 查结果，勿重复提交。
        """
        if (mode != "text" or target == "layer") and document_id is None:
            raise ValueError("请从 canvas_status 取得 document_id。")
        return jobs.submit(prompt=prompt, profile=profile, mode=mode, target=target,
                           document_id=document_id, references=references, ratio=ratio,
                           size=size, layer=layer, dry_run=dry_run)

    @mcp.tool()
    def canvas_result(job_id: str) -> dict:
        """查看生成进度与文件路径。running 时隔几秒再查，done 时检查 placed 与 warning。"""
        return jobs.get(job_id)

    @mcp.tool()
    def canvas_place(file: str, document_id: int, mode: Literal["selection", "canvas"] = "selection",
                     layer: str = "") -> dict:
        """把 output 中的 PNG 贴到当前选区或画布，不发起网络请求。先确认当前目标文档和选区。"""
        return engine.place_saved(file, document_id, mode, layer)

    mcp.run(transport="stdio")
