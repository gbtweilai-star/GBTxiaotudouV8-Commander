---
name: nologin-tools
description: "nologin-tools · 免登录隐私工具集与自动化平替中心"
---
# nologin-tools · 免登录隐私工具集与自动化平替中心

> 原生集成自 [nologin.tools](https://nologin.tools/zh)（开放 API + MCP 协议 + CADES 2.0 评测体系），收录 **460+ 款实机核验的免登录、零注册、纯本地端侧处理的 Web 工具**，覆盖 11 大核心分类与 760+ 款商业付费软件平替，内置 15 款端到端自动化流水线配方，提供本地离线高速数据库与原生 CLI，实现真正**无限制、零门槛、隐私绝对安全**的无限自动化使用能力。

---

## 核心定位与使用时机

当遇到以下需求或场景时，使用本技能：
1. **遭遇注册墙 / 付费墙**：用户使用或提及商业收费软件（如 Photoshop, Canva, Miro, Figma, Zoom, Acrobat, WeTransfer, Notion 等）或提示“需要找一个免费免注册的工具/平替”时。
2. **敏感数据隐私保护（气隙级别/零上传）**：需要处理敏感 PII、API 密钥、JWT 凭证、商业合同 PDF、代码 AST 等，要求**“绝不上传到远程服务器、100% 在本地浏览器内存 WebAssembly/Web Workers 处理”**。
3. **免登录多工具流水线编排**：需要多步骤完成复合任务（如录音剪辑音频制作、PDF 深度脱敏与加密传输、矢量图标精简为 Web 资产、在线无账号快速会议等）。
4. **自动化唤起与工作区集成**：在 Agent 执行过程中，自动查找对应功能的工具 URL、参数规范、实测工作流，并通过系统浏览器或 DSH 边栏自动打开工具供用户即开即用。

---

## 运行模式与无限使用保障

1. **本地离线全量缓存（100% 无限使用）**：
   - 技能内置已同步的 `data/tools_cache.json`（460 款工具完整 CADES 评测与技术规格）、`data/workflows_cache.json`（15 条流水线）与 `data/alternatives_map.json`（反向平替映射）。
   - 本地查询耗时 `<10ms`，无需网络、无 API 调用次数上限（Rate Limit 免疫），真正做到永久离线、无限次调用。
2. **在线双模热更新**：
   - 支持通过 `sync` 命令随时从官方开放 API（`https://nologin.tools/api/v1/`）同步最新收录的工具及安全评测。

---

## CLI 命令与自动化调用面

脚本路径：`<skill_dir>/nologin_cli.py`  
推荐通过当前环境的 Python 运行：`python <path-to>/nologin_cli.py <command> [args]`

### 1. 平替搜索 (`alt` / `alternatives`)
根据商业封闭 SaaS、付费软件或功能关键词，秒级匹配已验证的高分免登录本地平替：
```bash
# 查找 Photoshop 平替
python skills/nologin-tools/nologin_cli.py alt Photoshop

# 查找 Canva / Miro / Acrobat 等平替（支持以 JSON 格式输出供 Agent 解析）
python skills/nologin-tools/nologin_cli.py alt Canva -n 3 --json
python skills/nologin-tools/nologin_cli.py alt Miro
python skills/nologin-tools/nologin_cli.py alt Acrobat
```

### 2. 多维工具搜索 (`search`)
按任务关键词、分类、纯端侧属性、离线能力等精确筛选：
```bash
# 搜索 PDF 相关工具
python skills/nologin-tools/nologin_cli.py search pdf

# 仅筛选纯本地端侧处理（零上传）的设计类工具
python skills/nologin-tools/nologin_cli.py search -c Design --client-side

# 筛选支持离线 PWA 运行且已开源的开发工具
python skills/nologin-tools/nologin_cli.py search -c Development --offline --open-source

# 搜索音频剪辑工具
python skills/nologin-tools/nologin_cli.py search "audio trimmer"
```

支持的分类（`--category` / `-c`）：
- `AI`：免登录 AI 探索、Prompt 工具、本地大模型交互
- `Design`：图像编辑、矢量白板、压缩优化、SVG 查看
- `Writing`：Markdown 写作、语法纠错、可读性检测、匿名发布
- `Development`：正则调试、JSON/AST 解析、格式转换、API 调试
- `Productivity`：PDF 转换合并、番茄钟、计时器、多功能计算器
- `Media`：音频波形剪辑、格式转换、GIF 制作、和弦解析
- `Privacy`：数据泄露核验、临时邮箱、浏览器指纹与泄漏检测
- `Data`：DuckDB-WASM 内存 SQL、CSV 清洗、图表生成
- `Communication`：点对点加密协作、即时临时剪贴板、P2P 传输
- `Education`：函数与微积分图形计算、物理交互仿真、动态几何
- `Finance`：储蓄计算器、独立财务规划、复利模型

### 3. 工具深度安全评测与规格查看 (`inspect` / `info`)
查看工具的 CADES 评测得分、隐私核验结论、实测 Benchmark、优势局限与官方直达链接：
```bash
python skills/nologin-tools/nologin_cli.py inspect excalidraw-com
python skills/nologin-tools/nologin_cli.py inspect photopea-com
```

### 4. 端到端多工具组合流水线 (`workflow` / `workflows`)
获取官方推荐的多工具串联解决方案，包含各步骤输入输出格式与专家技巧：
```bash
# 列出全部 15 条流水线
python skills/nologin-tools/nologin_cli.py workflow

# 查看指定工作流（如播客制作、PDF脱敏、矢量图形转换）
python skills/nologin-tools/nologin_cli.py workflow private-podcast-production
python skills/nologin-tools/nologin_cli.py workflow secure-document-redaction
```

### 5. 快速打开工具 (`open` / `launch`)
在系统默认浏览器中一键打开对应工具工作台或其官方审计证书页：
```bash
# 打开 Excalidraw 画布
python skills/nologin-tools/nologin_cli.py open excalidraw-com

# 打开安全评测档案页
python skills/nologin-tools/nologin_cli.py open photopea-com --audit
```

### 6. 全量同步离线库 (`sync`)
拉取最新收录工具、更新评分与反向平替映射：
```bash
python skills/nologin-tools/nologin_cli.py sync
```

---

## 常用高分平替速查表

| 商业/付费工具 | 推荐免登录平替 | 评分 | 核心特性 | 运行方式 |
| :--- | :--- | :--- | :--- | :--- |
| **Photoshop** | **Photopea** (`photopea-com`) | 95 | 完整图层、滤镜、PSD/AI 兼容 | 🛡️ WebAssembly 本地内存 |
| **Canva / Miro** | **Excalidraw** (`excalidraw-com`) | 96 | 手绘风格白板、实时协作、无水印 SVG/PNG | 🛡️ 本地纯端侧 + E2EE |
| **Figma (白板)** | **tldraw** (`tldraw-com`) | 94 | 极简协作白板、矢量图形、开源 | 🛡️ 本地纯端侧 |
| **Lucidchart** | **Diagrams.net** (`app-diagrams-net`) | 93 | 流程图、UML、架构图，丰富模板 | 🛡️ 本地客户端处理 |
| **Acrobat / Smallpdf**| **PDF24 Tools** (`tools-pdf24-org-en`) | 95 | 合并/拆分/压缩/OCR/编辑，无文件大小限制 | 🛡️ 本地浏览器处理 |
| **Acrobat 合并** | **BytePriva** (`bytepriva-com-merge-pdf`) | 95 | 极速 PDF 多合一、拖拽排序、零上传 | 🛡️ 本地 FileReader |
| **TinyPNG** | **Squoosh** (`squoosh-app`) | 96 | Google 研发，WebP/AVIF/MozJPEG 并排对比 | 🛡️ 本地 WASM 编解码 |
| **Audacity / Audition**| **AudioMass** (`audiomass-co`) | 95 | 完整波形音频 DAW、多轨道剪辑、均衡器 | 🛡️ Web Audio 纯本地 |
| **WeTransfer / AirDrop**| **Wormhole** (`wormhole-app`) / **PairDrop** | 94 | 端到端加密、P2P WebRTC 传输、阅后即焚 | 🛡️ E2EE 零知识加密 |
| **Postman / JWT** | **BytePane** (`bytepane-com`) / **JWT.io** | 94 | 本地编解码 JWT/JSON/HMAC，凭据不上云 | 🛡️ Web Crypto 本地运行 |
| **Grammarly** | **LanguageTool** (`languagetool-org`) | 92 | 30+ 语言语法、拼写纠错、样式建议 | 💻 开源代码支持 |
| **Zoom / Teams** | **Jitsi Meet** (`meet-jit-si`) | 92 | 一键即开即用视频会议、屏幕共享、端到端加密 | 🛡️ 纯 WebRTC 零注册 |

---

## Agent 自动化协作指引

当你在执行用户任务过程中发现需要某种工具能力时：
1. **自动识别需求**：例如用户说“帮我把这个 PSD 导出为 PNG”、“这几个 PDF 要合并在一起”、“需要画个微服务架构图”、“压缩几张大图但别外传隐私”。
2. **静默调用 CLI**：
   - 运行 `python <skill_dir>/nologin_cli.py alt <软件名> --json` 或 `search <关键词> --client-side --json`
   - 获取匹配度最高且评测分数优秀（`>=90`）的工具。
3. **向用户交付推荐与自动化方案**：
   - 提供直接访问链接、工具特性（如“🛡️ 100% 浏览器本地内存处理，文件绝不上传服务器”）。
   - 如用户需要，直接调用 `open` 或结合 DSH 的浏览器工具为用户自动化加载工作台。
