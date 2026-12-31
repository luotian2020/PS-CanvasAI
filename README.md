# PS-CanvasAI

**专为 AI 助手设计的 Photoshop 自动生图插件。** 你只需选中要修改的区域，说清想要的效果。AI 就能通过 MCP 调用第三方生图服务，自动审阅生成结果、调整提示词和参数，再把选中的图片贴回 Photoshop 的独立智能对象图层。

**已经过 GPT 6.3 Astra 实测。** 支持 Windows 上的 Photoshop，提供 MCP、命令行、桌面窗口和 UXP 面板四种入口。

**Copyright 2027 洛天** · [Apache-2.0](LICENSE) · [贡献指南](CONTRIBUTING.md) · [安全与隐私](SECURITY.md)

## 一键复制给 Agent 安装

在 **Windows** 上，点击下方代码块右上角的复制按钮，把整段发给能操作本机文件和终端的 AI Agent。**这是给 Agent 的指令，不要直接粘贴到 PowerShell。** 想自己安装？跳到[手动安装](#手动安装)。

```text
请在我的 Windows 电脑上实际安装 PS-CanvasAI，并接入当前 Agent 的 MCP。
仓库：https://github.com/luotian2020/PS-CanvasAI.git

1. 检查 Git、Python 3.11+（含 Tk）和 Photoshop。优先复用已有安装；
   否则克隆到当前用户可写的固定目录。没有 Git 可下载仓库 ZIP 解压。
   阅读 README.md，检查安装脚本。不要覆盖已有项目、配置或返图。
2. 在项目根目录创建或复用 .venv，用其中的 Python 安装 requirements.txt。
   以下 python 均指项目内的 .venv\Scripts\python.exe。
3. 运行 python -X utf8 canvas.py mcp-config，按当前客户端支持的方式
   注册或核对 canvas_ai。保留其他 MCP 服务；若同名配置指向别处，先问我。
4. 运行 python -X utf8 -m tests.test_mcp 做离线自检。客户端加载后，
   再调用 canvas_status 验证接入。若需重启客户端，请告诉我如何重启和复查。
5. 如果已安装 Photoshop，也请安装 UXP 面板。先用 -WhatIf 预览
   .\scripts\install-panel.ps1 的目标。多版本时让我选择；需要提权或
   退出 PS 时先征得我同意。没有 PS 或面板暂时装不了，仍请完成 MCP 接入。
6. 最后告诉我安装目录、MCP 和面板各自的验证结果，打开“启动配置.cmd”，
   引导我在本机填写服务配置并连接面板。不要索要、读取或输出 API Key。
   本次仅安装和离线验证，不上传图片、不真实生图、不产生生图费用。
```

**安装后，你只需要做两件事：**

1. **配置生图服务**：在「启动配置」窗口选协议，填写服务商的 API 根地址、模型 ID 和密钥，保存为 `default`。已有可用配置可跳过。密钥只在本机填写，不要发给 Agent。
2. **检查连接**：让 Agent 执行「调用 `canvas_status`，只检查配置和当前文档，不生图」。能看到 `default` 就说明 Agent 已接入并能读取配置；没打开 PS 文档时，`document` 为 `null` 属正常情况。这一步不会验证服务商密钥或余额。

只用 Agent 时无需打开面板。想在 PS 里手动操作，可按[面板连接说明](#photoshop-面板可选)复制连接码配对。

## 让 AI 先审图，再回贴

例如，在 Photoshop 里选中一盏路灯，然后告诉 AI：

> 把路灯换成暖黄色宫灯，保留原来的透视和夜景氛围。允许上传当前选区外接矩形内的可见内容，最多生成两张。先检查灯笼的大小、光源方向和边缘衔接。如果第一张合适就直接贴回；否则调整提示词再生成一次，选更自然的一张。两张都不合适就停下来告诉我。

1. **自动生图**：AI 核对活动文档和选区，以 `mode=selection`、`target=file` 生成候选 PNG，审阅前不改动原图层。
2. **自动审阅与调整**：AI 打开 `canvas_result` 返回的本地图片，对照要求检查画面。比如发现灯光过曝，就补充「保留灯罩纹理，减弱光晕」，在授权次数内再生成。
3. **选优回贴**：AI 再次核对目标文档和选区，用 `canvas_place` 将选中的 PNG 作为智能对象贴回，并按当前选区创建蒙版。回贴已有图片无需再次生成。

自动审阅和调整由支持看图、读取本地文件和调用工具的 AI 助手执行。插件负责取图、生图和回贴，不内置审图模型。每次重新生成都可能收费；请在指令中明确上传范围和生成次数上限。

## 手动安装

需要 Windows、Python 3.11+（含 Tk）和可写的项目目录。选区、画布和回贴功能需要先打开 Photoshop。面板声明的最低主机版本为 25.0，已在 Photoshop 2026 验证过基本流程。纯文本生成并仅保存文件不需要启动 PS。

点击仓库的 **Code → Download ZIP**，解压到固定目录，在包含 `canvas.py` 的文件夹中打开 PowerShell。也可以先用 Git 下载：

```powershell
git clone https://github.com/luotian2020/PS-CanvasAI.git
cd PS-CanvasAI
```

接着创建虚拟环境、安装依赖并离线试跑：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -X utf8 canvas.py generate --mode text --target file --prompt "离线检查" --dry-run
```

看见 `"dry_run": true` 即表示入口正常。首次运行的 `"configured": false` 表示尚未保存服务配置。此检查不联网、不验证余额，也不会生成图片。

1. 双击 **启动配置.cmd**。脚本优先使用项目的 `.venv`，找不到时使用 PATH 中的 Python。
2. 保留配置名 `default`，选择协议，填写可信的 API 根地址、模型 ID 和自己的密钥，点击「保存配置」。本项目不附带密钥、服务或额度。
3. 在「生成图片」选择图源和输出，或[接入 MCP](#让-ai-通过-mcp-调用)。仅使用命令行和 MCP 时可以关闭配置窗口。

**点击提交或移除 `--dry-run` 会请求第三方服务，可能扣费。** 选区模式发送的是外接矩形，不规则选区以外的内容也可能被上传。请先隐藏不希望发送的图层。

## 服务协议

| 协议 | 根地址与模型 | 行为 |
| --- | --- | --- |
| images | 第三方 Images 兼容网关，可带 /v1。填写网关实际开放的模型 ID | 无图时调用 /v1/images/generations，有图时走 /v1/images/edits，使用 multipart 的 image[] 字段。支持 b64_json 和 HTTPS 图片 URL。 |
| gemini | Gemini 兼容网关，可带 /v1beta，模型名不带 models/ | 使用 generateContent 和 inlineData。兼容网关采用 Bearer，Google 官方域名采用 x-goog-api-key。 |
| grs | GRS 根地址，示例模型 nano-banana-pro 或 gpt-image-2 | 支持签名上传、/v1/draw/nano-banana 或 /v1/draw/completions，接收同步 JSON 或 SSE 最终结果。 |

请只填写可信的服务根地址，勿将密钥写在 URL 里。仅本机回环地址可使用 HTTP 和空密钥。模型、额度、支持的图片尺寸以你实际接入的服务为准。当前不轮询仅返回异步任务 ID 的渠道，不包含 ComfyUI 或 RunningHub 工作流。

## 让 AI 通过 MCP 调用

运行以下命令打印适配当前 Python 和项目目录的 stdio 配置：

```powershell
.\.venv\Scripts\python.exe -X utf8 canvas.py mcp-config
```

把返回的 `canvas_ai` 项合并到客户端的 `mcpServers` 中，保留已有服务。其他格式的客户端可直接使用相同的 `command` 和 `args`。也可手动修改 [示例配置](mcp.example.json) 中的两处绝对路径。移动项目后重新生成。配置输出包含本机路径，不要提交到仓库。

| 工具 | 调用方式 |
| --- | --- |
| `canvas_status` | 检查服务档案、当前 `document.id` 和选区。 |
| `canvas_generate` | 传 `prompt`、`mode`、`target` 等，操作文档时传 `document_id`。先用 `dry_run: true` 试跑。提交后得到 `job_id`。 |
| `canvas_result` | 在同一进程用 `job_id` 查询，直至 `done` 或 `failed`。检查 `result.file`、`placed` 和 `warning`。 |
| `canvas_place` | 确认目标后传 `file`、`document_id` 和 `mode`，将 output 中的 PNG 贴到选区或画布，不再发起生成。 |

示例指令：「检查当前 PS 文档，把选区里的路灯换成暖黄色宫灯，保持透视和环境光。先离线试跑，等我确认上传范围和费用后再生成一张，贴回新图层。」

## Photoshop 面板（可选）

无需为 MCP 安装面板。使用面板时，先保存工作并退出 Photoshop，任选一种方式安装：

- **手动**：在 Photoshop 安装目录的 `Plug-ins` 下创建 `local.canvasai.photoshop` 文件夹，将 `panel/` 中的 `manifest.json`、`index.html`、`panel.js` 直接放入该文件夹。
- **脚本**：运行 **更新PS面板.cmd**，首次安装和更新均可。自动检测 Program Files 下的单个 Photoshop 安装。若无写入权限，检查脚本后用管理员权限运行。多版本或自定义安装可使用下面的命令，先预览，确认后去掉 `-WhatIf`。如果脚本被系统策略阻止，请使用手动方式。

```powershell
.\scripts\install-panel.ps1 -PhotoshopDir "C:\Program Files\Adobe\Adobe Photoshop 2026" -WhatIf
```

启动 Photoshop，在「增效工具 → Canvas AI → Canvas AI · 生图」中打开面板。运行 **启动配置.cmd**，复制连接码并粘贴至面板，保持配置窗口打开。换文档或选区后点击「刷新」。在「参数」页选择配置、比例和分辨率；额外参考图请用桌面、命令行或 MCP。卸载时退出 PS，仅移除上述插件专用目录；本地配置和返图不会随之删除。

## 命令行

以下示例在项目根目录运行，先指定虚拟环境解释器。CLI 同步返回 JSON，不需要轮询。示例中的 `123` 需要替换成当前文档 ID。

```powershell
$canvasPython = ".\.venv\Scripts\python.exe"
& $canvasPython -X utf8 canvas.py status
& $canvasPython -X utf8 canvas.py generate --mode selection --document-id 123 --prompt "替换为暖黄色宫灯" --dry-run
& $canvasPython -X utf8 canvas.py place --file ".\output\已有文件.png" --mode selection --document-id 123
```

- --target 可选 auto、file、new、layer。--mode 可选 text、canvas、selection。--profile 默认为 default。--ref 可重复四次，传入本地绝对路径。
- --ratio 支持 auto、1:1、3:2、2:3、4:3、3:4、16:9、9:16。Images 协议按横、竖、方形映射到 1536x1024、1024x1536 或 1024x1024，auto 由服务商决定。
- --size 可选 auto、1K、2K、4K。影响输入图长边，也作为 Gemini 和 GRS Nano Banana 的输出尺寸请求。Images 与 GRS gpt-image-2 不接收这项输出参数。

## 回贴与限制

- **文生图**默认新开 PNG，可以附加 1–4 张 PNG、JPEG 或 WebP 参考图。有参考图时会发给服务商。
- **画布**发送当前可见合成图。**选区**发送选区外接矩形内的可见合成图，包含矩形内位于不规则选区之外的像素。请先隐藏不希望发送的内容。回贴时使用原选区创建蒙版。此模式不向服务商发送单独的 inpaint 遮罩。
- 截图在临时副本上处理，转成 8 位 PNG，默认最长边 2048。支持 RGB 文档，已用 Photoshop 2026 的 16 位 RGB 文档测试。返图总会先写入本目录下的 **output**，然后按需置入顶层智能对象。会将结果缩放到原矩形，比例不合时可能拉伸。插件不自动保存或覆盖 PSD。
- 等待时若活动文档、尺寸、名称、历史记录或选区边界发生变化，会保留 PNG 并报告回贴失败。确认目标后可用 place 命令重新贴回，无需再次请求服务。切换画板、隐藏图层、裁剪等操作前建议先等回贴完成。
- 桌面端和 MCP 各自的任务队列一次处理一项任务，独立 CLI 进程之间不互斥。请勿重复提交。断网或超时后应先查服务商任务记录。关闭面板不代表第三方已取消任务。

MCP 任务记录仅保存在当前服务进程，最多 100 条。服务重启后请先检查 `output/` 和服务商任务记录，不要直接重新提交。

## 开发与许可

[贡献指南](CONTRIBUTING.md) 包含模块分工、测试命令和源码打包流程。本项目采用 [Apache License 2.0](LICENSE)，署名见 [NOTICE](NOTICE)。第三方服务、模型及 Photoshop 不随源码分发。
