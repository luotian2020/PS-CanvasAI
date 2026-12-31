# 贡献指南

按 [README](README.md) 创建虚拟环境并安装依赖。请使用模拟服务测试协议，不要提交真实密钥、个人路径、用户文档、面板连接码、服务返回的签名链接或原始请求日志。

## 代码结构

| 路径 | 职责 |
| --- | --- |
| `canvas.py`、`server.py` | 命令行、MCP 服务和客户端配置输出。 |
| `engine.py`、`jobs.py` | 参数校验、取图、保存、回贴和进程内任务管理。 |
| `profile_store.py` | Windows DPAPI、本地档案和对外公开字段。 |
| `providers.py` | Images、Gemini、GRS 协议适配，HTTP 请求和图片校验。 |
| `photoshop.py`、`photoshop.jsx` | COM 连接、文档状态、临时副本取图和智能对象置入。 |
| `setup_ui.py`、`local_panel.py`、`panel/` | 桌面窗口、回环服务和 UXP 前端。 |
| `tests/`、`scripts/` | 离线测试、可选集成测试、面板安装和源码打包。 |

增加协议时，在 `providers.py` 中增加适配器并登记到 `_ADAPTERS`，在 `tests/test_canvas.py` 覆盖请求格式、错误处理和认证头。不要把服务密钥传给第三方图片下载地址。修改图源或回贴时同步更新 CLI、MCP、桌面和面板的参数说明。

## 验证

在项目根目录打开 PowerShell：

```powershell
$canvasPython = ".\.venv\Scripts\python.exe"
& $canvasPython -X utf8 -m unittest discover -v
& $canvasPython -X utf8 -m tests.test_mcp
```

第一条测试命令使用临时档案、回环模拟服务及模拟响应。第二条启动真实 stdio 子进程，在空配置目录中检查工具列表和离线任务；可查询当前 PS 状态，不修改文档。两条命令都不需要供应商密钥。若已安装 Node.js，还可运行 `node --check panel/panel.js`。

**可选 Photoshop 集成测试**：保存工作，打开 Photoshop，测试过程中不要切换文档。运行 `& $canvasPython -X utf8 -m tests.test_photoshop`。会创建并关闭临时文档，验证非矩形选区、透明边缘、智能对象、历史状态保护及本地模拟回贴，不请求真实服务。

## 准备源码包

运行 `& $canvasPython -X utf8 scripts/build_source.py`。版本来自 `panel/manifest.json`，压缩包位于 `dist/`。只收录脚本明确列出的文件；添加新模块时同步维护清单。发布前将 ZIP 解压到新目录，复跑离线测试并复核差异、署名和敏感信息。不要直接压缩整个工作目录。

提交变更请说明用途、影响范围与验证结果。涉及面板的变更请注明 PS 版本及面板尺寸，截图先移除文档名、图像与连接码。
