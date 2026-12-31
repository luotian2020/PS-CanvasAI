# Copyright 2027 洛天
# SPDX-License-Identifier: Apache-2.0
"""Launch a real stdio subprocess and submit a no-network task."""
import asyncio
import json
import sys
import tempfile
from pathlib import Path

from mcp import ClientSession, StdioServerParameters, stdio_client


async def check():
    with tempfile.TemporaryDirectory() as folder:
        await check_stdio(folder)


async def check_stdio(folder):
    server = StdioServerParameters(command=sys.executable, env={"LOCALAPPDATA": folder},
        args=["-X", "utf8", str(Path(__file__).resolve().parents[1] / "canvas.py"), "mcp"])
    async with stdio_client(server) as streams, ClientSession(*streams) as client:
        await client.initialize()
        tools = await client.list_tools()
        names = [t.name for t in tools.tools]
        print(names)
        assert set(names) == {"canvas_status", "canvas_generate", "canvas_result", "canvas_place"}

        async def call(name, args):
            reply = await client.call_tool(name, args)
            text = reply.content[0].text
            assert not getattr(reply, "is_error", False), text
            return json.loads(text)

        status = await call("canvas_status", {})
        assert status["profiles"] == {} and "document" in status
        job = await call("canvas_generate", {"prompt": "离线接口测试", "dry_run": True})
        for _ in range(50):
            result = await call("canvas_result", job)
            if result["state"] != "running":
                break
            await asyncio.sleep(0.1)
        assert result["state"] == "done" and result["result"]["dry_run"], result
        assert not result["result"]["configured"]
        print("MCP stdio OK")


if __name__ == "__main__":
    asyncio.run(check())
