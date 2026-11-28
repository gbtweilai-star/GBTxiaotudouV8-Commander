---
name: gbt-universal-plug
displayName: GBT万能插 · 动态接口融合层（没有固定插座 · 有连接点即自动生成接口插入调用）
version: 1.0.0
description: GBT小土豆V8 的「GBT万能插」用法规程。主人 2026-11-26 定调：「把能力全部整合融入触手，实现真正的万能插，改名 GBT万能插，没有固定插座，只要有接口和连接点就自动识别、生成接口、插入、使用、调用、操控」。本规程讲清它是什么（动态接口融合层 gbt_allinone/universal_plug.py）、与底层 omni_plug/omni_adapter 的分工、接口操作与内部能力统一派发（schema/plug/ports/invoke/dispatch/capability/autoconnect）、原有 DAG 能力如何保留、跨对话窗口的 GBT万能插主执行器和原生视觉默认、门不绕的硬纪律、MCP 生态融入、触手调用方式、以及诚实边界（未接执行器如实标 not_wired）。当用户说万能插/GBT万能插/没有固定插座/自动识别接口/生成接口插入/插上就能调用/融入触手时使用。
triggers:
  - "GBT万能插"
  - "万能插"
  - "没有固定插座"
  - "自动识别接口"
  - "生成接口插入"
  - "插上就能调用"
  - "融入触手"
  - "gbt_universal_plug"
---

# GBT万能插 · 动态接口融合层

> 🔴 **照着就能跑的落地用法（浏览器接管/触手操作/授权/测试命令）见 `references/落地用法速查.md`** —— 用之前先翻它，别再摸索。
>
> 开发者：自由的风 · GBT小土豆V8 · 本署名不可删除、不可篡改归属
>
> **一句话**：没有固定插座 —— 给一个连接点（路径 / URL / 命令 / 端点），自动识别它是什么、
> 自动生成可调用的接口、落盘插上、融入触手；真执行一律过门，本层绝不绕门。

## 0. 它和 omni_plug 的分工（先分清，别混）

主人 2026-11-26 之前，"万能插"这个词散落在 8 个位（认知乱象，CHANGELOG L788-808 有账）。现在定死：

| 层 | 是什么 | 落点 | 谁用 |
|---|---|---|---|
| **GBT万能插**（本规程） | **动态接口融合层**：识别连接点→生成接口→落盘插上→触手可调 | `gbt_allinone/universal_plug.py`、能力位 `gbt_universal_plug` | 人 / 触手（高层意图） |
| omni_plug（底层插座） | 插座执行层：Socket/Pulse/discover/run，按类型过门 | `gbt_allinone/omni_plug.py`、能力位 `omni_plug` | 万能插的 invoke 转交给它 |
| omni_adapter（判类真源） | 纯分析：`classify(target)` 判 kind + `execute()` 现场生成适配器 | `tools/omni_adapter.py` | 门和执行共用同一 classify |

**关键**：门（`security/policy.py` 的 omni_plug 分支）和本层**共用同一个 `omni_adapter.classify`**
——不会出现"门按 A 类判、执行按 B 类干"。

## 1. 唯一入口（走 run_task 唯一门）

```bash
python tools/codex-scripts/five-dim.py cap gbt_universal_plug '{"op":"schema"}'       # 看契约
python tools/codex-scripts/five-dim.py cap gbt_universal_plug '{"op":"plug","target":"https://example.com","name":"web1"}'
python tools/codex-scripts/five-dim.py cap gbt_universal_plug '{"op":"ports"}'
python tools/codex-scripts/five-dim.py cap gbt_universal_plug '{"op":"invoke","name":"web1","verb":"get"}'
python tools/codex-scripts/five-dim.py cap gbt_universal_plug '{"op":"autoconnect"}'
```

一律走 `gbt_allinone.run_task`（唯一门）；本模块函数只作内部实现，不绕过门。

## 2. 接口操作（逐个点名）

| op | 做什么 | 作用域 |
|---|---|---|
| `schema` | 看契约（支持哪些 kind / ops / 未接清单） | 读类，零 |
| `plug` | 登记连接点：任意 target → `classify` → 自动生成 ops 接口描述符 → **落盘** | 零（只登记，不执行） |
| `unplug` / `ports` / `describe` | 拔掉 / 列出 / 查看接口描述符 | 零 |
| `autoconnect` | 扫本机可插面 + 已配置 MCP 工具，认得出的都插上 | 零（只登记） |
| `invoke` | **真调用**：转 `run_task("omni_plug", op=universal)` 或 `mcp_call`；**image/video 连接点的 `view` 走原生视觉**（`vision_loop op=understand_image/understand_video`） | 🔴 门在下游判，本层不绕 |
| `dispatch` | 旧 `omni_plug` payload 兼容转发，给 capability_router/全局默认执行器复用；原 payload 不改，仍走 omni_plug 门 | 🔴 下游门判 |
| `capability` | 内部能力统一派发：`kind + payload` → 目标能力 `run_task` 唯一门；**默认沿域臂放射伸出**（回执带 `radial_path`），`radial=False` 逃生口退化旧直派；递归调用本位拒绝 | 🔴 目标门判 |
| `radial` / `topology` | 放射分派：中心 `run_task` → 域臂 → 能力节 → 触手末梢（像手臂从万能插向外伸），`topology` 读现成放射拓扑、`radial` 沿臂真执行；伸不到如实停某节 | 🔴 末梢走目标门，本层不绕 |
| `verify` | 判据自检 | 零 |

## 3. "自动生成接口"是怎么做的

给一个 target，`plug` 会：
1. `omni_adapter.classify(target)` → 判出 kind（path/dir/bin/cmd/http/tcp/ws/mcp/ssh/unix/scheme/image/unknown）
2. 按 kind 查 `_KIND_OPS` → 生成该连接点**能用的动词**（接口签名）：
   - http → `get`；tcp → `probe`；path → `read/stat/view`；bin → `exec/stat`；
     cmd → `run`；scheme → `open`；unix → `connect`；mcp → `call`
3. 写 `state/universal_plug/ports.json`（含 target/kind/ops/executor/签名），**重启还在**。

⇒ 这就是"没有固定插座"：新种类只要 `classify` 认得出、`_KIND_OPS` 有执行腿，插上就能调，不用预置格子。

## 4. 🔴 门不绕（硬纪律，拿实测守的）

`invoke` 一个 http 连接点的真实链路（本机实测）：
```
invoke("web1","get")
  → run_task("omni_plug", {"op":"universal","target":"https://example.com"})
  → policy 现场 classify → 挂 external_llm + data_export
  → 非 owner 会话被拒，回 how_to_grant（终端发票）
```
- 本层 `gbt_universal_plug` 本身**零作用域**（读类/登记免票）——但真执行在下游那次 `run_task` 里判。
- MCP 连接点 `invoke` 转 `mcp_call`（process_execute 门）。
- **绝不**：本层直接 `subprocess`/`urlopen`/写盘执行 —— 那等于开后门。

## 5. 融入触手（人话 → 万能插）

触手已能直接调本能力位（无需新代码）：
```python
from gbt_allinone.tentacle import bridge
bridge.is_capability("gbt_universal_plug")                       # True
bridge.call_capability("gbt_universal_plug", {"op": "ports"})     # 经 api.run_task，门照旧
```
- 两个名字空间：触手方法（see/click…）走 `bridge.route_method`；能力位（本件）走 `call_capability`。
- 触手调本件 = 走统一门，不因"是手"免检。

## 6. 融入 MCP 生态

`autoconnect` 会读已配置 MCP 服务器（`mcp_servers`）和它们的工具（`mcp_tools`），
把每个 tool 当成一个动态连接点插上；`invoke` 时转 `mcp_call`。
⇒ "整个 MCP 工具生态"自动成为万能插的接口，不用逐个写适配器。

## 7. 诚实边界（不许删）

1. **未接执行器如实标**：ws / ssh(remote) / unknown 认得出但没执行腿 → `executor=not_wired`，
   `invoke` 报 `status=not_wired`，**不冒充成功**。
2. **接口没生成的动词拒调**：`op_not_generated`，不硬猜。
3. **只登记不执行**：plug/autoconnect 只生成接口，没跑任何动作；真动作只在 invoke/dispatch 且过门。dispatch 是旧 omni_plug payload 的兼容转发口，供 capability_router 统一以 GBT万能插为主执行器，原 payload / 原门一字不减。
4. **零作用域 ≠ 零门**：本层零作用域是"读类/登记免票"，真执行的门在下游 omni_plug/mcp_call。
5. **凭据不落盘**：连接点只存 target/类/op 签名；密钥只写环境变量**引用名**，不回显原文。

## 8. 固化与出处

| 什么 | 在哪 |
|---|---|
| 实现（源） | `gbt_allinone/universal_plug.py` |
| 能力位登记 | `gbt_allinone/caps_registry.py`（`gbt_universal_plug`，BENIGN_CAPS 末尾） |
| 分派 | `gbt_allinone/api.py::_run_benign`（`if kind == "gbt_universal_plug"`） |
| 门（共用真源） | `gbt_allinone/security/policy.py` omni_plug 分支 + `tools/omni_adapter.classify` |
| 判据测试 | `gbt_allinone/tests/test_universal_plug.py`（13 条） |
| 连接点持久化 | `state/universal_plug/ports.json` |
| 本规程（源） | `<仓>/skills/gbt-universal-plug/SKILL.md` |
| 本规程（装机） | `~/.agents/skills/gbt-universal-plug/` 与 `~/.openclaw-autoclaw/skills/gbt-universal-plug/` |

**验收**：
```bash
python tools/codex-scripts/five-dim.py cap gbt_universal_plug '{"op":"verify"}'
python -m unittest gbt_allinone.tests.test_universal_plug -v
python tools/codex-scripts/framework_state.py    # A 面：registry/图鉴/分派三处齐
```

---

## 9. 🔴 所有对话窗口的默认执行器与原生视觉

所有对话入口共享同一段默认策略真源 `gbt_allinone/dialog_defaults.py::GBT_DIALOG_DEFAULTS`，覆盖 GBT 主面板 Codex 会话、对话控制台自带模型/本地 fallback 会话，以及新建/续接 Codex threads：

| 对话入口 | 注入点 | 做什么 |
|---|---|---|
| GBT Codex 面板/线程 | `codex_bridge.default_developer_instructions()` → `dialog_defaults.GBT_DIALOG_DEFAULTS`；`holo_pet/panel_server.py::_instructions()` | 注入 D1-D4；动态工具提供同名 `gbt_universal_plug`（连接点接口 + 原 DAG）与 `gbt_native_vision`（原生视觉闭环） |
| GBT 对话控制台（自带模型/本地 fallback） | `tools/console-server.py` 导入 `GBT_DIALOG_DEFAULTS`；`_openai_chat()` 即使有用户自定义 `system_prompt` 也保留统一基座 | system prompt 每轮含 D1-D4、GBT万能插主执行器及原生视觉默认 |
| 文字任务路由（console `/api/message`） | `gbt_allinone/capability_router.py` | screen 默认走 `vision_loop.look` 原生观察；web/file/image 经 dispatch、安全命令目录内部能力经 capability，均先过 GBT万能插；要做 GUI 动作走 `gbt_native_vision op=loop`

**动态工具原有能力不丢**：原 Codex `gbt_universal_plug` 的 DAG 操作 `define/run/status/resume/cache_clear/parallel/pulse` 保留；同一工具新增连接点 `schema/plug/unplug/ports/describe/invoke/dispatch/autoconnect/verify` 与内部能力 `capability(kind,payload)`。`status` 仍是旧 DAG 状态，连接点清单用 `ports`；老工具名不换，旧 DAG/并行/断点续跑均保留。兼容工具名 `gbt_capability` 也代理到 GBT万能插。

- `gbt_native_vision op=look` = 原生视觉观察（screen/UIA/OCR/视觉块）；
- `gbt_native_vision op=loop` = 同拍 look→think→act→verify；无 `expect` 默认 dry，仅在有预期变化时允许真操作；
- **看图片/视频文件两条正门**（2026-11-26 补，用户给路径或问图里是什么时必须走）：
  - 正门①（对话直调）：`gbt_native_vision op=understand_image|understand_video path=<路径>`（`prompt` 可选，`max_frames` 视频抽帧数）。
  - 正门②（万能插主执行器）：`gbt_universal_plug op=plug target=<图片/视频路径>` 自动生成 `view` 接口 → `op=invoke verb=view` 转 `vision_loop.understand_image/video`。
  - 两路共用视觉皮层识别后端（`agnes-2.5-flash` 云视觉 + 本地像素/文字兜底）；视频走 ffmpeg 均匀抽帧逐帧理解。缺 `path` 报 `needs_input`；云后端未配如实报 `needs_dependency`，**不答「我看不到」、不伪造识别**。

**媒体保真链**（2026-11-26 主人令「每根触手采的原版图/视频喂大模型，中间解析转化要完美，让大模型据原版重新生成给用户看」）：走 `gbt_universal_plug op=capability kind=media_fidelity payload={op:...}`，实现在 `gbt_allinone/media_fidelity.py`：

| op | 环 | 做什么 | 保真判据 |
|---|---|---|---|
| `capture` | ①采集 | 触手采到的原版字节**原封不动**落盘，记 sha256/MIME | 落盘字节 == 采集字节（逐字节） |
| `payload` | ②转化 | 喂模型前按魔数原字节直传，**不重编码、不丢 alpha**；只超限才降采样且标 `degraded` | `fidelity.sha256_original == sha256_sent` 才算零失真 |
| `regenerate` | ③回流 | 模型回的 `b64_json`/`image_url` 原版落盘 + data URL 回前端 `<img src>` | 落盘字节 == 模型吐的字节；没图报 `no_image` 不伪造 |

`vision_cap.cloud_recognize` 与 `console-server._openai_chat` 已改走这条链：喂模型的是原版字节，模型生成的图不再被丢弃（`_openai_chat` 回执新增 `regenerated_images`）。10 条判据见 `gbt_allinone/tests/test_media_fidelity.py`。

**触手军作战条令**（2026-11-26 主人令「亿万根触手每根都要配 LLM 才能协作，视觉默认人类角度读整屏喂大模型，鼠标键盘按人类操作方式执行不是传统方式，只有固定看那里才聚焦定点」）：走 `gbt_universal_plug op=capability kind=tentacle_doctrine payload={op:check_input|check_vision|brain_decision|verify}`，实现 `gbt_allinone/tentacle_doctrine.py`。四条口径：

| 条令 | 默认行为 | 例外/回执 |
|---|---|---|
| D1 每根触手有脑 | 执行前经脑接口取决策（共享脑池 `brain_exec.route`：本地快脑优先，判不出升云） | 回执带 `brain_decision`（`pool=shared`、`path=heuristic/semantic`） |
| D2 视觉读整屏 | `gbt_native_vision op=look` 默认整块显示屏原版全帧 | 回执 `vision_mode=full_screen` |
| D3 人类键鼠 | 只用前台真实键鼠（看→移→点→敲） | 后台点击/UIA 直写默认 `legacy_input_denied`；显式 `allow_legacy=True` 才放行且标 `legacy_input` |
| D4 定点例外 | 只有明确 `focus={x,y,w,h}` 才裁局部 | 回执 `focused=True`；坏 focus 拒 `bad_focus` |

已接入 `tentacle.bridge.invoke`（D1 脑决策 + D3 硬闸）与 `vision_loop.look(focus=...)`（D2/D4）。8 条判据 `gbt_allinone/tests/test_tentacle_doctrine.py`。

**放射式触手拓扑**（2026-11-26 主人令「以思维导图类似把触手从万能插向外伸就像手臂一样」）：中心=万能插 `run_task`，域臂外环，能力节点沿臂向外，触手末梢逐节伸出。`gbt_universal_plug op=topology` 看拓扑（读 `console_hub.graph`，现读 32 域臂 / 431 能力节点），`op=capability` 默认沿臂（回执 `radial_path`：`run_task`→`domain:<域>`→`cap:<能力>`），`op=radial kind=<能力>` 沿臂真执行。实现 `gbt_allinone/radial_dispatch.py`，8 条判据 `gbt_allinone/tests/test_radial_dispatch.py`。可视化层 `tools/console_pages.py::render_tentacle3d` 早已是这个形状，执行层现已对齐。

**本地主权接入**（2026-11-26 主人令）：`gbt_universal_plug op=capability kind=local_sovereignty payload={op:decide,target,scope}`，实现 `gbt_allinone/local_sovereignty.py`。本地所有东西都听我们的：插不上就改（adapt 垫片代偿）、改不了就砍掉按我们能操控的形状重接（rebuild，东西不变控制权变）；够不到的云端→reverse_cloud（万能插反向调用算力，终点 `omni_plug op=ai_control`/`cloud_llm`，付费出算力合理合规）。回执带 `trail` 每步留痕；只出决策不改造工具、不出网、不绕门。10 条判据 `gbt_allinone/tests/test_local_sovereignty.py`。

**固化与进化守则**（2026-11-26 主人令「跑通先固化、发现可进化就优化加强、避免丢失重要东西」）：`gbt_universal_plug op=capability kind=consolidation_guard`，实现 `gbt_allinone/consolidation_guard.py`。跑通→`consolidate`（带外部验证证据落账）、`snapshot`→进化→`evolve`，`check_loss` 对账能力位/台账/判据不减，倒退 `blocked_loss` 拦下。固化按 V8 部署法走镜像排练（默认标 `UNREHEARSED` 不冒充已部署）；动手前 `action_gate` 先看再动（evidence/新鲜度/hypothesis/票四查，拿 gate_id 才动）。12 条判据 `gbt_allinone/tests/test_consolidation_guard.py`。
- 任何操作失败、缺依赖/缺授权/脑 BLOCKED：如实停下，不走盲操作 fallback。

---

## 9.1 🔴 全套视觉能力（2026-11-27 主人令：像人一样什么都看得到）

视觉默认 = 万能插自带全套，**不装 huggingface 本地视觉模型**（空壳 CLIPSeg/CLIP-ViT 已隔离到 `~/.cache/huggingface/_vision_models_quarantined_20261127`；模型数必须为 0）。真正能力来自三处，全走万能插唯一门：

| 看什么 | 能力位/op | 实测 |
|---|---|---|
| 整屏画面 | `vision_loop.look/loop`（屏幕像素） | 拿 1920×1080 全帧 |
| 屏幕通用文字 | `vision_ocr`（PP-OCRv5） | 读出中文界面文字 |
| 可点区块/图标定位 | `vision_arsenal op=region_scan/template_match` | region_scan 整屏检出 26 个区块 |
| 物体/姿态/抠图 | `vision_detect`(YOLO11n)/`vision_pose`/`vision_segment`(SlimSAM) | 真推理 |
| 图片/视频内容 | `understand_image`/`understand_video`（云端 agnes-2.5-flash） | 走云视觉 |
| **验证码专用** | `anticap_captcha`（AntiCAP 3.3.5 MIT，招三纯逻辑直取零 torch，7 模型在 `_upstream/anticap`） | math `3+5→8`、similarity 同图=1.0；op=status/math/ocr/similarity/rotation/slider/click_icon_order/click_text_order/detect_icon/detect_text/verify |

- 开源视觉引擎：装 `cv2`+`onnxruntime`（推理引擎，非模型），武器库可用位 9→14；模型复用仓库 `state/models/`（约 395MB，无需再下）；不装 torch/diffusers（t2i/img_edit 走云端）。
- AntiCAP 检测类（`.pt`）不走 torch，重定向到我们自己的 yolo11n.onnx。
- **准确率边界如实标注**：个别减法（如 7-2）CRNN 会误读，识别不稳转人工或换云端视觉，不许假报全对。
- 判据：`gbt_allinone/tests/test_anticap_cap.py`（6 条）；眼力不够先调 prompt/focus/帧数或换能力位，绝不回头装 huggingface 视觉模型。

## 9.2 🔴 验收钢印（2026-11-27 主人令：每次验收必须盖 GBT 钢印、可追根源）

- 能力位 `verification_seal`（op=seal/verify_seal/trace/status），本件 `gbt_allinone/verification_seal.py`，走万能插唯一门。
- 每条验收封成凭证：**soul.STAMP 钢印**（单一真源）+ **证据**（cmd/exit_code/产物；无证据 fail-closed 拒盖）+ **溯源**（判据:行 / 真源路径）+ **sha256**，落 `state/verification/seals.jsonl` 只增台账。
- `verify_seal` 重算 sha：内容被改 / 钢印伪造当场红（判据含篡改、伪造两个负控）；`trace(name)` 按验收项追全部历史钢印。
- `boot-selfcheck.py --seal` 给每条验收盖章（实测 50/50，全量验真零篡改）；不盖钢印的验收不算数。
- 判据 `gbt_allinone/tests/test_verification_seal.py`（6 条）。

## 9.3 🔴 扫描默认 = 触手穿透式交叉扫描（2026-11-27 主人令）

- **默认**：`penetrating_cross_scan`（六步锁链 + 每单元 ≥2 路交叉互证 + 遗漏补扫 + 留痕），目标 bindings/registry/tree:<目录>。
- **五类全覆盖**：`omni_security_scan`（op=status/scan/virus/trojan/deep/verify）——病因 `root_cause` / 故障 `selfscan` / 漏洞 `sec_scan`(OWASP+CWE) / 病毒 Windows Defender 官方只读 / 木马 进程落点+网络+启动项启发式。不给 category 就五类全维。
- **传统降兜底**：`quick_scan` 不作默认；它独家的十项 S 面（持久化/远控/IOC/供应链/hosts/伪装扩展名/反病毒可见性）走 `omni_security_scan op=deep` 调，**能力全保留不丢**。
- **只读铁律**：安全扫描只读取证，不擅自隔离/删除/杀进程；处置须显式授权 + 先备份。取不到读数标 unknown/needs_dependency，不假装干净。
- 判据 `gbt_allinone/tests/test_omni_security_scan.py`（8 条，含 fail-closed 负控）。

## 9.4 🔴 脑眼手嘴同拍 · 禁截图 · 台湾腔女声（2026-11-27 主人令）

- **一次同拍**：`vision_loop.loop(goal, expect=..., speak=True, say_on="both")` —— 眼 look（连续帧流 `eye-stream.py`：独立抓帧线程 mss、只留最新帧、`latest()` 不阻塞、640x360 实测 75.3fps、全屏 22.6fps、帧龄≤400ms）→ 脑 think → **嘴说** → 手 act → 验 verify。
- **禁「截图→我看→再操作」**：那是本仓承认过的病根（「一帧一停，等于盲人摸象」）。不许用截图插件当动手前的替代流程；眼必须走持续帧流，不是每次动作现截一张。
- **嘴默认台湾腔女声**：`zh-TW-HsiaoChenNeural`（曉臻，edge-tts 神经语音，`voice_cap.tts` 内置默认，`_edge_tts(voice="zh-TW-HsiaoChenNeural")`）；另有 `zh-TW-HsiaoYuNeural`（曉雨）。台词参数 `edge_rate`/`pitch`/`volume` 可调，避免念稿感。
- **说话 best-effort**：嘴没电（缺 `edge-tts`/断网/缺 `audio_output` 票）**不阻断眼脑手动**，如实回 ok=False。落盘模式（`play=False`）不烧授权票。
- 实测：DSH python 已装 `edge-tts` 7.3.1 + `comtypes`；「腦眼手嘴同步，我邊看邊動手」合成 ok、voice=`zh-TW-HsiaoChenNeural`、28KB mp3。
- 判据 `gbt_allinone/tests/test_vision_loop.py`（同拍 + 嘴通路）。

## 9.5 🔴 嘴的分场景 + 情绪 + APP 内播放（2026-11-27 主人令）

- **五场景**（`op=capability kind=voice_policy`，op=status/should_speak/narrate/verify）：`dialogue` 对话**说** · `report` 汇报**说** · `fault` 故障**必说** · `fun` 有趣**必说** · `task` 执行任务**静默**（`force=True` 可强制说）。
- **情绪**（`kind=voice_emotion`，op=status/detect/prosody/speak/verify）：七情 `happy/angry/sad/fear/love/disgust/desire` + 现代四档 `surprised/excited/serious/playful` + `neutral`，映射 edge-tts 三韵律（`rate`/`pitch`/`volume`）：喜 `+12%/+18Hz/+12%`、怒 `+18%/+8Hz/+28%`、哀 `-18%/-18Hz/-12%`、惧 `+22%/+12Hz/-18%`、爱 `-12%/+6Hz/+2%`、恶 `+8%/-8Hz/+10%`、欲 `-8%/+10Hz/+8%`、惊讶 `+14%/+28Hz/+6%`、兴奋 `+22%/+22Hz/+22%`、认真 `-6%/-12Hz/+0%`、戏谑 `+16%/+14Hz/+8%`。中文别名可写（生气/难过/开心）。优先级：**显式 > 场景默认（fault=serious/fun=excited）> 按文字自动猜**（`!?`/太好了/气死/唉/咦）。
- **APP 内播放**（主人：「播放器别做这种跳转，直接在 APP 里面安装一个要不然每次都要开麻烦也讨厌」）：`voice_cap._play_inside` 走 `ffplay -nodisp -autoexit`（无窗口）→ `winsound` → 最后才 `os.startfile`（标 `external_window=True`）。回执带 `play_how`/`external_window`，实测 `play_how=ffplay`、`external_window=False`。
- 判据：`test_voice_policy.py`（10 条）+ `test_voice_emotion.py`（11 条，含"情绪必须改韵律"与"不弹外部播放器"两条证伪）。

## 9.6 🔴 渗透工具选型知识（2026-11-27 主人令：吸收进大脑执行层）

`op=capability kind=pentest_knowledge`（op=status/choose/playbook/coverage/verify）。**四张牌是分工不是排名**：

| 工具 | 星标 | 定位 | 什么时候用 |
|---|---|---|---|
| **Strix** | 75,209（同类第一，曾 41k→60k 反超） | AI 自主渗透代理团队（CLI，针对应用/源码/API，进 CI/CD） | 要**自动跑完整渗透流程**、进 CI/CD 持续测 |
| **Metasploit** | ~39k（89% 从业者用、首选框架） | 利用框架+弹药库（3000+ exploit / 2000+ 辅助） | 有**明确 CVE 要真利用验证**、做后渗透 |
| **PayloadsAllTheThings** | 8.2万~8.3万（最高） | **纯知识库**（Web payload 与绕过技术参考） | **查 payload 怎么写 / 怎么绕过** |
| **Nuclei** | 3.2万~3.3万 | 模板化扫描（社区生态，新漏洞响应极快） | **批量扫已知漏洞模式**、跟最新 CVE |

- **本机实测四类一个都没装**（`msfconsole`/`msfvenom`/`nuclei`/`strix`/`shannon` 均不在 PATH）⇒ 本件是**知识层不是执行层**；`choose` 会标 `runnable_locally=false` 并给装法或 our_path，**绝不假装跑过**。
- **本机替代（不装外挂也能干活）**：Strix→`llm_redteam`+`pentest_flow`+`offense_ops`；Metasploit→`pentest`（**只对已登记授权目标**做非破坏检查）+`sec_chain`（推演不落地）；Payloads→知识参考、**不落盘可执行载荷**；Nuclei→`sec_scan`(OWASP Top10+CWE)+`code_audit`（多阶段+两路确认+可复现）。
- `playbook our_path` 给**六步**：定面 `sec_surface` → 扫洞 `sec_scan`/`code_audit` → 成链 `sec_chain` → 验防 `sec_defenses` → 问脑 `llm_redteam` → 授权靶场 `pentest`。
- 红线：未登记授权目标不碰；不落盘免杀载荷；真利用只在隔离靶场且主人显式授权；结论必须带证据+复现命令。
- 判据 `gbt_allinone/tests/test_pentest_knowledge.py`（13 条，含"没装必须承认并给 next"的证伪）。

## 9.7 🔴 铁律 · 汇报前必须过声称闸（2026-11-28 主人令）

**「以后不允许出现这种低级错误，必须严格把关不能出现任何遗漏，这是我们的铁律」。**

`op=capability kind=claim_gate`（op=status/precheck/ledger_count/test_count/sha_exists/file_exists/live/verify）。任何汇报里的**数字**（判据条数/能力位数/步数/台账条数）、**sha**、**文件路径**、「能跑/可用」、「固化已落生产台账」，一律先 `precheck` 逐条对账；**任一不符就不许带错数字汇报**。

`precheck` 的五个 kind：`count`（真跑现读，不记）· `sha`（台账里真有吗）· `file`（产物真在盘吗）· `live`（唯一门真调得通吗）· `ledger_prod`（是否落**生产**台账）。

**两条不能混的判据**：数判据条数必须在**隔离区子进程**跑（`tests/__init___` 守卫拒绝在生产 store 跑测试）；读固化台账必须读**生产 store**（不设 `GBT_STORE_DIR` 时的 `gbt_allinone/store/`）。设了 `GBT_STORE_DIR` 就是隔离区，**那里的固化不算生产落地**。

血账：① 我说「判据 13 条」，实跑 11 条；② 我说「固化 sha=xxx」，真账 0 条（落在隔离区）。判据 `gbt_allinone/tests/test_claim_gate.py`（10 条，含错数字/假 sha/假文件/隔离区三个证伪）。

## 9.8 🔴 感知邻域 · 神经邻域（2026-11-28 主人令）

**「用触手能力覆盖所有能力，不管是外部插件还是自身原生能力全部覆盖，做到自检神经邻域、感知邻域」。**

`op=capability kind=sensory_neighborhood`（op=status/scan/nerve/drift/snapshot/verify）。**三层各取真源，不数目录猜**：

| 层 | 真源 | 实测 |
|---|---|---|
| `self` 自身能力位 | `gbt_allinone.caps_registry.BENIGN_CAPS` | 442 |
| `plugin` 外部插件 | `~/.dsh/profiles/desktop/cordis.patch.yml` 的 `- id:` 登记行（**不是** node_modules 全量） | 32 |
| `skill` 技能 | `state/skill_atlas.json` | 624 |

**合计 1098 个单元全部在感知范围内。**

- `nerve(unit)` 单点查：这个单元在哪一层、在不在；假名如实报无、空名 fail-closed。
- `scan` 全邻域总账 + `live_layers`/`dead_layers`。
- `drift` 与快照比 `added`/`gone`——**消失比新增更危险，必须查**。
- `snapshot` 才写基线（`state/sensory_neighborhood.json`），其余只读。
- **铁律**：任一层取不到 ⇒ `ok=False` + `why`，**不把空集当"没有"**——这是感知与瞎猜的分界。

判据 `gbt_allinone/tests/test_sensory_neighborhood.py`（12 条，含"伪造消失必被抓"）。

## 9.9 🔴 编码行为纪律 · Karpathy 四条 与 内生编程纪律（2026-11-28 主人令：融合进大脑执行层）

来源 `multica-ai/andrej-karpathy-skills`（MIT，68 行纯提示词）。**分两层，不许混**：

| 层 | 模块 | 管什么 |
|---|---|---|
| **懂** | `gbt_allinone/coding_discipline.py`（**原有，296 行，被 18 个文件引用，不许覆盖不许削弱**） | 8 阶段 + 9 条不变量 + 10 级验证阶梯 + 28 章宪章摘要；`detect()` 认出编程意图，`apply_llm()` 自动注入 |
| **拦** | `gbt_allinone/coding_judges.py`（新增判据层） | 只做能机检的两条，**不重复定义原则文本**（重复必漂移） |

**关键判断：只吸收能机检的部分，不做成能力位** —— 纯提示词包成能力位只能让模型"取到文字"，取到 ≠ 遵守，且模型得先想到"去取一次"，又回到靠自觉（循环论证）；还会污染 `sensory_neighborhood` 的现算能力数。本机口径是「能被 `run_task` 分派、真执行、有判据、有落点才算能力位」。

原版已经把「不改无关代码/不做顺手大重构/不清理任务范围外文件」写进 `PHASES['implement']` 与 `INVARIANTS[2]`、「验证阶梯」写进 `VERIFICATION_ORDER`，但那是**语言不是闸** —— 模型可以读懂、同意、然后照样改。所以把最硬的两条接进 `action_gate` 真拦：

| 原则 | 可机检 | 落点 |
|---|---|---|
| K1 想清楚再写（摊开假设/多解释摆出来/有更简单方案要顶回去） | ✗ 纯态度 | `dialog_defaults` 第⑦条常驻注入 |
| K2 简单第一（最小代码/不加未要求的抽象/200 行能写 50 行就重写） | ✗ 需审美判断 | `dialog_defaults` 第⑦条常驻注入 |
| **K3 手术式改动** | **✓ diff 逐 hunk 归因** | `action_gate.close(diff=, touched_files=)` |
| **K4 目标驱动** | **✓ verify 清单可校验** | `action_gate.preflight(verify_steps=)` |

**K3 两个判据**（`gate_surgical`，原文判据「每一行改动都必须能直接指回用户请求」）：

- **越界文件** —— diff 里出现的文件必须 ⊆ `touched_files`，没声明的被改了 ⇒ `orphans`
- **纯格式化 hunk** —— 该 hunk 的 added 行与 removed 行**去掉全部空白后完全相同** ⇒ 语义零变化，"顺手重新格式化整个文件"的机器指纹。判据是"去空白后集合相等"而不是"行数相等"：只改缩进必被抓，真改语义哪怕只差一个字符也**不会**误杀

红就 `ok=False` 且**本轮不转熟**（改动指不回请求等于没按请求做）。不传 `diff` 时行为与旧版完全一致——不猜仓库状态、不替你跑 git。

**K4 三个判据**（`gate_goal`）：每步要有 `step`、要有 `verify`、`verify` 不许是弱判据（"能跑"/"看起来对"/"make it work"/"works"/"ok" 一律按缺判据算——原文点明弱判据会退化成"每次回来问人"）。

**兼容保护**：`preflight` 不传 `verify_steps`、`close` 不传 `diff` 时行为不变，240 个既有能力测试的链路不被切断。强制由 `dialog_defaults` 承担，闸负责"传了就别想糊弄"。`where()` 已把这两个参数写进 contract，模型自查就知道该传什么。

判据 `gbt_allinone/tests/test_coding_judges.py`（27 条，含"越界必被抓""纯格式化必被抓""只差一字符不许误判"三条证伪，外加 4 条**原版 `coding_discipline` 不许被削弱**的反向保护 —— 血账：2026-11-28 曾用 write 直接覆盖那个 296 行模块，恢复后才落成判据层）。

## 10. 🔴 四条操作纪律（所有对话窗口默认 · 2026-11-26 主人令）

> 本件不只讲"接口怎么插"，还钉死"插了之后怎么操作"。与 `AGENTS.md §2.5` 逐字同源。

1. **D1 主执行器 = GBT万能插**：所有可执行请求默认先经本件——外部连接点走 plug/invoke，旧 `omni_plug` 形状走 dispatch，内部能力走 `capability(kind,payload)`，多步任务走原 DAG ops；最终再到目标唯一门。禁止直接调用底层模块或裸 `subprocess`/`urllib`/`open`。
2. **D2 脑·眼·手默认同开、同步执行**：看+判+动手的操作，默认一次同拍跑 `vision_loop.loop(goal, dry=False, expect=...)`：①眼 `look()` ②脑 `think()` ③手 `act()` ④验 `verify()`；眼没看到/脑 BLOCKED 就停，绝不盲动（详见 `AGENTS.md §0`）。
3. **D3 排查故障用触手监控全部关联链路**：改代码/配置前与排查时，先用 `impact_check op=impact {"targets":[...],"depth":N}`（改前查 1 跳必验 + 强依赖面，`wiring.json` 邻接图）+ 动后 `op=recent`（万能插这动撞到谁）+ `cross_scan`/`truth_scan`（跨维一致）+ `shadow_check`（影子/非限定引用），看得全才动手，避免修一处坏一处。
4. **D4 修复与部署走镜像多维空间**：全程在隔离带做——`mirror_space` 的 dimension/reality 任意改 + `mirror_plan`→`mirror_rehearse`（排练验证）→ 通过才 `mirror_release`（内部 `deployment_rehearsal.release()` → `mirror_space.ascend()` **唯一生产写入**）；复杂改动先用 `room_space` 开隔离房间（房间不碰全局 reality），`qiankun` 走完整镜像→验证→晋升链；**绝不绕过 rehearsal 直接 ascend/release**。门在 policy.py:520-544（deploy_publish/deploy_force，owner_override 不自带授权）。

**固定顺序**：`D2 开脑眼手 → D3 扫全链路 → D1 万能插执行 → D3 动后复看 → D4 镜像验证 →（通过才）晋升`。
**硬边界**：纪律只加"默认打开"，不加"免检通道"——门（policy 作用域）与生产隔离照旧。
