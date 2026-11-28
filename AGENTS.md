# AGENTS.md · GBT小土豆V8 便携版 —— 给接手这个仓的 AI 的作业须知

> 本文件是**入口**。真源是 `PROJECT_BLUEPRINT.md`（进度/依赖/风险，162 KB 全量蓝图）。
> 两者冲突时以 `PROJECT_BLUEPRINT.md` + 代码为准，本文只写「上手就要知道的硬口径」。

## 0. 原生视觉实时链路（默认主流 · 2026-11-07 主人令）

**默认只有一个跑法：眼在手前、脑在手里、验在动后，全程同一拍。**

持续帧流 → 原生观察（UIA + Windows OCR + 视觉块）→ **帧/视频原样交大模型看** → 万能插下发动作 → **下一帧帧差校验**。

- **禁止**把「截图 → 转文字 → 盲操作」当默认；单帧只在原生层不可用时兜底，回执必须标 `degraded=true`。
- **禁止**把单帧观察说成「实时」；实时 = 动作期间采集不停 + 每步由新帧反馈驱动。
- 新鲜度硬口径：**400 ms**；超过就不许动手（`vision_loop.STALE_MS`）。
- 动作后必须验：画面没变 = **没动成**；变了但非预期 = **变了但非预期**；只有「按预期生效」才算成。
- 入口：`omni_observe / vision_scene / vision_blocks / omni_locate / omni_ocr` 看；`input_*` 动；`vision_diff` 验；闭环 `vision_loop`；连续伺服 `body_realtime`。
- 机器判据：`state/vision-policy.json` 是唯一策略源；`.\pyembed\python.exe tools\codex-scripts\native-vision-policy-check.py` 必须 PASS。
- 执行器或能力不可用 → 停下说清缺哪一环，**不许静默退回截图串行**。
- **取帧必须落地址**：`see` 的帧在内存 `image_base64` 里；万能插取帧时落一份有界缓存
  （`state/vision/frames/obs-*`，最近 200 帧）并回传 `path`。没有 `path` 就等于没帧 ——
  别拿 `fmt/size` 充数，也别让调用方自己去猜图在哪。
- **已取到帧就不再让 pulse / method lane 重复决策**：否则「看看屏幕」会被判成 `body_eye`
  （不在只读白名单）回 denied，帧永远到不了模型。推理型模型 `content=null` +
  `finish_reason=length` 时加一次预算重试；仍空就如实报「token 全花在思考上」，不许把思考当回答。

详细口径见 `docs/原生视觉实时链路.md`。

### 全套视觉能力（2026-11-27 主人令：像人一样什么都看得到）

视觉默认 = 万能插自带全套，**不装 huggingface 本地视觉模型**（空壳 CLIPSeg/CLIP-ViT 已隔离，hub 缓存视觉模型数必须为 0）。能力构成：① 整屏 `vision_loop.look/loop`（屏幕像素）；② 通用文字 `vision_ocr`（PP-OCRv5，读中文实测）；③ 可点区块/物体/抠图 `vision_arsenal`（`region_scan` 实测整屏 26 区块、`vision_detect` YOLO11n、`vision_segment` SlimSAM）；④ 图片/视频内容 `understand_image/video`（云端 agnes-2.5-flash）。开源视觉引擎只装 `cv2`+`onnxruntime`（推理引擎非模型），模型复用 `state/models/`（约 395MB），不装 torch/diffusers。

**验证码专用视觉**：`anticap_captcha` 能力位（AntiCAP 3.3.5 MIT，gbt-vendor-intake 招三纯逻辑直取零 torch）——7 个模型在 `_upstream/anticap`（数学题/文字OCR/图标/文字检测/旋转/相似度/滑块，约 239MB），onnxruntime 推理，检测类走我们自己的 yolo。op=status/math/ocr/similarity/rotation/slider/click_icon_order/click_text_order/detect_icon/detect_text/verify。实测 math `3+5→8`、similarity 同图=1.0，6 条判据 `gbt_allinone/tests/test_anticap_cap.py`。**准确率边界如实标注**：个别减法（如 7-2）CRNN 会误读，识别不稳转人工或换云端视觉，不许假报全对。

## 铁律14·先看再动手（不懂必取证）——主人令 2026-11-27

**在使用万能插动手的时候必须先看在动手，如果不懂的东西必须精准抓取核心资料以及
全网搜索在分析真实度以及关键细节要点在开始，严禁无脑操作。**

机器闸挂在 `gbt_allinone/tools/action_gate.py`（五查）：
  ① 先看（证据真在盘上）② 新鲜（看过且没变）③ 动脑（hypothesis≥8 字）
  ④ 不懂必取证：陌生面+有副作用 ⇒ research={query,sources,analysis}（三样齐才放行）
  ⑤ 有票（写/执行类要主人授权）
通过后发 gate_id，做完 close 回填「结果+看到了什么」并把该域转熟。
判据：`gbt_allinone/tests/test_iron_rule14_research_before_act.py`（4 用例，负控判红）。
熟域登记：`state/action-gate-domains.json`；台账：`state/action_gate.jsonl`。

### 铁律14 补充·看清楚了没有（主人令 2026-11-27 追加）

**不管做什么必须看清楚，不能随便看一眼就胡乱无脑操作。**

这条管的是「先看」那两个字的真假 —— 看过 ≠ 看清楚。四种假看清，一律判违规：

- **只看了枚举/清单**（节点名、模型列表、目录列表）就下结论说"能跑 / 不能跑"。
  清单只证明"存在"，不证明"怎么用、卡在哪"。必须读实现：源码、配置、真实返回字段。
- **只读了报错首行**（如 `ServiceUnavailableError`）就当成最终原因，没读完整错误体、
  没分清是「没算力 / 没鉴权 / 参数不对」哪一层。
- **把"应该能""大概要""看名字像是"当依据**。依据只能是实测读数。
- **下过结论又被打脸，却不回头把判断链重写一遍**，下一轮接着用旧结论推。

判断错被纠正时，必须当场说清错在哪一条，而不是只道歉换下一招。适用范围：所有会话、
所有任务类型，不止万能插、不止 ComfyUI。

## 1. 这是什么## 1. 这是什么

GBT小土豆V8 是一个**协议式认知体**：`gbt_allinone/` 里约 426 个**能力位**（capability slot），
每个位有独立的 `run(op=..., **kw)` 契约，由一个统一的 `api.run_task(cap, params)` 分派。
外层是 `holo_pet_w3/` 的界面 + `state/` 的数据。整个目录拷走即可迁移。

**不要**把这里当普通 Python 项目改：能力位是契约，动一处会连带动到别人。

## 2. 三条硬口径（违反即回归）

### 2.1 失败三态，不是「成功/失败」两种

| 状态 | 含义 | 谁的问题 |
|---|---|---|
| `denied` | 缺票，会点名 `missing_scopes` | 授权 |
| `needs_dependency` / `needs_input` | 缺依赖 / 缺参数，带原因 | 环境或调用方 |
| `failed` | 真失败，回执带上游原话 | 代码 |

**不许**把「缺参数」包装成 `failed`，**不许**把「上游没给」写成假成功。

### 2.2 信封 `status=ok` ≠ 本体 `ok=true`

`api.run_task()` 返回的是信封：

```python
{"ok": True, "status": "ok", "kind": "<cap>", "result": {...}, "error": None}
```

**信封 ok 只说明「分派成功」**，本体可能在里面说 `ok: false`。
读结果必须往下钻一层（有时是两层：`result.result`）。

### 2.3 钢印文件不许删

文件头带 `# ⛔ 开发者：自由的风 · 永久钢印 · 禁止删除` 的，一律不动。

## 2.4 三条默认（**不用提醒，每次自动**）

> 主人令 2026-11-04：「把这三个调用设置成默认使用，别一直要我提醒你自己什么水平心里没点逼数吗？」

这三条不是「建议」，是**做完的判据**。少一条就等于没做完。

| 默认 | 什么时候必须自动跑 | 不跑会怎样 |
|---|---|---|
| **万能插 `omni_plug`** | 要碰触手以外的任何东西（文件 / 进程 / HTTP / 端口 / 页面 / GUI）**之前** | 自己写 `subprocess` / `urllib` / 裸 `open` 去干，等于绕开插座与作用域门 |
| **多域监控 `impact_check`** | 改任何 `.py` / 配置 / 图的**之前**，以及万能插**每次动作之后** | 不知道会撞到谁就动手 = 拿运气换进度；`op=recent` 会告诉你这一动影响了多少个节点 |
| **原子替换** | 写任何**别处会读**的文件（`wiring.json` / 索引 / 图 / 台账 / 指针） | `write_text` 直接覆盖：崩一次留坏档；且「旧权重配新边」**不报错**，只是悄悄算偏 |

### 原子替换的唯一写法

```python
tmp = path.with_name("%s.tmp-%d" % (path.name, os.getpid()))
with open(tmp, "w", encoding="utf-8", newline="") as fh:
    fh.write(text)
    fh.flush()
    os.fsync(fh.fileno())      # 先落盘
os.replace(tmp, path)          # 同卷原子
```

**而且必须**：写前校验内容、写后读回校验。

> 血账：`np.savez_compressed(rows=None)` **不报错**，它把 150 KB 的好图
> 替换成一个 323 字节的壳，`os.replace` 照样执行 ——
> 原子性只保证「要么旧的、要么新的」，**保证不了「新的有意义」**。

多文件产物还有顺序要求：**先数据、后标记**（图先写，`meta.json` 最后写），
于是「meta 存在 ⇒ 全部就绪」成立，中途崩只会留下旧 meta 触发自动重建。

### 一条命令验这三条

```powershell
.\pyembed\python.exe tools\codex-scripts\guard-three.py
```

现在这道闸有 **5 项**：万能插 / 多域监控 / 原子替换 / 探测超时 / **运行时**。

最后那项是 2026-11-06 加的牙，专治本文档 §3.1 坑 C 那类事故：它当场回答
「跑的是不是仓内 pyembed」「采集三路（dxcam/mss/pyautogui）齐不齐」「真能不能出一帧」。
口径：跑错解释器 = **fail**（用错工具，不是缺件）；仓内没有 pyembed = `needs_dependency`
（开发仓本来就不携带运行时，不许因此恒红）。

## 2.5 四条操作纪律（**所有对话窗口默认生效 · 2026-11-26 主人令**）

> 主人原话：「现在把所有对话窗口，以GBT万能插为主执行器，操作的时候必须默认打开的能力脑、眼、手，
> 同步执行以及排查故障的时候必须使用触手把故障区块关联的所有链路都监控主避免修一处坏一处，
> 修复和部署还是走镜像多维度空间避免把生产环境面板污染了」。

这四条是**每次操作的默认动作**，不是提醒项；新会话/任何对话窗口都照此执行，与 §0 视觉链路、§2.4 三条默认叠加生效。

**跨对话窗口单一注入真源**：`gbt_allinone/dialog_defaults.py::GBT_DIALOG_DEFAULTS`。GBT Codex 面板/新建续接线程由 `codex_bridge.default_developer_instructions()` 注入；GBT 对话控制台（自带模型/本地 fallback）由 `tools/console-server.py` 每轮拼到 system prompt，用户自定义 `system_prompt` 只能补充、不能覆盖；console `/api/message` 的 `capability_router` 读屏默认走 `vision_loop.look`，web/file/image 默认先走 `gbt_universal_plug op=dispatch`，安全命令目录的 `commander_dispatch` 内部能力默认走 `gbt_universal_plug op=capability`。Codex 动态工具同样提供 `gbt_universal_plug`（连接点 + 内部能力 + 原 DAG）与 `gbt_native_vision`（原生视觉闭环）；兼容 `gbt_capability` 也代理到主执行器。

**看图片/视频文件两条正门**（2026-11-26 补，用户给图片/视频或问"图里是什么"时必须走，不许答"我看不到"）：①对话直调 `gbt_native_vision op=understand_image|understand_video path=<路径>`；②以万能插为主执行器 `gbt_universal_plug op=plug target=<路径>`（自动生成 `view` 接口）→ `op=invoke verb=view`。两路共用视觉皮层（云视觉 `agnes-2.5-flash` + 本地兜底，视频走 ffmpeg 抽帧）。实现见 `gbt_allinone/tentacle/brain/visual_cortex.py::understand_image/understand_video`。

**媒体保真链**（2026-11-26 主人令「每根触手都能采原版图/视频，喂大模型的中间解析转化要完美，让大模型据原版重新生成给用户看」）：`gbt_universal_plug op=capability kind=media_fidelity payload={op:capture|payload|regenerate}`，实现 `gbt_allinone/media_fidelity.py`。三环硬口径：①capture 原版字节逐字节落盘+sha256；②payload 按魔数原字节直传（不重编码、不丢 alpha），只超限降采样且标 `degraded`，`fidelity.sha256_original==sha256_sent` 才算零失真；③regenerate 把模型回的图原版落盘 + data URL 回前端。`vision_cap.cloud_recognize`（喂模型）与 `console-server._openai_chat`（重生成回流）均已接此链。10 条判据 `gbt_allinone/tests/test_media_fidelity.py`。

**触手军作战条令**（2026-11-26 主人令「亿万根触手每根都要配 LLM 才能协作完成高质量任务；视觉默认人类角度读整屏喂大模型；鼠标键盘按人类操作方式执行不是传统方式；只有固定看那里才聚焦定点」）：实现 `gbt_allinone/tentacle_doctrine.py`，`gbt_universal_plug op=capability kind=tentacle_doctrine` 可调。四条硬口径：**D1** 每根触手执行前经脑接口取决策（共享脑池 `brain_exec.route`：默认本地快脑、判不出升云 LLM，回执带 `brain_decision`）；**D2** 视觉默认读整块显示屏（`look()` 回 `vision_mode=full_screen`）；**D3** 操控只用前台真实键鼠（看→移→点→敲），`click_window_occluded`/`_uia_set_value_*` 这类后台/UIA 传统方式默认拒（`legacy_input_denied`），要 legacy 须显式 `allow_legacy=True` 且回执标 `legacy_input`；**D4** 只有显式 `focus={x,y,w,h}` 才定点聚焦（`focused=True`），是例外不是默认。8 条判据 `gbt_allinone/tests/test_tentacle_doctrine.py`。

**放射式拓扑**（2026-11-26 主人令「以思维导图类似把触手从万能插向外伸就像手臂一样」）：执行拓扑中心=万能插 `run_task`，域臂外环，能力节点沿臂向外，触手末梢从中心逐节伸出。实现 `gbt_allinone/radial_dispatch.py`（op=topology/reach/dispatch），拓扑**读现成** `console_hub.graph()` 不重造域清单（现读 32 域臂 / 431 能力节点）。`gbt_universal_plug op=capability` 默认沿臂放射（回执带 `radial_path` 三关节路径），末梢仍走目标唯一门不绕门，`radial=False` 逃生口退化旧直派。可视化层 `tools/console_pages.py::render_tentacle3d` 早已是这个形状（中心 run_task + 域臂 + 能力节点），执行层现已对齐。8 条判据 `gbt_allinone/tests/test_radial_dispatch.py`。

**本地主权接入**（2026-11-26 主人令「除了云端够不到的，本地所有东西都听我们的；插不上就改，改不了就砍掉按我们能操控的做一个接上，东西还是这个东西但必须听我们的；云端用万能插反向调用算力，付费出算力合理合规」）：实现 `gbt_allinone/local_sovereignty.py`（op=decide/verify），经 `gbt_universal_plug op=capability kind=local_sovereignty` 可调。本地决策树：原生接口→plug、插不上可垫片→adapt、改不了→rebuild（按我们能操控的形状重接同一个东西）、都不行→reject；云端→reverse_cloud（终点 `omni_plug op=ai_control` / `cloud_llm`，借算力跑我们的东西）。每步留痕（trail），只出决策不改造工具、不出网、不绕门（真执行仍走目标唯一门）。10 条判据 `gbt_allinone/tests/test_local_sovereignty.py`。

**固化与进化守卫**（2026-11-26 主人令「以后不管是什么，只要跑通先固化，发现可进化就优化加强，记住这条守则，避免丢失重要东西」）：实现 `gbt_allinone/consolidation_guard.py`（经 `gbt_universal_plug op=capability kind=consolidation_guard` 可调）。三条默认动作：① **跑通即固化**——留外部验证证据（cmd+exit_code+产物）、`consolidate` 落 state/consolidation/ledger.jsonl（只增不减），经验本体仍归 experience_forge（不重造）；② **可进化即加强**——`evolve` 记改动+理由，发现更强/更快/更通用就当场优化；③ **绝不丢失**——进化前后 `snapshot`/`check_loss` 对账能力位不减、固化条目不减、判据文件还在，倒退即 `blocked_loss` 拦下回退，不许标记完成。8 条判据 `gbt_allinone/tests/test_consolidation_guard.py`。

**验收钢印**（2026-11-27 主人令「每次验收必须盖 GBT 钢印，不能没有任何证据，每一条验收必须能追踪到根源」）：实现 `gbt_allinone/verification_seal.py`（经万能插 `op=capability kind=verification_seal`，op=seal/verify_seal/trace/status）。每条验收封成凭证：soul.STAMP 钢印 + 证据（cmd/exit_code/产物，无证据 fail-closed 拒盖）+ 溯源（判据:行/真源路径）+ sha256，落 `state/verification/seals.jsonl` 只增台账。`verify_seal` 重算 sha——内容被改/钢印伪造当场红；`trace(name)` 按验收项追全部历史钢印。`boot-selfcheck.py --seal` 给 50 步验收逐条盖章（实测 50/50，全量验真零篡改）。判据 `gbt_allinone/tests/test_verification_seal.py`（含篡改/伪造钢印证伪）。

**脑眼手嘴同拍 · 禁截图传统动作 · 台湾腔女声**（2026-11-27 主人令「脑眼手嘴同步操作别使用截图插件，在动手这种传统动作必须跟人类一样边看边动手，以及使用台湾腔女声回复」）：看屏/操作现场一律 `vision_loop.loop(goal, expect=..., speak=True)` 一次同拍跑完 **眼（look 连续帧流 eye-stream 75fps·latest() 不阻塞·帧龄≤400ms）→ 脑（think）→ 嘴（说话）→ 手（act）→ 验（verify）**。**禁止「截图→我看→再操作」的割裂传统动作**——那正是本仓承认过的病根（「一帧一停，等于盲人摸象」），不许用截图插件当动手前的替代流程；眼必须走持续帧流，不是每次动作现截一张。**嘴默认台湾腔女声** `zh-TW-HsiaoChenNeural`（曉臻，edge-tts 神经语音，`voice_cap.tts` 内置默认），边看边说边动手（`say_on=before/after/both`）；说话 best-effort，嘴没电（缺包/断网）不阻断眼脑手动。DSH python 已装 `edge-tts` 7.3.1 + `comtypes`；实测「腦眼手嘴同步」合成 ok、voice=`zh-TW-HsiaoChenNeural`。

**感知邻域 · 神经邻域**（2026-11-28 主人令「用触手能力覆盖所有能力，不管是外部插件还是自身原生能力全部覆盖，做到自检神经邻域、感知邻域」）：`op=capability kind=sensory_neighborhood`（op=status/scan/nerve/drift/snapshot/verify）。**三层各取真源**：`self` 自身能力位（注册表 `BENIGN_CAPS`）· `plugin` 外部插件（`cordis.patch.yml` 的 `- id:` 登记行，**不是** node_modules 全量）· `skill` 技能（`skill_atlas.json`）。实测 **444 + 33 + 624 = 1101 单元全部在感知范围内**。`nerve(unit)` 单点定位到层；`scan` 全邻域总账+死层清单；`drift` 比快照抓新增与**消失**（消失更要查）。**任一层取不到标 ok=False+why，不把空集当"没有"**。判据 `gbt_allinone/tests/test_sensory_neighborhood.py`（12 条，含"消失必被抓"证伪）。

**渗透工具选型知识（大脑执行层）**（2026-11-27 主人令「把这些知识能力吸收进大脑执行层，要让她懂得这么使用、什么时候使用都要知道」）：`op=capability kind=pentest_knowledge`（op=status/choose/playbook/coverage/verify）。**四张牌是分工不是排名**——Strix 75,209★ 追趋势（AI 自主渗透代理团队/CI-CD）· Metasploit ~39k★ 立足现实（89% 从业者/3000+ exploit 一条龙）· PayloadsAllTheThings 8.2万★ 查知识（纯参考库）· Nuclei 3.2万★ 执行扫描（模板生态事实标准）。何时用哪个：自动流程进 CI→strix / 明确 CVE 真利用→metasploit / 查 payload 绕过→知识库 / 批量扫已知漏洞→nuclei / 本机不装→our_path。**本机实测四类一个都没装** ⇒ 知识层非执行层，`choose` 如实标 `runnable_locally=false` 并给装法或 our_path，**绝不假装跑过**。本机替代：Strix→`llm_redteam`+`pentest_flow`；Metasploit→`pentest`(仅授权目标)+`sec_chain`；Payloads→知识参考不落盘载荷；Nuclei→`sec_scan`(OWASP+CWE)+`code_audit`。判据 `gbt_allinone/tests/test_pentest_knowledge.py`（13 条）。

**嘴的分场景策略 + 情绪 + APP 内播放**（2026-11-27 主人令「对话的时候要使用语音回复，执行任务的时候可以不需要，但是发现故障和有趣等这些都要使用语音说出来；汇报都要说出来；喜怒哀乐、七情六欲都要加入进去，要不然说话没有人类的感觉；播放器别做这种跳转，直接在 APP 里面安装一个要不然每次都要开麻烦也讨厌」）：走 `op=capability kind=voice_policy`（op=status/should_speak/narrate/verify）——**dialogue 对话说 / report 汇报说 / fault 故障必说 / fun 有趣必说 / task 执行任务静默**（要听可 `force=True`）。情绪走 `kind=voice_emotion`（op=status/detect/prosody/speak/verify）——七情 `happy/angry/sad/fear/love/disgust/desire` + 现代四档 `surprised/excited/serious/playful`，映射 edge-tts 三个韵律参数（喜 `rate+12%/pitch+18Hz`、哀 `rate-18%/pitch-18Hz`…），优先级：显式 > 场景默认（fault=serious/fun=excited）> 按文字自动猜。**播放必须在 APP 内**：`voice_cap._play_inside` 走 `ffplay -nodisp -autoexit`（无窗口）→ `winsound`，**不许 `os.startfile` 弹外部播放器**；回执带 `play_how`/`external_window` 可核（实测 `play_how=ffplay`、`external_window=False`）。判据 `gbt_allinone/tests/test_voice_emotion.py`（11 条）+ `test_voice_policy.py`（10 条）。

**扫描默认 = 触手穿透式交叉扫描**（2026-11-27 主人令「扫描默认使用触手穿透式交叉扫描，把传统扫描清理或停用，补齐触手扫描全方位能力必须做到所有问题无所遁形」）：说"扫描/排查/查毒/查木马/找漏洞"时默认走 `penetrating_cross_scan`（六步锁链 decompose→spawn→hook→cross_validate→detect_omission→trace，每单元 ≥2 路交叉互证、不一致第三路仲裁、覆盖率<100% 有界补扫、全程留痕）；安全五类全覆盖走 `omni_security_scan`（病因 `root_cause` / 故障 `selfscan` / 漏洞 `sec_scan` OWASP+CWE / 病毒 Windows Defender 官方只读 `Get-MpComputerStatus`+`Get-MpThreatDetection` / 木马 进程落点+网络+启动项启发式），op=status/scan/virus/trojan/deep/verify。传统速扫 `quick_scan` **降级为深度兜底**（非默认）：它独家的十项 S 面安全判据（持久化/远控/IOC/供应链/hosts/伪装扩展名/反病毒可见性）经 `omni_security_scan op=deep` 调，能力全保留不丢。安全扫描一律只读检测取证，不擅自隔离/删除/杀进程，处置须显式授权并先备份。判据 `gbt_allinone/tests/test_omni_security_scan.py`（8 条）。

**编码行为纪律 · Karpathy 四条（判据层增补）**（2026-11-28 主人令「直接把这个能力融合进万能插的大脑执行层，我们主模型联通万能插大脑执行层这样不就是原生能力并且懂得这么去做事了吗」）：来源 `multica-ai/andrej-karpathy-skills`（MIT，68 行纯提示词，236,285★），**分两层落，不许混**——**懂的那层是原生的** `gbt_allinone/coding_discipline.py`（296 行：8 阶段 `orient/define/plan/mirror/implement/verify/harden/report` + 9 条不变量 + 10 级验证阶梯 + 28 章宪章摘要；`detect()` 认出编程意图后由 `apply_llm()` 自动注入，被 18 个文件引用。**它本来就在管这事，不许覆盖、不许削弱**）；**拦的那层是新增的** `gbt_allinone/coding_judges.py`（只做能机检的两条，**不重复定义原则文本**——重复必漂移）。原版把「不改无关代码/不做顺手大重构/不清理任务范围外文件」写进 `PHASES['implement']` 与 `INVARIANTS[2]`、「验证阶梯」写进 `VERIFICATION_ORDER`，但那是**语言不是闸**：模型可以读懂、同意、然后照样改。所以把最硬的两条接进 `action_gate` 真拦——`close(diff=真跑的 git diff, touched_files=本次声明改的文件)` 按 hunk 归因，**越界文件**（改了没声明的）或**纯格式化 hunk**（去掉全部空白后增删行完全相同 ⇒ 语义零变化，正是"顺手重新格式化整个文件"的机器指纹）任一出现即 `ok=False` 且**本轮不转熟**；`preflight(verify_steps=[{step, verify}])` 每步必须有可跑 verify，**弱判据**（"能跑"/"看起来对"/"make it work"/"works"）按缺判据算。**兼容保护**：不传新参数时闸的行为与旧版完全一致（不猜仓库状态、不替调用方跑 git），既有能力测试链路不被切断；强制由真源提示词承担，闸负责"传了就别想糊弄"。**为什么不做成能力位**：纯文本硬包成能力位只能让模型"取到文字"，取到 ≠ 遵守，且模型得先想到"去取一次"——循环论证；还会污染 `sensory_neighborhood` 的现算能力数。判据 `gbt_allinone/tests/test_coding_judges.py`（27 条，含"越界必被抓""纯格式化必被抓""只差一字符不许误判成格式化"三条证伪，以及 4 条**原版 `coding_discipline` 不许被削弱**的反向保护——血账：我 2026-11-28 曾用 write 直接覆盖该模块，恢复后才落成判据层）。

**固化按 V8 部署法 + 先看再动**（2026-11-26 主人令补）：① 固化不是直接写生产——先 `mirror_space` + `deployment_rehearsal` 镜像排练，全绿才 `mirror_release` 晋升；`consolidation_guard.consolidate(rehearsed=...)` 默认标 `deploy_status=UNREHEARSED`，不冒充已部署。② 不管做什么先看再动、严禁无脑操作——动手前 `action_gate` preflight 四查：evidence 非空且真在盘上、是新的（≤fresh_s 或 stale_ok+理由）、hypothesis≥8字、写/执行类要有票；拿 `gate_id` 才动，`close` 回填结果；任一不过就停，不盲猜不硬做。

| # | 纪律 | 必须怎么做（现成落点，不另起炉灶） | 违反的后果 |
|---|---|---|---|
| **D1 主执行器 = GBT万能插** | 所有可执行请求（外部连接点、内部能力、触手命令、多步流程）| 默认走同一个 `gbt_universal_plug`：连接点用 plug/invoke、旧 omni payload 用 dispatch、内部能力用 capability(kind,payload)、多步用原 DAG；最终仍转目标唯一门，保留原 `omni_plug` 能力 | 自己写 `subprocess`/`urllib`/裸 `open` 或直接绕开主入口 = 破坏统一审计/作用域门（§2.4 同款） |
| **D2 脑·眼·手默认同开、同步执行** | 任何"看+判+动手"的操作 | 默认打开并一次同拍跑：`vision_loop.loop(goal, dry=False, expect=...)` —— ①眼 `look()` ②脑 `think()` ③手 `act()` ④验 `verify()`；眼没看到/脑 BLOCKED 就停下，**绝不盲动** | 截图转文字盲操作、单帧当实时、动手后不验 —— §0 明令禁止 |
| **D3 排查故障 = 触手监控全部关联链路** | 改任何代码/配置前，以及排查故障时 | 先用触手把故障区块**关联的所有链路**都纳入监控：`impact_check op=impact {"targets":[...],"depth":N}`（改前查 1 跳必验 + 强依赖面；`wiring.json` 邻接图）→ 动后 `op=recent` 看万能插这动撞到谁 → `cross_scan`/`truth_scan`（跨维一致性）→ `shadow_check`（影子/非限定引用）；**看得全才动手**，避免修一处坏一处 | 只看单点就改 = 拿运气换进度；影子模块被误引用 = 静默解析错位 |
| **D4 修复与部署走镜像多维空间** | 任何"改完要部署/晋升"的动作 | 全程在镜像隔离带做：`mirror_space` 的 `dimension/reality` 任意改 + `mirror_plan`→`mirror_rehearse`（排练验证）→ 通过后才 `mirror_release`（内部 `deployment_rehearsal.release()` → `mirror_space.ascend()` **唯一生产写入**）；复杂改动先用 `room_space` 开隔离房间排练（房间不碰全局 reality）；`qiankun` 走完整镜像→验证→晋升链。**绝不绕过 rehearsal 直接 ascend/release** | 跳过排练直写生产 = 污染面板；`ascend` 是唯一生产写入口，门在 policy.py:520-544（deploy_publish / deploy_force，owner_override 不自带授权） |

**四条的执行顺序（每次操作固定）**：
```
D2 开脑眼手（看现状） → D3 触手扫全关联链路（看会撞到谁）
  → D1 经 GBT万能插执行（唯一门+作用域） → D3 动后 impact_check 复看波及
  → D4 镜像 rehearsal 验证 →（通过才）release 晋升
```

**机器判据**（不靠记忆，逐条可验）：
```powershell
.\pyembed\python.exe tools\codex-scripts\guard-three.py          # 三条默认闸（§2.4）
.\pyembed\python.exe tools\codex-scripts\five-dim.py cap gbt_universal_plug '{"op":"verify"}'   # D1
.\pyembed\python.exe tools\codex-scripts\five-dim.py cap vision_loop '{"op":"status"}'          # D2
.\pyembed\python.exe tools\codex-scripts\five-dim.py cap impact_check '{"op":"impact","targets":["gbt_allinone/xxx.py"],"depth":1}'  # D3 改前查关联
.\pyembed\python.exe tools\codex-scripts\five-dim.py cap impact_check '{"op":"recent"}'          # D3 动后看波及
.\pyembed\python.exe tools\codex-scripts\five-dim.py cap mirror_status                           # D4 镜像/生产漂移
```
**硬边界**：D1/D4 不因"万能插方便"就绕门或跳过镜像；门（policy 作用域）与生产隔离照旧，纪律只加"默认打开"，不加"免检通道"。

## 3. 路径规则（2026-11-04 全仓整治后）

**禁止**写死 `C:\Users\<某个人>\...`。本机曾散落 146 处指向不存在用户的路径，全部失效。

| 要什么 | 怎么写 |
|---|---|
| 包内某文件 | `ROOT = Path(__file__).resolve().parents[N]`（N = 该文件到 `payload/` 的层数） |
| 用户家目录下的东西 | `Path.home() / "..."` |
| 找外部程序（如 ComfyUI） | 先看环境变量，再 `Path.home()`，再包内；**都找不到就如实说找不到**，不要编路径 |

`tools/codex-scripts/fix-admin-paths.py` 是配套的修路器（支持干跑 / `--apply`）。

## 3.1 两个「OpenCV + 中文路径 + PowerShell 编码」的坑（已踩过两次）

### 坑 A · OpenCV 对非 ASCII 路径会**静默失败**

本仓路径含「GBT小土豆V8桌面版」。在 Windows 上：

| 调用 | 行为 |
|---|---|
| `cv2.imwrite(str(p), img)` | **返回 False，不抛异常** → 以为写好了，其实盘上没有 |
| `cv2.imread(str(p))` | **返回 None** → 以为图坏了，其实图是好的 |

**正确写法**：

```python
# 写：编码走内存，写盘走 Python
ok, buf = cv2.imencode(".png", frame)
p.write_bytes(buf.tobytes())

# 读：PIL 走 Python 文件句柄，不吃字符集这一套
from PIL import Image
img = np.asarray(Image.open(str(p)).convert("RGB"))[:, :, ::-1].copy()   # RGB → BGR
```

### 坑 B · `.ps1` 必须存成 **UTF-8 带 BOM**

PowerShell 5.1 读**无 BOM 的 UTF-8** 会按系统 ANSI(GBK) 解码：
中文变乱码，还可能吃掉字符串的结束引号，报 `The string is missing the terminator`。

```python
# 写 .ps1 一律用 utf-8-sig
Path("x.ps1").write_text(src, encoding="utf-8-sig")
```

同理，读仓里的 UTF-8 文本文件时，PowerShell 侧要显式 `Get-Content -Encoding UTF8`，
否则 `Select-String` 出来的都是乱码。

### 坑 C · `pyembed` 是 **embeddable 包**，`-m` 与 `PYTHONPATH` 都失效

`pyembed/` 根下有个 `python312._pth`（内容就三行：`python312.zip` / `.` / `Lib\site-packages`）。
**只要 `._pth` 存在，解释器就进 isolated 模式**：

| 做法 | 结果 |
|---|---|
| `.\pyembed\python.exe -m unittest ...` | ❌ `No module named 'gbt_allinone'` —— cwd 不进 `sys.path` |
| 设 `$env:PYTHONPATH` | ❌ **被整个忽略**，报错一字不差（实测过，别浪费时间） |
| `.\pyembed\python.exe xxx.py` | ✅ 但要脚本自己 `sys.path.insert(0, os.getcwd())`（`sys.path[0]` 是**脚本目录**，不是 cwd） |
| `.\pyembed\python.exe -c "..."` | ✅ 但 PowerShell 会吃掉内容里的双引号 → `SyntaxError` |

所以跑测试一律用壳：`.\pyembed\python.exe tools\codex-scripts\run-tests.py <模块名> ...`

> `._pth` 里全是相对路径，因此整个 `pyembed/` 可以整包搬走。
> 2026-11-05 就是这么把它从 `Documents\deepseek-harness\...\pyembed` 搬到本仓根下的
> （1568 文件 / 84.3 MB / Python 3.12.10），搬完 `mss` / `uiautomation` / `pyautogui` /
> `numpy` / `PIL` 全都在 —— **屏幕采集靠的就是这几个，别拿系统别的 Python 去跑本仓**。


### 坑 D · `grep` / `readFile` 的输出经过转义，判断不了源码的引号结构

`grepContent` 与 `readFile` 的文本结果都可能带 JSON 转义 —— 你在屏幕上看到的反斜杠数量
**和源码里不一样**：

| 屏幕上看到 | 源码里其实是 |
|---|---|
| `\"` | 一个 `"` |
| `\\\"` | `\"`（反斜杠 + 引号） |
| `\\n` | `\n`（反斜杠 + 字母 n，不是换行） |

于是「这个 `"` 是字符串的边界，还是字符串内部的一个转义引号」—— 这件事在屏幕上**看不出来**。

**血账（2026-11-05）**：改 `impact_check` 里「两种口径」的说明文字，把新句子和旧文本残片
拼在了一起 —— `逐字对齐"` 提前闭合了字符串、`"强边"` 这个 key 直接丢了。`grep` 看了、
`readFile` 也看了，屏幕上一切正常；文件其实 `SyntaxError`，**整个能力位 import 不了**，
而且一整天没人发现（后来是靠 `ast.parse` 逮出来的）。

**判据**：凡**动过源码里的字符串或注释文本**，收尾一律

```python
import ast, io
ast.parse(io.open(p, encoding="utf-8").read(), filename=p)   # 一秒钟指到行号
```

`ast` 会精确指出第几行、哪个 token 出问题；`grep` 会安静地骗你。
（本仓现成的机器判据：`gbt_allinone/tests/test_diag_kou_jing.py`。）

**配套**：PowerShell 下 `python -c "..."` 的双引号会被吃掉（见坑 C），
要验这类东西一律用 here-string 走 stdin：

```powershell
@'
import ast, io
ast.parse(io.open("x.py", encoding="utf-8").read(), filename="x.py")
print("OK")
'@ | .\pyembed\python.exe -
```

## 4. 怎么调能力位

```powershell
# 统一入口
.\pyembed\python.exe -c "import sys;sys.path.insert(0,'.');from gbt_allinone import api;print(api.run_task('look_grade',{'op':'list'}))"

# 五维台（人读用）
.\pyembed\python.exe tools\codex-scripts\five-dim.py cap look_grade '{"op":"list"}'
```

常用位速查：

| 位 | 干什么 |
|---|---|
| `impact_check` | **多域监控**＝影响面检查（改 X 会连带动到谁），读 `state/model-pack/wiring.json` |
| `tentacle_cognition` | 触手认知包（五件 + 三问 + 五红线）。**`op=standards` 取工程规范**：8 工序 / 9 不变量 / 10 步证据阶梯 / 28 章宪章 / 5 红线 / AGENTS 三条硬口径 / docs 律系列，**按 `scene` 挑**（不给就 verify）。实现在 `gbt_allinone/tools/standards_pack.py`；**触手启动时已由 `tentacle/bridge.build_cognition()` 自动带上**，不用手动调 |
| `omni_plug` | 万能插：`op=universal` 现场认接口生成适配器；**「全开」是 `op=surface_audit` + `op=full_sweep` + `op=discover`**（**没有 `op=all`** —— 曾写错在这里，照它调会得到 `不认的 op：all`） |
| `body_eye` / `body_see` | 看**屏幕**（截屏 → 理解 → 回坐标） |
| `vision_loop` | 眼→耳→嘴→手原生闭环（`look/hear/speak/think/act/verify/loop`） |
| `look_grade` | 外观库（调色），实现在 `tools/filmgrade.py` |
| `bounty_ops` | 安全众测闭环门面（自带 op 级门禁） |

## 4.1 新增能力位：三道门，少一道就等于没建

这是本仓最容易漏的一步，2026-11-04 实测踩过：

| 门 | 做什么 | 漏了会怎样 |
|---|---|---|
| ① desc 里写「常用说法：A / B / C。」 | `extract_intents.py` 用正则从 desc 抽触发词 | 索引里查不到这个位，只有 L2 统计去猜 |
| ② 手工加进 `router.py` 的 `INTENT_MAP` | L1 规则层（人工策展） | 同样只能靠统计碰 |
| ③ **跑 `extract_intents.py` 重建 `intent_extracted.json`** | `router.load_caps()` 读的是**这个索引**，不是注册表 | **①②都做了也命中 0** —— 索引里根本没这个位 |

**血账（2026-11-04 · see_camera）**：①②都做完后实测仍是 `L1 规则命中: 0`，
因为 `load_caps()` 打开的是 `C:\...\Desktop\intent_extracted.json`（256 KB 索引）。
跑一次 `extract_intents.py`（0.2 秒，256876 → 258232 B）之后立刻全绿。

**加规则前 vs 后（同一批原话）**：

| 原话 | 加前 | 加后 |
|---|---|---|
| 打开摄像头 | `hand_vision` L2-STAT | `see_camera` **L1-RULE 100.0** |
| 陪我看看外面 | `vision_loop` L2-STAT | `see_camera` **L1-RULE 100.0** |
| 拍一张 | `vision_embed` L2-STAT | `see_camera` **L1-RULE 100.0** |
| 连拍几张 | `vision_embed` L2-SEM | `see_camera` **L1-RULE 100.0** |

**加规则时必须同时验邻居**，否则会互抢。`see_camera` 的边界是：

- 「看屏幕 / 截屏 / 看桌面」→ `body_see`（看屏）
- 「识别图片 / 看这个图」→ `vision`（看已有的图）
- 「摄像头 / 拍一张 / 手机当摄像头」→ `see_camera`（看真实世界）

**测试时别把探针写进台账**。跑 `router.py "<原话>"` 会往
`state/query_log.jsonl`、`state/route_cache.json`、`state/last_route.json` 记账。
正确做法：跑前备份这三个文件 + 跑后还原；已经写进去的按 `ts` + `query` 白名单精确删，
不要按时间盲删（同窗口可能有真实查询）。

## 4.2 拉取源码要点赞（2026-11-04 主人令）

> 「设置一个拉取源码要求点赞。」

工具：`tools/codex-scripts/atomic-sync.py`

| 动作 | 要不要点赞 |
|---|---|
| `dry-run`（只算不写、只看 diff） | **不要** |
| 写主仓内的文件（开发改动） | 不要（那是 `code_patch` 的门在管） |
| **写产品目录 `payload/`：危险件 / 资金件** | **要** |
| **写产品目录 `payload/`：普通件（文档/技能/素材/普通代码）** | 不要 —— GBT 自决，落 `auto_approve` 账 |

> 2026-11-06 主人令（逐字）：「只有危险能力使用和资金转账需要终端 YES，其他的 GBT 自己决策不需要人工」。
> 分级写在 `atomic-sync.py` 里，随时可查：`atomic-sync.py policy`（配 `--paths-file` 可试算一批）。
> **判不准一律升 danger**；一批里只要有一件危险/资金 ⇒ **整批**要 LIKE。
> 自改门也在危险白名单里（`api.py` / `auth_gate.py` / `security/` / `caps_registry.py` / 本工具自身）。
> 想恢复旧的「逐件点赞」：`GBT_SYNC_STRICT=1`。

### 怎么点赞（必须在主仓终端由主人执行）

```powershell
# 主人在真终端里跑，会要求输入 LIKE 确认
.\GBT小土豆V8桌面版\payload\pyembed\python.exe tools\codex-scripts\atomic-sync.py like --note "把 caps_registry 的 16 个能力位拉过去"

# 然后才允许写产品目录
... atomic-sync.py put --src <主仓文件> --dst <payload文件> --root <payload> --apply
```

### 门的四条牙

1. **一次性**：点赞用掉即作废（`used: true`），不能一次点赞刷一批
2. **10 分钟 TTL**：`LIKE_TTL = 600`，过期作废（对齐攻击模式的 TTL 做法）
3. **agent 不能自批**：`like` 子命令要求 `stdin` 是真实 TTY。agent 通过管道/重定向调用时直接 `denied`
   —— 沿用本仓既有口径：「approve 在 CLI/终端侧执行，agent 不能自批」
4. **全落账**：点赞与每次拒绝都写 `state/atomic-sync/ledger.jsonl`

### 被拦时长什么样

```json
{"ok": false, "status": "need_like", "error": "还没有点赞",
 "how": "在主仓终端执行：python tools/codex-scripts/atomic-sync.py like --note \"说明\"",
 "why": "2026-11-04 主人令：拉取源码要求点赞；agent 不得自批"}
```

**看到 `need_like` 就停手报告，别想办法绕过。** 这条门的价值就在于 agent 过不去。



## 5. 改完必须自查

```powershell
# ① 全量语法
.\pyembed\python.exe -c "import py_compile,pathlib;[py_compile.compile(str(p),doraise=True,cfile=None) for p in pathlib.Path('.').rglob('*.py') if not {'pyembed','__pycache__','state','outputs'} & set(p.parts)]"

# ①.5 判据反推（每条结论都要能回到一条可复跑的证据）
.\pyembed\python.exe tools\codex-scripts\claim-audit.py run

# ② 导入冒烟（排除 store/ 这个第三方仓库快照目录）
# ③ 受影响的位跑一次真 op，看错误有没有从「路径不存在」变成「真问题」
```

`gbt_allinone/store/` 是**下载来的第三方仓库快照**（无 `__init__.py`），不是本框架代码，别去 import 它。
`gbt_allinone/tests/` 会**故意拒绝**在已绑定生产 store 的进程里跑测试 —— 那是设计，不是 bug。

## 6. 目录速查

| 路径 | 是什么 |
|---|---|
| `pyembed/` | 内置 Python **3.12.10**（embeddable 包），不用另装。**跑仓内一切 python 都用它** —— 系统别处的 Python 没有 `mss`/`uiautomation`/`pyautogui`，用它就等于"屏幕采集全灭" |
| `gbt_allinone/` | 能力位本体 + 记忆链 |
| `tools/` | 工具与 CLI（`filmgrade.py`、`control_loop.py`、`codex-scripts/`） |
| `holo_pet_w3/` | 界面与 3D 视图 |
| `state/` | 数据、记忆、绑定、设置 —— **全部数据都在这，迁移只需拷它** |
| `outputs/` | 产物与归因报告 |
| `.scratch/` | 临时产物（可删） |

## 7. 语音与视觉的既定选择

- **语音**：`edge-tts` → `zh-TW-HsiaoChenNeural` @ `+15%`（主人 2026-10-04 定）。
  打不开时退 `SAPI zh-TW (Microsoft Hanhan)`，**仍不行就不出声并报原因** ——
  **不许**用大陆腔顶替（`Microsoft Huihui`）。
- **视觉**：屏幕默认走 §0 的原生实时链路（持续帧 + UIA/OCR/视觉块 + 帧差校验）；
  单帧 `body_eye` 只作兜底并标 `degraded=true`；**摄像头**走 `see_camera`；
  两者都不许「凭想象描述」，拿不到帧就如实 `needs_camera`。
