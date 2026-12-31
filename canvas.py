# Copyright 2027 洛天
# SPDX-License-Identifier: Apache-2.0
"""Command-line entry point. All results, including errors, are JSON."""
import argparse
import json
import sys
from pathlib import Path

import engine
import providers


def mcp_config():
    """Generate a client entry for this interpreter, without reading profiles."""
    return {
        "mcpServers": {
            "canvas_ai": {
                "command": sys.executable,
                "args": ["-X", "utf8", str(Path(__file__).resolve()), "mcp"],
            }
        }
    }


def main():
    parser = argparse.ArgumentParser(description="Canvas AI · Photoshop 第三方生图")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("status", help="查看活动文档及可用配置，不返回密钥")
    sub.add_parser("mcp", help="启动标准输入输出 MCP 服务")
    sub.add_parser("mcp-config", help="打印当前安装路径对应的 MCP 客户端配置")
    sub.add_parser("setup", help="启动本机设置和 PS 面板连接服务")
    place = sub.add_parser("place", help="将已生成的 PNG 贴到当前选区或画布，不访问生成服务")
    place.add_argument("--file", required=True)
    place.add_argument("--document-id", type=int, required=True)
    place.add_argument("--mode", choices=["selection", "canvas"], default="selection")
    place.add_argument("--layer", default="")
    gen = sub.add_parser("generate", help="生成并按指定方式交付")
    gen.add_argument("--prompt", required=True)
    gen.add_argument("--profile", default="default")
    gen.add_argument("--mode", choices=["text", "canvas", "selection"], default="text")
    gen.add_argument("--target", choices=["auto", "file", "new", "layer"], default="auto")
    gen.add_argument("--document-id", type=int)
    gen.add_argument("--ref", dest="references", action="append", help="参考图绝对路径，可重复")
    gen.add_argument("--ratio", choices=providers.RATIOS, default="auto")
    gen.add_argument("--size", choices=providers.SIZES, default="auto")
    gen.add_argument("--layer", default="")
    gen.add_argument("--dry-run", action="store_true", help="仅本地检查图源，不发送网络请求")
    args = vars(parser.parse_args())
    command = args.pop("command")
    if command == "mcp":
        from server import serve
        serve()
        return
    if command == "setup":
        from setup_ui import launch
        launch()
        return
    try:
        actions = {
            "status": engine.status,
            "place": engine.place_saved,
            "generate": engine.run,
            "mcp-config": mcp_config,
        }
        result = actions[command](**args)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except Exception as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    sys.exit(main())
