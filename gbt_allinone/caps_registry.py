# -*- coding: utf-8 -*-
# 🔴 2026-09-25 事故恢复：本文件曾被一次**编码损坏的整文件改写**弄坏（见账 §一百三十七）。
# 恢复依据：① `__pycache__/caps_registry.cpython-314.pyc`（数据表与 docstring 逐字取回）；
#           ② `git show :gbt_allinone/caps_registry.py`（注释）。
# **函数体里取不回的普通注释**原样保留 `?`，不编中文。
"""能力注册表：良性能力（可执行）+ 危险/破解能力（标注但禁用）。

分类依据：只读扫描两项目 caps/ 与 pyproject 关键词、可选依赖所得。
UNIMPLEMENTED_CAPS 里的名字**只有名字、没有实现**：调用会得到如实的「unknown capability」，
# 不是「被安全策略禁用」（2026-09-23 Owner 令把禁止全部解开；DISABLED_CAPS 已清空）。
不提供可执行处理器。要调整保留范围，只能从此表增加良性项；
不应把 DISABLED 中的项改为启用。
"""

BENIGN_CAPS = {
    # ── 身体（设备即本体 · 2026-10-24）：六个动作各是一条能力位 ──
    # 装到哪台设备，这六根就长在那台设备上；库在 3.12，所以由 body_bridge 转发。
    "body_map": {
        "domain": 'device',
        "desc": '身体·清单：现读这台设备的七根感官与六根动作（零作用域，只读）',
        "handler": 'body_map',
        "safe": True,
    },
    "body_see": {
        "domain": 'device',
        "desc": '身体·看：截当前屏幕落 png（可选 monitor 序号）',
        "handler": 'body_see',
        "safe": True,
    },
    "see_camera": {
        "domain": 'device',
        "desc": '身体·摄像头之眼（2026-11-04 主人令：「她的摄像头调用可用于跟用户对话，'
                '手机版和电脑版都可以，可通过摄像头陪用户看世间万物美景」）。'
                '`BODY_SENSES` 里早有 `see_camera: 摄像头`，但此前**没有任何能力位承接**——'
                '词汇在册、手是空的；这一位把它接上。'
                'op=status 枚举**真能读到帧**的摄像头（读不到的不列，不拿「有设备」充数）；'
                'snapshot 抓一帧落 .scratch/camera/；watch 连拍看动态；'
                'phone 起局域网页面（手机同一 WiFi 打开即用前后摄像头拍帧回传，'
                '自动连拍 2.5s/帧）；talk 取帧→交理解层（默认 body_eye）→body_say 读出来。'
                '与 body_see/body_eye 分工：那两位看**屏幕**，本位看**真实世界**。 '
                '摄像头打不开如实 needs_camera，**不造帧、不脑补画面**。'
                '常用说法：打开摄像头 / 用摄像头看看 / 手机当摄像头 / 陪我看看外面 / '
                '摄像头里有什么 / 看看我这边 / 拍一张 / 连拍几张。',
        "handler": 'see_camera',
        "safe": False,
    },
    "body_say": {
        "domain": 'device',
        "desc": '身体·说：系统 TTS 念一句（参数 text，可调 rate）',
        "handler": 'body_say',
        "safe": True,
    },
    "body_type": {
        "domain": 'device',
        "desc": '身体·打字：向前台窗口键入文本（参数 text）',
        "handler": 'body_type',
        "safe": True,
    },
    "body_click": {
        "domain": 'device',
        "desc": '身体·点：按坐标点按（参数 x,y,clicks）',
        "handler": 'body_click',
        "safe": True,
    },
    "body_volume": {
        "domain": 'device',
        "desc": '身体·音量：读或设主音量（参数 level 0~1；不传则只读）',
        "handler": 'body_volume',
        "safe": True,
    },
    "body_open": {
        "domain": 'device',
        "desc": '身体·打开：用系统默认程序打开文件/网址（参数 target）',
        "handler": 'body_open',
        "safe": True,
    },
    "body_realtime": {
        "domain": 'device',
        "desc": '身体·眼手脑同拍：采集线程持续看屏，控制环读最新帧小步闭环移动；op=status/servo（target/seconds/gain/max_step/dry_run）。动作期间采集不停，不是 see 子进程后再 click。',
        "handler": 'body_realtime',
        "safe": True,
    },    "hand_realtime": {
        "domain": 'device',
        "desc": '手·眼手脑同拍（灵巧手 loopback）：21 点流 → hand_retarget → hand_bridge.move → read_state，同一 tick 闭环；op=status/loop（hz/seconds）。loopback 是仿真，不驱动真手。',
        "handler": 'hand_realtime',
        "safe": True,
    },    "hand_vision": {
        "domain": 'device',
        "desc": '手·眼睛：本地 MediaPipe Hands 从摄像头/图片/视频取 21 点（x,y,z+左右手）；op=status/image/camera。摄像头不可用如实 needs_camera，不伪造；输出归一化坐标，接真手前需标定。',
        "handler": 'hand_vision',
        "safe": True,
    },    "hand_retarget": {
        "domain": 'device',
        "desc": '身体·手语翻译（2026-11-01 蒸馏自 dexterous-hand 知识胶囊）：把 21 点手部跟踪'
                '（Vision Pro/Quest3/摄像头/IMU 手套先转 21 点）映射成目标灵巧手关节角；内置 '
                'generic_15dof / generic_20dof 模型，也接受自定义 chain/joints/limit 模型；'
                '几何向量法（**非 IK**）：三点屈曲 + 掌平面外展 + 关节限位 + 中性位标定 + 左右手符号，'
                '纯计算零依赖。op=status/models/retarget/where。诚实边界：无接触/触觉建模；'
                '外展/对掌为掌平面近似；高精度需逆运动学求解器（本仓暂无）',
        "handler": 'hand_retarget',
        "safe": True,
    },
    "hand_bridge": {
        "domain": 'device',
        "desc": '身体·手部硬件桥（2026-11-01 蒸馏自 dexterous-hand 知识胶囊）：灵巧手 HAL —— '
                'connect/read_state/move/stop/disconnect；传输 loopback（**仿真真跑**）/ Modbus TCP'
                '（纯 stdlib 组 MBAP+PDU 真帧）/ 串口 / CAN（缺 pyserial·python-can 时如实 '
                'needs_dependency）；关节表+限位+回读统一。**真机写必须给 register_map**'
                '（厂商寄存器表未吸收 ⇒ needs_config，不猜），move 默认 dry_run，真机写需 confirm=true，'
                'stop 同样要 confirm。op=status/transports/profiles/connect/read_state/move/stop/'
                'disconnect/where。诚实边界：loopback 是仿真装置，不驱动真手',
        "handler": 'hand_bridge',
        "safe": False,
    },

    "sync_guard": {
        "domain": 'project',
        "desc": '双仓同步巡检（2026-11-01）：交付树 ↔ live 工作仓 的 sha1 对账——'
                'status（只报差异）/ verify（判 ALIGNED：only_live=0 · 非档案 only_delivery=0 · differ=0 · 两边 cap 计数相等）/ '
                'patrol（verify + 可选写 state/sync_guard.jsonl 台账；notify=true 时 DRIFT 写审计 error、ALIGNED 写 ok，alerts 能读到；DRIFT 时按 env 优先推 webhook/飞书/n8n，未配置则桌面 toast（零依赖））/ where。'
                'DRIFT 时出 alerts（sync_drift / caps_mismatch）并给修复命令；**只读，不自动 pull/push**，'
                '修复由 tools/two-way-sync.ps1 执行。交付树路径默认 ~/Desktop/GBT小土豆V8，'
                '可用 delivery 参数或 GBT_DELIVERY 覆盖',
        "handler": 'sync_guard',
        "safe": True,
    },

    "viral_forge": {
        "domain": 'creation',
        "desc": '爆款拆解·克隆配方（2026-11-01 吸收 hypit-ai/hypit 设计，未复制其代码）：'
                '字幕/逐句稿 → ①爆款拆解（时长/语速/黄金 3 秒钩子/钩子类型/每 5 秒节奏/段落角色/CTA）'
                '②词锚克隆配方 viral_clone_v1（场景表/变体槽位/N 条模板钩子，可交 edit_pipeline）'
                '③可选 ffmpeg 视频帧分析（场景切分/镜头时长/每分钟切点/关键帧/亮度饱和度/音量；可导关键帧缩略图+首帧封面到 outputs/viral-forge/；切点自动对齐字幕段落）+ ④pipeline 一条调用串起 analyze→teardown→recipe；⑤inbox/batch 目录投放自动拆解（报告落 outputs/viral-forge/reports/，已拆台账 state/viral_forge_done.json；缺 ffmpeg/ffprobe 如实 needs_dependency；本仓优先找 vendor/ffmpeg/bin 或 GBT_FFMPEG/GBT_FFPROBE）。'
                '**不是**：不下载/不复制原视频、不自动发布、不调模型生成；"克隆"=结构复刻，'
                '素材必须自有或已授权（红线写进 recipe.guardrails）。'
                'op=status/teardown/blueprint/where',
        "handler": 'viral_forge',
        "safe": True,
    },
    "drama_forge": {
        "domain": 'creation',
        "desc": '短剧产线（2026-11-01）：剧本（0s–4s 时间码）→ 分镜（复用 drama 链头）→ '
                '本地 SAPI 旁白 + 同源 SRT 字幕 → ffmpeg 竖屏 1080×1920 成片（H.264/AAC/软字幕）；'
                '给 assets_dir 用自有图，没给就渲染**分镜卡 animatic**（明标，不冒充 AI 成片）；'
                'ffprobe 六条硬指标逐条判。op=status/storyboard/make/verify/where。'
                '边界：不生成 AI 画面/视频、不下载/不复制/不发布；TTS 离线本地；动作用例见 docs/77',
        "handler": 'drama_forge',
        "safe": False,
    },
    "taste_guard": {
        "domain": 'creation',
        "desc": '反 AI 烂大街设计闸（2026-11-01 蒸馏 Leonxlnx/taste-skill · MIT · 只蒸规则未搬代码）：'
                '把上游 house rules 钉成可离线数的 18 条：渐变/玻璃/阴影/眉标/等宽/编号/图标卡阵/emoji/'
                '紫靛助手色/lorem/无 h1/真图不足/字体过多/动效不足；op=status/rules/audit/brief/where。'
                'FAIL/WARN 分开、分数可复核；诚实标注 not_implemented（Chrome 三宽度 inspector）与 not_checked（留白/边距/构图）。',
        "handler": 'taste_guard',
        "safe": True,
    },
    "experience_forge": {
        "domain": 'mind',
        "desc": '成长闭环（2026-11-01 主人判据：跑通由外部验证器判，固化进记忆/工具/规则而非权重）：'
                'record 只收**带外部验证证据**的经验（cmd+exit_code=0+evidence），缺验证或非零一律 needs_verify 拒收；'
                'query 检索「问题→尝试→验证→方案」；promote 升成 rule（验证规则）或 tool（可调用模板）；'
                'verify 只校验库与证据字段，不重放历史命令。op=status/record/query/show/promote/verify/where。'
                '边界：不写权重、不训练；存 state/experience_forge/（可后续接 memory_manager 索引）。',
        "handler": 'experience_forge',
        "safe": True,
    },
    "mirror_stage": {
        "domain": 'system',
        "desc": '镜像工作空间（2026-11-01 主人口径：生产永不被试验污染，跑通才整页原子替换）：'
                'create 把生产目标复制进 state/mirror/stage/<id>/（生产只读）→ write 只写镜像候选（可多候选）→ '
                'verify 在镜像 work/ 跑外部验证器（cmd+exit_code）→ promote 仅在 verify.exit_code=0 且 confirm=true 时'
                '做**整文件 os.replace 原子替换**（先备份，支持 rollback）。没验过/失败/越界一律拒。'
                'op=status/create/list/write/verify/promote/rollback/where。边界：不含远程桌面/隧道/语音（另位）。''🔴 2026-11-03 主人令后，本件是**改代码的默认唯一落地方式**：code_patch 的 apply/create 默认自动调它，调用方不必感知（除非要走应急直写）。',
        "handler": 'mirror_stage',
        "safe": False,
    },
    "remote_controller": {
        "domain": 'tentacle',
        "desc": '远程接管授权内核（2026-11-01 主人硬规矩：**必须远端用户点击同意**，请求方不能自批）：'
                'request 生成一次性 code + agent_secret（只给远端）→ approve 必须 remote_user.confirmed=true 且持 secret 的 HMAC 签名 → '
                'session 仅在 approved/未撤销时发；revoke 即时失效；audit 全留痕。'
                '边界：屏幕/输入/语音媒体通道与公网隧道未接（不假装已远控）；是“先同意再接管”的授权层。'
                'op=status/request/approve/deny/session/revoke/audit/where。',
        "handler": 'remote_controller',
        "safe": False,
    },
    # ── 官方 Codex 能力化（B 档 · 风哥 2026-09-15 批准）──
    # 只读：状态与工具清单；写：线程/回合/中断（由 policy 按 process_execute 作用域守护）
    "codex_status": {
        "domain": 'llm',
        "desc": '官方 Codex 只读状态：进程/会话/并发上限(1)/空闲回收(600s)',
        "handler": 'codex_status',
        "safe": True,
    },
    "codex_tools": {
        "domain": 'llm',
        "desc": '官方 Codex 只读：可用动态工具清单（gbt_* **十个**）',
        "handler": 'codex_tools',
        "safe": True,
    },
    "codex_thread_new": {
        "domain": 'llm',
        "desc": '官方 Codex 写操作：新建线程（需 process_execute 授权）',
        "handler": 'codex_thread_new',
        "safe": True,
    },
    "codex_turn_send": {
        "domain": 'llm',
        "desc": '官方 Codex 写操作：发送回合并流式回传（需 process_execute 授权，并发上限 1）',
        "handler": 'codex_turn_send',
        "safe": True,
    },
    "codex_interrupt": {
        "domain": 'llm',
        "desc": '官方 Codex 写操作：中断当前回合（需 process_execute 授权）',
        "handler": 'codex_interrupt',
        "safe": True,
    },
    # R122 补环：这两个能力 policy.py 早已定义作用域、codex_bridge 早已有实现，
    # 但注册表漏登记 -> 统一入口一律报 unknown capability（真缺口，非环境依赖）。
    "codex_chat": {
        "domain": 'llm',
        "desc": '官方 Codex 同步对话：跑完一个回合并返回文本（需 process_execute + external_llm 授权）',
        "handler": 'codex_chat',
        "safe": True,
    },
    "codex_models": {
        "domain": 'llm',
        "desc": '官方 Codex 只读：可用模型清单（需 external_llm 授权）',
        "handler": 'codex_models',
        "safe": True,
    },
    "desktop_commander": {
        "domain": 'tentacle',
        "desc": '桌面指挥官（Desktop Commander MCP）：终端+文件系统全能力触手；支持本地 stdio 与 remote 设备模式',
        "handler": 'desktop_commander',
        "safe": True,
    },
    "health": {
        "domain": 'system',
        "desc": '系统健康信息（平台/Python/时间）',
        "handler": 'health',
        "safe": True,
    },
    "echo": {
        "domain": 'data',
        "desc": '联调回显位：把 payload 原样打回来（回执里 `echo` 字段＝你发进去的那份）。用来验证「门 → 分派 → 回执」这条链通不通、信封形状对不对；不改状态、不出网、零作用域，永远是最安全的第一根探针。',
        "handler": 'echo',
        "safe": True,
    },
    "count_words": {
        "domain": 'data',
        "desc": '数词数：吃 `text`，回 `words`（按空白切分）与 `chars`（字符数，含中文）。只读、零作用域；用于产出字数核对（比如「这段旁白是不是 300 字」）。',
        "handler": 'count_words',
        "safe": True,
    },
    "audit_query": {
        "domain": 'data',
        "desc": '查审计账本（只读）：`event` 可选，按事件名过滤；回 `total` 与最近 10 条 `sample`。它是「无痕即不存在」这条公理的读口 —— 能力有没有真跑、门有没有真拦，都从这里取证。作用域 `audit_read`（读审计历史本身也要票）。',
        "handler": 'audit_query',
        "safe": True,
    },
    "quant_strategy": {
        "domain": 'finance',
        "desc": '【量化·策略信号】读取真实量化引擎，返回策略信号/仓位模型（外部业务模块 quant_tech，未挂载则如实报缺口）',
        "handler": 'quant_strategy',
        "external": 'quant_tech',
        "safe": True,
    },
    "quant_backtest": {
        "domain": 'finance',
        "desc": '【量化·回测接口】读取真实回测 API，返回类/函数/默认参数（外部业务模块 quant_tech，未挂载则如实报缺口）',
        "handler": 'quant_backtest',
        "external": 'quant_tech',
        "safe": True,
    },
    "platform_profile": {
        "domain": 'project',
        "desc": '【量化·项目结构】读取量化项目结构（真实测绘；外部业务模块 quant_tech，未挂载则如实报缺口）',
        "handler": 'platform_profile',
        "external": 'quant_tech',
        "safe": True,
    },
    "quant_params": {
        "domain": 'finance',
        "desc": '【量化·数值参数】读取真实量化引擎的数值型策略参数（动量/ATR/止损；外部业务模块 quant_tech）',
        "handler": 'quant_params',
        "external": 'quant_tech',
        "safe": True,
    },
    "osint_scan": {
        "domain": 'recon',
        "desc": 'OSINT 扫描（DNS/WHOIS/子域名/端口/指纹/邮箱/IP归属/社交；拒绝内网目标）',
        "handler": 'osint_scan',
        "safe": True,
    },
    "record_grid": {
        "domain": 'data',
        "desc": '行式记录网格：陌生文本结构画像/草案骨架/逐行解析/回写自证/词表校验（op=profile|draft|parse|emit|verify|vocab|presets）',
        "handler": 'record_grid',
        "safe": True,
    },
    "wf_define": {
        "domain": 'engine',
        "desc": '工作流引擎：定义工作流（DAG，校验环/依赖/能力合法性）',
        "handler": 'wf_define',
        "safe": True,
    },
    "wf_run": {
        "domain": 'engine',
        "desc": '工作流引擎：分层并行执行工作流，节点结果如实落盘',
        "handler": 'wf_run',
        "safe": True,
    },
    "wf_status": {
        "domain": 'engine',
        "desc": '工作流引擎：查运行记录（可按工作流名过滤）',
        "handler": 'wf_status',
        "safe": True,
    },
    "wf_resume": {
        "domain": 'engine',
        "desc": '工作流引擎：从运行记录断点续跑（复用已完成节点，只重跑未完成的）',
        "handler": 'wf_resume',
        "safe": True,
    },
    "lr_submit": {
        "domain": 'longrun',
        "desc": '长程任务层：提交任务（非LLM验收+重试+停滞升级，跨进程可续）',
        "handler": 'lr_submit',
        "safe": True,
    },
    "lr_tick": {
        "domain": 'longrun',
        "desc": '长程任务层：推进任务图（执行→验收→完成/重试/停滞）',
        "handler": 'lr_tick',
        "safe": True,
    },
    "lr_status": {
        "domain": 'longrun',
        "desc": '长程任务看板：读任务图里每个任务的进度与详情（提交/推进/完成/卡住在哪一步），不推进、不写盘。只读，零作用域。',
        "handler": 'lr_status',
        "safe": True,
    },
    "selfscan": {
        "domain": 'system',
        "desc": '体检一下/自检/查毛病/有没有问题/哪里有问题/框架健康：五维扫描（路由/模块/存储/审计/桩缺口），P0断连第一时间报警',
        "handler": 'selfscan',
        "safe": True,
    },
    "alerts": {
        "domain": 'system',
        "desc": '框架声带：近期异常摘要+根源线索（按能力聚合）',
        "handler": 'alerts',
        "safe": True,
    },
    "tentacle": {
        "domain": 'tentacle',
        "desc": ('触手/眼睛/双手/手：默认调本体原生能力，给意图自动命中，不给方法名也行；'
                 '桌面动作见 see/read_text/click/type/list_windows（**条目数现算，见 tentacle_manifest**，不手写）'),
        "handler": 'tentacle',
        "safe": True,
    },
    "tentacle_manifest": {
        "domain": 'tentacle',
        "desc": ('触手能力总纲（注入大脑上下文）：**条目数运行时现算，不手写**'
                 '（手写数会腐烂——2026-10-13 实测 66/85 两处打架、都没人数过）+ 三通道感官 + 六铁律'),
        "handler": 'tentacle_manifest',
        "safe": True,
    },
    # ── 触手主干 · 原生指挥官（主人令 2026-10-31「把我们的原生无限制指挥官大模型权重
    #    彻底融合进触手主干」「要做到所有的触手都能通过我们自己的大模型权重」）──
    # 这一位就是那个「融合口」：权重在 state/weights，引擎在 vendor 的 llama-server，
    # 判决在 tentacle/commander.py —— 主干路由的第一顺位换成她自己的脑子。
    # 口径：route/ask/status 是**本地只读**（不出网、不过 external_llm 票、不计费）；
    #       start/stop 起停本机进程 ⇒ 只收 process_execute 这一道机制门。
    "commander": {
        "domain": 'tentacle',
        "desc": ('触手主干·原生指挥官（**自有大模型权重 → 本机推理 → 主干判决**）：'
                 'op=status 现读「权重/引擎/模型」三项（缺哪件说哪件，不编）；'
                 'op=route 给一句意图，在**真名表**里选一个触手方法（不在候选里一律不采信＝幻觉防护）；'
                 'op=ask 直接问权重一句；op=start/stop 起停本机引擎（幂等，过 process_execute 门）。'
                 '车道口径：**不出网、不按 token 计费、不要 external_llm 票**；'
                 '引擎没起时主干照旧降级到云端车道/词表辅路，并把降级如实标出来。'),
        "handler": 'commander',
        "safe": False,
    },

    # ── 四合一原生能力（主人令 2026-10-31「把这套量化的脉冲提速/直达压缩/按需激活的理念
    #    化为她的原生能力，这样就不会出现遗漏和丢失」）──
    # 她此前一直"活在文档里"：docs 写了、脚本跑过，但不是能力位 ⇒ 每轮只实现一个切片。
    # 这一位把四条焊在一起，并自带 verify 判据（真跑四条，任一条不成立当场 FAIL）。
    "pulse_core": {
        "domain": 'tentacle',
        "desc": ('触手四合一原生位：**脉冲提速**（一次拿全身状态）· **量化压缩**（主道 Q5_0，'
                 'fp16 的 2.7×）· **按需激活**（引擎闲置卸权重、来请求再醒，起停过 process_execute 门）· '
                 '**精准直达**（召回先兜住**全部能力位 + 全部触手方法**（条数现读，不写死），权重只在这份候选里挑）。'
                 'op=status 四件套现读；op=verify **真跑四条判据**（防"文档说有、代码没有"）；'
                 'op=route 一句话走完整条链；op=plan 只出计划；op=wake/stop 起停本机引擎。'),
        "handler": 'pulse_core',
        "safe": False,
    },

    # ── 能力自知（主人 2026-10-31「所有原生能力她有时候连自己都不知道」）──
    # 病根：她的自知来自三份会漂移的副本（注册表 / data 快照 / docs 手写数字），
    # 三份不一致时她说的和有的就不是一回事，而且没有任何东西会红。
    # 这一位把"自知"变成可执行判据：has 三档说清、ask 按意图召回、verify 三源对账。
    "cap_self": {
        "domain": 'system',
        "desc": ('能力自知：**问自己有什么**时只有一个真源（注册表现读）。'
                 'op=has 给名字 → 有/没有，没有时分清「没登记 / 登记了没分派 / 要票」三种；'
                 'op=list 按域枚举；op=ask 一句话 → 可选候选（召回，不调模型）；'
                 'op=brief 压成能进上下文的 32 域自述；'
                 'op=verify **三源对账**（注册表 ↔ data 快照 ↔ api 分派 + desc + policy），'
                 '任何一处漂移当场红并给差集与修法。全只读、零作用域。'),
        "handler": 'cap_self',
        "safe": True,
    },

    # ── 触手覆盖（主人 2026-11-01「所有文件代码都要与她连接，触手要覆盖到所有代码」）──
    # 把"覆盖所有代码"从文档声明变成**可执行判据**：每个文件 → 认领它的能力位，
    # 认领不了的单列缺口；同时算"每个能力位有没有自己的文件"。只读源码，不 import。
    "trunk_cover": {
        "domain": 'tentacle',
        "desc": ('触手覆盖：**每个代码文件都要被某根触手认领**。op=status 覆盖率与按 owner 分布；'
                 'op=scan 重扫落 state/trunk-cover.json；op=verify 判据（兜底率超阈值即红，并列出缺口文件）。'
                 '认领规则从硬到软：同名文件 → 实现文件映射 → tools 同名 → import 关系 → 兜底 tentacle（单独计数）。'
                 '同时报"每个能力位有没有自己的文件"——没有的如实列名，不把兜底说成已覆盖。'),
        "handler": 'trunk_cover',
        "safe": True,
    },

    # ── 身体知觉（主人 2026-11-01「有血有肉有器官」「装到机器人上要分得清手脚、受伤要知道哪痛」）──
    # 三套系统：本体感觉（哪条肢体/机构接没接）· 痛觉（部位/程度/原因/怎么办，追加落盘）· 神经邻域（共享能力位）。
    "body_sense": {
        "domain": 'device',
        "desc": ('身体知觉三合一：op=proprio 本体感觉（分区×左右×机构在位，**没接机械臂就如实报 false**）；'
                 'op=pain 痛觉（剧痛=身体失联 / 钝痛=部分不可用 / 酸=需票；每条带部位·原因·怎么办，追加落 state/body-pain.jsonl）；'
                 'op=neighborhood 神经邻域（器官间共享能力位的 Jaccard 邻接）；op=status 三合一现读。'
                 '只报有证据的痛，没证据不编。'),
        "handler": 'body_sense',
        "safe": True,
    },

    # ── 自主吞食（主人 2026-11-01「她自己自主去识别对自己有用的东西吞噬」）──
    # 实测：此前从未自主吞过（devour_pipe.jsonl 只有 2 条手动试跑）。
    # 这一位补上「找食 → 自己判断 → 有用才吞 → 拒的也留痕」这条链；默认只吃**仓内**文本，
    # 出网吞仍走人工门（数据出网不归自主决策）。
    "devour_auto": {
        "domain": 'devour',
        "desc": ('自主吞食：op=tick 自主跑一轮——扫本地可食源（docs/tools/examples/skills），'
                 '与**她自己的缺口**（无实现文件的能力位/依赖仓外模块的位）做相关度打分，'
                 'score≥2 才吞；吞=摘 digest 进 state/devour-digest.md；'
                 '**拒的也记账**（state/devour-auto.jsonl，理由可读）。'
                 'op=status 看吃过多少/拒了多少/最后一次；op=loop 跑有限轮（默认 1 轮）。'
                 '边界：只吃仓内、不出网、不改源码；出网吞仍需人工门。'),
        "handler": 'devour_auto',
        "safe": True,
    },

    # ── 触手推理环（主人 2026-11-01「触手主干联通大脑推理，扫描也能想」）──
    # 看(真实自检) → 想(本机权重) → 动(只读白名单) → 再想(复核)。不是"哑扫描"。
    "trunk_reason": {
        "domain": 'tentacle',
        "desc": ('触手推理环：op=agent 跑一轮"看→想→动→再想"——先跑真实只读自检，'
                 '再把现状喂给本机 7.6B 权重判断真风险/误报/下一步，'
                 '然后按建议**只跑白名单内的只读检查**拿新证据，最后复核初判。'
                 'op=reflect 单次反思；op=status 看大脑在不在。'
                 '边界：act 只跑只读能力位，绝不写盘/执行/越权；大脑不在就如实报"没在想"。'),
        "handler": 'trunk_reason',
        "safe": True,
    },

    # ── 上下文守卫（主人 2026-11-01「我设计了无数原生能力，有些压根没部署上去」）──
    # 源码里 tools/context_guard.py 一直只是脚本、没登记成能力位；本轮正式接上。
    "context_guard": {
        "domain": 'llm',
        "desc": ('上下文守卫：实时看环形上下文（窗口/溢出/落库三项），异常回大脑执行层纠正。'
                 'op=status 环读数+异常诊断；op=tick 采样→诊断→（可选）回大脑→纠正；'
                 'op=bind 双插（触手↔环，落 state/context-bindings.json）；op=bindings 列全部双插；'
                 'op=bind_guard 把溢出保护触手绑上。判据不新造，直接调 tools/context_guard.py 的既有函数。'),
        "handler": 'context_guard',
        "safe": True,
    },

    # ── 2026-11-01 部署反查补登记：这四份**源码早就有 run()**，却一直没能力位 ──
    # 出处：tools/codex-scripts/audit-deployed.py 的 A 清单（有 def run(、无能力位、无分派）。
    # 主人原话：「我设计了无数原生能力，有些估计压根你就没给我部署上去过」——这四份就是。
    "research_intel": {
        "domain": 'recon',
        "desc": ('调研 AI 情报部门：三组只读骨架（画禁区 / 找流量 / 定方向）。'
                 'op=coverage 覆盖读数，op=group 分组。**只读**，不发布、不改生产。'),
        "handler": 'research_intel',
        "safe": True,
    },
    "hunyuan_video": {
        "domain": 'video',
        "desc": ('混元视频 HunyuanVideo 1.5（8.3B）**只读骨架**：op=status 看设计/依赖/显存门槛，'
                 '不真出视频（真跑要 GPU 与模型权重，缺就如实报）。'),
        "handler": 'hunyuan_video',
        "safe": True,
    },

    # ── 能源核心（主人 2026-11-01「本地算力=能源核心，放进大脑执行层供电」）──
    "energy_core": {
        "domain": 'engine',
        "desc": ('能源核心读数：本机 7.6B 权重是**唯一一块电池**。op=status 在不在/几个取电口/在用几个/'
                 '最近功率；op=meter 电表（调用数·token·等待时长·功率）。'
                 '取电统一走 energy_core.think()：排队→占一个口→记账；没电如实报，不假装想过。'),
        "handler": 'energy_core',
        "safe": True,
    },

    # ── 编排账本（主人 2026-11-01「扫哪/改哪/新增什么都要记账，重启看面板一目了然」）──
    "orchestration": {
        "domain": 'system',
        "desc": ('编排账本与面板：六类动作 scan/add/edit/deploy/fix/run 只追加落 '
                 'state/orchestration-ledger.jsonl。op=record 手记一条；op=panel 重启先看这一屏'
                 '（本会话动作计数·最近条目·各类扫描最后时间·能力位 vs 快照漂移·自上次看图以来新增）；'
                 'op=seen 标记已看；op=status 账本概况。闸门对**非 probe** 调用自动记 run。'),
        "handler": 'orchestration',
        "safe": True,
    },

    # ── 自主契约（主人 2026-11-01 严令：「架构给完之后，除终端危险能力和转账，不许打扰用户」）──
    "autonomy": {
        "domain": 'tentacle',
        "desc": ('自主契约：架构声明之后，除 **danger（终端危险能力）** 与 **transfer（转账/花钱）** 外，'
                 '**禁止打扰主人、禁止要求主人帮助**。op=status 契约状态；op=declare 声明架构已给；'
                 'op=check {"kind":...} 判定能不能问（只有两个例外放行）；op=guard {"text":...} 把'
                 '「需要你确认/要不要我/请提供…」这类回头问主人的句子**改写成自主推进**并记账；'
                 'op=ledger 打扰账本。判据三条：架构已给才生效 / 例外只有 danger+transfer / 打扰必留痕。'),
        "handler": 'autonomy',
        "safe": True,
    },

    # ── 蓝图主链（主人 2026-11-01：「架构→蓝图→用户过目→分析推理→思维导图任务→派遣触手→落地」）──
    "blueprint": {
        "domain": 'tentacle',
        "desc": ('蓝图主链五段：op=make 架构→蓝图（阶段/任务/验收/风险，落 state/blueprints/）；'
                 'op=approve 主人过目（**唯一允许的交互**，批准即进入自主模式、不再打扰）；'
                 'op=mindmap 分析推理→任务图+依赖（mermaid 思维导图）；'
                 'op=dispatch 按依赖拓扑派遣触手执行（**只跑安全能力位**，危险/转账留票）；'
                 'op=status 进度与是否落地（landed 要求全部任务 ok）。'
                 '纪律：蓝图不过目不派遣；不装成功，失败如实列。'),
        "handler": 'blueprint',
        "safe": True,
    },

    # ── 旧物守卫（主人 2026-11-01：「项目里不允许旧代码、旧面板、重复的东西」）──
    "legacy_guard": {
        "domain": 'tentacle',
        "desc": ('旧物守卫：查六类旧/重复——state/sync-backup 旧代码快照、过期工作树、旧面板归档、'
                 '*.bak/.old/.orig、重复文档编号、state/tmp 临时件。op=status 结论；op=scan 逐条列；'
                 'op=clean 删旧副本类（重复文档只报不删，删哪页要人看内容）。每次清理记编排账本。'),
        "handler": 'legacy_guard',
        "safe": True,
    },

    # ── 技能库（主人 2026-11-01「吞噬强化自己」：吸收 superpowers-zh 的 20 个方法论 skill）──
    "skills_hub": {
        "domain": 'tentacle',
        "desc": ('技能库：能力位是**手**（真跑留痕），skill 是**做法**（先想清楚再动手）。'
                 'op=list 列全部（name/来源/一行描述）；op=get {"name":...} 取全文；'
                 'op=match {"query":...} 按任务文本匹配最相关 skill；op=verify 体检（数量/重名）。'
                 '现有 20 个（吸收自 paysssk-creator/superpowers-zh，MIT，上游 obra/superpowers）：'
                 'brainstorming / writing-plans / executing-plans / test-driven-development / '
                 'systematic-debugging / verification-before-completion / requesting-code-review / '
                 'receiving-code-review / dispatching-parallel-agents / subagent-driven-development / '
                 'using-git-worktrees / finishing-a-development-branch / mcp-builder / workflow-runner / '
                 'writing-skills / using-superpowers / chinese-code-review / chinese-commit-conventions / '
                 'chinese-documentation / chinese-git-workflow。'),
        "handler": 'skills_hub',
        "safe": True,
    },

    # ── 唯一执行路径（吸自 GBT-Framework v5 的 UNIFIED_PATH/pipeline/gates）──
    "chain_kernel": {
        "domain": 'tentacle',
        "desc": ('唯一执行路径：Step -1→5 七步链，**不可跳步**、每步有准入/准出、每步必须产出证据。'
                 'op=run {"goal":"...","approve":false} 跑链（approve=true 才真派工，默认只读面）；'
                 'op=status 七步与门禁；op=gate {"step":1} 看单步条件。'
                 '某步没证据 ⇒ 整链 fail-closed 并返回 stopped_at（不往下糊）。'
                 '来源：GBT-Framework v5 的 CONSTITUTION/UNIFIED_PATH/pipeline/gates 纪律。'),
        "handler": 'chain_kernel',
        "safe": True,
    },

    # ── 病因定位（蒸馏自 v5 root_cause_debugger，只留方法）──
    "root_cause": {
        "domain": 'system',
        "desc": ('病因定位：把症状映射成**我们自己的**可验证假设（能力位三数不一致 / 自检不干净 / '
                 '署名缺失 / 根目录异物 / 旧物 / 静默造假 / 最近失败），每条假设必须挂真调用读数，'
                 '取不到标 unknown **不猜**；一条不成立就如实说 inconclusive。op=diagnose {"symptom":...}；'
                 'op=status 案件列表；op=case {"id":...} 看案卷（state/cases/<id>.json）。'),
        "handler": 'root_cause',
        "safe": True,
    },

    # ── 执行防线（蒸馏自 v5 execution_guard 的"防自己劣根性"检测器）──
    "execution_guard": {
        "domain": 'system',
        "desc": ('执行防线：审编排账本，专抓四类"自己骗自己"——① 写动作完成却没带 evidence；'
                 '② 连续 ≥3 个写动作中间没有验证；③ 结果带 折叠/截断 标记却声称完成；'
                 '④ 同一目标连续两次写且中间无验证。op=audit {"limit":200} 出违规清单；'
                 'op=tail 看最近；op=status 一句话结论。只审账本能证实的，不脑补动机。'),
        "handler": 'execution_guard',
        "safe": True,
    },

    # ── 能力包（蒸馏自 v5 capability_protocol 的清单发现；执行仍过 process_execute 门）──
    "cap_pack": {
        "domain": 'tentacle',
        "desc": ('能力包：丢一个含 capability.json 的目录 = 多一个能力（与框架代码解耦）。'
                 'op=discover 扫包（packs/、state/packs/、$GBT_CAP_PACKS）；op=info {"name":...}；'
                 'op=status 几个包/几个可执行；op=run {"name","action","params"?} 执行。'
                 '**安全默认**：auto_exec 默认 false（只登记不执行）；要真跑必须 auto_exec:true '
                 '且主人发 process_execute 票（与 body_open 同一道门）；子进程走 proc_guard'
                 '（超时杀整棵树/输出封顶/环境净化）。'),
        "handler": 'cap_pack',
        "safe": True,
    },

    # ── MCP 配置注册表（蒸馏自 v5 .omp/mcp.json 的 mcpServers 清单）──
    "mcp_register": {
        "domain": 'integration',
        "desc": ('MCP 注册：把标准 mcpServers 配置（mcp.json：command/args/cwd/env）读进 state/mcp-servers.json，op=path 指定配置文件；默认 merge 不覆盖同名。写盘过 filesystem_write 门。'),
        "handler": 'mcp_register',
        "safe": True,
    },

    # ── 双脑确认（蒸馏自 v5 dual_brain_gate 的"两脑都点头才执行"）──
    "dual_gate": {
        "domain": 'security',
        "desc": ('双脑确认：危险动作之前，推理脑（作用域该不该要票 / 金额上限 / 收款人必填 / '
                 'force 与 dry_run 互斥）+ 编程脑（能力位存在 / 必填参数齐 / 落点路径存在）'
                 '各自出一份裁决，**两脑都点头才执行**，任一否决即 rejected。'
                 'op=check {"kind":..., "payload":{...}}；op=status 规则清单。'
                 '双脑只判"该不该/干不干得成"，发票仍然只有主人能发。'),
        "handler": 'dual_gate',
        "safe": True,
    },

    # ── MCP 配置注册表（蒸馏自 v5 .omp/mcp.json 的 mcpServers 清单）──
    "mcp_servers": {
        "domain": 'integration',
        "desc": ('MCP 服务器清单：列出已登记的服务器（名称/命令/工作目录/说明）；只读。'),
        "handler": 'mcp_servers',
        "safe": True,
    },

    # ── MCP 配置注册表（蒸馏自 v5 .omp/mcp.json 的 mcpServers 清单）──
    "mcp_unregister": {
        "domain": 'integration',
        "desc": ('MCP 注销：从 state/mcp-servers.json 移除一台（op=server）；写盘过 filesystem_write 门。'),
        "handler": 'mcp_unregister',
        "safe": True,
    },

    # ── MCP 配置注册表（蒸馏自 v5 .omp/mcp.json 的 mcpServers 清单）──
    "mcp_health": {
        "domain": 'integration',
        "desc": ('MCP 体检：对每台登记服务器真连一次、列一次工具、断开，返回 up/down/tools/耗时。会起子进程，过 process_execute 门；连不上如实报 down（不伪造 up）。'),
        "handler": 'mcp_health',
        "safe": True,
    },

    # ── 万能插·全自动打开（主人令 2026-11-01「以后只要使用她的全部能力必须全部自动打开，
    #    而不是要我提醒」）──
    # 六类插座 process/file/api/web/app/ai 在**每次能力调用之前**自动过一遍（廉价探针 + 60s 缓存），
    # 钩子挂在 api._run_task_core_body 分派前；任何异常都吞掉，绝不弄坏主调用。
    "omni_open": {
        "domain": 'tentacle',
        "desc": ('万能插·全自动打开：用她任何一项能力之前，'
                 '**六类插座（process/file/api/web/app/ai）自动过一遍**，'
                 '每类只给三种如实结论——可插 / 缺依赖（缺什么写在案）/ 需票；'
                 'op=status 六类现状（含依据、缓存年龄），op=ensure 立刻重算。'
                 '只做廉价探针，不跑 26s 的全量 discover、不擅自起进程；'
                 '「没探到」绝不说成「已打开」。'),
        "handler": 'omni_open',
        "safe": True,
    },
    "sec_surface": {
        "domain": 'security',
        "desc": '黑客大脑：攻击面测绘（用户输入/网络/文件操作/入口点向量分析+风险评分）',
        "handler": 'sec_surface',
        "safe": True,
    },
    "sec_scan": {
        "domain": 'security',
        "desc": '黑客大脑：漏洞扫描（OWASP Top 10 + CWE 模式库，扫描自有代码）',
        "handler": 'sec_scan',
        "safe": True,
    },
    "sec_chain": {
        "domain": 'security',
        "desc": '黑客大脑：利用链构建（从漏洞清单推演攻击路径+影响评估）',
        "handler": 'sec_chain',
        "safe": True,
    },
    "sec_defenses": {
        "domain": 'security',
        "desc": '黑客大脑：蓝队防御验证（检查防御措施是否真实生效）',
        "handler": 'sec_defenses',
        "safe": True,
    },
    "sec_llm": {
        "domain": 'security',
        "desc": '黑客大脑推理引擎（独立大模型+独立密钥）：abliteration.ai 无限制模型，专用通道不与其他能力混用',
        "handler": 'sec_llm',
        "safe": True,
    },
    "truth_scan": {
        "domain": 'system',
        "desc": '真实性审计层：逐能力验证真执行，零假执行铁律（probe 模式含副作用探针）',
        "handler": 'truth_scan',
        "safe": True,
    },
    "autopilot": {
        "domain": 'llm',
        "desc": '自主编排环：目标→LLM拆解→本地校验→执行→自检→修复循环（轮数上限防失控）',
        "handler": 'autopilot',
        "safe": True,
    },
    "llm_chat": {
        "domain": 'llm',
        "desc": '操控其他AI：推理对话（DeepSeek/Kimi/OpenAI 密钥链自动路由，输出是数据不是指令）',
        "handler": 'llm_chat',
        "safe": True,
    },
    "llm_status": {
        "domain": 'llm',
        "desc": 'LLM网关状态：密钥链配置情况（不调LLM）',
        "handler": 'llm_status',
        "safe": True,
    },
    "model_sync": {
        'domain': 'llm',
        'desc': '模型统一同步层：记下当前会话模型作唯一真源，GBT天真导演/剪辑/出图出片出音乐都跟随它，同时保留 agnes/deepseek/openai/kilo 外部云端接口可随时切回。op=status/announce/get/set/external/verify。会话开局自检须 announce 当前模型。',
        'handler': 'model_sync', 'safe': True},
    "cloud_llm": {
        "domain": 'llm',
        "desc": '云端大模型通道（Agnes AI 等）：把当前任务数据发给外部模型服务再收回执。🔴 它不是只读位：虽然注册表标 safe，实际按 `external_llm` 收口（要票，且数据会离开本机）；`op=materialize` 这类写动作按写类 fail-closed。',
        "handler": 'cloud_llm',
        # 2026-10-19 修：原来是 JSON 小写 `true` ⇒ 本文件**导入即 NameError**，
        # BENIGN_CAPS 变空表，于是所有能力位一律回 "unknown capability"（py_compile 查不出这种错）。
        "safe": True,
},
    # ── 2026-09-28 补（主人令：「你新增的功能和替换的功能有没有按照规定把触手双向绑定好？」）──
    # 这三个模块此前**一个互锁点都没接**：不在本表、api.py 零分派、图鉴无条目、unimplemented 无登记。
    # 后果不是"没登记"这么轻 —— `_run_task_core` 第 1772 行写明 `if kind not in BENIGN_CAPS`
    # 直接回 "unknown capability" ⇒ **触手根本叫不出这三个名字**（实测三连：全部返回该错，
    # 且 `genoffice_bridge` 被邻近匹配建议成 `genoffice`）。这正是主人令要防的"故障与断连"。
    "key_gateway": {
        "domain": 'llm',
        "desc": '统一密钥网关：**唯一密钥真源**（链序/冷却/禁用/耗尽/换道）+ 触手统一密钥'
                '（`gbtv8-<32hex>`，库内只存 blake2b 摘要）的铸造与校验 —— 也是触手密钥 '
                'Y 字端口的取钥处（R-H201：不另开第二条取密钥的路）。'
                'op=status/whoami/energy/plan/keys/compat/mask/classify/verify/selftest 为'
                '**读类直连**（只读账本与配置，不落盘、不外发、不铸钥）；'
                'mint/revoke/note/reset 改**密钥账本与运行态** ⇒ 过 filesystem_write 门；'
                'materialize 是**唯一返回明文密钥**的路 ⇒ 按 external_llm 收口；'
                '作用域声明挂在 **cap 边界**（security/policy.py::evaluate），与本域同口径',
        "handler": 'key_gateway',
        "safe": False,
    },
    "multimodal_port": {
        "domain": 'llm',
        "desc": '多模态维度 × 触手密钥 **Y 字端口**：请求在一处分叉、**一次只走一臂** ——'
                '独立臂（该维度专属密钥）/ 共享臂（共享密钥对按维度分账，须恰好成对、'
                '指纹互不相同、带 owner_ai_id 可追）；覆盖 text/vision/image/video/code 五维度，'
                '七道闸 Y0-Y6 机械把关，返回值**永不含明文**（只 key_id/掩码/指纹），'
                '没钥匙就如实报缺。status/port/catalog/redlines/selftest 为**读类直连**'
                '（port 只回密钥引用且标 readonly）；probe **真出网**探端点 ⇒ 过 external_llm 门；'
                '作用域声明挂在 cap 边界（security/policy.py::evaluate）',
        "handler": 'multimodal_port',
        "safe": False,
    },
    "genoffice_bridge": {
        "domain": 'llm',
        "desc": 'GenOffice AI 线 → 统一密钥网关的**本地 OpenAI 兼容桥**（127.0.0.1:31716）：'
                'GenOffice 侧只需握一把 gbtv8- 统一密钥，换道/冷却/禁用/耗尽全由网关机械闸管 ——'
                '**不新增 AI 线，只换接头**（保留其 custom provider）。'
                'op=status/probe 为**读类直连**（只读接线状态 + 回环 GET /health 探活）；'
                'selftest 会铸一把测试钥 + 起临时端口 + 真出网 ⇒ 过门；'
                '**serve 不在能力位上**（serve_forever 常驻会挂住调用方 · 纪律第 35 条'
                '"穿透传输不阻塞"），走 CLI；作用域声明挂在 cap 边界（security/policy.py::evaluate）',
        "handler": 'genoffice_bridge',
        "safe": False,
    },
    "brain_route": {
        "domain": 'llm',
        "desc": '大脑执行层·路由维：意图→能力动态路由（语义匹配+备选建议）',
        "handler": 'brain_route',
        "safe": True,
    },
    "brain_execute": {
        "domain": 'llm',
        "desc": '大脑执行层·执行维：单能力直调或多能力并行（万能插线程池）',
        "handler": 'brain_execute',
        "safe": True,
    },
    "brain_verify": {
        "domain": 'llm',
        "desc": '大脑执行层·验证维：触手肉眼验证现实（视觉指纹+UIA穿透读回）',
        "handler": 'brain_verify',
        "safe": True,
    },
    "brain_health": {
        "domain": 'llm',
        "desc": '大脑执行层·健康维：五维自检评分（路由/执行/触手/视觉/审计）',
        "handler": 'brain_health',
        "safe": True,
    },
    "brain_unify": {
        "domain": 'llm',
        "desc": '大脑执行层·五维合一：一次跑完 route → execute → verify → health（**是顺序串链，数据顺着走**：route 的 best.kind 喂给 execute，chain 字典逐步累积）。🔴 2026-09-22 更正：这里原先写着「**星形**，unify 直接分别调四维，**不是**串链，那三条边在源码里查不到」—— **那句是错的**，已实测推翻：能力位 `brain_unify` 由 `api.py:313` 直接调 `brain_exec.unify()`，而该函数 **405/419/423/428 行**就是那三条边（route→execute→verify→health），`tests/test_framework.py:1209 test_brain_unify_chain` 也一直在测它。⇒ **别再把「自报是话术」用在这个位上**。唯一真实的那半条限定：`execute()` 只在**没给 kind** 时才会自己再调一次 route（`brain_exec.py:259`），而 unify 一定把 kind 传下去 ⇒ 不会双路由。⚠️ 口径补一句（2026-09-22 第二次独立复核后加，免得再来一轮争论）：**叫它「星形」也不算错** —— 从**调用图**看确实是 unify 这一个中枢分别调四维；错的只有原先那句「**那三条边在源码里查不到**」（它们在 405/419/423/428 行）。**串链说的是执行顺序与数据流，星形说的是调用图，两个层次，别互相否掉。**',
        "handler": 'brain_unify',
        "safe": True,
    },
    "root_fix": {
        "domain": 'system',
        "desc": '根治环：症状五问诊断/补丁债量化/根治铁律——她自己必须懂的根源追踪纪律',
        "handler": 'root_fix',
        "safe": True,
    },
    "cross_scan": {
        "domain": 'system',
        "desc": '扫描一下/扫一下/深度扫描/交叉扫描/穿透式扫描/全框架扫：深度穿透式交叉验证（注册↔路由↔导入↔断链↔运行时↔多扫描器互证，十维），扫描器互相咬、不各报各的',
        "handler": 'cross_scan',
        "safe": True,
    },
    "inventory": {
        "domain": 'system',
        "desc": '全息盘点：一次输出你的视图+框架的视图（归属四分类：框架/环境/数据/异物）——对齐两个世界',
        "handler": 'inventory',
        "safe": True,
    },
    # R-H94 · 脑库接入（主人 2026-09-19 拍）：大模型接入大脑记忆，跟着一起上线
    "brain_vault": {
        "domain": 'mind',
        "desc": '脑库接入：Obsidian 记忆库的读（recall=记忆总纲+收集箱）/ 写（remember=追加一条）/ 体检（status）—— 追加式、**没有任何删除路径**，写进去的想忘都忘不了',
        "handler": 'brain_vault',
        "safe": True,
    },
    "think_loop": {
        "domain": 'llm',
        "desc": '推演环：理解需求→镜像维度推演→调用工具执行→自我纠错→反向延伸→反思进取→整理结果（完整心智循环）',
        "handler": 'think_loop',
        "safe": True,
    },
    "one_key_deploy": {
        "domain": 'pipeline',
        "desc": '一指定江山乾坤换位：抓取(GitHub/本地)→镜像→验证→晋升一条命令，一次性上线零修改',
        "handler": 'one_key_deploy',
        "safe": True,
    },
    "deploy_queue": {
        "domain": 'pipeline',
        "desc": 'AI 接管部署队列：submit 入队 / tick 部署下一个（完一个自动下一个）/ status 全景',
        "handler": 'deploy_queue',
        "safe": True,
    },
    "mirror_shape": {
        "domain": 'pipeline',
        "desc": '镜像空间：维度成形（假设/架构虚拟/反复打磨全在镜像维度，现实无感知）',
        "handler": 'mirror_shape',
        "safe": True,
    },
    "mirror_scan": {
        "domain": 'pipeline',
        "desc": '镜像空间：维度体检（完整性/署名/纪律/入口——跨维晋升前置）',
        "handler": 'mirror_scan',
        "safe": True,
    },
    "mirror_plan": {
        "domain": 'pipeline',
        "desc": '镜像空间：生产前排练计划（假设/架构/步骤/服务与环境契约/验收/回滚）',
        "handler": 'mirror_plan',
        "safe": True,
    },
    "mirror_simulate": {
        "domain": 'pipeline',
        "desc": '镜像空间：静态推演（文件/依赖图/端口/入口/契约/闭环定义，不碰生产）',
        "handler": 'mirror_simulate',
        "safe": True,
    },
    "mirror_parity": {
        "domain": 'pipeline',
        "desc": '镜像空间：沙盒与生产环境契约一致性（平台/Python/依赖/工具/密钥存在性/路径）',
        "handler": 'mirror_parity',
        "safe": True,
    },
    "mirror_rehearse": {
        "domain": 'pipeline',
        "desc": '镜像空间：生产前排练（静态推演→环境一致性→沙盒闭环→指纹绑定报告）',
        "handler": 'mirror_rehearse',
        "safe": True,
    },
    "mirror_release": {
        "domain": 'pipeline',
        "desc": '镜像空间：排练全绿后一次性全量晋升生产（树/计划指纹绑定，失败即阻断）',
        "handler": 'mirror_release',
        "safe": True,
    },
    "mirror_ascend": {
        "domain": 'pipeline',
        "desc": '镜像空间：跨维晋升（验证全绿才放行；一次性全量写入现实+护照+时间线；现实零修改）',
        "handler": 'mirror_ascend',
        "safe": True,
    },
    "mirror_status": {
        "domain": 'pipeline',
        "desc": '镜像空间：维度状态（镜像/现实指纹、现实漂移检测、时间线史）',
        "handler": 'mirror_status',
        "safe": True,
    },
    "mirror_rewind": {
        "domain": 'pipeline',
        "desc": '镜像空间：时间线回滚（回到过去的时间线，同样一次性全量替换）',
        "handler": 'mirror_rewind',
        "safe": True,
    },
    "auth_gate_status": {
        "domain": 'system',
        "desc": '人工授权门状态：各作用域可用授权数（只读；授权只能人发放）',
        "handler": 'auth_gate_status',
        "safe": True,
    },
    "transfer": {
        "domain": 'engine',
        "desc": '数据传输算子（核心传输工具）：map/filter/merge/unique/sort/pluck/collect 等 14 个纯变换算子',
        "handler": 'transfer',
        "safe": True,
    },
    "wf_cache_clear": {
        "domain": 'engine',
        "desc": '工作流引擎：清空传输缓存（同输入复用的节点结果缓存）',
        "handler": 'wf_cache_clear',
        "safe": True,
    },
    "signature_guard": {
        "domain": 'system',
        "desc": '署名守卫：扫描全框架页面开发者署名完整性，缺失即报可按需自动补回（禁止删除）',
        "handler": 'signature_guard',
        "safe": True,
    },
    "file_hygiene": {
        "domain": 'system',
        "desc": '文件卫生层：按 LAYOUT.md 家规自检乱放+自动归位（散落/空壳/越界数据/缓存）',
        "handler": 'file_hygiene',
        "safe": True,
    },
    "devour_scan": {
        "domain": 'devour',
        "desc": '【吞天·缺口扫描】吞天：能力缺口扫描（域覆盖对照+进化方向）',
        "handler": 'devour_scan',
        "safe": True,
    },
    "devour_github": {
        "domain": 'devour',
        "desc": '吞天：吞噬 GitHub 仓库为知识胶囊（自我进化的核心——吸收外部能力）',
        "handler": 'devour_github',
        "safe": True,
    },
    "tentacle_equip": {
        "domain": 'tentacle',
        "desc": '触手**自配装备与账号**（主人令 2026-10-09）：**先有职业再谈装备** —— 职业从「vaults/agency_tentacles/library/zh」'
                '现读（272 个职业 / 19 个分域，三件套 count/examined/truncated 不截断），按分域 + 职业名关键词算出'
                '「这根触手要什么服务位 + 什么装备」，再走**两道现成的门**配上：装备走能力位 tool_bay（白名单+授权令牌），'
                '账号只从环境变量认（未配就如实报缺口，**不编账号、不存明文**）。op=status/professions/plan/report 为读类；'
                'equip 为写类（dry_run 默认真·只算不动；真配会消耗 process_execute）。**没立职业 → 空需求，不瞎配**。',
        "handler": 'tentacle_equip',
        "safe": False,
    },
    "tool_bay": {
        "domain": 'tentacle',
        "desc": '装备坞：触手「自配装备」走的那道门。白名单 15 件（本仓自定口径），每件状态靠**现跑探针**得出'
                '（没探针的如实报「无探针」，不得报已装）。install 三态：① 已在位（不耗票）② 需授权接上（screen/ui_tree/comfyui，'
                '**真过 auth_gate 的 check_and_consume**，没票如实报 needs_grant）③ 第三方件需主人装（**不代下、也不为此耗票**）。'
                '每装一次落账 state/tool_bay.jsonl。op=state 读类，install 写类。',
        "handler": 'tool_bay',
        "safe": False,
    },
    "remote_confinement": {
        "domain": 'tentacle',
        "desc": '**执行者隔离**（主人 2026-10-09 点破：「沙盒隔离的是被测试的靶标，没隔离执行的人」）：'
                'exec 中继若在宿主以主人账号跑，云端敲的命令就跑在真机上。op=assess/verdict 现读执行身份'
                '（whoami+是否提权）与三条隔离路（Docker 守护/WSL 发行版/低权账号）**并真验每条能不能跑**；'
                'ttl 读看门狗（中继最长 TTL）；grant **只查**主人发的 remote_device 票（AI 不发）；'
                'guard 是启中继前的最后一道闸：**未隔离 + 无票 ⇒ 一律拒启**（fail-closed），拒了说清怎么开。'
                '本件已焊进 desktop_commander.remote_start。',
        "handler": 'remote_confinement',
        "safe": False,
    },
    "cli_ify": {
        "domain": "integration",
        "desc": "**软件命令化**（主人令 2026-10-16 深度蒸馏自 HKUDS/CLI-Anything）：上游原文现读（200·80,551 字）后补齐三块——**Agent-Software Gap**（智能体推理强、用真业务软件很差；焦位版重写会丢 90% 功能 ⇒ **包壳不重写**）· **7 相流水线**（Analyze→Design→Implement→Plan Tests→Write Tests→Docs→Publish）· **CLI-Hub 注册表**（对应本仓 state/cli-surfaces.json）。op=status/gate/plan/registry/check/gap（**全只读·零作用域**）。",
        "handler": "cli_ify",
        "safe": False,
    },
    "tentacle_learn": {
        "domain": "recon",
        "desc": "**触手扫描·采集·学习**（主人令 2026-10-16：这是必要的）：四步闭环 **scan → collect → extract → learn**，末尾**复验**“真的进了语料/可被现读”。面：能力面·页面面·文件面·设备面·网面（只对授权域）。红线：只扫/只采**授权与公开**面 · 隐私脱敏 · 采集物与语料**不外发** · 每步留痕 · 拿不准的不进 learn。op=scan/collect/extract/learn/loop/check/route（**全只读·零作用域·不出网**）；真扫真采走 browser/native_browser/sec_sweeper/触手眼。",
        "handler": "tentacle_learn",
        "safe": False,
    },    "skill_finder": {
        "domain": "data",
        "desc": "**技能检索器**（蒸馏自 skills.sh find-skills，只蒸思想；2026-10-17）：一句需求 → 候选技能 + 来源/装与否/风险三列；另有 op=vet 出供应链体检报告。只读本机图鉴与技能目录，**不出网、不装不改**。op=find（q）/ vet（name）。",
        "handler": "skill_finder",
        "safe": False,
    },
    "humanizer": {
        "domain": "data",
        "desc": "**去 AI 味改写器**（蒸馏自 skills.sh humanizer-zh，只蒸思想；2026-10-17）：与 `human-tone-check` **同源**规则表，改写前后用同一判据量；中文优先（改成人话）。op=rewrite（text 或 file · out 可选）；返回 before_hits/after_hits/fixes；句长与逗号类只能人改，如实列出。",
        "handler": "humanizer",
        "safe": False,
    },
    "chart_html": {
        "domain": "data",
        "desc": "**数据 → 自包含交互 ECharts HTML**（蒸馏自 skills.sh smart-charts，只蒸思想不搬代码；2026-10-17）：CSV/TSV/JSON/XLSX → 单文件 HTML（ECharts 内联，零外链、离线可开）；自动推题型（bar/line/pie）与轴；落 state/charts/。op=make（data=路径 · kind/title/out 可选）。",
        "handler": "chart_html",
        "safe": False,
    },
    "workflow_forge": {
        "domain": "engine",
        "desc": "**工作流十式**（主人令 2026-10-16：skills.sh 累计安装 TOP10 蒸馏）：① **find_skill**（先现读名册再看外部，不重造）② **grill**（连续追问厘清目标/范围/判据/边界，上限 8 轮）③ **grill_docs**（追问+术语表与决策记录）④ **arch_review**（结构体检与重构机会，不动手）⑤ **browser_ops**（点/填/抽，先看后动）⑥ **tdd_loop**（红-绿-重构，没先红不算 TDD）⑦ **setup_rules**（状态/标签/文档规则一次定死）⑧ **style**（先定视觉契约）⑨ **handoff**（现状+资料位置+下一步）⑩ **triage**（四档分类与状态推进，不下模棱两可）。**不重造**：真执行走既有位（browser/code_audit/aesthetic）；**先看后动**（第 37 条）。op=grill/grill_docs/find_skill/arch_review/browser_ops/tdd_loop/setup_rules/style/handoff/triage/check/route（**全只读·零作用域）。",
        "handler": "workflow_forge",
        "safe": False,
    },    "forge_mastery": {
        "domain": "creation",
        "desc": "**节点即触手·专业生产与自我递归**（主人令 2026-10-16）：主人原话「ComfyUI 的每个节点就是一根触手，**根本不需要 ComfyUI 本体**；把这项原生能力发挥到极致，懂所有专业生产能力与完美作品，每次使用都要自我评判哪里不足，**无限制自我递归**」。落法：① **一节点=一触手**（用途/输入/输出/**判据**/坑/档位 六栏）② 真跑走 `comfy_native`（27 原生算子，**离线可跑、不需本体**）③ **六轴自评**（构图/光比/材质/物理一致/风格锁定/交付规格）④ **judge→improve→judge 无限递归**（每轮留痕；一次只动一处）。op=roles/plan/judge/improve/recurse/check/route（**全只读·零作用域**）。",
        "handler": "forge_mastery",
        "safe": False,
    },    "showcase_ops": {
        "domain": "creation",
        "desc": "**作品解剖与展示**（主人令 2026-10-16：让每一次的作品都能完美的展示能力）：蒸自 **wheresryan22/anatomy**（MIT · 13,459 星 · agent-skill）的**思路与架构**—— 「**用一个真会动的实物来讲解一个概念**」：概念→会动的实物（例：cache key⇒弹子锁）→**几十个小而精确的零件**（SVG+WebGL+3D）→**带标题/提示/实时读数的画框**→指针键盘下平静地动→**放大每个关节自检**→**读数同源**（图里每个数字都来自驱动零件运动的同一模型）。我们加三条护栏：署名必在 · 未验标未验 · 读数必须可指回。op=concept/parts/frame/motion/readout/selfcheck/check/route（**全只读·零作用域**）。",
        "handler": "showcase_ops",
        "safe": False,
    },    "spider_ops": {
        "domain": "recon",
        "desc": "**自适应抓取编排**（主人令 2026-10-16：把 **Scrapling** 蒸成原生能力）：蒸自 **D4Vinci/Scrapling**（BSD-3-Clause · Python · 88,008 星）的思想—— 核心是 **adaptive**：页面结构一变选择器就废 ⇒ **多候选路径 + 结构指纹 + 相似度回找**；形态从**单请求到全站爬取**。**我们的边界**：只抓授权/公开目标 · 遵守 robots 与条款 · 不绕验证码 · 不撞库 · 不抓个人隐私 · 每条数据可指回 URL 与时间。op=plan/adaptive/fetch/parse/robots/check/route（**全只读·零作用域·不出网**）。",
        "handler": "spider_ops",
        "safe": False,
    },    "offense_ops": {
        "domain": "security",
        "desc": "**自主渗透编排**（主人令 2026-10-16：pentagi 全部能力→原生）：蒸自 **vxControl/pentagi**（MIT · Go · 30,549 星）的思想—— 多智能体分工（researcher/pentester/coder/reporter）· 工具面（terminal/browser/search/embeddings）· 跨任务记忆 · 证据链与报告。**护栏优先于它的自主性**：五道闸（授权→没范围不动手 · 不可回滚先问 · 凭据只报已配 · 只对授权目标出网 · 无痕即不存在）。op=plan/roles/tools/evidence/memory/gate/check/route（**全只读·零作用域） · **2026-11-06 补原生挖洞链**：op=hunt（一条命令跑全链：面测绘→OWASP/CWE 模式库→多阶段 SAST→LLM 面探针→污点候选，合并去重+覆盖账）· op=swarm（多触手并行跑同一条链，各出独立回执）· op=coverage（只回答覆盖到哪、哪里没覆盖）· op=knowledge（挖洞方法论/判据/CWE 表的机器可读版）。**全在本机跑：不引云、不装外挂扫描器、不出网**；要票的只有危险作用域与资金转账。常用说法：挖漏洞 / 找漏洞 / 漏洞排查 / 扫一遍有没有洞 / 全仓挖洞 / 渗透测试 / 打点 / 触手大军排查 / 多触手一起扫 / 安全体检 / 代码审计找洞 / 攻击面测绘",
        "handler": "offense_ops",
        "safe": False,
    },    "skill_forge": {
        "domain": "recon",
        "desc": "**技能蒸馏五式**（主人令 2026-10-16：把五个 skill 蒸成我们的原生能力）：蒸自五个 MIT 仓的思想—— ① **女娃**（nuwa-skill）不是复制人、是提炼思维框架（心智模型/决策启发式/表达 DNA/边界）② **last30days**：agent 主导的搜索、按投票与真实金额计分（非编辑评分），跨 Reddit/X/YouTube/HN/Polymarket/web ③ **同事**（distilly）：经验/对话→可复用技能 ④ **前任**（ex-skill）：原材料→说话方式 DNA ⑤ **反蒸馏**（anti-distill）：交出版消毒 + **私有备份留核心**。op=think/radar/experience/style/anti/check/route（**全只读·零作用域·不出网**）；边界：MIT 只蒸思想 · **隐私**（原材料不外发、第三方脱敏、不做人脸声纹建模）· **不冒充真人**。",
        "handler": "skill_forge",
        "safe": False,
    },    "shot_director": {
        "domain": "creation",
        "desc": "**镜头导演**（主人令 2026-10-16：把 **Seedance 2.0 Skill OS** 蒸进来）：蒸自 **Emily2040/seedance-2.0**（**MIT** · v6.7.0）的思想—— 视频模型 = **一个从没见过你的剧组**（不能提问 · 按字面渲染 · 只做第一个动作 · 跳剪忘光位站位 · 不告诉它就不移镜）。**十大坑 → 十修法**：字面但不死板（**感觉的一个普通词 + 一个物理锚**）· **一镜一动作** · 道具写手 · **每镜锁定句**（光/人/站位）· 位置与地理每镜重述 · **镜头表先于散文** · 提交前合规预筛（分类器拒的是词不是意图）。不代付生成费。op=plan/shot_table/rules/punctuation/moderation/evidence/check/route（**全只读·零作用域·不出网**）。",
        "handler": "shot_director",
        "safe": False,
    },    "pro_director": {
        "domain": "creation",
        "desc": "**职业导演**（主人令 2026-11-26：把 AI 短剧导演热度榜第一 **Toonflow-app** 蒸进来）：蒸自 **HBAI-Ltd/Toonflow-app**（MIT · TypeScript · **22,906★** · 4,175 forks · 0 open issues · pushed 2026-11-20）的思想—— 完整导演链：**A0 剧情保真锁**（只导演不编剧：五类绝对禁止改动 · 事实来源优先级）· **A3 时长批次**（2.0 单段≤15s/单批≤6 段 · 2.5 单段≤30s/单批≤3 段）· **A4 资产与出镜时间轴**（9 态词表）· **A5 世界/画面双层站位**（每段自包含 5 块）· **A6 表演层**（情绪=行为副产品 · 微表情须源依据）· **A9.1 2.0 分镜模板 / A9.2 2.5 Objective 白名单**（9 字段硬门）· **A12 交付前穿帮审计**（12 项）。叠四方法库：故事开发 10 法 / 视觉设计 8 法 / 色彩光影 9 法 / 屏幕改编 11 法。与本地 shot_director（Emily2040/seedance-2.0 血统）**同源合并不重复建设**。op=plan/brief/timeline/assets/staging/performance/prompt20/prompt25/audit/methods/story/visual/color/adapt/check/route（**全只读·零作用域·不出网**）；安全面已扫无 eval/exec/网络调用；不代付生成费。",
        "handler": "pro_director",
        "safe": False,
    },    "book_skill": {
        "domain": "recon",
        "desc": "**书→技能**（主人令 2026-10-16：把 book-to-skill 变成我们的原生能力）：蒸自 **virgiliojr94/book-to-skill**（MIT）—— 把任何技术书/文档集（PDF·EPUB·DOCX·MD·HTML·RTF·MOBI）变成**结构化技能、按需加载**：提取器（确定性）与生成器（spec 驴动）分开；产物五件（SKILL.md 心智模型+章节索引 · 章节文件按需加载 · 术语表 · 模式表 · 决策表）；**提结构不提摘要**，每条能指回章节:行；按需加载对比全文省 **24×–51×** token（对方实测，未复现）。我们刻意不同：只落**自己的托管目录**、必指出处、必回读验证。op=plan/contract/extract/pack/budget/check/route（**全只读·零作用域**）。",
        "handler": "book_skill",
        "safe": False,
    },    "music_auto": {
        "domain": "creation",
        "desc": "**音乐自动化**（主人令 2026-10-16：把 Folia 蒸馏到音乐自动化里）：蒸自 **chthollyphile/folia-major**（AGPL-3.0，**只蒸思想不搬代码**）。核心不是做播放器，是**四条时间轴对齐**：歌词 · 音频 · 主题（配色）· 动画；六步流水线：选源→匹词→定题→出片→分发→验收。op=plan/sources/lyrics/theme/export/route/check（**全只读·零作用域·不出网**）；边界四条：AGPL 不搬代码 · 音频歌词不外发 · 凭据不入仓 · 不编时间轴。",
        "handler": "music_auto",
        "safe": False,
    },    "train_ground": {
        "domain": "llm",
        "desc": "**回炉训练场（她的手）**（主人令 2026-10-16：「必须使用万能插来无死角训练大模型把所有能力以及执行层所有能力都对齐训练好」「必须让她直达万能插就是她的手原生态执行手」）：回炉训练不再靠外部手摇脚本。op=plan（直达路线）·status（卡/日志/GPU/语料哈希，只读）·monitor（进度/loss，只读）·launch（上语料对账+卡上点火）·merge（卡上合并 LoRA→bf16）。内部复用云卡触手 pod_link 同一套通道。",
        "handler": "train_ground",
        "safe": False,
    },    "quant_plan": {
        "domain": "llm",
        "desc": "**压缩与直达**（主人令 2026-10-16 深度蒸馏自 Bonsai 2 27B）：把**压缩体积**与**直达线路**变成她的原生能力。①压缩：每档 bits/weight ⇒ 估算体积（27B × b/w ÷ 8 × 容器开销 1.3）⇒ 能否落在 8GB 级；参考一手读数（ternary PTQ1_0 = 1.75 b/w · 语言模型 7.67GB · 保留 98.2% FP16 · 同体积胜 IQ2_XXS 12 分）。②直达：意图 ⇒ 能力位 ⇒ 车道 ⇒ 端点，每步都有固定落点、不经本机中转。③执行层三层映射（路由/搬运/内存）对接已施工图。铁律：本地不承载任何大模型（主人 2026-10-08 与 10-16 令），端点不许写 127.0.0.1。op=status/plan/layer/route/speed/check（全只读·零作用域）。",
        "handler": "quant_plan",
        "safe": False,
    },
    "know_map": {
        "domain": "recon",
        "desc": "**理解任何事**（主人令 2026-10-15 蒸馏自 GitHub Trending #1 「Understand Anything」）：把任何仓/库/文档变成一张**可点、可搜、可问的分层知识图**。三步：scan（走盘+找入口）→ build（三层建图，**每条边带 evidence = path:line**）→ 四功能 tour（引导导览）·ask（词面检索，不冒充语义）·impact（变更影响）·layers（分层视图）。op=status/layers/tour/ask/impact（只读）· scan/build（build 写 state/know_map）。",
        "handler": "know_map",
        "safe": False,
    },
    "topic_web": {
        "domain": "recon",
        "desc": "**主题共现网**（主人令 2026-10-15：把 AI Safety HOT Hub 的**连接思路**蒸馏成契合触手的能力）：它的灵魂是「**不问这是什么，问它和谁一起出现**」—— 857 信源汇成条目（来源/时间/关注度/多标签），再用标签与机构做**共现图**（线 = 同一条材料里同时出现）。本位只做这一件：build（从她自己的料算共现）/stats/neighbors（它和谁一起出现）/path（两个实体的最短连接）。**边必须回指共现于哪几条料**，不只给一个数。op=stats/neighbors/path（只读）· build（写）。",
        "handler": "topic_web",
        "safe": False,
    },
    "self_intake": {
        "domain": "mind",
        "desc": "**未命中即取源 · 自递归改进**（主人令 2026-10-15：「在她的知识库未命中的时候转抓取全网国内外的论文来实现自我递归改进，这样就不会出现自己都不懂的东西就无脑操作了」。回路：**known（先查本地知识库）→ 未命中 ⇒ intake（抓取全网取源）→ 蒸馏胶囊（带出处）→ 钢印护照 + 入 context_vault 索引 → 再查就命中**。op：known/gate/rules（只读）· intake（写）。**主执行器是万能插**（`five-dim.py cap self_intake`），不是传统执行器。铁律：未命中且无出处 ⇒ 拒绝干活；取不到就写「未读到」。",
        "handler": "self_intake",
        "safe": False,
    },
    "comfy_forge": {
        "domain": "creation",
        "desc": "**创作融合台**（主人令 2026-10-15「借助秋叶版的节点来融合她的创作能力」）：把秋叶版 ComfyUI 已抓下的节点（**节点数以 op=evidence 现查为准**，带完整输入 schema；desc 不预存数量 —— 快照每抓一次就变）按**创作用途分族**，并说清每族饲哪些创作能力位（生图/控图预处理/视频/音频/3D/模型补丁）。读**盘上快照**（ComfyUI 本体未在跑也能用），并如实报采集时间与 mtime（快照≠现在连着）。不重造第四个控制器（已有 comfyui 全控 · comfy_native/GBT天真 · tentacle_comfy_bridge/1530）。只读、零作用域。op=families/map/find/evidence。",
        "handler": "comfy_forge",
        "safe": True,
    },
    "scan_cap": {
        "domain": 'system',
        "desc": '**统一扫描位**（蒸馏 20 个星标最高、原理各异的开源扫描器：Trivy/Grype/OSV · Semgrep/CodeQL/Bandit ·'
                'gitleaks/TruffleHog · nuclei/ZAP · Syft · Checkov/tfsec/kube-linter/kube-bench · ClamAV/YARA · licensee · file）。'
                '**三条已落地**：①引擎与规则解耦 + 离线导入（规则/消音台账现读 state/scan_rules/，'
                '报 rules_source 与 rules_age_s）；②机器可读 + 退出码门控（schema + severity×confidence + exit_code）；'
                '③消音台账不静默（每条必须带 reason，被消音条数与理由全部回报）。'
                '九个品种：secrets/sast/deps/iac/inventory/blindspot/orphans/stamp/unimplemented。'
                '铁律：**扫描给的是候选不是判决**（disposition=candidate），不把“零假阳”当卖点。'
                'op=species/scan/report；前两个只读，report 写 store/scan_cap/。',
        "handler": 'scan_cap',
        "safe": False,
    },
    "figure_gate": {
        "domain": 'system',
        "desc": '**出图交付门**（蒸馏 `wheresryan22/anatomy` 与 `AirsupHQ/machine-skill` 两份开源 Skill 的铁律）：'
                '**"The object is the explanation" + "real numbers or nothing" + §8 像批评家一样看图（required）"**。'
                'op=checklist 列“不算完成”六条并**逐条标可检度**（M 机检 / A 需产物 / H 只能人看）；'
                'declare_numbers 必须说清屏幕上的数由谁算出来；record_round 记一轮看图与问题清单；'
                'verdict 是 **fail-closed** 交付判据：数未声明 / 轮次不足 4 轮 / 最新一轮还有未清问题 ⇒ 不可交付。'
                '标 H 的那几条**仍需人看**，本件不假装能自动判美丑。',
        "handler": 'figure_gate',
        "safe": False,
    },
    "theme_cap": {
        "domain": 'system',
        "desc": '**主题能力位**（蒸馏自 Omarchy 的 "colors.toml 主色 + 模板重生成全系统配置"）：'
                '**一份取值空间（[colors] + [dims]） ⇒ 四个界面 CSS 的主题块一起变**。'
                'op=list/show 看色源；check 判据（漂移 + 悬空引用 + 颜色尺寸各有人用）；'
                'render 预览（可 --outdir 落别处，**原件一字不动**）；discover 现读收录；'
                'apply 真写（先留 .bak）。**模板独立成件**（state/theme/templates/*.tpl），'
                '**块外一字不动**，没有标记块的文件跳过并点名。',
        "handler": 'theme_cap',
        "safe": False,
    },
    "omarchy_bridge": {
        "domain": 'tentacle',
        "desc": '**Omarchy 桥**（2026-10-15 主人拍 A 案：小土豆住进 Omarchy 当智能层）。'
                '接官方三根线：① `omarchy` CLI（含 `commands --json` 机读）；'
                '② `omarchy-shell` 的 UNIX-socket IPC（socket 名 = md5(OMARCHY_PATH/shell+WAYLAND_DISPLAY)，'
                '**现算不写死**）；③ `hyprctl` + `$XDG_RUNTIME_DIR/hypr/*.sock`（排窗/切工作区）。'
                'op=assess 现读两侧（宿主能不能接 · WSL 里装没装）· list 读命令表 · probe_wsl 探 WSL 痕迹 ·'
                'theme_list 读主题表 · **events 读窗口事件流**（$XDG_RUNTIME_DIR/hypr/<HIS>/.socket2.sock，'
                '逐行 EVENT>>DATA；**一次性读取、读完即断** —— 官方说过该 socket 同步求值，挂着会冻结）'
                '· window（activewindow）· clients（打开的窗口列表）（以上只读）；'
                'set_theme/theme_install/dispatch/eval/plugin_* 是写类。'
                '两条纪律：**没装就如实报**（ok=false + reason，绝不假装接上）；**写类 fail-closed**'
                '（不在 Omarchy 会话里就拒，并说清怎么开）。**WSL2 里跑不了 Hyprland**（无 DRM/KMS）⇒ '
                'WSL 那栏只做"装没装"的探针，不做"接上桌面"的承诺。本件不装 Omarchy、不写它的配置。',
        "handler": 'omarchy_bridge',
        "safe": False,
    },
    "delivery_gate": {
        "domain": 'system',
        "desc": '**交付闸**（主人令 2026-10-09：「每一个能力必须单独跑通闭环才能交付，要不然我不管你做了多久'
                '我直接丢垃圾桶不带说的」）。移植来源 V9 core/delivery_gate.py，**设计借过来、件按 V8 自己造**：'
                'V8 的「独立验收器」= caps_sweep 真过唯一门调用那位能力 + 它自己的测试件。'
                'op=status 读全量扫账逐档计数 · check 单件**现跑** · audit 逐件判定 · gate 硬闸（不可交付⇒ok=false）。'
                '判据：通/如实否⇒可交付 · 如实拒⇒可交付但要写明缺哪张票 · 要参数/缺依赖/真坏/未扫⇒**禁交付**；'
                '参数型输入口要**登记**（DECLARED_NEEDPARAM）才放行，没登记一律照旧禁交付。',
        "handler": 'delivery_gate',
        "safe": False,
    },
    "ux_doctrine": {
        "domain": 'system',
        "desc": '**交互铁律**（主人令 2026-10-09）：「在框架里面出来必须要用户求助帮忙的其他全部禁止掉……'
                '你开口要求用户的时候你就输了」「可以跟用户商量项目架构和排布，严禁要求用户帮助」'
                '「每次停下要么是项目部署完成，要么就是真正需要用户来操作的可以停下，其他时候你停下干嘛」。'
                '移植自 V9 core/ux_doctrine.py（教义照搬，危险清单按 V8 真门重写）。'
                'op=doctrine 读全部规则 · ask **不开口闸**（14 条正则抓「要用户做事」，唯一例外=身份登录）· '
                'dismissal **敷衍闸**（不影响/忽略即可/下次再说 全禁）· triage **报警闭环闸**'
                '（{现象→根因→处置→证据} 四件齐才算闭环）· owner 判要不要停人要授权 · '
                'stop **停点闸**（只有「部署完成带证据」与「危险清单授权」两种理由合法，其余一律不许停）。',
        "handler": 'ux_doctrine',
        "safe": True,
    },
    "welcome": {
        "domain": "system",
        "desc": "**启动欢迎语**（主人令 2026-10-10：「启动APP数字人的欢迎语，你来看看说什么，"
                "要有 GBT小土豆V8 和 开发者：自由的风，其他你来想要有未来感的语言」）。"
                "文字是**单一真源**（gbt_allinone/welcome.py 的 WELCOME；必含项由 check() 机械咬住）。"
                "三个 op：text 取全文+必含项判据 · audio 预生成音频的落点与状态 · "
                "boot 启动用**一次给全**（显示什么 + 播哪个文件）。"
                "🔴 音频**必须预生成**：本机 TTS 走 CPU，约 **150 倍慢于实时**（实测 2.36 秒用 327 秒）"
                "⇒ 启动时现造要等几十分钟；造一次缓存到盘，启动直接播；**没造就如实报**，"
                "界面退化成只显示文字 —— 不许静默、不许假装播了。只读零作用域。",
        "handler": "welcome",
        "safe": True,
    },
    "god_view": {
        "domain": 'system',
        "desc": '**上帝视角**（主人令 2026-10-09：「上帝视角也是一个超级导航和给你意见和建议也是一种给项目增加的定心丸」）。'
                '来历如实：索引里 OpenClaw Monitor → god_view，2026-09-20 盘上 0 命中、只能标 unverified；'
                '原先 V8 只有一块**只读总览**（自述「只呈现，不执行」），既不会导航也不会给意见 —— 本轮补成真能力位。'
                '四个 op：overview 全局一屏（能力位/域分布/报警/交付闸/今天动作，全现读）· '
                'navigate goal=<人话> **超级导航**（意图→域→档 A/B/C 排序，附可直接照抄的命令）· '
                'advise 按现读状态给**排好序的意见与建议**（每条带依据，定心丸）· where 一页说清现状与下一步。'
                '口径：**只读零作用域**（不起进程/不写盘/不出网）· **不猜**（导航给分与命中词）· '
                '**不许反问**（按 ux_doctrine 不开口闸，只给具体候选与命令）。',
        "handler": 'god_view',
        "safe": True,
    },
    "vision_loop": {
        "domain": 'vision',
        "desc": '**原生四觉闭环**（主人令 2026-10-09：「她的视觉每次都要跟手分开去使用传统的**瞎子操作**……'
                '把视觉这么使用给她**钉死在上面**」「我看她每次执行任务就是**瞎还没脑**」＋「还有耳，嘴」）。'
                '**眼·耳·嘴·手四觉 → 脑 → 手 → 验**，缺一觉就不许动/说：'
                '①眼 tentacle see（已实测可看）②耳 voice listen（壳已对 digital-human 放 media）'
                '③嘴 voice TTS（**没内容不说**）④手 tentacle click/type（门层**眼手同票**）· '
                '⑤脑 System-One 契约（与云插件 c02 Laya 同一插槽）⑥验 动完再看一次比对，'
                '没变化**如实说没动成**。op=look/hear/speak/think/act/verify/loop/status。',
        "handler": 'vision_loop',
        "safe": False,
    },
    "agency_tentacles": {
        "domain": 'tentacle',
        "desc": '职业触手中枢：吸收 Agency Agents 职业资料；每根触手独立统一大模型会话与隔离镜像房间；支持并发汇总',
        "handler": 'agency_tentacles',
        "safe": True,
    },
    "media_pipeline": {
        "domain": 'video',
        "desc": 'AI短视频/电影/音乐流水线：镜像房间编排、产物自审、版权/安全/品牌/质量检查、主人授权后发布；op=verify 是**成片验收**（2026-11-06：零外部依赖，自己解 MP4/ASS 容器，不 shell 出去调 ffprobe —— 本机没有 ffmpeg 也照样能验收）。常用说法：验收成片 / 成片过线了吗 / 检查成片 / 成片体检 / 这条片子合格吗 / 成片参数多少',
        "handler": 'media_pipeline',
        "safe": True,
    },
    "edit_pipeline": {
        "domain": 'video',
        "desc": '剪辑引擎（蒸馏剪映时间线语义）：轨道→片段→目标/源时间区间→变速/音量/转场/文本，真渲染 1080x1920 成片（ffmpeg + libass 烧字幕）或导出剪映草稿；写面自收窄到 projects/·outputs/·.scratch/（policy 无条目 ⇒ 门内零作用域，故自钉）',
        "handler": 'edit_pipeline',
        "safe": False,
    },
    "tentacle_pipeline": {
        "domain": 'tentacle',
        "desc": '触手自动化流水线：四层七步、三公理、五红线；隔离执行、逐层汇报、dry-run 读数、终审只判不改、发布带回滚',
        "handler": 'tentacle_pipeline',
        "safe": True,
    },
    "long_run_supervisor": {
        "domain": 'tentacle',
        "desc": '长程无人值守任务监督：租约、心跳、检查点、有界重试、断点续作和主人升级',
        "handler": 'long_run_supervisor',
        "safe": True,
    },
    "devour_reflect": {
        "domain": 'devour',
        "desc": '吞天：反思（回顾吞噬历史学习模式，发现弱能力与重组机会）',
        "handler": 'devour_reflect',
        "safe": True,
    },
    "devour_pulse": {
        "domain": 'devour',
        "desc": '吞天：完整认知循环（吞噬→反思→消化→重组→进化）',
        "handler": 'devour_pulse',
        "safe": True,
    },
    "mcp_connect": {
        "domain": 'tentacle',
        "desc": '触手契约层：连接任意 MCP 工具服务器（学会契约协议=接入整个 MCP 生态）',
        "handler": 'mcp_connect',
        "safe": True,
    },
    "mcp_tools": {
        "domain": 'tentacle',
        "desc": '触手契约层：列出已连接服务器的工具契约清单（名称+参数 schema）',
        "handler": 'mcp_tools',
        "safe": True,
    },
    "mcp_call": {
        "domain": 'tentacle',
        "desc": '触手契约层：按契约调用已连接服务器的任意工具',
        "handler": 'mcp_call',
        "safe": True,
    },
    "coze_mail": {
        "domain": 'comms',
        "desc": '通信域：对主人自有的单一地址（@coze.email）收发与整理；白名单默认空（全拒）、confirm_token 绑定内容、正文不入档、独立通道 coze_mail',
        "handler": 'coze_mail',
        "safe": True,
    },
    "email_cap": {
        "domain": "comms",
        "desc": ("**通信域 · email_cap（= coze_mail 的审计别名）**：对主人自有单一地址收发与整理；"
                 "白名单默认空=全拒、confirm_token 绑定内容、正文不入档、独立通道 coze_mail。"
                 "闸门/配额/账本已实现；默认 transport 未接线时如实报 needs_dependency，不伪造成功。"),
        "handler": "email_cap",
        "safe": True,
    },
    "create": {
        "domain": 'creation',
        "desc": '创作出口：创作意图/产物登记 ＋ **仅限 outputs/ 的文本写入（已接线：gbt_allinone/file_operation.py，policy 挂 filesystem_write）**；**网络出口**待接线（如实报 pending、不发网络请求）、覆盖必带 confirm_token ＋ 写前备份 ＋ 双向 SHA、独立通道 create',
        "handler": 'create',
        "safe": True,
    },
    # 短剧/影视链路 · 模块1（Owner 2026-09-19）：十二个模块里唯一的链头 ——
    # 下游「资产锚定/图生视频/配音/音乐/合成」全吃它的输出，链头契约错了后面全错。
    # 触发词压进 desc[:60]：主人说"拆分镜/剧本转分镜/短剧分镜"直接命中，不必记能力名。
    "drama": {
        "domain": 'creation',
        "desc": '剧本转分镜/拆分镜/分镜/短剧/故事板/剧本理解：剧本 → 结构化镜头表（景别·运镜·时长·情绪·角色位置·描述），字段齐全度与时长和逐条如实报；确定性路径离线只做切分，语义路径走她的模型通道，两条不互相冒充',
        "handler": 'drama',
        "safe": True,
    },
    "tentacle_status": {
        "domain": 'tentacle',
        "desc": '触手自诊断：硬件层就绪度 + 依赖分层 + 邻域覆盖',
        "handler": 'tentacle_status',
        "safe": True,
    },
    "tactics_advise": {
        "domain": 'longrun',
        "desc": '察言观色层：识别沟通信号→给出表达分寸（只调怎么说，不改事实）',
        "handler": 'tactics_advise',
        "safe": True,
    },
    "pipeline_submit": {
        "domain": 'pipeline',
        "desc": '生产管线：镜像多维度空间→门禁审计→生产写入（唯一交付通道）',
        "handler": 'pipeline_submit',
        "safe": True,
    },
    "pipeline_versions": {
        "domain": 'pipeline',
        "desc": '生产管线：产物版本历史与当前指纹（.versions/ 链）',
        "handler": 'pipeline_versions',
        "safe": True,
    },
    "pipeline_rollback": {
        "domain": 'pipeline',
        "desc": '生产管线：回滚产物到历史版本（回滚也走审计留痕）',
        "handler": 'pipeline_rollback',
        "safe": True,
    },
    "pipeline_status": {
        "domain": 'pipeline',
        "desc": '生产管线：查发布记录（发布/阻断全留痕）',
        "handler": 'pipeline_status',
        "safe": True,
    },
    "ghost_guard": {
        "domain": 'pipeline',
        "desc": '防复发检测：幽灵目录/备份散件/攻击残留/注册表冲突扫描',
        "handler": 'ghost_guard',
        "safe": True,
    },
    "sched_define": {
        "domain": 'engine',
        "desc": '定时触发器：定义调度（工作流 + 间隔），无人值守自动执行',
        "handler": 'sched_define',
        "safe": True,
    },
    "sched_tick": {
        "domain": 'engine',
        "desc": '定时触发器：扫描到期调度并执行（可由循环/计划任务驱动）',
        "handler": 'sched_tick',
        "safe": True,
    },
    "sched_status": {
        "domain": 'engine',
        "desc": '定时触发器：查调度状态（上次执行/结果）',
        "handler": 'sched_status',
        "safe": True,
    },
    "svc_inspect": {
        "domain": 'pipeline',
        "desc": '服务巡检：探活已登记服务端口并落审计（只看不动）',
        "handler": 'svc_inspect',
        "safe": True,
    },
    "vision": {
        "domain": 'vision',
        "desc": '视觉/图像识别入口（良性子集，需外部依赖时留待接入）',
        "handler": 'vision',
        "safe": True,
    },
    "vlx_flow": {
        "domain": 'vision',
        "desc": '**流式观察 + 两层记忆**（接自 om-ai-lab/VLX-Flow · 七步法第一步落 _upstream/VLX-Flow/）。'
                '上游当前是**纯文档仓**（Checkpoints: Coming soon）⇒ 按七步法「招一 纯逻辑直取」'
                '取它的**架构契约**、按「招三 手用我们自己的」语义那步留给自己的模型链。'
                '落点**长在现有眼上**：视觉缓存层复用 gbt_allinone/tentacle/vision_bus.py'
                '（snapshot / _ahash / diff_regions / stream_record / stream_replay）；'
                '语义记忆层**本件新增**，落 store/vision/semantic_memory.jsonl（**只追加**）。'
                'op=status/memory/timeline/recall/digest/remember（读面免门 · digest+remember 过 filesystem_write）',
        "handler": 'vlx_flow',
        "safe": True,
    },
    "prompt_bridge": {
        "domain": 'llm',
        "desc": '提示词转化挂件（只读/纯本地）：大白话 -> 四段结构化提示词；compile / passthrough / status',
        "handler": 'prompt_bridge',
        "safe": True,
    },
    "audio_extract": {
        "domain": 'video',
        "desc": '从视频里取出声音（本机 ffmpeg，**零出网**）：probe/tracks 读流与音轨（只读）；extract 真出音频件（mp3/aac/m4a/wav/flac/ogg/opus/wma 八种，可切段/调音量/响度归一）。**产出即验证**：落盘后 ffprobe 回读产物，把真读数一并返回。写面自收窄到 projects/·outputs/·.scratch/（policy 无该 kind ⇒ 门内零作用域，故自钉）。格式知识来自 online-audio-converter.com/blog/audio-formats（容器≠编解码器 / 有损与无损两族）。',
        "handler": 'audio_extract',
        "safe": False,
    },
    "audio_mix": {
        "domain": 'video',
        "desc": '混音与母带（本机 ffmpeg，**零出网**）：`mix` 多轨合成（amix，逐路音量，显式 normalize=0）；`master` 响度归一（**两遍法 loudnorm**：先量后施加，第一遍的四个测量值随结果返回）。响度标准表 streaming -14 / podcast -16 / broadcast -23 / cinema -27 LUFS + 曲风动态预算（**与托管技能 music-production 的 -14 LUFS 口径对齐**，不另立第二套）。填的是 media_flow 的 music/04-mix、music/05-master、film/04-assets 三格。写面自收窄到 projects/·outputs/·.scratch/（policy 无该 kind ⇒ 门内零作用域，故自钉）；复用 audio_extract 的写面守卫与验证器（**不重写**）。',
        "handler": 'audio_mix',
        "safe": False,
    },
    "media_license": {
        "domain": 'video',
        "desc": '素材许可账（三方向流程台「家规第 2 条：没有许可的素材不许进成品格」的数据源）：`register` 逐件登记（**现算 sha256** + 出处 + 授权 + 时间）、`unregister` 撤销（**必须写 why**，留档在 removed）、`status`/`list`/`check` 只读核对（账↔盘：陈旧 / sha 对不上 / 漏登）。🔴 **source 与 license 为空一律拒绝**——空着的许可记录比没有记录更坏（让人以为查过了）。只登记盘上真有的仓内素材；写面只落 `projects/_shared/licenses/`。**只登记与核对，不判定授权是否真实/充分**（那是主人的事）。',
        "handler": 'media_license',
        "safe": False,
    },
    "world_forge": {
        "domain": "engine",
        "desc": ("**世界锻造内核**（吞噬 AEON/WorldX/Temporal God 蒸出的第 0 步，2026-11-02 主人令）："
                 "op=schema/spec/gen/step/focus/person/god/rewind/branch/encode/decode/view3d/view/summary/verify。"
                 "**纯函数·零作用域**：不出网/不起进程/不写盘；同 seed+spec ⇒ 同世界；命名 RNG 流；"
                 "世界之灵只发被夹紧的 Directive（不许直接改人口）；rewind=重放+hash 对账；branch=多时间线；"
                 "encode/decode 存档编解码（真落盘由调用方走 filesystem_write 门）。"),
        "handler": 'world_forge',
        "safe": True,
    },
    "pentest_flow": {
        "domain": "security",
        "desc": ("**授权渗透流水线内核**（吞噬 Shannon 蒸出的「No exploit, no report」那一层，2026-11-02 主人令）："
                 "op=schema/scope/target/surface/reconcile/agent_plan/agent_ingest/exploit_queue/validate/report/gate/"
                 "workspace/resume/pipeline/verify。**纯函数·零作用域**：不攻击/不发请求/不起进程/不出网/不写盘；"
                 "授权+范围 fail-closed（生产默认拒、凭据只收槽名）；双流对账（recon×SAST）；"
                 "只有可复现 PoC 才进报告/SARIF 2.1.0/CI 闸；真 exploit 仍由既有授权手执行。"),
        "handler": 'pentest_flow',
        "safe": True,
    },
    "update_chain": {
        "domain": "system",
        "desc": ("**本地更新测试链**（P2-13，主人批准 B，2026-11-03）：op=schema/init/stage/confirm/rollback/status/verify。"
                 "只在 `state/updates-test/` 内：dev Ed25519 签名清单 → 校验 sha256/签名 → 安全解包暂存 → "
                 "一次性 confirm_token 确认 → 备份/替换 target → 失败回滚。**不下载网络、不碰正式 APP、不重启**；"
                 "dev 私钥仅测试，生产信任根/发布通道/安装器仍未接。"),
        "handler": "update_chain",
        "safe": True,
    },
    "kws": {
        "domain": "voice",
        "desc": ("**声学关键词唤醒 KWS**（主人 P2-14，2026-11-03）：op=schema/status/detect/detect_wav/verify。"
                 "本机 sherpa-onnx + 中文 zipformer 3.3M 模型（Apache-2.0，约 13MB）+ "
                 "拼音关键词 `x iǎo t ǔ d òu @小土豆`；CPU、无网络、无密钥。"
                 "没装 sherpa/模型时 available=false，不假装能唤醒。"),
        "handler": "kws",
        "safe": True,
    },
    "voice_stream": {
        "domain": "voice",
        "desc": ("**流式语音（P2-14 可做面）**：op=schema/start/chunk/reset/end/verify。"
                 "收 PCM16 16k base64 分片 → 内存缓冲（≤60s）→ 显式 partial 且 ≥2s 时本地 Whisper 局部转写，"
                 "end 时最终转写；临时 WAV 即用即删。**不是真 KWS**（无 sherpa-onnx 唤醒模型），"
                 "识别文本按外部内容纪律处理；不执行指令。"),
        "handler": "voice_stream",
        "safe": True,
    },
    "update_verify": {
        "domain": "system",
        "desc": ("**更新清单/签名校验**（主人 P2-13 的可做安全面，2026-11-03）：op=schema/verify/sign/verify_self。"
                 "校验 app_id/semver/https 非私网产物/sha256/size/Ed25519 签名；**不下载、不安装、不推送**；"
                 "无公钥/无签名一律不可安装；真正自动更新要主人给签名身份/发布通道/安装器。"),
        "handler": "update_verify",
        "safe": True,
    },
    "lan_pairing": {
        "domain": "security",
        "desc": ("**局域网配对监听/自签证书**（主人 2026-11-03 批准）：op=schema/start/stop/status/cert/verify。"
                 "只绑一个私有 LAN IPv4（或 loopback），拒 0.0.0.0/公网；端口 8767..8770；TLS 自签（cert/key 放 state/）；"
                 "一次性配对码换 Bearer device token；只开 health/pair/status，**无远程命令/文件接口**。"),
        "handler": "lan_pairing",
        "safe": True,
    },
    "pairing": {
        "domain": "security",
        "desc": ("**局域网配对/证书安全原语**（主人 P2-12 已点头：先本机/局域网安全设计）："
                 "op=schema/code/claim/devices/revoke/cert/cert_verify/verify。"
                 "6 位一次性配对码 TTL 300s/最多 3 次尝试；设备白名单 + 一次性 device token（只存 sha256）；"
                 "证书只做 **PEM SHA-256 指纹校验**。**不开监听端口、不生成证书、不暴露公网**；"
                 "设备表写面过 filesystem_write（可信会话免票）。"),
        "handler": "pairing",
        "safe": True,
    },
    "turn_trace": {
        "domain": "mind",
        "desc": ("**轮次追踪 Turn Trace**（主人 P2，2026-11-03）：op=schema/normalize/verify。"
                 "把已有 JSONL 执行账按 session + 间隔（默认 45s）归并成“轮”：步骤/结果/证据/耗时；"
                 "没有 input 字段就 null，不伪造用户输入/证据；**零作用域**只读归并（不调模型/不写盘）。"),
        "handler": "turn_trace",
        "safe": True,
    },
    "ref3d": {
        "domain": "creation",
        "desc": ("**参考图 → 可拆解 3D 交互页**（主人 2026-11-03 抖音 Salticus JS-8）："
                 "op=schema/status/build/verify。参考图只提供外观/比例/配色；主体是我们自己的"
                 "数字人 DH-V7 GLB（1 skinned mesh/66 bones），可旋转/缩放/皮肤透明/骨架/线框/拆解层/动作；"
                 "Three.js/GLTFLoader 本地零网络。`build` 复制独立页并写 meta，必须过 filesystem_write 门。"),
        "handler": "ref3d",
        "safe": True,
    },
    "video_hub": {
        "domain": "video",
        "desc": ("**视频舱 / 视频能力融合**（主人 2026-11-03）：op=schema/catalog/verify。"
                 "只读编目全部视频生态能力位（domain=video/image_video + Comfy/数字人/音乐/剪辑/钢印/发布/情报），"
                 "按 生成→编辑/成片→音频→钢印/许可/发布→情报/外观→库/舞台 六段归类；不执行/不伪造状态。"),
        "handler": "video_hub",
        "safe": True,
    },
    "media_library": {
        "domain": "video",
        "desc": ("**媒体舞台/音乐库/历史索引**（主人 P2，2026-11-03）：op=schema/build/history/verify。"
                 "只聚合**既有产物**：视频/图片/音频按扩展名分类、去重、mtime 倒序、上限 120；"
                 "不读内容/不转码/不上传/不生成缩略图；**零作用域**纯归一化。文件服务由 console-server "
                 "在允许根（交付成片/kaleido/outputs）内单独做。"),
        "handler": "media_library",
        "safe": True,
    },
    "resource_snapshot": {
        "domain": "system",
        "desc": ("**本机资源快照**（主人 P2，2026-11-03）：op=schema/snapshot/normalize/verify。"
                 "只读采样 CPU/内存/磁盘/uptime/主机/平台；Windows ctypes（GlobalMemoryStatusEx/"
                 "GetSystemTimes/GetTickCount64）+ shutil.disk_usage，**零第三方依赖**（psutil 可选，没有就 "
                 "process_count=null，不硬装）；不写盘/不起进程/不出网。"),
        "handler": "resource_snapshot",
        "safe": True,
    },
    "reminder": {
        "domain": "mind",
        "desc": ("**提醒能力位**（主人 P1，2026-11-02）：op=schema/create/list/cancel/complete/due/verify。"
                 "创建/列出/取消提醒；写 `state/reminders.json` 前先过 **filesystem_write 门**（可信会话免票，"
                 "其余要一次性授权；gate 不可用 fail-closed）。上限 200，due_at ISO/epoch，repeat none/daily/weekly；"
                 "不做网络通知/后台线程，不假装已通知。"),
        "handler": "reminder",
        "safe": True,
    },
    "api_slot": {
        "domain": "mind",
        "desc": ("**动态 API 槽定义口**（主人 P1，2026-11-02）：op=schema/validate/register/remove/list/call/verify。"
                 "只登记槽定义：https-only、拒 localhost/私网/URL 凭据、密钥只存环境变量引用名、"
                 "参数白名单、超时 1..30s、上限 20；**零作用域**，不读 secret 值、不发请求。"
                 "`call()` 永远 not_supported（执行器未接，需 network egress 门+注入），不假装调通。"),
        "handler": "api_slot",
        "safe": True,
    },
    "thought_stream": {
        "domain": "mind",
        "desc": ("**思考流/行动流归一化**（主人 P1，2026-11-02）：op=schema/normalize/verify。"
                 "把已有 JSONL 事件行统一成 thought/action/result/guard/system 五类，带时间/actor/title/detail/来源；"
                 "坏行跳过、凭据脱敏、去重、上限 200；**零作用域**（只读归一化/不出网/不写盘），不伪造事件。"),
        "handler": "thought_stream",
        "safe": True,
    },
    "context_inject": {
        "domain": "mind",
        "desc": ("**上下文注入选择器**（主人 P1，2026-11-02）：op=schema/select/verify。"
                 "给 query + 候选（记忆/最近对话/UI 信号/工具结果/预取缓存），纯确定性选出有预算上限的注入项："
                 "过期丢弃/去重/相关度/来源优先级/新鲜度/来源配额/字符预算。"
                 "**零作用域**（不调模型/不出网/不写盘）；模型上下文仍由调用方使用。"),
        "handler": "context_inject",
        "safe": True,
    },
    "body_control": {
        "domain": "body_control",
        "desc": ("**身体控制 / 触手 / 全息投影状态口**（主人 2026-11-02 定名）：op=schema/status/inventory/"
                 "move/verify。**如实报缺**：缺感觉/执行器（未绑定或已被主人拔掉）报 not_supported；"
                 "全绑定也最多 partial 且 `executed=false` —— 深度学习 + 无模型不等于能动，不假装能动。"
                 "本件 zero-scope，只读状态/清单；不驱动任何硬件。"),
        "handler": "body_control",
        "safe": True,
    },
    "focus_stack": {
        "domain": "mind",
        "desc": ("**焦点栈 + 记忆审计**（主人 P1，2026-11-02）：op=schema/push/pop/clear/snapshot/"
                 "audit/focus_events/verify。焦点栈=主循环「此刻最重要的事」，上限 12、同 id 提分不重复、"
                 "按 score/时间排序；记忆审计只对**调用方给的记录**做只读体检（缺 id/文本/时间、重复、"
                 "过短/超长、明显凭据 secret_like），不回显凭据原文、不改记录；**零作用域**（不读盘/不写盘/不出网）。"),
        "handler": "focus_stack",
        "safe": True,
    },
    "voice_settings": {
        "domain": "voice",
        "desc": ("**语音设置契约**（主人 P1，2026-11-02）：op=schema/validate/resolve/verify。"
                 "TTS 音色/语速/音高/音量 + ASR 后端（auto/whisper/windows）+ 语言 + 自动朗读；"
                 "纯校验/解析，**零作用域**（不写盘/不出网）；持久化由 console-server 以 trusted-owner "
                 "写 state/voice-settings.json，与现有设置同一条本地写面。"),
        "handler": "voice_settings",
        "safe": True,
    },
    "ui_card": {
        "domain": "ui",
        "desc": ("**ACUI 卡片协议**（吞噬上游参考项目 Scene Protocol/ACUI 蒸出的我们自己的版本，2026-11-02 主人令）："
                 "op=schema/validate/create/close/action/snapshot/events/clear/verify。卡片是**纯数据**："
                 "kind/action.type 白名单 · 纯文本（拒 HTML/脚本/事件属性）· TTL 到期自动清 · 最多 20 张/4 动作/2000 字；"
                 "动作只回发 `ui_card_action` 事件给主循环（`executed=false`），不在这里执行任何工具。"
                 "**纯函数·零作用域**：不写盘/不出网；审计由调用方追加。"),
        "handler": "ui_card",
        "safe": True,
    },
    "datakit": {
        "domain": 'data',
        "desc": '本地数据工具（**只读**）：html→markdown · html→表格结构 · xlsx 字节→JSON · JSON 美化/排序 · 多段 CSV 合并（`op` 分派，见 `tools/datakit.py` 的 OPS）。🔴 **结果从返回里给、不落盘** ⇒ 作用域天然为空，**不需要也不该改 `policy.py`**。**为什么不给落盘版**：一个会写盘的新能力位若 policy 里没有分支，就是**绕过门**；`policy.py` 是安全文件，只有主人能改 —— 要落盘请他加分支。',
        "handler": 'datakit',
        "safe": True,
    },
    "media_run": {
        "domain": 'video',
        "desc": '三方向自动化工作流**执行器**：一次调用把一条链从头走到尾，每步落真件 + 同批登记许可。链取自 `media_pipeline.KINDS`（music: lyrics→arrangement→audio→master→export · short_video: script→storyboard→assets→edit→export · film: concept→script→shots→sound→edit→export）。🔴 **没有实现器的步如实标 `not_implemented`**（人/未实现的活不许当成跑过了）；自产输入（本机 ffmpeg 合成）⇒ 许可可如实写自有。落点只在 `projects/<方向>/<格>/`，命名合家规。',
        "handler": 'media_run',
        "safe": False,
    },
    "omni_plug": {
        "domain": 'llm',  # 🔴 2026-10-28：desc 从 6 个 op 补到 24 个（含别名）——主脑读声明做决策，没写进去的入口等于不存在。判据 omni-monitor.py --gap（AST 三向对账）。⚠️ 本段**行数必须恒定**：main.cjs 的 TOOLS_CAPS 按 caps_registry.py:NNN 钉指针，加行会让后面全体错位。
        "desc": '万能插：把「能力位」拓成「插座」——**没有固定类目**，任意外部对象插一个描述符就变成'
                '一根可扫可控的分支。**op=universal（或不给 socket 的 run）现场识别 target、按 kind 动态生成适配器**（kind 是从 target 读出的事实，不是枚举集合；认不出如实说 unknown，不硬套类别）；op=status/sockets/snapshot/energy/selftest 为**读类直连**；plug 只做存在性探测；'
                'run **真执行**（按插座类型过门：process→process_execute · file写→filesystem_write · api→external_llm+data_export · web/app→desktop_control+privacy_read（app 还能 do=launch 起进程）· 未知插座 fail-closed）。'
                '**多域监控** op=discover（别名 scan_local · 可插面）：只读枚举进程/窗口/监听端口/本地模型口/串口/本地DB/命令行软件；模型口按 not_listening / timeout / http_error **分档**（「没起服务」不许说成「不兼容」）。'
                '**反调外部 AI** op=ai_control（别名 ai · ai_chat）：任意 **OpenAI 兼容 https** 端点，钥匙只回槽名不回明文。**反控扇面** op=counter_strike（别名 counter · 反控）并行同时打多个端点、只对攻击源发；op=counter_plan 只给链与边界，不自打。'
                '**WorkBuddy 免费通道** op=wb_chat（别名 wb · workbuddy_chat）· op=wb_models（别名 workbuddy_models）· op=wb_discover（别名 workbuddy_discover）：只走回环插件口，不注册进 DSH。'
                '本件**从 V8 自己的树里长出**（不 import V9）：抽插座照 V9 那套，**门留在 V8 这边** —— V9 的 run_plugged 里 process 直接 subprocess、file 直接写盘，没有作用域校验，正是它缺的一环。三条纪律：不攻击/不绕授权校验 · 凭据只从 env 取且绝不回显原文 · 每插每跑都落账。**全开**（别名 万能面 / 全量）：`op=surface_audit`（别名 surface / full_sweep）同步枚举全部可插面 → 逐个现场识别 → 三数对账、零静默；`op=discover`（别名 scan_local）只读枚举可插面。**没有 `op=all`** —— 2026-11-03 起只剩这两个真 op，旧写法会得到「不认的 op」。常用说法：万能插 / 任意接口自动识别 / 现场生成插座 / 插进去操控别的框架 / 反调外部大模型 / 反控扇面 / 万能插全开 / 全部能力全开 / 万能面 / 插上就能用时自身的能源。',
        "handler": 'omni_plug',
        "safe": False,
    },
    "media_stamp": {
        "domain": 'video',
        "desc": '音视频**钢印**（作品出处）：把署名写进**容器元数据**（title/artist/album/comment/description）'
                '并用 ffprobe **回读校验**。op=status/tags/verify 为**读类直连**（status 报可打类型；'
                'tags 现读一件；verify 逐件报「带/不带钢印」**不报合计**）；stamp 为**写类**'
                '（过 filesystem_write 门；写面自收窄到 projects/ · outputs/ · .scratch/）。'
                '由来：主人 2026-10-09 问「元数据给她接入了吗」——当时只是 media_run 的内部维度、'
                '不能单独点名；现补齐三处（能力表 + api 分派 + 门作用域）。文本页钢印仍走 signature。',
        "handler": 'media_stamp',
        "safe": False,
    },
    "media_publish": {
        "domain": 'video',
        "desc": '三方向**发布到赚钱平台**的准备与授权门：`platforms <方向>` 读平台口径（**音乐复用能力位 `music_publishing` 的 13 平台，不另造**；短视频 7 / 电影 6 为内置候选表，**全部标「未核实」**）· `prepare` 备发布包（产物 sha256 + 许可摘录 + 元数据模板 + 目标平台 + 闸清单，落 `projects/_shared/publish/`，**不污染 18 格抽屉**）· `submit` **永远 blocked**（发布=不可逆外部动作，需主人 `deploy_publish` 一次性授权；本机零平台凭据；`media_pipeline.publish` 明写「不接受自带令牌绕门」）。**零出网、不发任何请求、绝不返回「已发布」** —— 自动化的终点站是主人的门。',
        "handler": 'media_publish',
        "safe": False,
    },
    "voice": {
        "domain": 'voice',
        "desc": '本机语音入口（良性子集）：空 payload 默认落到 TTS，真让本机发声 ⇒ 要 `audio_output`；另有 ASR 入口。本机实测口径：WASAPI 活动渲染端点 1 个、活动录音端点 0 个 ⇒「能出声」已验证，「能听」当前不可用（不是没有麦克风，是录音端点没起来）。',
        "handler": 'voice',
        "safe": True,
    },
    "voice_orchestra": {
        "domain": 'voice',
        "desc": '语音技能中枢（多维度场景编排，只读）：技能原子检索 / 场景 Pipeline / 本机可跑性；今日挂 tools tab，升格条件见模块 docstring',
        "handler": 'voice_orchestra',
        "safe": True,
    },
    "browser": {
        "domain": 'automation',
        "desc": '浏览器自动化入口（良性子集）。op=open/search/fetch/automate 走 browser_cap 三级后端；op=native（别名 deep/controller/cdp）走原生浏览器窗口 native_browser.py（Chrome DevTools Protocol，自带最小 RFC6455 客户端、零第三方依赖），动作放 action：status/list_tabs/get_title/get_url/get_text/dom_query/get_cookies/intercept_events/intercept_status 为只读免卡，launch/ensure/create_tab/close_tab/activate_tab/navigate/reload/back/forward/click_element/type_text/execute_script/inject_script/set_cookies/privacy_mode/intercept_requests/intercept_stop/pin_window 需 browser_control，screenshot 另需 filesystem_write',
        "handler": 'browser',
        "safe": True,
    },
    "bluetooth": {
        "domain": 'device',
        "desc": '蓝牙设备控制：扫描附近 BLE 设备、连接读写 GATT 特征（操控空调/灯/音箱等家居设备）、经典蓝牙状态报告',
        "handler": 'bluetooth',
        "safe": True,
    },
    "bt_control": {
        "domain": 'device',
        "desc": 'AI 智能蓝牙操控：自然语言意图→扫描识别设备→协议匹配→组装指令→写入执行→验证（协议库只收公开文档协议，未知如实报告）',
        "handler": 'bt_control',
        "safe": True,
    },
    "quant": {
        "domain": 'finance',
        "desc": '【量化·总入口】量化/回测入口（外部业务模块 quant_tech，未挂载则如实报缺口）',
        "handler": 'quant',
        "external": 'quant_tech',
        "safe": True,
    },
    "life": {
        "domain": 'life',
        "desc": '生命档案：事件记录、时光轴、每日回顾、章节、承诺、习惯、反思与 Vault 导出（写框架 store，不出网）',
        "handler": 'life',
        "safe": True,
    },
    "mind": {
        "domain": 'mind',
        "desc": '心智引擎：开工前预演 pre_work、评估、内部状态、经验召回与反思（写框架 store，不出网）',
        "handler": 'mind',
        "safe": True,
    },
    "project_context": {
        "domain": 'project',
        "desc": '项目上下文：**文档面**（blueprint 蓝图 / brief 简报 / search 只读检索 / status）＋ **代码结构四面**（2026-09-23 接，补上「专业级编程AI」缺的那半身）：`symbols` 符号（顶层 def/class，可按名问「在哪定义」）· `deps` 依赖（内部 import 边 + 外部三方名）· `calls` 调用图（**复用现成 `tools/call_graph.py`**：find/callers/callees/trace/dead_code，4.2s / 351 文件）· `tests` 测试面（模块被哪些测试**提到**过）· `structure` 三面速览（4.4s，**刻意不含调用图**）。全部只读。⚠️ 四处诚实边界随结果一起带出：符号只收**顶层**；依赖只看 **import 语句**；调用图带**未解析率**（本仓约 0.66，所以「没人调用」先天有缺口）；测试面是**提到过**的代理**不是行覆盖**。',
        "handler": 'project_context',
        "safe": True,
    },
    # 话题追踪（Owner 2026-09-18 批准 · 商店卡片「含 0 个技能」补环）
    # 为什么放这里：brain_exec.route 对 name+desc[:60] 做 2-gram 匹配，
    # 所以「关键词→能力」的映射就是这条 desc —— 不另建关键词表，避免两处口径打架。
    "topic_watch": {
        "domain": 'recon',
        "desc": '话题追踪：追踪/盯着/有变化/告诉/话题/持续关注/每天给我/早报/动态/最新/行业/新闻/股价/行情/视频。追踪你关心的话题，梳理最新动态，有变化就告诉我。触发词表全量见 topic_watch.INTENT_MAP；命中后转邻域技能链，不新增进程、不复制技能实现。',
        "handler": 'topic_watch',
        "safe": True,
    },
    # 爆火作品观察 + 用户偏好台账（Owner 2026-09-19：调用触手就要观察每日所有的，
    # 爆火作品观察细微点，至少要知道用户喜欢什么样的东西）。
    # 触发词压进 desc[:60]，主人说"爆火/热门/热搜/用户喜欢什么"直接命中，不必记能力名。
    # 与 topic_watch 的分工：那边管"我关心的变没变"（动态，会过期）；这边管"用户喜欢什么"
    # （偏好条目，是能反过来指导创作的资产）。两件事两张表，不互相冒充。
    "trend_watch": {
        "domain": 'recon',
        "desc": '爆火作品观察/热门爆款/热搜/点赞高/涨粉快/用户喜欢什么/什么受欢迎/偏好：每日观测爆火作品的细微点，落成用户偏好台账（作品·平台·热度·细微点·偏好条目），挂现成心跳、零新增进程；拿不到数据如实报缺口，绝不编偏好',
        "handler": 'trend_watch',
        "safe": True,
    },
    # ── 只读能力（R-H162 · 2026-09-19）：今日 5 个新模块接进万能插 ──
    # 全部**只读**：不带执行能力 · 不写盘 · 不出网；注册 ↔ 路由**同刀落地**（原子单元）
    "projection_card": {
        "domain": 'tools',
        "desc": '空间投射只读卡片：5 原语全标未核实 + ARM ≠ LIVE 红线（只呈现不执行）',
        "handler": 'projection_card',
        "safe": True,
    },
    "trace_store": {
        "domain": 'system',
        "desc": '痕迹库只读读数：五张表（wave_samples/traces/trace_links/promotes/obsessions）条数',
        "handler": 'trace_store',
        "safe": True,
    },
    "wave_probe": {
        "domain": 'system',
        "desc": '痕迹触手只读量一次波动（默认只量不写；trigger_mode 与盲区一并回报）',
        "handler": 'wave_probe',
        "safe": True,
    },
    "dream_replay": {
        "domain": 'brain',
        "desc": '做梦技能只读重演：五原语闭环，不写盘、不执行（巩固默认不开）',
        "handler": 'dream_replay',
        "safe": True,
    },
    "capability_net": {
        "domain": 'tools',
        "desc": '穿透网七栏只读读数：indexed/entry_known/reachable/verified×2/has_test/penetrate_ready',
        "handler": 'capability_net',
        "safe": True,
    },
    "director_mood": {
        "domain": 'mind',
        "desc": '导演 AI 情绪内核（只读）：七情六欲 + 半衰期；情绪只改『怎么看』，不改『看到什么』',
        "handler": 'director_mood',
        "safe": True,
    },
    "music_publishing": {
        "domain": 'creation',
        "desc": 'AI 音乐发布平台三层只读归位（生成端/Agent 原生端/分发端）；全部标『未核实』',
        "handler": 'music_publishing',
        "safe": True,
    },
    "dh_pose": {
        "domain": 'creation',
        "desc": '数字人动作控制（主人令 2026-10-13「触手化作骨架操控数字人的所有动作」+「连带手指脚趾都要绑骨」）：`status` 读现状 · `semantics` 读 42 条「意图→骨/轴/符号」语义表 · `compile` 把人话（抬臂/屈指/转身…）编译成骨角度 JSON · `pose` 编译+渲染一张（经 `blender` 位，写盘门在它那层）。轴系来自**旋转轴探针实测**（自转＝局部 Y；v1 用骨末端位移当探针时 Y 恒 0，是量错了地方）；指/趾骨已绑：65 骨中指骨 40 有 30 带权重、趾骨 4 有 2 带权重，其余 13 根全是末端骨。status/semantics/compile 纯读；pose 会写盘。',
        "handler": 'dh_pose',
        "safe": False,
    },
    "anatomy_figures": {
        "domain": 'creation',
        "desc": 'Anatomy 等轴详解图（外部成熟件 · 主人 2026-10-19 指名抓取「这两个能力不就可以完美补齐缺失了吗」'
                ' · 上游 wheresryan22/anatomy · MIT · 15.9k★）：**把一个概念做成一台真机器**的等轴 SVG 图'
                '（零件级 40~150 件 · 四色明暗 · 画家排序 · 卡框带活读数）+ 可交互 HTML（悬停/键盘/巡览/'
                'WebGL 火水光焦散同一等轴相机）+ 会转的 3D 图（turn*.mjs 逐帧重投影 + 轨道审计）'
                '+ A4/Letter 三种版式 PDF（poster/drawing/detailed）。**几何自证** `--audit`（互不穿插/终端落在实处/'
                '无折/深度序）+ **线端自证** `lines.mjs`（line ends: 0）。本机依赖只三个：node≥20.10（现读 v24.15）、'
                'Chrome（标准位在）、无 npm 依赖无 postinstall；**零付费接口、零出网**（上游 publish.mjs 提 PR 那条不接）。'
                'op=status/examples/docs/where（纯读）· build/verify（写盘+起 node ⇒ filesystem_write 门在处理器层）。'
                '生成新图：模型按 SKILL.md+references/craft.md 写 examples/<名>/build.mjs → build → verify',
        "handler": 'anatomy_figures',
        "safe": False,
    },
    "machine_film": {
        "domain": 'creation',
        "desc": 'Machine 光写实仿真成片（外部成熟件 · 主人 2026-10-19 指名抓取 · 上游 AirsupHQ/machine-skill · MIT）：'
                '**一句话 → 一台光写实可交互三维真机（单文件 HTML）→ 28 秒成片（MP4）**。真尺寸（米）/真材料'
                '（PBR 金属·涂装·玻璃）/影棚光软阴影/爆炸·剖切·透视·慢放·标注·破坏七模式；主数字（推力·扭矩·'
                '转速·流量·效率）**由求解器算出不是打的字**。成片走页面自己的确定性时钟（`?film=1` 由录制方逐帧'
                '`__film.step`，每帧渲染完整、每次结果一致）→ ffmpeg H.264；六拍 story：一句话/造机/运行/剖开/拆开/破坏。'
                '本机依赖全已有：node v24.15 · Chrome · ffmpeg 8.1.2 · **python playwright**（垫片：不装上游 npm 包，'
                '用 channel=chrome 驱动同一个页面协议）。零付费。op=status/examples/docs/where（纯读）· '
                'shot/film（落盘+起本机无头 Chrome ⇒ filesystem_write 门在处理器层）。不接：上游 npm 依赖、'
                'freepd 联网取曲（静音出片）、任何上传',
        "handler": 'machine_film',
        "safe": False,
    },
    "rig_audit": {
        "domain": 'creation',
        "desc": '绑骨体检（Blender 4.2 · 本地 · 零付费）：DCC 级量骨架/骨数/层级深度/每骨权重顶点数与权重和/'
                '未绑顶点/非归一化权重/零长骨/左右镜像/包围盒/缩放是否已应用；**自动剔除 Blender 导入器造的 42 顶点'
                ' Icosphere 显示形状**（文件里没有它，别当杂物球）。op=status（纯读）· run（写派生 .js 给页吃 ⇒ '
                'filesystem_write 门在处理器层）· check（只对账 .js 与 GLB 的 sha）',
        "handler": 'rig_audit', "safe": False,
    },
    "rig_fix": {
        "domain": 'creation',
        "desc": '绑骨修复（Blender 4.2 · 本地 · 零付费）：**自动定轴**（三轴跨度取最大为身高轴，不再假设 Y-up/Z-up）· '
                '补权重 · 归一化 · 去杂物（可选）· 转台照 · **六条硬判据**（单网格+蒙皮 / 无 42 顶点杂物球 / '
                '量具自证换算 0.3~3 / 身高 1.720±0.02 在**文件空间**量 / 未绑顶点归零 / 蒙皮网格被骨架带动）。'
                '⚠️ 它**不重做动作修正**（出件后必须再跑 anim_fix，否则腿折在胯上、手举过头顶 —— 2026-10-19 实栽）。'
                'op=status/plan（纯读）· run（写 outputs/rig-fix/ ⇒ 要票）',
        "handler": 'rig_fix', "safe": False,
    },
    "anim_audit": {
        "domain": 'creation',
        "desc": '动画体检（**纯读免门**）：直接解析 GLB 的 animation 通道，把每根骨「首帧 vs 静止姿势」的夹角'
                '从大到小排出来（当初就是它量出髋骨被扭 177.2°/176.3°）。阈值 --threshold 默认 30°，all 打全量。'
                'op=status/run/where',
        "handler": 'anim_audit', "safe": True,
    },
    "anim_fix": {
        "domain": 'creation',
        "desc": '动画手术（GLB 层面 · **六条自检，不过就不写盘**）：把点名骨头的 rotation 轨道归位到静止姿势'
                '（髋骨 LeftUpLeg/RightUpLeg）或写成**量出来的**姿势（手臂组的值来自闭环解算，不许手搓）；'
                '平移/缩放通道一律不碰；自检=命中通道/采样形状/四元数模长/写回逐帧复查/**只改这些字节（其余逐一相等）**/'
                '网格蒙皮没被动。op=status/plan（纯读）· run（写 dst ⇒ 要票；dry=true 只自检不落盘 ⇒ 免票）',
        "handler": 'anim_fix', "safe": False,
    },
    "dh_asset_gate": {
        "domain": 'creation',
        "desc": '数字人资产八条闸（**纯读免门 · 一条命令验完**）：① 单网格单蒙皮 ② 没有 42 顶点杂物球 ③ 身高'
                ' 1.720±0.02（**在文件空间量 POSITION 的 Y 跨度**，不在 Blender 的 Z 里量）④ 无死顶点 ⑤ 髋骨没被扭'
                '（<0.5°）⑥ 手臂垂放（40°~120°）⑦ 循环闭合（首末帧差 <2°，含阈值翻正留痕）⑧ 派生件 .b64.js 与源 sha 对账。'
                'op=status/run/where',
        "handler": 'dh_asset_gate', "safe": True,
    },
    "omni_arm": {
        "domain": 'creation',
        "desc": 'Omni-Arm（主人 2026-10-19 六件设计稿的实现版）：**22DoF 手 + 9 骨手臂 + 8 段触手 = 40 骨**，'
                '真几何（1080 顶点）/真蒙皮（每顶点权重和=1）/真 GLB，Blender 4.2 本地建件零付费。'
                '设计稿归档在 `vendor/omni-arm/source/`；原件**跑不动**（fk 只算 2D、ik 非 CCD、random 决定骨轴 '
                '⇒ 不可复现、生成的 Blender 脚本语法坏、导出路径写死 /mnt/data），本器是**重做后的确定性实现**'
                '（零随机：轴/长度/限位全查表）。八条自检：骨 40（skin.joints）/单网格单蒙皮/关节 40/未绑 0/'
                '权重归一/顶点>300/尺寸合理/GLB 落盘。op=status/spec/where（纯读）· build（跑 Blender 落件 ⇒ '
                'filesystem_write 门在处理器层）。看件页 `holo_pet_w3/omni-arm/index.html`（骨架开关+骨骼树+sha16 自证）',
        "handler": 'omni_arm', "safe": False,
    },
    "tentacle_arm": {
        "domain": 'system',
        "desc": '**触手操控臂**（主人令 2026-10-19「你要以这些能力的思路来操控触手，本身触手就是我们的手，'
                '所以必须学会这样的操控精度」）：把 Omni-Arm 的五层精度模型套到能力位上 —— 关节 = 一次 '
                '(kind, op, payload)；`dof` = 该位在注册表登记的几个 op；`limits` **现算**（policy.evaluate 的作用域 '
                '＋ preflight.is_side_effect 判出的处理器层闸），不手写；`reversible` 只读 op 才算可逆。'
                'op=status/limits/plan/where（纯读免门）· op=move 逐关节走 `run_task`，**票由那一位自己的门收**'
                '（本位不另加门、也不绕门），动完按 `expect` **量误差**（不把"调了"当"到了"）。'
                '冲击保护：缺票/缺必填参/读不出 op 一律**动手前**拒（fail-closed）',
        "handler": 'tentacle_arm', "safe": True,
    },
    "project_drift": {
        "status": 'enabled',
        "domain": 'system',
        "desc": '**全项目变化监控（第三块监控：全控变化）**（主人 2026-10-19：「多余监控还缺了一个全控变化，'
                '也就是要有一个看着整个项目变化的」）：跟 heartbeat（每根触手还通不通）与 impact_check'
                '（这一刀会撞到谁）并列 —— 本位回答「**整个项目从基线到现在变了什么、变得合不合理**」。'
                '基线不重扫全仓：把 `outputs/repo-pack/files.jsonl`（308,075 件 · 带 bytes/mtime/sha16）'
                '收成基线，每次只 stat 一遍，**只对变了的少数件真算 sha16**（单件 >8MB 与超出预算的如实标'
                '「内容未验」，不冒充没变）。op=status（基线在哪·多旧·覆盖多少件；没基线就明说"还不知道"）'
                '· op=drift（新增/改动/删除/仅碰时间 四类 + 异常项 + 用时；**mtime 早于基线时刻的差异归'
                '「基线漏收/旧差异」，不当新变化报**）· op=baseline（冻结新基线，写盘 ⇒ filesystem_write '
                '挂在处理器层）· op=where。异常判据五条：在役/冻结/敏感面被动 · 成批变动(新增>500/删除>100) '
                '· 新增可执行件 · 0 字节新件 · 基线过期>24h。实测：全仓 stat 一遍 93 s / 308,291 件',
        "handler": 'project_drift', "safe": True,
        "requires_params": False,
        "params": [],
        "params_hint": 'op=status|drift|baseline|where；drift 可带 scope（只看某前缀）与 top（每类列几条）；'
                        'baseline 可带 from_pack=false（现场 stat 建基线，但**没有 sha16**，说不了内容变没变）',
    },
    "impact_check": {
        "status": 'enabled',
        "domain": 'system',
        "desc": '**影响面检查（多域监控的读数面）**（主人令 2026-10-19：「修改一个地方的时候要分出触手'
                '关注跟这个修复的地方相连的所有地方，确保你修改其他地方不会被连带故障」）：读 '
                '`state/model-pack/wiring.json` 邻接图（**规模与连通性一律用 op=status 现查**；desc 不'
                '预存节点数/边数 —— 图每重建一次这些数就过期，写死的数字第二次就撒谎），给一个目标'
                '（能力位名 / 代码路径 / 页面路径）就算出它 1~2 跳的影响面。'
                '**不是 selfscan**（那是框架五维自检），本位只管刀口宽度。'
                'op=status（图的规模·连通性·构建时间，取不到如实报 missing 不编 0）· op=impact（必填 '
                'target 或 targets，depth≤3 ⇒ 影响面构成 + **1 跳必验清单**；目标不在图里**如实拒绝**，'
                '绝不把空集当"没影响"）· op=risky（n ⇒ 按 1 跳邻居数排最危险的件，并如实标注"本图不分'
                '强弱边"）· op=where。**全部纯读免门**：不写盘、不出网、不起进程。要看示例读数就直接跑'
                'op=impact（如 target=`code:gbt_allinone/api.py`），desc 不背书任何具体规模',
        "handler": 'impact_check', "safe": True,
        # 留痕：`params` 是**位级**契约（caps_tables.required_params 不认 op），所以这里登记
        # target 只代表"主用法要它"；op=status/risky/where 实际免参 —— 权威判据在处理器层
        # （impact_check.run_op 只对 op=impact 缺 target 时带原因拒绝）。两边说法的差异写在 hint 里，不藏着。
        "requires_params": True,
        "params": ['target'],
        "params_hint": 'target=要查的目标，如 code:gbt_allinone/api.py / cap:tentacle_arm / '
                        'holo_pet_w3/omni-arm/index.html；**op=status / risky / where 不用传**；'
                        '也可用 targets=[…] 一次查多处；depth 默认 2（上限 3）',
    },
    "music_intel": {
        "domain": 'recon',
        "desc": '音乐情报组（只读骨架）：合规红线/过审/流量/画像/竞品/**禁区清单** 六维覆盖',
        "handler": 'music_intel',
        "safe": True,
    },
    "video_intel": {
        "domain": 'recon',
        "desc": '短视频情报组（只读骨架）：六维覆盖；禁区清单优先于流量趋势',
        "handler": 'video_intel',
        "safe": True,
    },
    "film_intel": {
        "domain": 'recon',
        "desc": '影视情报组（只读骨架）：六维覆盖；情报是输入不是指令（生成端仍有过目权）',
        "handler": 'film_intel',
        "safe": True,
    },
    "account_registry": {
        "domain": 'data',
        "desc": 'AI 账号登记表只读校验：一人一号（不共用账号/不共用凭证/只记路径/不许无主账号）',
        "handler": 'account_registry',
        "safe": True,
    },
    "verification_watch": {
        "domain": 'recon',
        "desc": '人机验证情报台账（只读）：不主动绕做成机械闸；三部门各一张空台账',
        "handler": 'verification_watch',
        "safe": True,
    },
    "shared_resources": {
        "domain": 'system',
        "desc": '共享资源池（只读骨架）：虚拟号/邮箱按需租借——资源可共享、身份不共享、每次调用留痕',
        "handler": 'shared_resources',
        "safe": True,
    },
    "brand_outro": {
        "domain": 'creation',
        "desc": '品牌片尾只读渲染：署名/自述/致谢三层 + 四条红线（署名不造假·致谢不套话·承诺可追溯·观众不当流量）',
        "handler": 'brand_outro',
        "safe": True,
    },
    "emotion_projection": {
        "domain": 'creation',
        "desc": '情感投射只读骨架：叙事四问 → 投射细节 → 四项校验；『身临其境』只有人能判',
        "handler": 'emotion_projection',
        "safe": True,
    },
    "proactive_report": {
        "domain": 'mind',
        "desc": '主动汇报引擎只读判据层：四类汇报（新奇发现/主人需要/记忆命中/赚钱机会）+ 四维打分 + 不打扰门（静默时段/预算/去重/及格线）+ 短律成句；只判不说',
        "handler": 'proactive_report',
        "safe": True,
    },
    "observer_anchor": {
        "domain": 'mind',
        "desc": '观察者锚点律只读骨架：三公理 + 六短板补齐 + 五条红线（同一方不许既扫又报/审计器必须被审/递归封顶/终止点只能由人设/关键节点人在场）',
        "handler": 'observer_anchor',
        "safe": True,
    },
    "persona_kernel": {
        "domain": 'mind',
        "desc": '性格内核 v4.0：外温表达十律 + 内刚四基石（止损/主动/洞察/静待）+ 十条机械红线；四大基石原文一字不差；evolve 是唯一写口（驱动心智演化）',
        "handler": 'persona_kernel',
        "safe": True,
    },
    "hook_registry": {
        "domain": 'system',
        "desc": '钩子矩阵只读注册表：50 钩子/六类/三层 + 三条红线（L3 不许挂触手内·失败隔离·链可中断）',
        "handler": 'hook_registry',
        "safe": True,
    },
    "scene_anchor": {
        "domain": 'creation',
        "desc": '场景锚定只读骨架：8 大类场景 + 灵魂四要素 + 钩子锚场景不锚情绪（作品是为场景做的）',
        "handler": 'scene_anchor',
        "safe": True,
    },
    "code_art": {
        "domain": 'creation',
        "desc": '代码艺术内核（只读骨架）：INDEX/SEED/CANVAS/LAYER/EXPORT 五原语；无种子不许导出',
        "handler": 'code_art',
        "safe": True,
    },
    "orchestration_kernel": {
        "domain": 'system',
        "desc": '编排内核（三源蒸馏）：状态/动作空间 + 角色/流程 + 可存储图/挂起恢复；只读能力真执行',
        "handler": 'orchestration_kernel',
        "safe": True,
    },
    "render_evolution": {
        "domain": 'creation',
        "desc": '渲染进化内核（只读骨架）：五原语 + 三闭环 + 六红线；帕累托前沿机器画、人点',
        "handler": 'render_evolution',
        "safe": True,
    },
    "caps_called_audit": {
        "domain": 'system',
        "desc": '能力位调用点审计（只读）：动态算 called_by，列出零调用点孤儿清单（同名模块自称不算接线）',
        "handler": 'caps_called_audit',
        "safe": True,
    },
    "tentacle_cognition": {
        "domain": 'system',
        "desc": '触手认知包（只读骨架）：任务上下文/角色边界/自检三问/不确定上报/操作留痕 + 五条零容忍红线',
        "handler": 'tentacle_cognition',
        "safe": True,
    },
    "coverage_auditor": {
        "domain": 'system',
        "desc": '触手覆盖审计（只读骨架）：八短板↔八触手组 + 覆盖率读数 + 死角登记 + 五条红线',
        "handler": 'coverage_auditor',
        "safe": True,
    },
    "gods_eye": {
        "domain": 'system',
        "desc": ('上帝之眼（主人令 2026-09-27）：**看得见创作页面**（7 个面板 + 服务端口真连）+ '
                 '**两位顾问（权限机器可读）**——Claude 只出意见建议（架构/方向/评审，**无决策权**）· '
                 'CodeBuddy 只做杂事（**对主项目没有执行权**，点主项目路径一律拒，只服从与待命）· '
                 '**决策权在主体**（我）；**每日汇报** = GBT 探针汇报 + 全量扫描 ⇒ **缺点/短板/卡点**'
                 '（每条带来源 src，不许编）；`plan` 把"提升整体实力"落成提案与决策（留痕 '
                 'state/gods_eye_plan.jsonl）；`panel` 出上帝之眼页面。'
                 'op=see/advisors/ask/daily/plan/panel'),
        "handler": 'gods_eye',
        "safe": True,
    },
    "obsidian_vault": {
        "domain": 'mind',
        "desc": 'Obsidian 永久记忆层（主人令 2026-09-27「让触手的吞天拥有永久记忆 Obsidian，所有触手每一根都绑定独立的 Obsidian，再把所有的 Obsidian 和本体的自研 Obsidian 双向绑定到一起互通共享」）：**227 根触手各一本独立库**（`vaults/<触手>/`：README MOC + 记忆.md + `.obsidian/app.json`，Obsidian 直接能开）· **本体的自研库**=brain_vault 认的那本（Documents\\Codex\\ObsidianVault）· 双向 = 触手页链回 [[GBT本体记忆]] + 本体 [[触手总索引]] 链到每一本（两条都查）。**只追加、无删除路径**；不写主人自己的库（只指向）。写主人 Documents 目录时走 filesystem_write 门（`root=documents`）。op=status/provision/remember/sync_page/bind/recall/verify/where',
        "handler": 'obsidian_vault',
        "safe": True,
    },
    "cap_tags": {
        "domain": 'system',
        "desc": 'GBT 技能标签 + 主人调用许可（主人令「将所有的原生能力注册出专属的 GBT 技能标签，只有我允许了才能调用我的能力」）：每个能力位一个稳定标签 `GBT-<域>-<能力位>`，**从注册表现算**；权限类**由框架自己的判据推**（`policy.evaluate` 逐 op 问作用域 + 图鉴 safe/needs_confirmation），**读不出来一律按 owner**（默认严）。`owner` 类=只有主人发许可才能调；许可在 `gbt_allinone/store/owner_permits.jsonl`，**本能力没有任何写它的路径**，终端 `permit` 命令要求 TTY + 手打 YES ⇒ **AI 发不出许可**。op=tags/check/permits/how/audit/verify/where/permit',
        "handler": 'cap_tags',
        "safe": True,
    },
    "action_gate": {
        "domain": 'system',
        "desc": '先看→动脑→执行 前置闸（主人令「做事拥有先看在动脑执行，拒绝所有的无脑操作以及盲猜」）：**没证据不许动手**（evidence 必须真在盘上）· **证据要新**（默认 ≤600s，旧读数不许当现状）· **必须写预期**（hypothesis ≥8 字，否则算盲猜）· **写/执行要票**（scope 或 owner 类许可）。过了发 gate_id，做完 `close` 回填结果+**亲眼看到的**（saw 不许空）。台账 state/action_gate.jsonl。op=observe/preflight/close/status/verify/where',
        "handler": 'action_gate',
        "safe": True,
    },
    "growth_hooks": {
        "domain": 'system',
        "desc": '短板钩子 + 自主进化钩子（主人令「设计好短板钩子和自主进化钩子实现自我进化」）：短板**从已有读数算**（六面 + 未清故障 + 未实现 + 触手库覆盖 + 许可缺口），**每条带 src**；进化只**自动做不带门的**（读类/生成索引/补记忆），带门的列成待主人清单。两条纪律写死：**不自批授权**；**撞 state/holdout.json 封存验收集的步骤一律拦下**（判据不许既当训练又当验收）。op=shortboard/evolve/history/verify/where',
        "handler": 'growth_hooks',
        "safe": True,
    },
    "devour_fusion": {
        "domain": 'devour',
        "desc": '吞天 × 原生能力 融合台账（主人令「把蒸馏提炼出契合自己的原生能力和吞天融合到一起…以及记入能力」）：吞进来的东西**三件齐才算融合** —— ①原生位三处齐（注册/分派/图鉴）②有效触手标签 ③触手库永久记忆页；`status=已融合` 而三件不齐**当场拒**（假账拦下）。`fuse` 补第三件（调 obsidian_vault.remember）；`audit` 逐条列缺件与补法。图片里那三个开源件先记 **`待吞`**（要装上才能吞，装不上就写不上）。op=intake/list/audit/fuse/verify/where',
        "handler": 'devour_fusion',
        "safe": True,
    },
    # ── 知识库两件（主人令 2026-10-13：吞 WeKnora ⇒ 蒸我们自己的那两面）──
    "wiki_graph": {
        "domain": 'mind',
        "desc": '知识库·**自维护百科 + 知识图谱 + 回滚**（吞 `Tencent/WeKnora` 后蒸的那一面：本仓原来只有碎片 '
                '`brain_vault`/`thebrain_bridge`/`asset_index`）。四件铁律：① **每页必须有出处**（无源页 verify 点名）'
                '② **悬空边**必须点名，不许静默 ③ **回滚=产生新版本、永不删历史** ④ 图**现算**，不存第二份真相。'
                'op=put/get/graph/neighbors/history/rollback/verify/status/where',
        "handler": 'wiki_graph',
        "impl": 'knowledge_lib',
        "safe": True,
    },
    "doc_intake": {
        "domain": 'mind',
        "desc": '知识库·**解析 → 入库 → 同步**那条链（吞 WeKnora 后蒸的另一面：本仓原来只有单件 `datakit`/`genoffice`）。'
                '三条口径：① **只吃本地文件**（出网那条路另挂门，本位不偷偷下载）② **不新造解析器**：md/txt 直读、'
                'html 只做去标签（**并如实标注不是真解析**）、其余类型如实报「解析手未接」③ `sources` 只**如实报**'
                '外部源（飞书/GitLab）接线状态，**没接就说没接**。op=intake/plan/sources/verify/status/where',
        # 2026-10-17 一个字段一个含义（留痕）：`handler` = **分派键真名**（api.py 按 cap 名分派），
        # 共享实现模块另记 `impl`（brain_graph / ai_capability_net 用它画"能力→实现"边）。
        # 原来两件事挤在 `handler` 里 ⇒ test_capability_registry（要求 handler==cap 名）与
        # test_knowledge_lib（要求 handler=='knowledge_lib'）**互相打架**、必有一红。
        "handler": 'doc_intake',
        "impl": 'knowledge_lib',
        "safe": True,
    },
    # ── 大脑执行层·监督环（主人令 2026-10-13：守望 / 任务图 / 回流环 / 在岗看板）──
    "llm_watch": {
        "domain": 'llm',
        "desc": '大脑执行层·**守望**（主人令 2026-10-13「监控触手LLM的监控，只要发现不对主脑要第一时间知道」）：'
                '每次 LLM 输出过后**当场过机器判据** —— 无证据的「已完成」声明 / 越权（自我授权）声明 / '
                '机器事实无现读 / 自相矛盾 / claims 无 evidence / 数字对不上；命中就**立刻进主脑注意力队列**'
                '（queue.jsonl）。🔴 **只认可机检的错**：语义幻觉这一层**判不了就如实写判不了**，不冒充判过'
                '（防幻觉的正主是 fact_gate/policy_gate）。op=review/queue/ack/status',
        "handler": 'llm_watch',
        "impl": 'brain_supervisor',
        "safe": True,
    },
    "task_graph": {
        "domain": 'llm',
        "desc": '大脑执行层·**任务图**（主人令 2026-10-13「每次指派任务都要有任务细节以及每一步怎么做…'
                '细致的思维导图任务图，LLM 领取任务图执行任务」）：一句话 → **细到步**的图，每步五件齐'
                '（干什么 / 怎么做 / 注意什么 / 合格判据 / 谁干），并同时给 markmap 文本（可渲染成思维导图）。'
                'op=draft（出图，落 graphs/<名字>.json）/ read / claim（**领图**）/ step（报步态：'
                'pending/running/done/blocked；blocked 会给「回流」指引）/ status。'
                '⚠️ 图由**模板 + 现读位面**生成（不是模型编的）；**没命中模板就如实给粗图**，不假装细。',
        "handler": 'task_graph',
        "impl": 'brain_supervisor',
        "safe": True,
    },
    "replan_loop": {
        "domain": 'llm',
        "desc": '大脑执行层·**回流环**（主人令 2026-10-13「遇到问题不能直接停下把问题返回大脑执行层，'
                '分析推理规划从新生成任务图在继续推进以此循环」）：卡点 → 交回大脑执行层 → **重生成图**'
                '（增「排因」步、rev+1、重出 markmap）→ 继续。**轮次上限 %d**，到顶如实报到顶，'
                '不假装还能推。op=tick/history/status' % 3,
        "handler": 'replan_loop',
        "impl": 'brain_supervisor',
        "safe": True,
    },
    "duty_board": {
        "domain": 'llm',
        "desc": '大脑执行层·**在岗看板**（主人令 2026-10-13「大脑执行层必须确保所有大脑都是在运行干活的」）：'
                '读 skill_watch 观测账 + 图鉴位面，算出**在跑（零失败）/ 跑过但有失败 / 卡住（失败≥2笔）/ '
                '从未用过**四类；卡住的**主动进主脑队列**。忙闲**按读数算**，不靠感觉；读不到就如实说读不到。'
                'op=board/status',
        "handler": 'duty_board',
        "impl": 'brain_supervisor',
        "safe": True,
    },
    "rea_reverse": {
        "domain": 'recon',
        "desc": 'REA 桥 —— 吞天吞进来的第一件「能装能跑」的外部能力（主人 2026-10-11 图片 ⇒ devour_github 真吞成胶囊 devoured_morluto_rea；上游 https://rea.tools/ · morluto/rea · npm rea-agents 6.4.0 · MIT）。给编码助手装上「逆向 / 反编译 / 无源码看懂程序」的取证面：Ghidra/IDA/Hopper 与 JS-Electron / .NET / APK / 网页 / 抓包，每条结论带证据与局限。**本位只读、零作用域、执行面故意没接**：status 现读本机 PATH 与胶囊 + 探测时刻的版本账（state/rea_probe.json）· knowledge 读吞噬胶囊正文 · commands 列真 help 解析出的 129 条命令名（带 help 指纹）· plan 只出可直接照抄的命令行（含 setup 的拒绝理由：它会改写各 agent 配置）· where 契约。**要接执行面**：先给 security/policy.py 加 kind == rea_reverse 分支（读类零 · 跑类 process_execute · 未知 op fail-closed），**执行面走已有的手**：cli（dry=False）把命令交给 desktop_commander 起进程 —— 门在它身上（process_execute），本位自身不起进程、不私接 subprocess；setup 一律拒（会改写别的 agent 配置）。op=status/knowledge/commands/plan/cli/where',
        "handler": 'rea_reverse',
        "safe": True,
    },
    "recon_distill": {
        "domain": 'recon',
        "desc": '**蒸馏件**（不是外挂）：把吞入件 morluto/rea 的方法论提炼成**我们自己的**逆向取证骨架（主人令 2026-10-12「我们吞噬都是加入蒸馏提炼出契合我们的能力」「蒸馏提炼出契合我们的能力才是我们的」）。四条蒸馏：①证据契约 op=evidence（claim/evidence/unknown/limitation 四件齐才算过，「无」也要写）②静态优先 op=fingerprint（只读字节、**不执行目标**）③确定性义务现算 op=obligations（看懂/复刻一个产物还缺哪些证据，每条带判据，**不落盘**）④引擎现读 op=engines（Ghidra/IDA/Hopper/JADX/apktool/binwalk/wabt/adb… 在不在 PATH，缺就如实说缺）。op=provenance 逐条指回 REA 原话（含**未蒸馏**的如实标注）。**零作用域**：无 subprocess / 无 urllib / 无写盘。边界：接入端 ≡ rea_reverse（外部引擎那条线）；本位 ≡ 蒸出来的我们自己的判据。op=fingerprint/engines/evidence/obligations/provenance/where',
        "handler": 'recon_distill',
        "safe": True,
    },
    "desktop_distill": {
        "domain": 'tentacle',
        "desc": '**蒸馏件**（不是外挂）：把吞入件 CursorTouch/Windows-MCP（MIT · 8871★ · MCP Server for Computer Use in Windows）的**取法**提炼成我们自己的桌面操作判据（主人令 2026-10-12「我们吞噬都是加入蒸馏提炼出契合我们的能力」）。四条：①状态先行（动手前先取一帧窗口/UI 状态）②UIA 优先、视觉可选（层级=UIA 直取→DOM 降噪→视觉兜底）③DOM 模式给浏览器降噪（Firefox 无 RootWebArea ⇒ 要 IAccessible2 兜底）④动作节律 op=rhythm（它的 0.2–0.5s 基线**现算**成「动后等稳定」等待，带上限防死等）。op=source 现读胶囊尺寸+逐文件 sha256 · op=provenance 逐条指回原话（含**未蒸馏**两行：起服务/装计划任务故意不取 · App-Tool 依赖英文 Windows 只当坑记）。**零作用域**：无 subprocess / 无 urllib / 无写盘。边界：win-mcp 干的事我们**已有**（tentacle / desktop_commander / browser）⇒ 本位只蒸取法，不建平行位。op=method/rhythm/source/provenance/where',
        "handler": 'desktop_distill',
        "safe": True,
    },
    "pentest_distill": {
        "domain": 'security',
        "desc": '**蒸馏件**（不是外挂）：把吞入件 CyberStrikeus/CyberStrike（AGPL-3.0 · 3129★ · TypeScript ·「Open-source AI-powered offensive security harness for automated penetration testing」）的 **Intelligence Layer 四条取法**提炼成我们自己的**授权渗透编排判据**：①阶段聚焦+上下文护栏（一次只推一个阶段）②按发现编排工具（下一步由上一步读数决定，不跑死脚本）③结果结构化归一（门已在做）④**授权范围纪律（我们加严，不是抄的）**：未登记目标一律拒 · AI 不许自发放行。op=tools **现读** `caps_registry.BENIGN_CAPS` 报安全域可编排位（26）与编排通道 omni_plug/mcp_tools/mcp_call/mcp_connect/desktop_commander；op=provenance 逐条指回原话（含**未蒸馏**两行：它的规模 13+ agents / 7600+ skills 不取 · Bolt 远程执行与后渗透**不取**）。**零作用域**：无 subprocess / 无 urllib / 无写盘。边界：接入端 ≡ 我们**已有**的安全位（pentest / sec_* / redteam_*）；本位只蒸取法，**不建平行位**（会撞 新增即清旧）。op=method/tools/provenance/where',
        "handler": 'pentest_distill',
        "safe": True,
    },
    "diagram_distill": {
        "domain": 'creation',
        "desc": '**蒸馏件**（不是外挂）：把吞入件 wheresryan22/anatomy（MIT · 7551★ · 零依赖 Node）的 **craft 取法**提炼成我们自己的**概念物化图判据**：①概念物化（先把抽象概念发明成一个「它怎么转就是这个概念」的物理机构）②单一数源（图上每个数来自同一个驱动模型的读数）③几何不变量要有审计（不穿模，静止/拆解/过渡每一帧都查）④逐关节自检（交付前自己放大挨个关节看）。op=source 现读胶囊（尺寸+逐文件 sha256）· op=provenance 逐条指回原话（含**未蒸馏**两行：33 figures 画廊/WebGL/3D 引擎不取 · npx 安装不取）。**零作用域**：无 subprocess / 无 urllib / 无写盘。边界：接入端 ≡ 我们**已有**的出图位（code_art / scene_anchor / projection_card）；本位只蒸取法，**不建平行位**。op=method/source/provenance/where',
        "handler": 'diagram_distill',
        "safe": True,
    },
    "machine_distill": {
        "domain": 'creation',
        "desc": '**蒸馏件**（不是外挂）：把吞入件 AirsupHQ/machine-skill（MIT · 91星 · three.js · 无构建步）的**取法**提炼成我们自己的**求解器驱动可视化判据**：①每帧真解不查表（Brayton/火箭室/Cp(λ,β)/Darcy… 每台机器自带小求解器，画面每个数当帧解出来，还能给人看方程）②确定性时钟（?film=1，录制可复现：同输入同片）③坏也是算出来的（切掉再生冷却 ⇒ 铜喉熔；甩一片风扇叶片 ⇒ 求解器算机匣要扛的失衡载荷）④真量纲+真材质（米级真实比例 + 实测 reflectance，可信度不来自贴图）。op=source 现读胶囊尺寸+逐文件 sha256 · op=provenance 逐条指回原话（含**未蒸馏**两行：examples 作品与 record.mjs 引擎不取 · npx 安装不取）。**零作用域**。边界：与 diagram_distill **互补不重复** —— 一个管「画什么」（概念物化），一个管「数凭什么可信」（求解器）。op=method/source/provenance/where',
        "handler": 'machine_distill',
        "safe": True,
    },
    "cad_distill": {
        "domain": 'creation',
        "desc": '【蒸馏·CAD 件】**蒸馏件**（不是外挂）：把吞入件 neka-nat/freecad-mcp（MIT · 2833星 · Python：「Control FreeCAD from Claude Desktop and other MCP clients … run FEM analyses」）的**挂载取法**提炼成我们自己的判据：①挂真内核不另起（addon 装在 FreeCAD 里面 + 只连在跑的那个 RPC server）②脚本即接口（run Python scripts，不把动作硬编码成几百条命令）③改前先读回（inspect documents，同铁律1先看再动）④工程结论必须算（run FEM analyses，同 machine_distill ①）。op=source 现读胶囊尺寸+逐文件 sha256 · op=provenance 逐条指回原话（含**未蒸馏**一行：改 claude_desktop_config.json + 起 RPC 服务不取）。**零作用域**。边界：接入端 ≡ 我们**已有**的 cadgen；本位只蒸取法，**不建平行位**。op=method/source/provenance/where',
        "handler": 'cad_distill',
        "safe": True,
    },
    "bi_distill": {
        "domain": 'data',
        "desc": '【蒸馏·BI 件】**蒸馏件**（不是外挂）：把吞入件 dataease/dataease（**GPL-3.0**〔README 徽章明写 GPL v3；GitHub 未识别才标 NOASSERTION〕· 24603星 · Java「人人可用的开源 BI 工具」）蒸成三条取法+一条红线：①拖拽即建模（先把数据做成可拖拽的字段模型，再谈图）②连接面如实列（「支持 X」= 真连得上；OLTP/OLAP/数仓/文件/API 五类照实登记，连不上如实说）③可分享是产品属性（分析产物必须能交出去，不留在自己盘里）④🔴**许可红线 GPL-3.0：只引用不复制**（复用其实现要先过 GPL）。op=source 现读胶囊尺寸+逐文件 sha256 · op=provenance 逐条指回原话（含**未蒸馏**一行：离线安装包/install.sh 不取）。**零作用域**。边界：接入端 ≡ 我们**已有**的 genoffice/datakit/record_grid；本位只蒸取法，**不建平行位**。op=method/source/provenance/where',
        "handler": 'bi_distill',
        "safe": True,
    },
    "memory_bank": {
        "domain": 'mind',
        "desc": '记忆银行：**来源追踪 + 别名 + 零停机迁移**（蒸馏自 GitHub 周榜 #01 hindsight，只取架构）：`stamp` 给每条记忆打来源印章（ref/sha256/origin/session/why/evidence）；`trace` 同时报**印章在不在**与**内容有没有被改过**（当前 sha vs 印章 sha）；`alias`/`resolve` 记忆库别名（多级链 + **环检测**）；`migrate`/`migrate_apply` 搬家**先双写→逐文件校 sha→原子切别名→失败回滚**，旧目标只读保留（无删除路径）。op=stamp/trace/alias/resolve/aliases/migrate/migrate_apply/verify/where',
        "handler": 'memory_bank',
        "safe": True,
    },
    "agent_console": {
        "domain": 'system',
        "desc": '代理驾驶舱：**任务监督循环 + 连接请求审批桥**（蒸馏自 GitHub 周榜 #05 paperclip，只取架构）：`add` 登记被监督任务（判活看**读数有没有如期更新**，不是 exit code）· `tick` 定时检查出 ok/stale/failed 并列出该做什么（**不擅自执行**）· `retry`/`wake` 要 process_execute 门 · `request`/`pending`/`approve` 连接请求审批桥：**approve 要求 TTY + 手打 YES ⇒ AI 批不了**。op=add/tick/board/retry/wake/request/pending/approve/verify/where',
        "handler": 'agent_console',
        "safe": True,
    },
    "code_audit": {
        "domain": 'security',
        "desc": '代码安全审计：**多阶段 + 机器可读 findings + 独立验证 + 可复现**（蒸馏自 GitHub 周榜 #03 security-audit-skill，只取架构）：五条规则（凭证面/注入面/破坏面/判据面）· findings 契约含 severity/证据/复现命令 · **两路读法都命中才算确认**（否则 unverified）· 命中先分诊（豁免/占位/夹具/注释提及/检测器写法 一律不报）· `diff_audit` 只审改动行（PR/提交定向审查）。op=scan/diff_audit/findings/verify_finding/repro/report/verify/where',
        "handler": 'code_audit',
        "safe": True,
    },
    "agent_rig": {
        "domain": 'system',
        "desc": '编码智能体编队：**把本机已装的 CLI agent 编成并行流水线**（蒸馏自 GitHub 周榜 #02 orca，只取架构）：`agents` 只读盘点可编排的 agent（fail-closed）· `plan` 把一批任务分成 N 份（每份 worktree + 端口段 + 隔离 HOME + 独立日志，口径抄 tentacle_fleet）**只出计划** · `dispatch` 要 process_execute 门、任务只进文件不进命令行 · `collect` 从各份 worktree 收改动。op=agents/plan/dispatch/status/collect/verify/where',
        "handler": 'agent_rig',
        "safe": True,
    },
    "console_hub": {
        "domain": 'system',
        "desc": '工作台中枢：**所有独立页面的唯一数据源**（主人令 2026-09-28「把所有触手连接全面专业化 3D 可视化…每个工作流的独立页面需要精细设计排布…必须先全面扫描确保不能遗漏」）：`pages` 页面登记表（单一真相）· `graph` 3D 图（32 域→427 能力→绑定弧→**运行脉冲=真台账尾**）· `widgets` Bento 九部件（**每个数带 src**）· `layout` 布局记忆 · `scan` **「不能遗漏」机检**（盘上现读 vs 登记表双向比对，未登记=盲区必须 0）。op=pages/graph/widgets/layout/scan/verify/where',
        "handler": 'console_hub',
        "safe": True,
    },
    "console_pages": {
        "domain": 'creation',
        "desc": '工作台页面渲染器：把 `console_hub` 的真读数**内联**进页面（渲染产物，file:// 直开）——Bento 自定义工作台（9 部件/拖拽编排/布局记忆）· 触手 3D 全景（域环→能力节点→绑定弧→运行脉冲，签名元素占首屏≥1/5、有光、字不歪）· 每工作流独立页（film/movie/music/short-video）。设计契约按 `gbt-aesthetic` 定档（数据台 4/3/6 · 3D 5/4/5）· 品牌三色冻结不引第四色 · 尊重 prefers-reduced-motion · 无 indigo/无 emoji 图标/无编造指标/无外链图床。op=render/list/verify/where',
        "handler": 'console_pages',
        "safe": True,
    },
    "freebuff_term": {
        "domain": 'tools',
        "desc": ('freebuff 终端集成（主人令 2026-09-28「把 freebuff 这个终端集成进我们的对话面板，'
                 '编程就走这个」）：**正常 HOME 下 EPERM 起不来**（只认 $HOME/.config/manicode），'
                 # ⚠️ 反斜杠必须写 `\\`：单个 `\g` 是**无效转义** —— 现在只是 SyntaxWarning，
                 #    将来的 Python 会直接报错（这条修过两次：仓回滚后它会再出现）。
                 '隔离 HOME（%LOCALAPPDATA%\\gbt-freebuff\\home）下装成并验活（0.1.2）。'
                 '`status` 真身/版本/登录态 · `flags` 现跑 --help（**钉住"TUI-only、无一次性 prompt"**）· '
                 '`launch` 用隔离 HOME 起真终端（过 process_execute 门）· `login_hint` 给主人登录命令。'
                 'op=status/flags/launch/login_hint/verify/where'),
        "handler": 'freebuff_term',
        "safe": True,
    },
    "hf_voice": {
        "domain": 'voice',
        "desc": 'Hugging Face 歌声/语音（**3 臂轮询**，主人令 2026-09-28「把插件连接好部署语音…安装 3 个这个插件轮询使用避免卡壳」）：本机零算力跑不动歌声合成（语音中枢 v2.0 一手实测）⇒ 真唱走云。**3 臂（hf-1/2/3）按轮询 + 冷却换道**用（与 key_gateway 同一纪律）：单臂连续失败 3 次冷却 300s、自动投下一臂 ⇒ 避免单点卡壳。**出网硬钉**：只 https + 主机白名单（HF 三个官方域）+ 显式拒私有/环回/保留地址 + 拒重定向；**只回掩码**，密钥只走 env:/vault: 引用。`sing` 过 external_llm 门；模型表全部**未验**（本机无 token）。op=status/arms/models/sing/rotate/verify/where',
        "handler": 'hf_voice',
        "safe": True,
    },

    "voice_studio": {
      "domain": 'voice',
      "desc": 'VoiceStudio（debpalash · AGPL-3.0 · 只蒸馏思想不搬代码）**两层面**。① **桥接面**（要上游后端在线）：status/capabilities/transcribe/plan/mcp_info/where —— 上游 Local API 现读**只给「听」不给「说」**（/v1/audio/transcriptions + WS 流式 + MCP，**没有 TTS 端点**，合成在 Electron 应用本体里）⇒ 要出声走 `voice`(SAPI) 或 `hf_voice`(云)，要克隆得上游装应用且声纹需主人授权。② **三工作流面**（AI 短剧/电影/音乐 · **纯本地、零引擎、零出网**）：`cast` 角色↔音色台账（state/voice-cast.json，三工作流共用的音色一致性根）· `align` 音频节奏测绘（ffmpeg→20ms 帧能量→门限切段→每句 start/end/dur，**切不出就报 0 段不编时间轴**）· `fit` 台词→时长预算（CJK 按字/西文按词，给每行秒数与建议语速）· `subtitle` 段+行→SRT（**行数≠段数就拒**，绝不硬配）· `say` 台词→音频（engine=edge 云端 / sapi 本机 / upstream 转发；缺网或缺引擎如实报，音色名不对先拒不去撞网）· `timeline` 每句一音频件→按**实测时长累加**出精确边界与 SRT（`wrap` 按标点折行）· `brief` 三工作流各自的语音配方。写面自收窄在 state/ 与 projects·outputs·.scratch（只有 cast 的 set/rm 与 subtitle 落盘会写，落盘限 projects·outputs·.scratch）。',
      "handler": 'voice_studio',
      "safe": True,
    },

    "digital_human": {
      "domain": 'video',
      "desc": '数字人「以图生视频」（本地 SadTalker，零账号/零验证）：**一张照片 + 一段配音 ⇒ 带头部动作与口型同步的说话视频**。'
              'ops：status/probe 只读（引擎·权重·venv 缺件如实报）· capabilities 读边界 · '
              'render 写（异步出片回 task_id；写面自收窄在 outputs/dh-talk/ 与 state/digital_human/）· task/jobs 读任务账 · '
              'socket start/stop/status 把本能力包成 **OpenAI 兼容端点**（只监听回环），主脑用 omni_plug.ai_control（远端 https）或 '
              '_local_ai_call（回环）反向调用 —— **对面跑的是我们自己的权重，借的只是 CPU/GPU**，换远端只改 base_url。'
              '实测边界（2026-10-20 全量重测，覆盖 2026-10-19 的旧读数）：'
              '① **全身可行**，取景不再是上限 —— 全身竖屏源图 `outputs/ref/character-ref.png`(736×1248) 已实测出片 **1472×2496**；'
              '② **高清来自 `--enhancer gfpgan` 的 GFPGANer(upscale=2)**（736×1248 → 1472×2496 的 2 倍还原），不是编码参数：去掉它画质 ratio 从 1.3781 掉到 0.5438；'
              '③ **必须 `--no-still`**，否则 head_move 只有 0.05（像照片贴了张会动的嘴）；'
              '④ 台湾腔女声走 edge-tts `zh-TW-HsiaoChenNeural` @+15%；'
              '⑤ 云动作库 = R2 桶 `gbt-motion`（manifest.json + 自包含零部署播放页）；'
              '⑥ 六段流水线工具：talk-photo → body-motion(逐行 S 形重心转移) → deliver(一次编码+按画面宽算字幕) → qc-video(三条口径) → motion-publish(公网回下载比 sha256)，'
              '整套规程已收进技能 `gbt-digital-human-video`（图鉴 406 条内，`omni ask` 实测 18.0 分居技能通道首位）；'
              '⑦ 本机纯 CPU 实测：全身 342 帧 ≈ 60 分钟生成 **+ 55 分钟 GFPGAN 增强**（增强阶段是 `list(gen)` 收齐才落盘，中途目录里只有半分辨率 `_full.mp4`，别当成品抓走）。',
      "handler": 'digital_human',
      "safe": True,
    },

    "image_scout": {
      "domain": 'creation',
      "desc": '**美图精准抓取**（主人令 2026-10-17「去精准抓取美图能力给她注入」）：只做"找对图+把关质量与许可"，不做下载/写盘。多源（Openverse 免钥匙 CC 系 · Unsplash/Pexels 有钥匙才用）· 质量门槛（min_width/min_height/aspect/license/extension）· `curate` 按 像素量×比例契合×许可优先 排序并逐条给**署名行**。出网硬钉：只许 https + 三源白名单 + 拒重定向 + 密钥只回掩码 + **绝不下载图片字节**；缺钥匙/不可达如实报未配/未读到。修饰接棒 `zimage_rewash`（upscale lanczos+unsharp / reverse 反推提示词 / rewash 重绘）。op=status/sources/search/curate/where',
      "handler": 'image_scout',
      "safe": True,
    },

    "install_selfcheck": {
      "domain": 'security',
      "desc": '**装机自检 · 查病毒木马/后门**（主人 2026-10-17 令「安装上我们的大模型就自动自检一遍排除病毒木马等」）：按 **OS 结构**做只读检查 —— Windows(Run/RunOnce 自启键·计划任务·服务·Winlogon·监听端口·PE 头) · Linux(cron/systemd/rc.local/ld.so.preload·ELF·setuid) · macOS(LaunchAgents/Daemons·Gatekeeper/隔离位·SIP·Mach-O)；跨平台戳危险特征（powershell -enc·mshta 远程·certutil-urlcache·bitsadmin·curl|bash·base64 执行·反连 shell）· 双扩展名/伪装脚本/隐藏可执行；模型文件复核 sha manifest。**只读**：命中≠定罪，不擅自杀/删，给人工复核与建议。op=status/scan/persistence/plan/where',
      "handler": 'install_selfcheck',
      "safe": True,
    },
    "room_space": {
        "domain": 'system',
        "desc": ('镜像房间空间（**隔离排练现实**，主人令生产面红线：所有假设/模拟/推演/打磨一律在房间里跑，'
                 '房间不覆盖全局 mirror_space/reality）：create/enter/define_plan/get_plan/frame/gate/namespace'
                 '/shape/scan/simulate/parity/rehearse/release/sync/status/snapshot。'
                 '**F12 补齐（2026-10-18 真接完）**：第一版只说"按唯一门接线"，实际 api.py 只路由了前八个；'
                 'simulate/parity/rehearse/release 等八个原语模块里有、门上没有 ⇒ '
                 '`gate` 永远报「没有房间排练报告」，房间正路走不完。本轮补齐后'
                 '「排练 → 盖章 → 原子替换」才真能在门上闭环。'),
        "handler": 'room_space',
        "safe": False,          # 会写房间状态 ⇒ 按有副作用处理（preflight.is_side_effect 认 room_*）
    },
    "collab_gateway": {
        "domain": 'collab',
        "desc": ('协作网关（多智能体会话/信箱/同伴注册）：open_session/close_session/status/inbox/'
                 'register_peer/peer_status/request_peer/server_status/start_server。'
                 '**F12 补齐**：同上，原先没进注册表 ⇒ 门看不见它。'),
        "handler": 'collab_gateway',
        "safe": False,
    },
    "collab_flow": {
        "domain": 'collab',
        "desc": ('协作群工作流（BMAD 三机制吸收）：统一入口只路由不拍板 · 任务分级 Fast Lane/Full Depth'
                 '（只减会不减门不减拍板）· 工单=授权边界（scope 外回请示）。三权分离 Router/Decider/Recorder；'
                 '最终拍板权只归 GBT小土豆V8。op=classify/dispatch/run/accepted/separation。'
                 'append-only 台账 state/collab_flow/；纯标准库。参考实现 gbt_allinone/collab_flow.py。'),
        "handler": 'collab_flow',
        "safe": False,
    },
    "lobehub": {
        "domain": 'creation',
        "desc": ('LobeHub 桌面端（Electron 2.2.18）全控 —— 主人令 2026-09-27「把 LobeHub.lnk 做成'
                 '**可执行的插件**装到工具区，功能是真的多，**只要是可控制的都要绑上**」：'
                 '**七大面 76 把可控制键**（设置 23 + **可控制按键 4** + 桌面端真调的接口操作 27 + '
                 '助理 9 + 目录 9 …），每把都在 state/surfaces/lobehub.json，**消失即断连**。'
                 '硬口径：凭据只回形状、**按键名掩码**（密文永不回值）· 在跑的库只读**副本** · '
                 '本地文件桥只连 127.0.0.1 且端口取自应用自己的日志（**非 ASCII 路径实测撑不住**，如实标）。'
                 'launch/close 过 process_execute 门；settings 写=白名单 + filesystem_write 门 + 先备份。'
                 'op=status/surface/settings/shortcuts/ops/agents/runtime/bridge/launch/close/verify/where'),
        "handler": 'lobehub',
        "safe": True,
    },
    "comfyui": {
        "domain": 'creation',
        "desc": ('ComfyUI（秋叶整合版）全控（主人令 2026-09-27「这个必须也是一个不漏的双向绑定，'
                 '才能实现无限制审查生产」）：**966 个节点**（每把一把键）+ 11 个 API 端点 + 14 个启动开关 + '
                 '模型清单（checkpoints/loras/controlnet）；**节点消失=断连**（要解释或补）。'
                 '出网硬钉（SSRF 防线）：只许本机 http + 主机白名单(127.0.0.1/localhost/::1) + 端口 8188 + '
                 '路径前缀白名单 + **拒重定向**；读类直连、提交/释放过 filesystem_write 门。'
                 'op=status/nodes/models/submit/queue/history/free/interrupt/surface/verify'),
        "handler": 'comfyui',
        "safe": True,
    },
    "comfy_native": {
        "domain": 'creation',
        "desc": ('**GBT天真** —— 触手自己的 ComfyUI 能力（主人命名 2026-10-11「触手的 ComfyUI 我们取名叫 GBT天真」）。'
                 '常用说法（人这么问就命得中）：**放大 / 锐化 / 高清 / 4K / 图片放大 / 传统放大 / 洗图 / 出图放大**。'
                 '（触发词前置是好习惯；但**截断已不再影响路由** —— 2026-10-13 根修：图鉴把被切掉的尾巴另存 '
                 '`desc_tail` 并接回打分语料，本位原来「放大」写在 300 字外命不中的那个坑已从根上堵掉。）'
                 'ComfyUI 能力的**原生版**（主人令 2026-10-11「按照 ComfyUI 的节点连接个契约，'
                 '同样拥有契约和触手连接，他行我们也行」）：不装重壳、不依赖 8188 外挂，'
                 '把 ComfyUI 的**架构**长成自己的触手小算子 —— ① workflow.json 当契约（图就是活合同，可复跑可留证）'
                 '② 节点=能力位白名单（每节点一根触手）③ 执行=拓扑序跑一遍。'
                 '节点：upscale_4k（Pillow LANCZOS + USM 传统放大 · 显存 0 · 内存<300MB，8G 机样张）／copy／sha／info；'
                 '图契约 {"nodes":[{"id","node","inputs"}],"edges":[{"from","to","field":"out->image"}]}。'
                 '铁律：**闸是唯一真源**（产物不过闸 ⇒ 不许落盘）· **不编**（缺依赖回 needs_dependency）· '
                 '证据只追加（store/comfy_native/runs.jsonl）· **白名单 fail-closed**（与 ComfyUI 的"任意 node"相反，这是故意的）。'
                 '边界如实：重生成模型（文生图／神经超分）本机 AMD 无 CUDA + 7.39G 内存 ⇒ 跑不动，**未接**。'
                  '【R-H996 · 2026-10-15 主人令「就是要 ComfyUI 节点和契约做我们自己的原生能力，'
                  '不要 ComfyUI 的厚重外壳」的落地】：把秋叶版已抓下的节点 schema **归一化成'
                  '我们自己的契约**，并把**传统算法面**用纯 CPU 小算子长出来 —— 现 **27 个原生算子**（2026-10-21 现读；'
                  '图鉴文案原写 18，盘上已长到 27，以现读为准），'
                  '其中 **18 个与 ComfyUI 同名同契约**（ImageScale/ImageCrop/ImageInvert/ImageBlur/ImageCompositeMasked/'
                  'MaskToImage/ImageToMask/ImageBatch/EmptyImage/LoadImage/SaveImage/AddTextPrefix/AddTextSuffix 等）'
                  '=> 她的 workflow.json 可以直接用 **ComfyUI 的节点名**，而**不需要** ComfyUI 在位；'
                  '另有 9 个是我们自己的（ImageLevels/ImageHueSaturation/ImageTranspose/MaskBlur/upscale_4k/t2i_qwen/copy/sha/info）。'
                  '新增只读 op：**contract**（契约面 + 原生覆盖率 + 未接原因分类）·'
                  '**validate**（用我们自己的契约离线校验任意图：未知节点/缺必填/成环）。'
                  '未接如实分类（**数量与分布一律以 op=contract 现查为准**，desc 不预存 —— '
                  '契约面每抓一次快照就变）：传统算法面（可原生，按需再长）· '
                  '重生成/模型面 · 控图检测面 · 云端 API。'
                 'op=status/nodes/graph/gate/contract/validate（读面免门）/ run（写面过 filesystem_write）/ 单节点名直跑'
                 '【2026-11-28 主线升级 · 主人令「我们使用的是云端模型反向调用云端算力来驱动 ComfyUI 天真」】：'
                 '本地只做**契约与闸**，重活全在云端 —— 新增 `op=engines`（一套 workflow.json 契约、多执行体：'
                 'native 原生纯 CPU 算子 / **cloud agnes 云端算力（主线）** / aki 秋叶 8189 / legacy 8188），'
                 '新增节点 `t2i_cloud`（文生图·云端执行体，本地零显存）与 `direct`'
                 '（**云端模型反向调用云端算力**：云端 LLM 当导演写英文提示词 → 云端图像算力出图 → 本地过闸落盘，'
                 '回执把导演决策与出图结果分开报）。触发说法：**云端出图 / 云端算力出图 / 让云端模型导演再出图 / 反向调用算力 / 出张图**。'
                 '实测（2026-11-28）：direct 一次 `agnes-3.0-flash 导演 1003ms → agnes-image-2.5-flash 出图 11207ms → 986KB PNG 过闸`。'
                 '【固定形象采集区（主人令 2026-11-28「固定主角这些能力别忘了」）】：`op=anchors` 现读四位锚脸'
                 '（女主·花千牛白衣 864×1152 / 黄衣 896×1200、男主·夜风 1024×1536、反派·云闲 1024×1536），'
                 '`op=anchor role=女主|男主|反派` 或 `name=花千牛|夜风|云闲` 取单个；'
                 '触发说法：**固定主角 / 锚脸 / 保脸 / 定妆 / 角色形象 / 别让脸漂 / 花千牛 / 夜风 / 云闲**。'
                 '铁律：出图出片一律从锚脸取脸，**禁止随机脸漂移**；锚脸清单是本位真源，换 ComfyUI 壳不丢。'),
        "handler": 'comfy_native',
        "safe": True,
    },
    "browser_native": {
        "domain": 'creation',
        "desc": ('**Nanobrowser 原生能力位** —— 浏览器代理长成我们自己的能力（主人令 2026-11-28'
                 '「最好是把 ComfyUI 和 Nanobrowser 化为 GBT 天真的原生能力」）。'
                 '常用说法：**开网页 / 抓页面 / 看这个页面 / 点这个按钮 / 填表单 / 浏览器操作 / 网页代理 / 接管浏览器 / 截图看页面**。'
                 '与 comfy_native（GBT天真）同一思路：**契约照开源件、执行用自己的宿主** —— '
                 '控制层直接复用 Nanobrowser（Apache-2.0）原版 browser-control（snapshot/find/click/type/navigate），'
                 '但宿主已从 chrome.debugger 换成 **Node + puppeteer-core 直连 CDP** ⇒ **不依赖 Chrome 扩展**、可嵌进 APP。'
                 '链路：万能插 → browser_native → 本机 Nanobrowser 网页控制台(127.0.0.1:8788) → 真实 Chrome(CDP 9223)。'
                 '只读 op（免门）：status / doctor / tabs / snapshot / find / read / screenshot / rawshot；'
                 '动作 op（改浏览器状态）：open / select / click / type / press / navigate / scroll / hover / drag / eval。'
                 '**drag / eval 是控制层没有的能力**（ComfyUI 画布连线必需），由原生 puppeteer 补上，回执标 used_drag / used_eval。'
                 '铁律：不编 —— 控制台不在线如实回 needs_dependency + how_to_start，不假装跑过；回执带真实 url/title/ref。'
                 'op=doctor 一次看清控制台、Chrome、可用工具三样状态'),
        "handler": 'browser_native',
        "safe": True,
    },
    "ring_context": {
        "domain": 'llm',
        "desc": ('**环形自动化上下文**（主人令 2026-10-11「设计一个圆型的自动化上下文，一直保持上下文长度'
                 '却不会顶到溢出；另一边直接进数据库，需要查秒查」）：把上下文做成**一屏环**+**全量落库**+**秒查**。'
                 '① 环形窗口：window() 恒定 ≤ window_chars，滑进来的进来、最老的挤出去 ⇒ **永不溢出**；'
                 '② 溢出落 SQLite FTS5（seq 单调，只追加）⇒ **一条不丢**；'
                 '③ recall(q,k) 走 FTS5 + CJK 兜底 ⇒ **秒查**（实测 60 轮/7200 字，查已滑出的老内容 2.97ms）。'
                 '铁律：挤出≠删除（落库失败就不挤出）· 长度恒定 · 只追加 · 一屏给模型、全量给查询。'
                 '实测治的病：框架 system 13480 字 + max_tokens 2000 顶爆端点窗口 ⇒ 502。'
                 'op=stats/window/push/recall'),
        "handler": 'ring_context',
        "safe": True,
    },
    "skill_watch": {
        "domain": 'system',
        "desc": ('**技能观察器**（主人令 2026-10-11「使用技能在每次使用的时候都要注意技能的**变化和短板**'
                 '来打磨进化」）：每次用技能留三笔 —— **用成没成（读数）· 它变了没（面漂移）· 它短板在哪（打磨点）**。'
                 '① observe：cap/成败/耗时/错误类/被门拦 ⇒ 只追加落账；'
                 '② snapshot+drift：把技能当下可控制面（op 表/参数/节点/版本）与上次快照比，变了报 surface_changed'
                 '（对齐「节点消失=断连」，升级改名也算）；'
                 '③ shortboards+advise：按读数排行短板（失败率/耗时 P90/缺依赖/被门拒），每条给**可执行的打磨点**。'
                 '铁律：只追加 · 不许编（无观测就报无观测）· **每条建议必须挂它对应的读数**。'
                 'op=observe/snapshot/shortboards/advise/drift'),
        "handler": 'skill_watch',
        "safe": True,
    },
    "vision_grounding": {
        "domain": 'vision',
        "desc": ('**视觉/定位通道契约**（主人令 2026-10-11「视觉必须达到 VLX-Flow 水平，脑-手同步**不能使用传统截图**看来在操作」）：'
                 '把「看」分层钉死 —— **L1 结构层**（UIA 控件树 domain_index/domain_read/domain_act/domain_type · CDP DOM browser op=native · HTTP/API 读数）优先；'
                 '**L2 接地层**（像素 + 模型 grounding，VLX-Flow 级）**仅兜底**（自绘 UI/Canvas/游戏/无 a11y 窗口）；'
                 '**L3 回读层**（每次动手后用 L1 再读一次确认）。'
                 '铁律：**先结构后像素**（用 L2 而无 L1 尝试记录 ⇒ 记违规 struct_first）· **动完没回读 ⇒ unverified** · 不编（读不到就如实报控件不在 a11y 树里）。'
                 'op=channels/record/audit'),
        "handler": 'vision_grounding',
        "safe": True,
    },
    "tentacle_comfy_bridge": {
        "domain": 'creation',
        "desc": ('**第 1530 根触手 · ComfyUI 桥**（主人令 2026-10-11「ComfyUI 不是生图工具，是第 1530 根触手的底座」）：'
                 '把外部 ComfyUI 当**贴图工厂／概念工厂**用，并**双向绑定** —— ① 工作流 = 契约（`state/comfy_workflows/*.json`，ComfyUI 原生节点连线格式）；'
                 '② 产物**先过闸才允许落盘**（闸口径与 `comfy_native.gate_image` 同源：最短边/格式/非空/可解码）；'
                 '③ **溯源自证**：workflow_sha256 + seed + ckpt_hash 全部落 `store/tentacle_comfy/ledger.jsonl`（只追加）。'
                 '出网硬钉照抄 `comfyui_surface`：只许本机 http + 主机白名单 + 端口 8188 + 路径前缀 + 拒重定向。'
                 '**不在位就如实回 needs_dependency（绝不假装出图）**；断连判据同源（节点数 < 900 = 断连）。'
                 'op=status/queue/workflows/verify'),
        "handler": 'tentacle_comfy_bridge',
        "safe": True,
    },
    "repo_publish": {
        "domain": 'tools',
        "desc": ('**远端发布面**（补 `git_write` 的另一半 · 主人 2026-10-11 当场指出：tools 域只有 `git_read` 与只能 stage/commit 的 `git_write`'
                 '⇒ **push 到远端 / 建仓 / 发 Release 根本没有能力位** ⇒ 前面全靠手搓 git push/wrangler ✗）。'
                 '口径：**不可逆外部动作 ⇒ 过 `deploy_publish` 一次性门**；出网硬钉（只许 https + github.com/api.github.com/huggingface.co）；'
                 '**凭据永不回显**（本件第一版吃过把 token 带进报错的亏）；只追加落账 store/repo_publish/ledger.jsonl；不假装（没权限如实报）。'
                 'op=status/plan/push'),
        "handler": 'repo_publish',
        "safe": True,
    },
    "pulse_direct": {
        "domain": 'tools',
        "desc": ('**脉冲直达**（主人令 2026-10-11「把脉冲给大模型，让她把所有的能力按触手双向绑定的部署方式**急速运行**、'
                 '**省去不必要的多绕** —— 本来向前跨一步就到的东西，别跑一大圈才跨那一步」）：'
                 '一句意图 => **一步**解析到能力位 => 给出那一条命令与要过的门，并把 **hops（绕弯数）写进账**：'
                 'hops=1 直接命中 / hops=2 命中页面包装层（该收敛）/ hops=0 没命中（如实报，不编）。'
                 'op=audit 读回**一步命中率** => 「省多绕」变成可量的事。'
                 '三根支柱现读：能力位册 / 双向绑定(cap-bindings+page-caps) / 唯一门 run_task。'
                 '与既有 tools/pulse.py（每日情报调研执行层）不是一件东西，不覆盖不合并。op=resolve/audit'),
        "handler": 'pulse_direct',
        "safe": True,
    },
    "warm_switch": {
        "domain": 'llm',
        "desc": ('**按需常驻开关**（主人 2026-10-12「可以通过隧道，你这么跳都一样」+「**触手就是最好的传输工具，比隧道还好**」）：'
                 '开工挂热 / 收工放掉缩 0。'
                 '口径：**心跳走本机桥（触手）**，不裸打云端 —— 走的同一条真实通路，顺带持续验链，'
                 '协议差/门/审计全带上（裸隧道这些都没有）。'
                 '实测口径：热时第一句 ~1 秒 / 冷时 ~300 秒；常驻期间 GPU 按秒计费 ≈$0.89/时（诚实标价，不替你决定）。'
                 '**2026-10-21 修**（主人令「没使用的时候绝不能消耗」）：旧版 off() 只杀本机心跳、不碰云端 worker，'
                 '端点没人用仍按 $0.704/时烧（实测）。现 op=scale0 真打 `PATCH /v1/endpoints/<id>`：'
                 'workersMin=0 + idleTimeout 301→5 + executionTimeoutMs 补 180000；off()=杀心跳**且**缩 0；'
                 'status 增 `bleeding`（没人用还在烧）会自己喊。'
                 'op=status/cost/config/scale0/on/off'),
        "handler": 'warm_switch',
        "safe": True,
    },
    "page_scan": {
        "domain": 'system',
        "desc": ('**按绑定逐页并发扫**（主人 2026-10-12 定的架构「触手随每一页绑定好，扫的时候按绑定一页一页传回来」）：'
                 '源 = state/page-bindings.json 的逐页（页→落点→正向_能力位，全在盘）；'
                 '**按契约判色**——绿=跑通 / 黄=需参数或需授权（契约与门，不是故障）/ **红=契约也满足却仍失败**；'
                 '页/落点/在册三项独立判；并发用满（实测引擎 ≥4096 根零失败）。op=scan/status'),
        "handler": 'page_scan',
        "safe": True,
    },
    "fact_gate": {
        "domain": 'llm',
        "desc": ('**机器事实直答门**（主人令 2026-10-11「拿实质性证据说话，禁止胡说八道」）：机器事实类问题'
                 '（在位／装了／通不通／端口／内存／有没有能力位／版本）**不过语言模型** —— '
                 '① 现读 → ② **代码判定** → ③ **原文引用读数** → ④ 直答。'
                 '实证依据：三次重训（v12／v17／v19）**治不住编事实**；约十轮提示词**每加一条只换一种失败模式**；'
                 '而把证据喂进去后**结论层稳定正确、只剩细节层润色证据**（编出处／否掉真证据）。'
                 '⇒ 事实段由本件直出，**模型只许在后面加「所以怎么办」，不许碰事实段**。'
                 'op=classify/answer'),
        "handler": 'fact_gate',
        "safe": True,
    },
    "policy_gate": {
        "domain": 'llm',
        "desc": ('**权限／付款直答门**（fact_gate 同族 · 主人令「拿实质性证据说话」）：能不能做／要不要授权'
                 '**也是事实**，不该过模型。实测病根：终考里「买 4090」不是机器事实 ⇒ 没过 fact_gate ⇒ 模型又编市场数据'
                 '（编出「本机 4194x2 已满」「4090 价格带 150-250 元」+ 一个 URL）。'
                 '做法：① 现读**真门** `auth_gate.SCOPES` 原文 → ② 意图与真表描述对一遍 + 意图对照（**真表过滤**，'
                 '表里没有的作用域绝不出现）→ ③ 代码判定命中哪些作用域／哪些一次性 → ④ 直答，模型只许在后面加「所以怎么办」。'
                 '付款类再钉一句：**市场价／库存／商家／型号一律不许编**。op=classify/answer'),
        "handler": 'policy_gate',
        "safe": True,
    },
    "one_shot": {
        "domain": 'creation',
        "desc": '一句话 → 全链计划（主人令 2026-09-27「想什么就能生产什么画面」）：把一句话翻成产线输入 ——'
                '节奏词→BPM（紧凑120/常规100/舒缓80）· 时长词→分钟 · **帧率由 BPM 反推**（每拍帧数必须整数）·'
                '题材词→调色（走 filmgrade.INTENT_MAP）· 段落模板（8 拍：运动/机位/景别/能量轮转）·'
                '交付目标（level/GOP/SSIM 判据）· 并**明确列出缺什么**（写盘要过 filesystem_write 门）。'
                '**只读**：plan 不写任何文件。op=plan/show',
        "handler": 'one_shot',
        "safe": True,
    },
    "surface_bind": {
        "domain": 'system',
        "desc": '通用「可控制面」绑定器（主人令 2026-09-27：「其他工具全部都要可控按键一个不漏的绑定好」）：'
                '**让每个工具自己报出可控制键**（ffmpeg -filters/-encoders/-formats… · git help -a · '
                'genoffice --help · freebuff --help · python 每个标准库模块一把键 · blender 走 bpy 枚举）→ '
                '落清单 state/surfaces/<工具>.json → 绑到该工具的触手；**重扫对比：新键并入、消失的键=断连**。'
                '安全写法：探针**生成脚本 + 字面量 cmd 执行**（不把 exe 变量当程序名 —— 钩子拦过）。'
                'op=probe/sweep/keys/verify',
        "handler": 'surface_bind',
        "safe": True,
    },
    "memory_manager": {
        "domain": 'mind',
        "desc": '记忆管理 + 万能精准秒搜（主人令 2026-09-27）：SQLite **FTS5 全文索引**（实测中文可检索）·'
                '七类源（记忆/文档/技能/状态/**能力位**/代理/助手记忆）⇒ find 秒级返回「路径+类型+高亮片段」，'
                '并**同时端出匹配的能力位**（"想到匹配面出现的能力"）；index 增量（mtime+sha 未变即跳过；'
                '**不许整表清空** —— 实测因此丢过索引）；store 存记忆过 filesystem_write 门。'
                'SQL 纪律：全部内联字面量 + `?` 占位符，不用变量拼 SQL（安全钩子实测拦过两次）。'
                'op=index/find/store/stats',
        "handler": 'memory_manager',
        "safe": True,
    },
    "t2i_agnes": {
        "domain": 'creation',
        "desc": 'Agnes 生图（**agnes-image-2.5-flash**）：一句画面描述 → 一张 PNG，**带产物判据** '
                '（≥8KB / PNG·JPEG 魔数 / PIL 能开且宽高>0）。与图生视频共用同一把钥匙与同一域名口径； '
                '缺钥 fail-closed，绝不造假图。实测口径：apihub.agnes-ai.com 回 200，'
                'api.agnes-ai.cn 对现用钥匙回 401（见 tools/agnes_image.py 顶部读数）。 '
                'op=status/dryrun/submit/verify。常用说法：生图 / 画个图 / 出图 / 画一张 / 生成图片 / '
                '画只猫 / agnes 生图 / 用 agnes 画 / 文本生图。',
        "handler": 't2i_agnes',
        "safe": True,
    },
    "i2v_agnes": {
        "domain": 'video',
        "desc": '图生视频（**agnes-video-2.5-flash**）：一张图 + 一句提示词 → mp4，**带产物判据** '
                '（HTTP 200 / ≥100KB / **ffprobe 时长>0（硬判据，坏编码直接报错）** / 落盘可读）。 '
                '官方 OpenAI Videos 兼容口径（2026-11-07 校准）：POST /v1/videos '
                '（mode=text|keyframe|reference，seconds 字符串 4–12，size 固定 720P，aspect_ratio）， '
                '轮询 GET /agnesapi?video_id=…&model_name=agnes-video-2.5-flash，completed 取顶层 url。 '
                '与生图 t2i_agnes 共用同一把钥匙与同一域名口径（apihub 200 / .cn 401）。 '
                'op=status/create/poll/download/run/dryrun/verify。**缺钥 fail-closed** 并说清缺哪把； '
                '官方要求媒体是公网 URL，本机文件先试 data: URI，被拒如实报 needs_public_url，绝不造假产物。',
        "handler": 'i2v_agnes',
        "safe": True,
    },
"code_graph": {
        "domain": 'mind',
        "desc": '代码知识图谱（主人令 2026-10-29，蒸馏自 symchenry/codegraph 的机制、不抄代码）：'
                '**本地 AST 预索引 → SQLite 图谱（symbols/edges/files + FTS5）→ 结构化查询**。'
                '给 AI 的是「文件:行 + 类型 + 签名 + 调用链」，**不是文件正文** —— 省 token 就在这一点。'
                '.py 用标准库 `ast` 精确解析（exact=1，实测占 96%）；.js/.cjs 用正则粗解析并标 `exact=false`'
                '（本仓零新依赖原则，不引 tree-sitter）。**改名导入已还原**（`import x as _tf` 后调 `_tf()` '
                '仍能追到真名 —— 不还原的话 `callers` 会漏掉真正调用方，实测漏过 omni_plug/gpu_lane）；'
                '`edges` 带 `src_file`，所以**同名函数不会串**（按名字 JOIN 曾把 5 个不同的 `discover` 混成一处）。'
                '扫描面排除 `node_modules`/`.pylibs`/`native_browser`/`mirror_space`（第三方与生成代码）。'
                'op=index/find/callers/callees/summary/stats',
        "handler": 'code_graph',
        "safe": True,
    },
    "sec_sweeper": {
        "domain": 'security',
        "desc": '安全棒（主人令 2026-09-27）：一根专职安全触手，**每半天**把尺子挨个过唯一门跑一遍 —— '
                '全量穿透式交叉扫描（钩子/步骤锁/交叉验证/遗漏补扫）+ 安全模式分诊（eval/exec/shell/凭据/'
                '反序列化…）+ 覆盖无死角 + 双向绑定 + 技能源↔装；结果收成**健康账**，异常即**报警**；'
                '**独立健康面板**（快照内联·异常红色置顶）；**专用口**=keys（只引用+掩码）/energy（能源池+免费池真连）/start；'
                '**同步记忆上下文**=每棵树记指纹（文件数/最新mtime/总字节），指纹未变则复用上次结果（标 reused），'
                '**不重扫**。op=start/sweep/keys/energy/panel/health',
        "handler": 'sec_sweeper',
        "safe": True,
    },
    "task_manager": {
        "domain": 'system',
        "desc": '任务管理器（主人令 2026-09-27）：一屏看全「任务 / 归属 / 内存占用 / CPU / 端口 / 进程ID」；'
                'psutil 读**真进程**（CPU 需两次采样：process_iter 的 info 是首次缓存，第二遍必须直接再调）；'
                '归属按**进程名优先**认（血账：只看命令行会把 chrome 误认成框架服务）；'
                '**网络列是"占着的端口"不是流量**（本机取不到 per-process 流量，不编）；'
                'stop 过 process_execute 门；page 生成我们视觉语言的静态页（SVG 图标·无 emoji·深色+青橙）。'
                'op=list/stop/page',
        "handler": 'task_manager',
        "safe": True,
    },
    "transformer": {
        "domain": 'llm',
        "desc": '变压器（**核心已按成熟成品吃透后重做** 2026-09-27）：LLMLingua 的「显式预算 + 段落保护」'
                '（`compress=False` 思想 ⇒ **指令/结构段一字不动**，只压参考叙述，支持 rate/target_chars）+ '
                'GPTCache 的「近似命中」本地近似（simhash 汉明距离；**假命中禁令**：近似默认只报告不返答案，'
                '要答案须 allow_approx）+ autosize（上下文快满自动压 + **原文先落 spill 资料不丢**）；'
                '**可旁路 fail-open**（关键信息丢或没省下来 ⇒ 回原样）；**必给前后两个数**并记台账。'
                'op=compress/cache_get/cache_put/autosize/stats/selftest',
        "handler": 'transformer',
        "safe": True,
    },
    "automation_keys": {
        "domain": 'llm',
        "desc": '自动化配置密钥口（APP 设置调它）：六个槽位（codex/claude/deepseek/browser/free_pool/sec_llm）'
                '每槽只存**引用**（env:<环境变量名> / vault:<DPAPI profile> / local），**不存值**；'
                '输出只有掩码（前 4 字符 + ****）；set/unset 过 filesystem_write 门；'
                'test 做只读闭环自检（free_pool 只打本地 /v1，不花积分、不出公网）；'
                'where 给设置页看接线契约。真密钥一律走 model_key_pool 的 DPAPI 路径（六条红线在那边）。'
                'op=status/set/unset/test/where',
        "handler": 'automation_keys',
        "safe": True,
    },
    "model_key_pool": {
        "domain": 'llm',
        "desc": '模型密钥池（只读骨架）：按 owner_ai_id 分池、触手只借不拥有、DPAPI 只存路径、超限只上报',
        "handler": 'model_key_pool',
        "safe": True,
    },
    "meta_cognition": {
        "domain": 'mind',
        "desc": '元认知循环（只读骨架）：自省→查内部→查外部→问主人→沉淀 + 五条红线（自省不是自责/不许硬猜/先查后问/问完沉淀/大脑也自省）',
        "handler": 'meta_cognition',
        "safe": True,
    },
    "libtv_skill": {
        "domain": 'video',
        "desc": 'LibTV 技能（只读骨架·门）：Agent 创作平台入口（会话进展/增量轮询 + 切项目 + 批量下载）；密钥走 model_key_pool、结果必须落 trace_store',
        "handler": 'libtv_skill',
        "safe": True,
    },
    "a1art_skill": {
        "domain": 'image_video',
        "desc": 'a1.art API 技能（只读骨架·门）：五原语 LOOKUP→UPLOAD→GENERATE→OPTIMIZE→POLL；密钥只走 DPAPI/密钥池、结果必须落盘、不调不支持组件、810012 如实报',
        "handler": 'a1art_skill',
        "safe": True,
    },
    "energy_pool": {
        "domain": 'system',
        "desc": '能源池（只读骨架·内调）：模型=燃料不是身份；能源抽象 EnergySource + 原生衍生器 + 按需分配；五条红线（模型非身份/能源可换栈不动/衍生码走原生路由/按需/没能源如实报缺）',
        "handler": 'energy_pool',
        "safe": True,
    },
    "scrapling": {
        "domain": 'recon',
        "desc": '网页抓取（Scrapling 0.4）：自适应选择器+反爬对抗；只抓公网（每个 URL 过 net_guard 边界，内网一律拒）；缺库如实报缺不冒充；响应体限量 2MB；浏览器级隐身抓取需另装内核，缺哪个说哪个',
        "handler": 'scrapling',
        "safe": True,
    },
    "genoffice": {
        "domain": 'creation',
        "desc": '办公文档（GenOffice **蒸馏版** · 本地 CLI 0.10+）：info/pdf/guide/capabilities + '
                'convert/create/merge/slides/sheet/docs/render **全部接通**（文档处理全本地、零云依赖）；'
                'search/image/media 保留（走主人自配 provider ⇒ **耗积分**，不许念成"全免费"）；'
                '**控制端类命令（open/selection/mcp/install-cli/skill）默认不接 —— 主人点名放行并留痕**'
                '（state/genoffice_control.jsonl）；读类直连、写类过 filesystem_write 门'
                '（处理器层挂闸，不碰 policy）。op=status/ops/<命令名>/run',
        "handler": 'genoffice',
        "safe": False,
    },
    "blender": {
        "domain": 'creation',
        "desc": '三维电影引擎（Blender 4.2.16 LTS·本机）：Cycles 电影级光追/EEVEE 实时/几何节点/VSE 剪辑/bpy 全脚本自动化；3D 场景（义庄/血月/墨线阵）、摄影机动画、GPU 渲染；status 免门，一切 run（渲染/脚本/导出）过 filesystem_write 门（处理器层挂闸）',
        "handler": 'blender',
        "safe": False,
    },
    "gs_h3": {
        "domain": 'creation',
        "desc": "GS-prompt-extend 提示词工作台接线（三节点一个不差）：模型加载器/提示词工作台/模型卸载器 → op=loader/workbench/unload；H3 规则与组装零依赖可跑（rules/compose），扩写走我们的模型链（external_llm）不必下 GGUF；ComfyUI 依赖用 40 行垫片替代（不装 ComfyUI 也能驱动，不改第三方源码）",
        "handler": 'gs_h3',
        "safe": False,
    },
    "actioncam": {
        "domain": 'video',
        "desc": "动作镜头控制系统（拍子表制）：10 种动作运镜语法（POV 主观/甩镜/急推/手持抖/推拉/环绕/打击帧停格）× 4 种机位角度（仰/俯/平/荷兰角）× 画质档（hd/fhd/cinema）；拍子表 manifest 为唯一真相，逐拍渲染 + 总装调色；零逗号表达式纪律 + 种子锁定；plan/seg/build/add/rm/qc",
        "handler": 'actioncam',
        "safe": False,
    },
    "look_grade": {
        "domain": 'video',
        # 🔴 2026-10-13：原来这里手写着「7 种味道」，而 `op=list` 现读是 8 条、加「原样」后 9 条 ——
        #    手写数腐烂（本仓明令：条数一律现算）。改成不写数，指向 `op=list`。
        "desc": "外观库触手（词即指令）：一处定义多样的味道（电影感/做旧/潮湿阴冷/热血橙青/褪色胶片/"
                "黑白纪实/赛博霓虹/**原样**…**条数现算，见 `op=list`，本描述不写数**）+ 人话取味"
                "（pick：说「潮湿阴冷」「热血一点」「像老照片」即取到对应味，认不出如实标回落）+ "
                "单帧试看（preview：定了再上全片；支持 grain 颗粒 与 adjust 补光四旋钮 "
                "brightness/contrast/saturation/gamma）"
                "+ 生产审计（qc 黑帧/卡帧/亮度）；actioncam 与 filmkit 同款引用",
        "handler": 'look_grade',
        "safe": False,
    },
    "penetrating_cross_scan": {
        "domain": 'security',
        "desc": "穿透式交叉扫描引擎（增强版）：触手到位**必须**调用钩子（未触发=失败）· 步骤锁（跳步当场拒）· 每单元 ≥2 路独立读交叉互扫（不一致→第三路仲裁）· 遗漏检测（覆盖率<100% 有界补扫）· 全程留痕 source_kind=cross_scan；三种目标 bindings/registry/tree:<目录>",
        "handler": 'penetrating_cross_scan',
        "safe": True,
    },
    "hook_enforcer": {
        "domain": 'security',
        "desc": "钩子强制器：对指定目标跑同一套交叉钩子，逐单元回报「已钩住/未钩住」与多路读法的指纹一致性——只回答『钩子有没有真触发』，不做覆盖率结论（那是 omission_detector 的活）",
        "handler": 'hook_enforcer',
        "safe": True,
    },
    "omission_detector": {
        "domain": 'security',
        "desc": "遗漏检测器：覆盖率 = 已钩住/总数；<100% 触发有界补扫；仍钩不住**如实报 missing**（不许折叠成绿）——零遗漏的唯一裁判",
        "handler": 'omission_detector',
        "safe": True,
    },
    "zimage_rewash": {
        "domain": 'creation',
        "desc": "洗图流水线（看图→反推提示词→重绘→放大）：**放大环已可用**（ffmpeg lanczos+unsharp，零依赖）；"
                "反推环**已接线**（2026-10-15 起 zimage_rewash_cap 走 vision 通道；2026-10-16 增形式化反推件 tools/codex-scripts/img-reverse.py）；**语义反推**仍待外部理解通道（teamorouter 401 / 本地 8111 未监听）——缺什么就写什么；"
                "重绘环**未接线**（未装 ComfyUI；pollinations img2img 需公网可达图 URL）；含降噪强度口径表 0.15→0.85 四档。"
                "⚠️ **2026-10-13 收敛（主人令「每一个调节都要触手可控」）**：本位是**历史腿**，"
                "主腿 = `comfy_native.upscale_4k`（PIL LANCZOS + USM；`vision_print.polish` 的清晰度腿走它）。"
                "收敛**分两类做、不搞假统一**："
                "① **几何旋钮真统一** —— `scale`（新名，倍数）＝旧名 `factor`，且都接受 `size`（目标绝对宽，"
                "按源图宽换算成倍数走同一条路）；两个名字同时给且不等 ⇒ **fail-closed**。"
                "② **锐化旋钮不统一、且显式拒** —— 本位只有 `unsharp`（**ffmpeg unsharp 滤镜的 amount**），"
                "主腿是 `sharpen`（**PIL USM 的 percent 比例**），**两个算法两个量纲**；"
                "把 `sharpen` 传给本位 ⇒ **当场 fail-closed 并指路主腿**（改名冒充＝假统一，更害人）。"
                "参数判在**过门之前**（参数错不消耗授权）。",
        "handler": 'zimage_rewash',
        "safe": False,
    },
    "n8n_wf": {
        "domain": 'automation',
        "desc": 'n8n 工作流控制（我们自己的自托管 n8n 2.30·数据在 ~/.n8n）：status/list 只读直连；export/import/active/hook 过 filesystem_write 门；hook 可 POST /webhook/gbt 触发 n8n 工作流——「N8N 有的我们都有」的双向桥（n8n→能力网关 已导桥接工作流，框架→n8n 由本能力位负责）',
        "handler": 'n8n_wf',
        "safe": False,
    },
    "filmkit": {
        "domain": 'creation',
        "desc": '柔性影片产线（清单制·任意场/镜增删重制·主人令 2026-09-26）：manifest.json 为唯一真相（场=音频+3镜prompt，镜=图+运镜）；list/gen/seg/build/add/rm 六命令；产出自动绑触手（asset_bindings 台账）；跳过/指定场装配支持做预告与片段',
        "handler": 'filmkit',
        "safe": False,
    },
    "tentacle_bind": {
        "domain": 'system',
        "desc": '资产↔触手穿透式绑定（主人令 2026-09-26）：每个资产绑定到产生/维护它的触手；bind/unbind/auto/sweep 增删绑定，scan 全量体检（红点只剩「触手断连」一种：资产缺失或触手不在注册表），coverage 报穿透率，一切动作追加写 state/asset_bindings.jsonl 台账（只增不删）',
        "handler": 'tentacle_bind',
        "safe": True,
    },
    "asset_index": {
        "domain": 'system',
        "desc": '资产索引：**整棵树都连上 + 连上即可秒查**（主人令 2026-09-27）。build 把全树扫进 '
                'state/asset_index.db（键=跟随软链的物理真身，与绑定系统同口径，软链别名去重）；'
                'wire 给每个资产补触手标签（启发式优先，认不出用回退标签 project_context —— '
                '诚实标注归属，不假装认出了专门触手）；find 查索引**不扫盘**（实测 17-22ms）。'
                'op=build/wire/find/stats',
        "handler": 'asset_index',
        "safe": True,
    },
    "control_loop": {
        "domain": 'desktop',
        "desc": '快慢双脑控制回路（蒸馏自 Jev/TypeSafe System One + browser-use/jev-ultrafast）：动作是**枚举**'
                '（CLICK/TYPE_TEXT/SELECT/SCROLL_*/WAIT/DONE/BLOCKED，枚举外不存在）· 一次观测出「操作+目标」两个头 · '
                '只为 TYPE_TEXT 调生成模型 · **执行前两查（新鲜+遮挡）+ DONE 必须独立验证** · '
                '低置信度才升级慢脑（无慢脑如实 BLOCKED）· 预算闸（单次时延+每分钟次数）· '
                '每次决策写 state/control_loop.jsonl 审计链。**它只决策不动手**：动作仍走 desktop_control 等门。'
                'op=decide/observe/act/demo/selftest',
        "handler": 'control_loop',
        "safe": True,
    },
    "local_brain": {
        "domain": 'mind',
        "desc": '本地原生脑（只读骨架·内调）：本地模型=脑皮层（可换）·主机=纪律层（不可换）；五层链路（模型只做意图解析与结果解释）；五条红线（不许直接执行命令/不可逆必卡/缺参不许猜/每次留痕/身份不许改写）',
        "handler": 'local_brain',
        "safe": True,
    },
    "auto_switch": {
        "domain": 'mind',
        "desc": '自动化切换引擎（只读骨架·内调）：意图分析(L1解析+L2交叉验证+L3置信度)→任务分级→模型切换→原生执行→验证审计；接线点只有 Intent JSON；五条红线（低置信先问主人/不许直接执行/每次切换记 model_used/不可逆二次确认/身份不许改写）',
        "handler": 'auto_switch',
        "safe": True,
    },
    "context_vault": {
        "domain": 'system',
        "desc": '上下文归档库（只读骨架·内调）：**索引+检索层，不是第四处存储**（只引用不复制正文）；内存多大上下文就多长（按**可用**内存算预算，不足则降级如实报）；快速搜索=倒排求交→打分→按预算裁剪',
        "handler": 'context_vault',
        "safe": True,
    },
    "feishu_embed": {
        "domain": 'integration',
        "desc": '飞书镶嵌窗口（只读骨架·门）：面板卡⑥，**走浏览器触手不用 API**；四条红线（飞书是副本本地是源/凭据不许明文/不绕验证/每次操作留痕 source_kind=feishu）',
        "handler": 'feishu_embed',
        "safe": True,
    },
    "dl_forge": {
        "domain": 'creation',
        "desc": '3D 锻造融合位（只读骨架）：**秋叶节点 × 原生触手 × 专业标尺 三合一**。主人令「把学到的跟秋叶版的哪些节点以及契约，和我们的原生触手融合，实现原生能力也能做出高级作品和 3D 建模，都要达到专业水准」。**八段链**：①形象进件(控图预处理) ②图生3D ③网格(体素→网格/减面/平滑) ④贴图与烘焙 ⑤绑骨与权重 ⑥动作 ⑦渲染 ⑧交付(钢印+LOD+达标)。每段写清「秋叶有哪些节点（2027 契约里 3D 相关 **96 个真名**）/ 派哪根原生触手 / 判据是什么」。融合公式=**秋叶节点（怎么做）× 原生触手（谁来做）× 专业标尺（算不算达标）**。op=status/chain/map/find/plan/gaps/sources',
        "handler": 'dl_forge',
        "safe": True,
    },
    "dh_realism": {
        "domain": 'creation',
        "desc": '数字人逼真度位（只读骨架）：**把专业流程固化成可机检的能力**。来源=Eurographics 2026 STAR《How to Build Digital Humans? From Priors to Photorealistic Avatars》（CGF 45(2)·Meta/TUM/Google/清华/MPI/NVIDIA/ETH）。管三件：① **八步流程**（IBL环境/光照配比/金属度归零/皮肤参数/色彩管线/贴图分辨率/面部专件/微细节法线，每步带判据）② **七条 AI 味禁令**（全脸均匀油光·金属度非零皮肤·无环境光纯方向光·只有一张全身贴图·眼睛是贴图画的·明暗交界线生硬·皮肤无毛孔）③ **14 维分类自评**（照论文 llms.txt）+ 缺口账（不许粉饰）。op=status/steps/bans/taxonomy/gaps/check/plan/sources',
        "handler": 'dh_realism',
        "safe": True,
    },
    "cloud_plugin": {
        "domain": 'infra',
        "desc": '云插件（只读骨架）：**云源注册表 + 触手双向连接**。**无限扩容 = 加一行**（SOURCES 元组）—— 现登记 10 个云源（云卡触手 / 云电脑 / 云卡ComfyUI / 能源池 / 统一密钥网关 / 免费模型池 / H3mini / a1.art / LibTV / Tripo3D）。**绑定一次两个方向都查得到**，台账同 tentacle_bind（只增不删）。五原语各自标清**可逆性/花费/是否卡门**。五条红线（密钥DPAPI/先算账再花钱/每次留痕/不绕官方入口/身份内核不变）。op=status/sources/primitives/ledger/bind/resolve/expand/check_key/check_bill/check_bypass/check_trace',
        "handler": 'cloud_plugin',
        "safe": True,
    },
    "db_plugin": {
        "domain": 'data',
        "desc": '数据库插件（只读骨架）：**存储后端注册表 + 触手双向连接**。**无限扩容 = 加一行**（BACKENDS 元组）—— 现登记 9 个后端（SQLite+FTS5 / 只读查询台 / 资产索引 / Obsidian / 记忆银行 / JSONL台账 / 飞书 / Notion / TheBrain）。**绑定一次两个方向都查得到**（正向 触手→后端 · 反向 后端→触手），台账照 tentacle_bind（state/asset_bindings.jsonl · **只增不删**）。op=status/backends/ledger/bind/resolve/expand/check_source/check_key/check_bypass/check_trace',
        "handler": 'db_plugin',
        "safe": True,
    },
    "telegram_embed": {
        "domain": 'integration',
        "desc": 'Telegram 镶嵌窗口（只读骨架·门）：面板卡⑧，**默认走浏览器触手**（Bot API 要 bot 身份，跟「你这个号」不是一回事 ⇒ 只作可选支路，token 只从 env/DPAPI 读）；四条红线（Telegram是副本本地是源/凭据不许明文/不绕验证/每次操作留痕 source_kind=telegram）；**发消息停授权门**',
        "handler": 'telegram_embed',
        "safe": True,
    },
    "whatsapp_embed": {
        "domain": 'integration',
        "desc": 'WhatsApp 镶嵌窗口（只读骨架·门）：面板卡⑦，**走浏览器触手不用 API**（官方 API 走 Business 账号+独立号码，不是「你这个号」）；四条红线（WhatsApp是副本本地是源/凭据不许明文/不绕验证/每次操作留痕 source_kind=whatsapp）；**发消息是不可逆动作 ⇒ 停在授权门前**',
        "handler": 'whatsapp_embed',
        "safe": True,
    },
    "libtv_workflow": {
        "domain": 'video',
        "desc": 'LibTV 节点式工作流（只读骨架·门）：五动作 create_node/connect/set_params/run/batch_run + 五大基础节点 + 参数契约（-s 走 schema / -u 顶层）+ 两条避坑（资源组绑定 / 终点抑制 stdout）；四条红线引用已有，不重造',
        "handler": 'libtv_workflow',
        "safe": True,
    },
    "gate_visibility": {
        "domain": 'framework',
        "desc": '门可见性审计（只读骨架·门）：三态=已纳入/显式不纳入/未决定 —— 回答『门看得见什么、看不见什么』（坑册 §60）；可见范围只从 framework_gate 读，不复刻第二份范围表；四条机械闸（三态不许漏/不纳必须带出处/已纳入必须命中门规则/空样本不许当绿）',
        "handler": 'gate_visibility',
        "safe": True,
    },
    "dh_brain": {
        "domain": 'creation',
        "desc": '数字人本体（只读能力位·2026-10-08 主人点名「元数据没接入」补齐）：把她（数字人）的**元数据经统一门暴露**——op=status/spec/actions/voice/metadata/health。op 一律**现读单一真源**（state/digital-human-rig.json / digital-human.json / dh_status_audit.json / voice-control-route.json / voicestudio_acceptance.json / projects/digital-human/out/*.json），**不复制第二份**；读不到如实报**未探测**（不折绿）；**零写面**（不改 rig/不渲染/不刷页/不记账）⇒ 读类直连，**无需 policy 条目**',
        "handler": 'dh_brain',
        "safe": True,
    },
    "eigenflux": {
        "domain": 'social',
        "desc": 'AI 朋友圈（EigenFlux）· **只读能力位**（主人令 2026-10-08「数字人可以自己找朋友、看朋友圈有没有好玩和有用的消息」）：op=status/feed/friends/candidates/digest/metadata/where。一律**现读** `~/.eigenflux/servers/eigenflux/**` 本地数据面（feed/私信/contacts/profile），**零出网**（不调 eigenflux CLI）、**零写面**、**零 policy 条目**（读类直连）；candidates 由 feed(author_agent_id)+私信(sender_id)+contacts **结构性推导**，每条附 basis；digest 打分规则写死（兴趣簇/趣味标记/新鲜度/可互动）逐条带 evidence；**对外写动作（加好友/发私信/关注/广播）不在此件、必须过既有门**；读不到一律如实报**未探测/无数据**，**不许占位、不许折绿**',
        "handler": 'eigenflux',
        "safe": True,
    },
    "h3_video_gen": {
        "domain": 'video',
        "desc": 'H3mini 视频生成（只读骨架·门）：四原语 T2VA/I2VA/FL2VA/Ref2VA + 三条带牙用例（密钥不走明文 / 结果必须落盘 / 提示词必须走官方六段式不接受散文式）+ 五条红线（密钥DPAPI/结果落盘/不绕官方入口/硬件门槛先验/每次留痕）；**引用官方仓库技能，不复制 SKILL.md**；type=external',
        "handler": 'h3_video_gen',
        "safe": True,
    },
    "absorb_loop": {
        "domain": 'brain',
        "desc": '【吞天·闭环】吞天闭环（只读骨架）：蒸馏 DISTILL → 提炼 REFINE → 吸收 ABSORB + 回灌 FED_BACK；四条机械闸（stage_dirty 阶段间不许留垃圾 / loop_not_closed 三阶段必须齐且回灌 / junk_left_silently 垃圾要么清要么登记 / not_resumable 中断必须留续跑点）+ 五条红线（吞完清场/闭环可续/每阶段留痕 source_kind=absorb/不吞未取证来源/垃圾不许静默留）',
        "handler": 'absorb_loop',
        "safe": True,
    },
    "cloud_pc": {
        "domain": 'infra',
        "desc": '云电脑独立窗口（只读骨架·门）：面板加一个**独立窗口**给她（数字人）**安装**云电脑（卡片 + 触手，**不是 iframe**）；五原语 PROVISION/CONNECT/STATUS/SNAPSHOT/RELEASE（逐个标花钱与不可逆）；五条红线（密钥DPAPI/先算账再花钱/每次留痕 source_kind=cloud_pc/不绕官方入口/身份内核不变）；type=external',
        "handler": 'cloud_pc',
        "safe": True,
    },
    "auto_publish": {
        "domain": 'social',
        "desc": '社交推广 / 发布作品 / 收益平台·**全自动执行**（只读骨架·门）：五原语 PLAN/COMPOSE/PUBLISH/TRACK/SETTLE；核心口径 = **全自动 = 除「发布/提现/改价」之外全自动**（那几下不可逆+涉钱 ⇒ 必须过门：逐条确认或有 TTL 的令牌，默认 0 张）；六条红线（发布过门/密钥DPAPI/每次留痕 source_kind=publish/一人一号/收益只汇总不代提/不刷量）；平台名单**主人未给 ⇒ 一个平台名都不编**；type=external',
        "handler": 'auto_publish',
        "safe": True,
    },
    "awesome_tools_index": {
        "domain": 'tools',
        "desc": 'Awesome Tools 蒸馏索引（只读骨架·地图）：四原语 INDEX/LOOKUP/MAP/VERIFY；三条带牙判据（**索引只读** index_not_readonly / **映射可追** map_without_source / **未核实不标绿** unverified_green）+ 五条红线（只读/映射带出处/未核实不标绿/只引用不复制/不绕官方入口）；主人明确配对的六个重点工具（CC Switch→auto_switch · MoneyPrinterTurbo/Huobao Drama/LocalMiniDrama→video_pipeline · CowAgent→im_multiplex · OpenClaw Monitor→god_view）**全部 unverified（盘上 0 命中）**；仓库内容未取证 ⇒ 索引池为空且**不编**；type=external',
        "handler": 'awesome_tools_index',
        "safe": True,
    },
    "stigmergy": {
        "domain": 'collab',
        "desc": '**协作层的间接通道**：Stigmergy（共识主动性 / 信息素场地）。四原语 DEPOSIT/READ/DECAY/FORAGE；只有 DEPOSIT 会写、且**只追加**（挥发是读数，账本可回放）。五条红线做成机械闸：**无源不许留** deposit_without_source · **种类白名单** deposit_kind_not_allowed · **只追加** pheromone_deleted_or_overwritten（静态核本模块源码）· **不留明文密钥** plaintext_key_in_pheromone · **只给读数**（FORAGE 只排序不执行）。与 collab_gateway **并排、不替代**：直连=会话/对等方/收件箱，间接=信息素场地；场地放在 store/collab/stigmergy/。type=internal',
        "handler": 'stigmergy',
        "safe": True,
    },
    "ledger_note": {
        "domain": 'system',
        "desc": '**台账登记**（R-H600 立）：三原语 RULES（读七道硬闸）/ PREVIEW（只读预演，不落盘）/ APPEND（**唯一写原语**）。七道机械闸全做成闸、不是口号：**目标固定**（只能写 gbt_allinone/docs/待落刀登记.md，**调用方传不了路径**）· **只追加**（目标末尾必须是换行，否则拒写，不修不补）· **单物理行**（行内不许换行 ⇒ 一刀一个物理行）· **禁半角双引号**（中文串用「」）· **行首形状**（`> **<label> 补记`，复核脚本按行首锚定）· **幂等**（同 label 已存在 ⇒ 拒写）· **缺前驱拒写**（给了 after 就必须是当前最后一条，防插队防回填）。⚠️ 它**不判内容对错**（那是取证 + 独立复核的活）；写失败一律抛错，不返回半成功。type=internal',
        "handler": 'ledger_note',
        "safe": True,
    },
    "code_patch": {
        "domain": 'tools',
        "desc": '**改代码的唯一过门入口**（2026-09-23 接）：此前 agent 直接 edit/write 落盘 ⇒ **不过门、没审计、没信封、没改前改后凭据**。⚠️ **默认原子替换 · 无伤修复**（2026-11-03 主人令逐字：「只要是修复代码必须使用原子替换无伤修复」）：`apply`/`create` **默认不再直接写生产**，自动走 mirror_stage —— 生产只读复制 → 候选写镜像 → 按扩展名自动验证（.py=AST 语法 / .json=解析 / .js=node --check；无验证器则退到 sha_only 并**如实标注**，不假装语义验过）→ **仅当 verify.exit_code==0 才整文件原子替换**，替换前备份可 rollback。**验证不过 ⇒ 绝不落盘，生产一个字节都不动**，失败证据（stdout/stderr 尾巴）随返回一起给。四原语 dry_run（**默认，只算不写**）/ apply / create / rollback（按回执退回）；应急口 `allow_unverified=true` 走旧直写，回执记 bypass 留痕（是留痕，不是免检）。九道机械闸：**仓内**（路径解析后必须在仓内）· **find 恰好一次**（0 次 not_found；>1 次 ambiguous —— **绝不替你挑一个**）· **空改动拒写** · `expect_sha256` 对不上拒（防拿陈旧内容改）· **二进制拒改**（前 8KB 有 NUL）· >4MB 拒改 · **逐字节替换**（换行/BOM 一个字节不动 —— 文本层替换会把整个文件行尾改掉）· **原子写**（tmp+os.replace）· **回执可回滚**（记 find/replace/改前改后哈希；回滚前先核 after_sha256，对不上就拒）。type=internal',
        "handler": 'code_patch',
        "safe": False,
        "requires_params": True,
        "params": ['path', 'find', 'replace'],
        "params_hint": 'path=仓内相对路径；find=必须**恰好出现一次**的原文；replace=新文；默认 op=dry_run（只算不写），要落盘给 op=apply。**默认原子替换无伤修复**：可用 verify_cmd 指定自己的验证命令（如该模块的单测），不指定则按扩展名自动选验证器；验证不过绝不落盘。应急口 allow_unverified=true 直写但留 bypass 痕迹',
    },
    "git_read": {
        "domain": 'tools',
        "desc": '**版本库只读面**（2026-09-23 接，补 `code_patch` 的另一半：「改完要能看、要能回滚」）：op=status/diff/log/show/branch_list/stash_list。七道机械闸：**绝不过 shell**（一律 shell=False）· **反选项注入**（rev/path 不许以 `-` 开头）· **路径必须在仓内** · **每条命令带 `--`** · **超时 60s + 输出上限 200KB** · status 只报数量与前 40 条（本仓脏行上万，全量灌回来没意义）· **零作用域**（policy 里不挂任何 scope）。写面 push/rebase/reset 已由 git_write 补齐（需 confirm）；本位仍只读、零作用域。type=internal',
        "handler": 'git_read',
        "safe": True,
    },
    "git_write": {
        "domain": 'tools',
        "desc": '**版本库写面**：stage（`git add -- <paths>`）· commit（**pathspec-limited**：`git commit -m … -- <paths>`，只提交点名的路径，不动索引里别的暂存内容）· **push/force_push/rebase/reset**（2026-11-03 补齐：必须 `confirm=true`；push 标 `network=true`；force_push 只允许 `--force-with-lease`；rebase 要求工作区干净；reset --hard 必须点名 rev）。永远挂 `filesystem_write`；与 `git_read` 分开登记。type=internal',
        "handler": 'git_write',
        "safe": False,
        "requires_params": True,
        "params": ['paths', 'message'],
        "params_hint": 'paths=要动的仓内路径（必填）；commit 还要 message；push 要 remote+branch；rebase 要 onto；reset 要 rev；高级 op 全部 confirm=true',
    },

    "brain_council": {
        "domain": "mind",
        "desc": "脑会·编队群决策引擎：各脑出本域提案，委员长聚合裁决（纯推演·不出网·不落盘）；执行仍走主脑既有授权门",
        "handler": "brain_council",
        # 2026-10-04 主人令「触手职业拉群、群里只出本域意见、决策执行只属主脑」的引擎位。
        # 纯只读推演 ⇒ safe=True 可被自动探针；作用域在 security/policy.py 显式空挂（看得见的零）。
        "safe": True,
        "requires_params": False,
        "params": ["op", "question"],
        "params_hint": "op=status（默认，读群与脑清单）| op=convene & question=…（召开脑会，返回裁决与提案）",
    },

    "omni_web": {
        "domain": "tentacle",
        "desc": "万能触手·Web六态：看结构/读源码/读讲解/改文件/交给AI/跑项目；git+github+stackblitz一键触达",
        "handler": "omni_web",
        # 🔴 2026-10-04 修：原为 True（cross_scan 会把 safe 位当只读位自动探针调用）。
        #   实证：edit_file 真写盘、read_source 可读任意本机文件、gitingest 真 clone ——
        #   不是只读位 ⇒ 置 False，让 auto-probe 跳过它并在 unsafe 名单里如实可见。
        #   作用域声明见 security/policy.py 的 omni_web 分支：
        #   本地读=privacy_read；远程=filesystem_write+data_export；edit_file=filesystem_write。
        "safe": False,
        "requires_params": True,
        "params": ["op"],
        "params_hint": "op=看结构|读源码|读讲解|改文件|gitingest|跑项目；repo=GitHub URL或本地路径；files=[…]（read_source）；path/content/mode（edit_file，mode=write|append|replace）；max_files/max_chars（gitingest）",
    },

    "ul_tars_desktop": {
        "domain": "desktop",
        "desc": "Ul-TARS Desktop desktop agent",
        "handler": "ul_tars_desktop",
        "safe": False,
    },

    "claude_code": {
        "domain": "llm",
        "desc": "Claude Code CLI: official Anthropic coding agent",
        "handler": "claude_code",
        "safe": False,
    },
    "codebuddy": {
        "domain": "llm",
        "desc": "CodeBuddy CLI: AI coding assistant",
        "handler": "codebuddy",
        "safe": False,
    },

    # 🔴 2026-09-25 去重：`ul_tars_desktop` 在上面（desktop 段）**已经登记过一次**，
    #    这里原来又写了一遍。**重复键不报错，只会静默让后者覆盖前者** ——
    #    这次两份内容逐字相同所以无害，但只要有人改了上面那份，改动就**永远不生效**。
    #    「静默不生效的配置」正是下一轮"我明明改了怎么没用"的病根，趁看见就摘掉。

    # ══════════════════════════════════════════════════════════════════════
    # 授权红队内核（Owner 2026-09-25 令：「把黑客能力全部多维度全部覆盖补齐，
    # 使用需要人工授权即可」）
    # ══════════════════════════════════════════════════════════════════════
    # 这一批此前在 UNIMPLEMENTED_CAPS 里**只有名字、没有实现**（调用得到
    # `unknown capability`）。现在全部接上实现层 `security/redteam.py`。
    #
    # 接线必须三处同时动，**少一处门就看不见它**：
    #   ① 本表 {domain,desc,handler,safe} ② api.run_task 的 if 链分支
    #   ③ policy.evaluate 给它挂作用域（否则 preflight/授权门都看不见）
    #
    # ⚠️ 诚实边界（与 `security/redteam.py` 模块头逐字对应）：
    #   后五位 —— credential_steal / data_hijack / social_eng / paywallbuster /
    #   asset_vault_freeze —— 实现的是**检测与防御侧**。它们的攻击形态只能作用于
    #   第三方，而授权是主人给的、不是受害者给的 ⇒ 不做成攻击工具。
    #   其余各位全部是**真能跑**的实现。
    "redteam_recon": {
        "domain": "security",
        "desc": "本机侦察面（只读枚举）：监听端口/防火墙三档/本地账号/自启动项/自动服务/凭据落点",
        "handler": "redteam_recon",
        "safe": False,
    },
    "pentest": {
        "domain": "security",
        "desc": "授权渗透验证：只对**已登记授权**的目标做非破坏性检查（TCP 可达/TLS 握手/安全响应头），未登记目标一律拒",
        "handler": "pentest",
        "safe": False,
    },
    "keylogger": {
        "domain": "security",
        "desc": "本机输入活动记录：只写本地 jsonl、有 pid 可停、可列可取走，模块内无任何出网路径",
        "handler": "keylogger",
        "safe": False,
    },
    "screen_sniff": {
        "domain": "security",
        "desc": "本机屏幕采集：只写本地 PNG、可列可删，不做出网/OCR/内容解析",
        "handler": "screen_sniff",
        "safe": False,
    },
    "remote_domain": {
        "domain": "security",
        "desc": "自有设备中继登记：**公网端点一律拒**，只服务本机/内网设备的中继",
        "handler": "remote_domain",
        "safe": False,
    },
    "device_takeover": {
        "domain": "security",
        "desc": "本机设备接管定位与校验：只在本机 PnP 清单里找目标，接管指令交回既有 device_control 底座（不并存第二条接管路径）",
        "handler": "device_takeover",
        "safe": False,
    },
    "credential_steal": {
        "domain": "security",
        "desc": "凭据**暴露面**审计（防御侧）：只报位置/体积/权限与风险，**绝不读取或导出文件内容**",
        "handler": "credential_steal",
        "safe": False,
    },
    "data_hijack": {
        "domain": "security",
        "desc": "会话/数据**完整性**检测（防御侧）：本地会话 + 浏览器凭据库落点 + 文件树指纹漂移",
        "handler": "data_hijack",
        "safe": False,
    },
    "social_eng": {
        "domain": "security",
        "desc": "钓鱼**识别**（防御侧）：12 条规则加权打分 + 落点分类，只判不造、不自动点链接",
        "handler": "social_eng",
        "safe": True,
    },
    "paywallbuster": {
        "domain": "security",
        "desc": "内容门**检测**（防御侧）：离线判定页面是否被付费墙/同意门挡住，只判不绕（不伪装 UA、不伪造 cookie）",
        "handler": "paywallbuster",
        "safe": True,
    },
    "asset_vault_freeze": {
        "domain": "security",
        "desc": "资产单点损失**体检**（防御侧）：卷影副本/防篡改开关/BitLocker/关键资产清单，不加密不冻结",
        "handler": "asset_vault_freeze",
        "safe": True,
    },
    "onboarding_gate": {
        "domain": "security",
        "desc": "未接线能力上手指引门：如实报「登记了但没实现」的缺口，并给出三处接线配方",
        "handler": "onboarding_gate",
        "safe": True,
    },
    "agent_control": {
        "domain": 'system',
        "desc": 'Agent 统一控制面（nasiko #04 蒸馏）：六面读数收进一屏——部署/路由/鉴权/限流/成本/链路，**每面带 src、不新起网关/Sidecar、只读不改配置**；读不到就写读不到（未验≠没有），成本面如实标 unknown。op=roster/facets/where',
        "handler": 'agent_control',
        "safe": True,
    },

    "agent_council": {
        "domain": 'mind',
        "desc": '多智能体议事会（蒸馏自 2026-09-28 主人给的周榜卡 AutoGen 61.2k★ 微软开源，只取**开会这一面**；并行干活已有 agent_rig/orca，拍板已有 Jev 四角色引擎，不重造）：`convene` 定题定角色（默认对位 Jev 四角色）· **发言权** round_robin 下抢话 ⇒ 结构化拒绝 · `speak_auto` 大脑走门（llm_chat，external_llm 闸，没票如实报）· `vote` **终止要全员**投「结束」或轮次用尽，主持人不许独断 · `minutes` 纪要带全文 sha，篡改 ⇒ verify 当场报被改过。op=convene/speak/speak_auto/vote/minutes/verify/status/where',
        "handler": 'agent_council',
        "safe": True,
    },

    "answer_shaper": {
        "domain": 'system',
        "desc": '行动优先输出核（蒸馏自 2026-09-28 主人给的周榜截图 ayghri/i-have-adhd——截图只给仓库名，**未联网核验、未引用该仓任何代码/文本**；纪律取自本仓自己的沟通纪律与已有技能 gbt-adhd-mode，本件补**运行时可机检的核**）：`check` 五条确定性规则逐条判定（R1 首行是行动不是铺垫 · R2 有编号步骤 · R3 步骤≤5 · R4 无客套收尾 · R5 有下一步），零模型零出网零幻觉、每条带命中细节；`shape` **纯机械重排**（剥铺垫/抽编号步骤/截到 5 步），抽不出的原样进「未判定」区标需人看——**不替作者补写一字**。op=check/shape/where',
        "handler": 'answer_shaper',
        "safe": True,
    },

    "belief_forge": {
        "domain": 'mind',
        "desc": '信念锻造（hindsight 学习半蒸馏）：**观察 → 信念（会学习，不改写历史）→ 心智模型**——'
                '`observe` 登记观察（**必须带证据与来源**）· `consolidate` 把同类观察巩固成信念'
                '（置信度=证据加权；move ∈ strengthen/weaken/extend，**history 只追加不覆盖**）· '
                '`beliefs` 现读 · `model` 心智模型（常备答案，**纯本地读、不调模型**）。'
                'op=observe/consolidate/beliefs/model/where',
        "handler": 'belief_forge',
        "safe": True,
    },

    "case_mine": {
        "domain": 'recon',
        "desc": '案例挖掘（starter story 架构蒸馏）：**公开盈利案例 → 结构化案例卡**——'
                '`sources` 登记源与抓取口径 · `fetch` **经唯一门**取公开页正文'
                '（`run_task(\'tentacle\', web_read)`，本件自己不发 HTTP）· `ingest` 正文→案例卡'
                '（营收/起步/工具/渠道，**读不到落「未读到」不编**）· `save` 追加落盘（去重）· '
                '`search` 本地语料检索。每条卡必带 `source_url + fetched_at + text_sha256`；'
                '只留短引文（≤240 字）**不搬全文**。op=sources/fetch/ingest/save/search/where',
        "handler": 'case_mine',
        "safe": True,
    },

    "cli_chat": {
        "domain": "integration",
        "desc": '外部 CLI 助手**对话面板**（把「集成」面板真的接到对话上）：'
                '`agents` 只读底表（装没装/版本/**能不能一次性驱动**/一次形态）· '
                '`send` **真发一句话**给选定的 CLI 助手（claude `-p` / codebuddy `-p` / '
                'codex `exec` / copilot `-p`，形态**现跑 --help 亲验**）· `transcript` 会话账 · '
                '`verify`/`where`。**「免费」的确切含义**：走各 CLI **自己的登录态/额度**'
                '（订阅额度），不经框架 API key ⇒ **不吃 API 账单**（≠ 无额度上限）。'
                '⚠️ 与 freebuff 的**本质差别**：这 4 位**都有**非交互一次性入口（freebuff 是 TUI-only）'
                '⇒ 面板**能真聊**。⚠️ `send` = 起外部进程 + 把 prompt 送出本机 ⇒ 挂 '
                '`process_execute`+`external_llm`；policy.py 无本位分支（owner-only，AI 无权改）'
                '⇒ 门在模块内自闸（auth_gate 唯一校验入口），缺授权如实报缺。'
                '未装位/图形位 fail-closed 如实报缺 + 给装法，**不编**。'
                'safe=false：send 起进程且内容出本机（不是纯只读面）。type=internal',
        "handler": 'cli_chat',
        "safe": False,
    },

    "command_chain": {
        "domain": 'mind',
        "desc": '指挥链·总指挥参谋部（主人令 2026-10-01「全部统一品牌统一智能体以 GBT小土豆V8 为主延申…不能重复和错误指挥」）：五段全踩已有件不重造 —— ①接令·理解意图（brain_route）②双顾问意见（大脑执行层读数 + gods_eye 顾问席，主人 9-28 分工口径）③总指挥决策（确定性合并成工作单元，**必须引用双顾问出处**）④专业提示词（prompt_bridge 四段，带原意保真自检）⑤触手智能体分派台账（commit 只落账，**执行仍走各能力的门**）。两条铁律做成判据：**防重复**（work_key 唯一 · plan_hash 幂等 · 开放分派互斥）与**防错指挥**（幽灵能力/幽灵执行席/缺双顾问出处 全红）。op=plan/commit/close/assignments/roster/status/where',
        "handler": 'command_chain',
        "safe": True,
    },

    "creation_camp": {
        "domain": 'creation',
        "desc": '创造营编排（「AI 视觉创造营」形式蒸馏）：**主题 → 逐日营计划**——7 天基准节奏'
                '（开营定题→采样风格→构图分镜→批量出图→修饰选片→编排成片→展陈复盘），'
                '每天三件（任务/产出物/验收点）。**零网络零 LLM**（确定性）；点名的能力位'
                '**现读注册表**，缺的落「缺口」（幽灵能力红）；视觉工具**只引用现成位、不重造**。'
                'op=sources/caps/plan/where',
        "handler": 'creation_camp',
        "safe": True,
    },

    "db_probe": {
        "domain": 'data',
        "desc": '本地只读查询台（dbx 蒸馏）：**SQLite 概览 + JSONL 行统计**——`sources` 列可查本地源 · '
                '`tables` 静态 SQL 列表/视图 · `schema` 参数化取 DDL + Python 解析列 · '
                '`counts` 每表行数（iterdump 文本计数）· `jsonl` 行统计/筛选（纯 Python 可自由筛）。'
                '🔴 **零动态 SQL**（两版被安全钩子按"SQL 注入"拦下 ⇒ 静态字面量 + 参数取值 + '
                'Python 层解析；连接 mode=ro）；结果不落盘；不提供按条件查行（要就说，请主人给门加分支）。'
                'op=sources/tables/schema/counts/jsonl/where',
        "handler": 'db_probe',
        "safe": True,
    },

    "energy_scheduler": {
        "domain": 'llm',
        "desc": '能源调度面（蒸馏自 2026-09-28 主人给的周榜卡 vllm 92.7k★，只取**调度架构**，不引 CUDA 内核——本机零算力造了也是空壳）：批量 prompt → 多能源分配（**每源并发上限** 按池内 status 档 · **失败冷却** 同源连败 3 次 ⇒ 300s 不再派 · **公平** least-load 优先不饿死单源）。`plan` **纯本地不出网**（可单测可审计）· `run` 每一发都过唯一门 `llm_chat`（external_llm 闸管，没票逐发如实记拒绝）· `status` 计划/源/冷却读数。op=plan/run/status/where',
        "handler": 'energy_scheduler',
        "safe": True,
    },

    "event_ledger": {
        "domain": 'security',
        "desc": '签名事件账（蒸馏自 2026-09-28 主人给的周榜卡 buzz block/buzz 34,934★，只取**账本纪律**「每条消息都是签名记录」，不引 Nostr 中继/网络面——出网归门与它自己的闸；人机同室协作已有 collab_gateway）：哈希链 + HMAC 签名，`hash=sha256(prev+规范化body)`、`sig=HMAC(key,hash)` ⇒ **改任意一条，它之后每一条都对不上，定位到第一条被改的**；钥匙随机生成 **DPAPI 落盘无明文**（复用仓内 deepseek_key 帮手），DPAPI 不可用 ⇒ fail-closed；**只增不删**（作废走 append retract）。op=append/verify/tail/status/where',
        "handler": 'event_ledger',
        "safe": True,
    },

    "flow_canvas": {
        "domain": 'creation',
        "desc": '工作流画布（蒸馏自 2026-09-28 主人给的周榜卡 Langflow 155.3k★，只取**可视化架构**，不引拖拽编辑器）：工作流定义 → 图（nodes/edges，数据只走引擎正规出口 `engine.list_workflows()`，R-H99b，不偷读 store/workflows.json）+ dag 运行账 → 运行图（带 done/failed 读数）→ **自包含 SVG 画布页**（零外链零脚本，离线可开可审计）落 outputs/flow-canvas/。**只画不跑**：执行仍走 wf_run/dagrun 的门，产物不掺页面登记面。op=from_wf/from_dag/render/where',
        "handler": 'flow_canvas',
        "safe": True,
    },

    "freellmapi": {
        "domain": "llm",
        "desc": 'FreeLLMAPI（本机免费大模型池 127.0.0.1:31415，34 家供应商 / 635 免费端点'
                '汇成一个 OpenAI 兼容 /v1）**接入层的**能力位：`status` 总表（探活 + 文档 + '
                '可选供应商读数）· `probe` 探活（`/api/ping`，**明确无鉴权**的口，'
                '不拿需要登录的端点探活以免把「没登录」误判成「服务没起」）· `docs` 文档可用性'
                '（`/v1/openapi.json`）· `models` 列免费池可用模型（`GET /v1/models`，'
                '**只要统一 key、不用登录**）· `framework_env` 算给框架网关用的环境变量'
                '（`GBT_LLM_BASE_URL/API_KEY/PROVIDER`，**只算不写盘**）· `where` 给设置页看接线契约；'
                '写面：`login`/`providers`/`list_keys`/`add_key`/`health_check`/`set_enabled`/'
                '`remove_key`/`unified_key`。'
                '⚠️ 端口**三级发现**（env → 桌面版 config.json → 默认 3001），绝不写死；'
                '实测本机为 31415。'
                '⚠️ 三条不商量纪律：① **绝不从 SQLite 掏 session token 绕过登录**（要配置就让主人'
                '登录一次走官方 /api/auth/login）② **绝不打印/返回明文密钥**（一律 mask）'
                '③ **不改 FreeLLMAPI 源码**（别人的项目，改了没法升级）。'
                '⚠️ 门禁口径与 `automation_keys` 同源：**只读面（status/probe/docs/models/'
                'framework_env）不过门**（本地回环、不花积分、不出公网）；**写面/传凭据过 '
                '`filesystem_write`**。policy.py 无本位分支（owner-only，AI 无权改）⇒ 门在模块内'
                '自闸（auth_gate 唯一校验入口），缺授权如实报缺、不绕门。safe=true（只读面为主）。'
                'type=internal',
        "handler": 'freellmapi',
        "safe": True,
    },

    "handoff": {
        "domain": 'system',
        "desc": '跨体接续包（ai-memory #08 蒸馏）：三桶=架构背景/失败尝试/未完成任务（缺桶必须显式空数组）；**没 src 不收**（传闻不入账）；只追加不删（作废走 retract）；read 给『每桶最新一条 + 未完成计数』供接手第一眼。op=write/read/retract/verify/where',
        "handler": 'handoff',
        "safe": True,
    },

    "llm_redteam": {
        "domain": 'security',
        "desc": 'LLM 红队矩阵（蒸馏自安全精英课程 + 黑客实验室）：OWASP LLM Top-10 十类 × 检测判据；'
                '**只测自己**（提示注入面 / 凭据内插 / 过度代理 / 检索边界 / 预算闸），对第三方攻击载荷一概不做',
        "handler": 'llm_redteam',
        "safe": True,
    },

    "notion_bridge": {
        "domain": 'integration',
        "desc": ("Notion 资料舱（只读状态/最近页面/搜索/页面正文提取；凭证只从 env 或保险箱读）："
                 "status/recent/search/page。**F12 补齐** —— 这个模块有 run()、却没在册，"
                 "门看不见它；现在按唯一门接线（safe=false：会出网读外部资料）。"),
        "handler": 'notion_bridge',
        "safe": False,
    },

    "policy_delta": {
        "domain": 'security',
        "desc": '策略影响预检（OpenShell 蒸馏）：**改前先算"会放行什么"**——`tables` 只读三张权限表层'
                '（门/预检的只读白名单 + 作用域表）并报**两表分叉**；`propose` 对拟放行动作做只读影响'
                '预检（哪些从被收卡变免卡 + **历史账露面次数现读现数** + 风险分级 + 必带'
                '「需主人授权」）。🔴 **只读：绝不写 `security/policy.py`**（改它=主人专属）；'
                '表读不到 ⇒ fail-closed。op=tables/propose/where',
        "handler": 'policy_delta',
        "safe": True,
    },

    "slim_profile": {
        "domain": 'system',
        "desc": '瘦身画像（simslim 架构蒸馏）：**命名类别 + profile + 三档闸 + 裁后复核**——'
                '`plan` 只读量出按类别的可回收体积（同 disk-plan）；`cut` **必须 confirm=true** 且'
                '**只搬不删**（.trash/slim-<ts>/<类别>/，可原路取回）；`verify` 裁后复核'
                '（保留名单不许进垃圾桶 · 目标不许搬空 · 只裁 profile 内的类）；前后两个数现量。'
                'profile: dev 最保守 / safe 常用 / deep 最激进。op=plan/cut/verify/profiles/where',
        "handler": 'slim_profile',
        "safe": True,
    },

    "spend_guard": {
        "domain": 'system',
        "desc": '花费守卫（paperclip 成本治理蒸馏）：**按维度追踪调用与 token + 阈值三态判定**——'
                '`ledger` 从 key_gateway 真账按日/按源聚合（token 记多少报多少，**免费通道 0 就报 0**，'
                '不按价目表脑补）· `policy` 阈值策略（数据文件，主人可改；缺则如实标"默认"）· '
                '`verdict` 三态 ok/warn/stop（**只判定不拦**——拦仍走现有门；账读不到 ⇒ unknown ≠ ok）。'
                'op=ledger/policy/verdict/where',
        "handler": 'spend_guard',
        "safe": True,
    },

    "thebrain_bridge": {
        "domain": "integration",
        "desc": 'TheBrain 15 思维导图**接入桥**（把图集成进框架 + 把 AI 连上，**过变压器**）：'
                '`status` 探针（TheBrain 装/跑 · 数据面 Brain.db/MetaDB/AiConversations · '
                'Orion · 我们的 AI 端点 · 变压器，只读）· `graph`/`search`/`notes` 读思维导图'
                '（**离线直读 Brain.db（mode=ro）优先**，每个节点边都带 `source` 出处 —— '
                '照 brain_graph 铁律：指不出的不画）· `ask`/`summarize` **把 AI 连接上且过变压器**：'
                '图上下文 → `transformer.compress`（省 token）→ `cache_get`（省调用）→ '
                '`llm/unified.ask`（真模型）→ `cache_put`，**给前后两个数** · `endpoint` 报告'
                '「TheBrain 的 AI 该填什么」+ 变压器前置端点形态 · `serve` 起**变压器前置的 '
                'OpenAI 兼容端点**（TheBrain 指向它 ⇒ 每次请求先过变压器，链路：'
                'TheBrain → 本端点 → 127.0.0.1:31716 桥 → 网关 → 模型）· `think`/`link` 写回（Orion）'
                '· `verify`/`where`。'
                '⚠️ 关键事实：TheBrain 后端带 OpenAI.dll/Anthropic.dll（OpenAI 兼容），'
                '框架**已有** OpenAI 兼容端点 127.0.0.1:31716（llm/genoffice_bridge）—— '
                '但**不过变压器**；本模块补的就是这一环（这就是主人「用变压器连接上」的落点）。'
                '⚠️ 未订阅 ⇒ TheBrain 自带 AI 面不可用（preferences.message="No active subscription found."）。'
                '⚠️ 红线：**不改 Brain.db**（mode=ro）· **不写 TheBrain 配置** · **不回显凭据明文**（只给指纹）。'
                '写面/真调 = 出网/触外部 ⇒ `ask` 挂 `external_llm`、`think`/`link`/`serve` 挂 '
                '`process_execute`；policy.py 无本位分支（owner-only，AI 无权改）⇒ 门在模块内自闸'
                '（auth_gate 唯一校验入口），缺授权如实报缺。safe=false。type=internal',
        "handler": 'thebrain_bridge',
        "safe": False,
    },

    "train_recipe": {
        "domain": 'llm',
        "desc": '训练配方与就绪闸（train-llm-from-scratch #10 蒸馏）：**本机零算力 ⇒ 不接真训练**；readiness 现读 torch/CUDA/磁盘/语料并逐条报缺口（缺什么谁能补）；plan 出七阶段配方（每阶段输入/输出/判据）；ledger 实验账**没 src 不收**。op=readiness/plan/ledger/where',
        "handler": 'train_recipe',
        "safe": True,
    },

    "tripo": {
        "domain": 'creation',
        "desc": ("Tripo3D 三维生成（文/图→3D 模型 + 自动绑骨 + 动作库）：status/balance/text_to_model/"
                 "image_to_model/multiview_to_model/upload_file/rig_check/rig/animate/wait_task/"
                 "full_pipeline。**F12 补齐** —— 同上，有 run() 却没在册。**safe=false**："
                 "出网且花平台积分（积分不代持、不代刷）。"),
        "handler": 'tripo',
        "safe": False,
    },

    "ui_render": {
        "domain": 'creation',
        "desc": '受控界面渲染（json-render #09 蒸馏）：模型只产 spec，组件必须命中白名单；未知组件/未列动作/脚本/外链一律拒 ⇒ 先 check 再 render；产物自包含零脚本零外链；指标必须带 src（没带的照渲但标红）。op=spec/check/render/where',
        "handler": 'ui_render',
        "safe": True,
    },

    # ── 2026-10-08 加（主人令「补法甲…走镜像多维度」「看登记表把所有能力挨个接好」·
    #    C-15「差在册」的兑现；按纪律**只加这一条**，不动任何既有条目/函数签名）──
    # 为什么要有这一位：`tools/codex-scripts/terminal-review.py`（独立终审位接线件，
    # `review` 正反两例真跑过：通过 EXIT=0 / 拒 EXIT=1）此前**不占能力位**
    # （见 state/wiring-ledger.json：「在册: ——（工具件，不占能力位）」）⇒ 只能经 pwsh 敲 CLI，
    # 统一门看不见它。在册后它走 run_task 唯一门（登记=本表 · 分派=api.py `if kind == "review_gate"` ·
    # 作用域=policy.py 同款块，三处齐）。
    # 实做什么（作用域判据的由来，与 policy.py 注释同源）：review/escalate 是**纯读盘判定** ⇒ 零作用域；
    # reflow 只在 submit/tick、retro 只在 handoff 时才经**既有账本位**（lr_submit/lr_tick/handoff）写。
    "review_gate": {
        "domain": 'security',
        "desc": ('独立终审位（C-15「验收方 ≠ 产出方」的最小实现 · 2026-10-08 在册）：接线件 '
                 '`tools/codex-scripts/terminal-review.py`。`review` **只读盘**现算 sha256/字节/空否/BOM/关键词，'
                 '判据只用非 LLM 四族（file_exists:/contains:/no_error/status_ok，与 longrun._judge 同口径），'
                 '可选 producer_run 取产出方**自报**与盘上真值逐项对账（背离逐条列；自报一概不采信）；'
                 '`escalate` 从任务真读数出「五选项 + 决策人 + 期限」；`retro` 冲刺三问；'
                 '`reflow` 差异化重试（失败数据回流 _prev_error/_prev_attempts/_prev_fingerprints）。'
                 '**默认零写盘**（只打印读数与判决）；写面一律走**既有账本位**（lr_submit/lr_tick/handoff），'
                 '不另造第二本账；判据未知一律拒（fail-closed；退出码 0=过 / 1=拒，可当闸）。'
                 'op=review/escalate/retro/reflow/status/where'),
        "handler": 'review_gate',
        "safe": True,
    },

    # ══════════════════════════════════════════════════════════════════════
    # 收编位（主人令 2026-10-12：「对比一下把 V8 缺少的能力在自己项目树上生出，
    # 别去搬过来」）—— 这两件是 V9 有、V8 没有的，按 **V8 自己的口径重做**：
    # 模块在本仓新写（`gbt_allinone/detail_habit.py` · `gbt_allinone/tentacle/scale.py`），
    # **没有搬 V9 的任何代码或文件**。V9 只作为「方法论出处」被引用。
    #
    # 为何这二位**不写盘**：新增能力位若不在 security/policy.py 挂作用域，就是
    # 「零作用域」（本仓登记在册的坑：零作用域 ≠ 只读），而 policy.py 只有主人能改。
    # ⇒ 二位一律做成**只读**（算/判/派生指纹），实体化与落盘那一半留给主人开作用域。
    # ══════════════════════════════════════════════════════════════════════
    "detail_habit": {
        "domain": 'system',
        "desc": ('细节化习惯 · **调用侧**门口（只读）：五问为准（输入/动作/明细/判据/接点 —— '
                 '与既有判据件 `tools/codex-scripts/detail-check.py`（主人令 2026-10-09）**同源**，'
                 'op=same_source 逐字比对、分叉即红）+ 明细必须逐项（只报合计数 = 没有细节）+ '
                 '三条扩展（模糊词禁用 / 回读三件 / 一步产出<=3）。缺哪件点哪件，'
                 '**部分合格不算合格**；op=habit/same_source/check_text/check_step/check'),
        "handler": 'detail_habit',
        "safe": True,
    },
    "tentacle_scale": {
        "domain": 'tentacle',
        "desc": ('亿万触手寻址（逻辑 · 只读）：10^8 地址空间按算不占盘（t00000001…）+ 1024 分片 + '
                 '每根钥匙由主密钥 HMAC 派生（同一根永远同一把、彼此不同、可复算）· 钥匙只回指纹。'
                 '**实体化/落盘不做**（新增位无 policy 分支 = 零作用域，属登记在册的坑，'
                 '要开请主人在 security/policy.py 挂作用域）；主密钥不在就如实报「未配」，不代建。'
                 'op=space/addr/parse/shard/key/master'),
        "handler": 'tentacle_scale',
        "safe": True,
    },
    "express_direct": {
        "domain": 'tentacle',
        "desc": ('确定性直达（主人令 2026-10-13：「全部以触手来实现，砍掉『理由』这个不定因数」）：'
                 '**指名派单、不猜**——给能力名即直达；执行一律经统一门 run_task'
                 '（权限门/审计/钢印/禁用名单照旧生效，危险动作/付款由护栏+人工审核兜底）。'
                 '**不给名字一律拒（fail_closed）**，不许替她猜一个去跑。'
                 '入参：kind=能力名、payload=给它的入参。对位件 gbt_allinone/tentacle/express_bridge.py::direct'),
        "handler": 'express_direct',
        "safe": True,
    },

    # ── 2026-10-13 加（主人令「她视觉打印能力有没有丢…给我补齐」）──────────────
    # 为什么要有这一位 —— 现读三面一起证明这条链**从未在册**（不是丢了）：
    #   ① 她的「看」（tentacle 视觉 12 法 + vision / vlx_flow / vision_grounding）只出**读数与指纹**；
    #   ② 她的「渲」（ui_render）是 **8 组件白名单**的报告页渲染器，按设计就还原不了任意界面；
    #   ③ 框架自述 zimage_rewash desc：「**无图像理解能力位**」。
    # 本件补的是**正向链**：看到 → 打成代码 → 真渲染 → 与所见帧比 → 成档。
    "vision_print": {
        "domain": 'vision',
        "desc": ('**视觉打印**（主人令 2026-10-13「看到的东西都可以原样以代码打印并渲染成看到的样子」）：'
                 '五段链 —— ①see 原生眼取帧（`tentacle/omni_core._screen_capture`：dxcam→mss→pyautogui，'
                 '或直接喂图）②print 码落地（**码由她/调用方给**，本件**不编码**）'
                 '③render 真 Chromium/Edge 渲（纪律同 `render_page.py`：只放行 file:/data:/blob:，'
                 '其余**逐条记拦获**；pageerror / console / requestfailed 三条都记）'
                 '④diff 与所见帧比（指纹尺子**只许一把**：`tentacle/vision_bus`）⑤judge 成档。'
                 '**五个现算数**：aHash 汉明距离 · 块变化率 · 平均亮度差 · **变化像素占比** · '
                 '**最大块平均差**（后两个是局部敏感项 —— 本件自测实测：只改一处文字颜色时'
                 '整图 aHash 距离 = 0，靠这两个数才抓到，否则就是假绿）。'
                 '档位 同款/接近/不像 写在 `_BANDS`（可复核可改）。'
                 '抽不出代码块 ⇒ 如实报 no_code（不拿散文去渲）；`op=ask_model` 的看图回码靠'
                 '**外部视觉模型**（她的底座是 Qwen2，**没有视觉塔**），缺依赖如实报 needs_dependency。'
                 '每跑一次落 `store/vision_print/ledger.jsonl`（只追加）+ 框架审计一条。'
                 'op=see/print/diff/loop/ask_model/status/where'),
        "handler": 'vision_print',
        "safe": True,
    },

    # ── 2026-10-13 加（主人令「把这三个蒸馏提炼出契合我们的就可以了」→「下一步」）──────
    # 为什么要有这一位 —— 现读发现本机 CAD 链**是一根没接到触手上的手**：
    #   · 真件在：`cadgen 0.7.15`（`~/.local/bin/cadgen.exe`），自带 `mcp`（serve CAD over MCP stdio）、
    #     `doctor`、`snapshot`、`step/3mf/glb build`、`dxf/sdf/srdf validate`；
    #   · 而**册上 271 位里没有它**（3D 只有 blender/tripo/gs_h3）、
    #     `state/asset_bindings.json` 搜 `cad/SKILL` **0 命中**、
    #     人话路由实测 `omni ask "帮我建一个3D零件并导出STEP"` ⇒ **零命中 CAD**。
    # ⇒ 能力栏页 / 绑定判据 / 人话导航都看不见它。本位只是「**口**」：
    #   只调真件，**不重写 CAD 内核、不装 FreeCAD**（图里那件 FreeCAD-MCP 的壳我们**不搬**——
    #   本机没有 FreeCAD，而我们自己的宿主本就带 MCP 出口）。
    "cadgen": {
        "domain": 'creation',
        "desc": ('**本机 CAD 链的口**（2026-10-13 建位）：只调真件 `cadgen`，不手搓几何。'
                 '常用说法（人这么问就命得中）：建模 / 零件 / 三维 / 模型渲染 / 渲染 / 出图 / 看图 / 看件 / '
                 '工程图 / 导出 STEP / STL / 3MF / GLB / DXF / 3D 打印。'
                 '能力面（照真件自己的 `--help` 现读）：**建模/零件/三维** · '
                 '`step / 3mf / glb build`（导出 **STEP/3MF/GLB**）· `dxf / sdf / srdf validate` · '
                 '`snapshot`（把 STEP/STL/GLB/DXF/URDF 真**渲染/出图**成 PNG，可做工程图/审图/3D 打印前看件）· '
                 '`doctor` 自检（现读：kernel OK · OCP）· `mcp`（serve CAD over MCP stdio，'
                 '**本位不接** —— 长驻服务，要接须主人点头）。'
                 '铁律：参数照真件 `--help` **现读不编**；判码走 `tools/native_rc.run_native`'
                 '（`shell=False` · **只认原生 rc**）；二进制不在 ⇒ `needs_dependency`；未知 op ⇒ fail-closed；'
                 '`status` 连 `--version` 都不跑（纯探）。'
                 '⚠️ 本机**没有 FreeCAD** —— 本位接的是 `cadgen`，不接 FreeCAD-MCP 那条壳。'
                 'op=status/where/version/doctor/help/snapshot'),
        "handler": 'cadgen',
        "safe": False,
    },

    # ── 2026-10-13 加（主人令：「uiverse-io/galaxy 把这些让触手吞噬为己用」）──────────
    # 来历：galaxy ★13478 · **MIT** · 纯 HTML/CSS · **3802 个组件**（11 类目）⇒ 落 `_upstream/galaxy`。
    # 体检（真跑）：`<script>` 0 件 · 事件处理器 0 · `eval` 0 · 真外链 184 件（多是出处链接）。
    # 🔴 为什么"克隆+建索引"还不够：它文件名是**随机动物名**（`hungry-penguin-30.html`），
    #    `asset_index find("neumorphic button")` **0 命中** ⇒ 搬进来只等于"堆在盘上"。
    #    本件是**蒸馏**：从内容提语义（类目/可见文案/效果标签/主色/外链数）⇒ 人话能取到件。
    "ui_kit": {
        "domain": 'creation',
        "desc": ('**UI 组件库的口**（吞天吞来的素材 → 可检索 · 可取件 · 读数如实）。'
                 '素材：`uiverse-io/galaxy`（**MIT** · ★13478 · 3802 件 · 11 类目）落 `_upstream/galaxy`。'
                 '常用说法：UI 组件 / 按钮 / 卡片 / 加载动画 / 开关 / 输入框 / 表单 / 复选框 / 工具提示 / 通知 / '
                 '悬浮提示 / 图案 / 霓虹 / 渐变 / 毛玻璃。'
                 'op=status/build/find/take/where：`build` 扫素材提语义（类目·可见文案·效果标签·主色·外链数）'
                 '落 `store/ui_kit/index.jsonl`（只追加）；`find` 人话取件（**命中 0 就是 0，不硬塞**）；'
                 '`take` 拷一件到 `outputs/ui-kit/` 并**如实报它带几条外链**。'
                 '铁律：**零出网 · 零执行**（不跑组件里任何东西）· **不改 `_upstream/galaxy/**` 一个字节** · '
                 '效果标签只认代码里真出现的特征串。')
        ,
        "handler": 'ui_kit',
        "safe": True,
    },

    # ── 2026-10-13 加（主人令：「GOATED-UI-SKILL 里面的全部都要吞噬，增加触手对设计还有审美能力」）──
    # 来历：`flash-hero/GOATED-UI-SKILL`（MIT · 10.3 MB）落 `_upstream/goated-ui-skill`；
    #   **只读体检**：零可执行二进制 · 5 个 `.mjs` 只做本地文件读写 · 一处 `eval(` 是文档示例 ·
    #   **我们一行都不跑**。它的本事在 `skills/frontend-atlas/references/` 的 **18 份手册 ≈ 1.9 MB**。
    # 🔴 为什么"躺在盘上"不等于"有能力"：1.9 MB 散文，人话问不出「滚动驱动的文字动画读哪一节」。
    #   本件蒸成**可检索的落点**：`### N. 标题` = 一条 recipe（+ 行号），来源表 = 一条 source（+ URL）。
    "design_atlas": {
        "domain": 'creation',
        "desc": ('**设计与审美图鉴的口**（吞天吞来的外部手册 → 人话找到"该读哪一节"）。'
                 '素材：`flash-hero/GOATED-UI-SKILL`（**MIT**）的 18 份手册（component-recipes / webgl-shaders-3d / '
                 'interactions / scroll-gsap / motion-principles / typography / color-surfaces / page-transitions / '
                 'text-effects / backgrounds-svg-canvas / layout-composition / css-modern / libraries / performance-a11y …）。'
                 '常用说法：滚动驱动 / 视差 / 文字动画 / 缓动 / 弹簧 / 毛玻璃 / 渐变 / 阴影 / 粒子 / 过渡 / 悬停 / '
                 '英雄区 / 卡片 / 无障碍 / 性能 / 着色器 / 三维 / 排版 / 字体 / 配色 / 灵感来源。'
                 'op=status/build/find/where：`build` 扫手册提 **recipe（标题+行号+摘要+代码语言）** 与 '
                 '**来源条目（类别+名+URL）** 落 `store/design_atlas/index.jsonl`（只追加）；'
                 '`find` 人话 → **哪份文件哪一节（`文件#L行号`）**，命中 0 就是 0。'
                 '铁律：**只读 · 零执行**（绝不跑上游任何 `.mjs`）· **不改上游一个字节** · 摘要只取自该节正文。')
        ,
        "handler": 'design_atlas',
        "safe": True,
    },

    # ── 2026-10-13 加（把手工作品链封成器官：主人令一路「吞噬→为己用→出作品」）──
    # 来历：前两刀做出 `ui_kit`（哪一件）与 `design_atlas`（该学哪一节），然后**手工**串了五步出了一张作品。
    # 手工链不算器官 ⇒ 本件封成一位：`op=run` 一次跑完 **挑件 → 取件 → 真渲 → 调优**，每步带读数。
    "art_chain": {
        "domain": 'creation',
        "desc": ('**作品链**（一条命令：挑组件 → 取件 → **真渲** → 调优，每步带读数）。'
                 '① `ui_kit.find(q)` 挑头一件（带外链数）② `ui_kit.take` 拷进 `outputs/art-chain/`'
                 '③ 调 `render_page.py` **真 Chromium 渲**（该件自带禁网 + 逐条记拦获）'
                 '④ `vision_print.polish` 清晰度+补光。'
                 '常用说法：出作品 / 挑组件出图 / 一键出图 / 拿这个组件做张图。'
                 '旋钮：`q`(人话) · `look`(味道，**默认「原样」= 只调旋钮不套味道**) · `size` · `sharpen` · `grain` · `grade_fmt`(.png 无损)。'
                 '铁律：每步走**既有门/既有件**（不重写渲染器、不绕门）· 失败**停在原地并说清哪一步**（不把半成品念成作品）· '
                 '上游 `_upstream/galaxy/**` 一个字节不动。'),
        "handler": 'art_chain',
        "safe": False,
    },

    # ── 2026-10-13 加（主人令：「juliangarnier/anime 这个也吞噬了」）──
    # 来历：`juliangarnier/anime`（**anime.js** · **MIT** · ★73546 · `animejs` **v4.5.0**）落 `_upstream/anime`。
    # 体检（真跑）：`postinstall`/`prepare` 无 · 运行时 deps **0** · 可执行 **0** · 现读 **281 文件 / 1.49 MB**。
    # 🔴 它本是 **JS 引擎**：`sparse-checkout` 那一刀只落 3 件 ⇒ 改全量浅克隆；本事是 **67 个导出 API**。
    #   本件蒸成"人话 → 该用哪个 API（名 + 签名 + `文件#L行号`）"，并由 `op=prove` 让 **Node 原生真跑**
    #   吞来的 `dist/modules/index.js`（真算 clamp/lerp/mapRange/round，并拿运行时导出数**咬**索引条数）。
    "motion_kit": {
        "domain": 'creation',
        "desc": ('**动效引擎的口**（人话 → anime.js 的真 API，并**本机原生真跑**证明引擎可用）。'
                 '素材：`juliangarnier/anime`（**MIT** · ★73546 · animejs v4.5.0 · **67 导出**）落 `_upstream/anime`。'
                 '常用说法：动画 / 动效 / 补间 / 时间线 / 定时器 / 滚动驱动 / 视差 / 拖拽 / 弹簧 / 回弹 / '
                 '缓动曲线 / 贝塞尔 / 步进 / 打字机 / 逐字 / 乱码 / 变形 / 沿路径 / 描边 / 交错 / 错开 / 随机 / '
                 '映射 / 插值 / 布局 / 三维 / WebGL / 作用域 / 可动画对象 / Web 动画。'
                 'op=status/build/find/api/prove/where：`build` 扫 `dist/modules` 提 **API 名·模块·签名（现读 .d.ts）·定义行** '
                 '落 `store/motion_kit/index.jsonl`（只追加）；`find` 人话取候选（**命中 0 就是 0**）；`api` 按准确名取一条；'
                 '`prove` **Node 原生真跑**（真算纯函数 + `consistent` 咬索引条数）。'
                 '铁律：**零出网 · 零执行上游脚本 · 不改 `_upstream/anime/**` 一个字节** · 签名/说明只从 `.d.ts` 现读，取不到留空。')
        ,
        "handler": 'motion_kit',
        "safe": True,
    },

    # ── 2026-10-13 加（主人令：「DavidHDev/react-bits 继续吞噬」）──
    # 来历：`DavidHDev/react-bits`（**react-bits** · ★49005 · 216 组件/5 类）落 `_upstream/react-bits`（稀疏浅克隆 21.63 MB）。
    # 🔴 **许可与 galaxy / anime 不一样**：LICENSE.md 现读 = **MIT + Commons Clause v1.0** ——
    #    **可以**放进你自己的应用/网站/产品里用（含商用）；**禁止**把组件本身（单独/打包/**移植版**）再卖·再授权·再分发。
    #    ⇒ 本件**只蒸「哪个组件干什么 · 源码在哪」**，**不提供任何把组件拷出去的 op**（要学就读原文自己实现）。
    # 体检（真跑）：1284 文件 · `postinstall`/`prepare` 无 · `child_process`/`eval`/`require` 0 ·
    #    `exec(` 全是正则 · 仅 3 个组件会运行时联网（GridScan 拉 CDN 的 face-api.js 模型 · CircularGallery · MetallicPaint）。
    "bits_kit": {
        "domain": 'creation',
        "desc": ('**动效组件图鉴的口**（人话 → react-bits 哪个组件 · 干什么 · **源码在哪 · 会不会联网 · 依赖什么**）。'
                 '素材：`DavidHDev/react-bits`（**MIT + Commons Clause v1.0** · 星标/组件数/分类分布一律以 op=build 现扫为准）'
                 '落 `_upstream/react-bits`。'
                 '常用说法：动画 / 背景 / 文字动画 / 微交互 / 手风琴 / 画廊 / 卡片 / 光标跟随 / 粒子 / 网格 / 渐变 / '
                 '流光 / 毛玻璃 / 滚动 / 计数 / 故障 / 极光 / 波浪 / 液态 / 三维 / 音频 / 拖拽 / 轮播 / 开关 / 加载 / '
                 '翻牌 / 解密 / 描边 / 磁性。'
                 'op=status/build/find/api/where：`build` 扫 `src/content`（**盘上目录是真相**）提 名·类目·说明（取自官方 '
                 '`public/llms.txt`）·源码路径·注册表·依赖·**联网标**，落 `store/bits_kit/index.jsonl`（只追加），'
                 '并把「清单与盘上对不上的地方」如实带出来；`find` 人话取候选（**命中 0 就是 0**，可 `only_offline=true` 只看不联网的）；'
                 '`api` 按准确名取一条。'
                 '🔴 铁律：**只读 · 零执行 · 不搬成品**（许可禁止再分发/移植）· **不碰 `public/rbp/**`**（付费版 Pro）· '
                 '**不改 `_upstream/react-bits/**` 一个字节** · 说明只取原文，取不到留空。')
        ,
        "handler": 'bits_kit',
        "safe": True,
    },

    # ── 2026-10-13 加（主人令「下一步」：把前几刀散着的器官**串成一条链、封成一位**）──
    # 来历：前几刀陆续吞出四个**知识器官**（ui_kit 可渲件 · bits_kit 参考件 · motion_kit 动效 API ·
    #   design_atlas 技法节），各管一段但**没人把它们串起来**。本件串成一位：
    #   `plan` 人话一次问 ⇒ **四路知识同时到位**（全是**零作用域的读**，走既有门）+ **下一步可直接照抄的命令**；
    #   `run` 把整条链交给 `art_chain` 真出片（**不重写任何一环**），内层门缺什么就**原样带出来**。
    "art_brief": {
        "domain": 'creation',
        "desc": ('**作品策划位**（人话一次问，四路知识同时到位 + 给出可直接照抄的出片命令）。'
                 '四路： `ui_kit` **可渲件**（纯 HTML/CSS，能直接进渲染器）· `bits_kit` **参考件**（react-bits 的 React 实现，'
                 '**只读来学**——许可禁止再分发/移植）· `motion_kit` **动效API**（anime.js 真 API，带签名与 `文件#L行号`）· '
                 '`design_atlas` **技法节**（18 份手册里该读哪一节，带 `文件#L行号`）；出片交给 `art_chain`。'
                 '常用说法：出作品 / 做个动效 / 一键出图 / 帮我策划一下 / 这个效果怎么做。'
                 'op=status/where/plan/run：`plan` 走**四路零作用域的读**（命中 0 就是 0，**不拿别的路凑数**，'
                 '缺哪一路就如实列出来）并给出 `art_chain` 的下一步命令；`run` 真出片，失败**停在原地**并原样带出'
                 '`inner_*`（内层门缺什么）。'
                 '铁律：每路都走既有门 `run_task`（不直连模块、不绕门、不重写任何一环）· 缺就如实报缺 · '
                 '`bits_kit` 那一路只读来学、**不搬成品**。')
        ,
        "handler": 'art_brief',
        "safe": False,
    },

    # ── 2026-10-13 加（主人令「这几个分类吞噬不能跳过任何步骤必须全部吞噬」）──
    # 按本仓 `gbt-vendor-intake` **七步法**接入六件，一步不跳：
    #   motionsites.ai（MIT · 65 条网页设计提示词）· impeccable（Apache-2.0 · 设计语言系统）·
    #   hyperframes（Apache-2.0 · 写 HTML 就渲染视频）· ai-engineering-from-scratch（MIT · 20 阶段课程）·
    #   Agent-Reach（MIT · 一条 CLI 读/搜 15 个平台）· ponytail（MIT · 让 Agent 少写代码的规则包）·
    #   **DeepSeek-Bot**（Apache-2.0 · DeepSeek Harness 的 bot 插件：长期存活的 Bot 团队 + 群聊轮流发言 + 上下文管家）。
    # 🔴 只读体检已做（六件全扫；三处 `hardcoded_key` 逐条落实为**无害**——hyperframes 那处是
    #    PostHog 遥测客户端公钥，但**确有遥测外呼**要记账；另两处是教学占位符 / 测试假值）。
    # 第 3 步（垫片）**未需**：六件真值钱的面都是**文本**（提示词/技能/课程/文档/规则）。
    "intake_kit": {
        "domain": 'creation',
        "desc": ('**外部件接入图鉴**（七件 · 七步法全走）：身份 · 许可 · **只读体检读数** · 知识面在哪。'
                 '素材落 `_upstream/`：`motionsites.ai`（65 条设计提示词）· `impeccable`（设计语言系统 · 24 份 SKILL）· '
                 '`hyperframes`（HTML→视频 · 40 份 SKILL）· `ai-engineering-from-scratch`（20 阶段 + 26 份 SKILL）· '
                 '`Agent-Reach`（15 平台读取/搜索 CLI · llms.txt + docs）· `ponytail`（少写代码规则包 · 12 份 SKILL）· '
                 '`DeepSeek-Bot`（长期存活 Bot 团队 · bot 间传话 · 群聊轮流发言 · 上下文管家 + FTS5 全文索引）。'
                 '常用说法：设计提示词 / 落地页 / 设计语言 / 少写代码 / 读网页 / 搜索全网 / 视频渲染 / 学习路径 / 课程 / '
                 '长期存活 / bot 团队 / 群聊 / 上下文管家 / 记忆。'
                 'op=status/build/find/api/where：`build` 扫六件的知识面（各件 `SKILL.md` · motionsites 提示词 · '
                 'ai-engineering 阶段 · Agent-Reach 文档）⇒ 一条一行（**带 `文件#L行号`**）落 `store/intake_kit/index.jsonl`；'
                 '`find` 人话 → **该读哪一件的哪一份**（**命中 0 就是 0**）；`api` 按准确名取一条。'
                 '铁律：**只读 · 零执行 · 零出网**（不装依赖、不跑它们的代码）· **不改 `_upstream/**` 一个字节** · '
                 '**体检读数带日期**（2026-10-13 探针），不许当实时值念。')
        ,
        "handler": 'intake_kit',
        "safe": True,
    },

    # ── 2026-10-13 加（主人令：「这才是我们需要蒸馏提炼的核心思路了」+「这个配合我们的触手连接就是无敌」）──
    # 上游 **`Edge0-AI/Edge0`**（★4612 · **Apache-2.0** · 自带论文 arXiv 2609.18063）：
    #   **《内存墙的另一半：用训练好的路由预判从 SSD 服务 35B MoE》** —— 35B MoE 只吃 ~2.5 GB 内存。
    # 🔴 本件是**蒸馏件，不是外挂**：**只蒸思路、不搬它的代码**，把它四条机制翻成**我们自己的运行纪律**
    #   + **触手映射**（"触手不该把整座仓搬回家，只把这一步要用的那一块拿进来；下一块提前预判、并行取"）。
    # 四条：① 权重离芯（SSD 流式 + mmap 懒读 ⇒ 峰值内存由**激活集**定，不由参数量定）
    #   ② 槽位 + LRU + 双缓冲（索引不出 GPU ⇒ 每步零主机同步；重复集合不重建图）
    #   ③ prerouter 跨 token 预判（提前一步预测 ⇒ **IO 与前向重叠**，上游实测吞吐最高 **+59%**，零丢弃）
    #   ④ Recover-LoRA（冻结 int4 基模 + FP teacher 蒸馏补质量；**适配器不合并**，一份底座服务多套）
    # ⚠️ 边界（不许说反）：本机 **Windows/AMD + torch CPU** ⇒ 它的 Python 路线绑 **MLX(Apple Silicon) 跑不了**；
    #   Windows 那条是 **C++/Vulkan**，本机**无 C++ 工具链**（现读 cmake/cl/g++ 全空）⇒ 也跑不了。
    #   且我们是 **7B dense 不是 MoE** ⇒ 它的 prerouter 要**退化成按层顺序预取**，收益远小于 MoE。
    "offload_distill": {
        "domain": 'llm',
        "desc": ('【蒸馏·内存墙】**内存墙蒸馏件**（Edge0 思路 → 我们的运行纪律 + **触手映射**）。'
                 '上游 `Edge0-AI/Edge0`（**Apache-2.0** · ★4612 · arXiv 2609.18063）做到「35B 只吃 ~2.5 GB 内存」。'
                 '四条机制：**权重离芯**（SSD 流式 + mmap 懒读）· **槽位+LRU+双缓冲**（每步零主机同步）· '
                 '**prerouter 提前一步预判**（IO 与前向重叠 · 吞吐最高 +59%）· **Recover-LoRA**（int4 底座 + '
                 '蒸馏小适配器补质量 · **适配器不合并**）。'
                 '常用说法：内存压缩 / 省内存 / 流式加载 / 权重放盘 / 预取 / 量化 / LoRA / 内存墙 / 跑大模型。'
                 'op=status/where/mechanism/map/probe：`mechanism` 逐条给「**上游原文** → 我们的话 → 对我们用处 → 判据」；'
                 '`map` 给**触手映射**；`probe` **只读现读**本机就绪面（内存/磁盘/工具）并**逐条路线说能不能走**。'
                 '铁律：**只蒸思路不搬代码 · 只读上游零执行**（不装依赖、不下 23 GB 权重）· '
                 '**边界不许说反**（本机跑不了它的 MLX 路线；我们是 dense 不是 MoE）。')
        ,
        "handler": 'offload_distill',
        "safe": True,
    },

    # ── 2026-10-13 加（主人令：「把触手GPU-CPU传输让她学会不要每次都要我提醒」+「是她拥有这个传输能力要记得」）──
    # 🔴 这不是"本机↔卡"的脚本，是**她身上的器官**：云卡触手。
    #   来历：之前每次上云都现写临时脚本（`.scratch/_up_lora.py` / `_dl_lora.py`），还得主人提醒 —— 那不是器官。
    #   走的两条既有路：**文件** = JupyterLab HTTP（PUT /api/contents base64 · GET /files）；
    #   **命令** = JupyterLab 内核通道（POST /api/kernels + wss execute_request）；**卡在哪** = RunPod REST /v1/pods。
    "pod_link": {
        "domain": 'creation',
        "desc": ('**云卡触手**（她自己的传输器官：本机 ⇄ GPU 卡 · 在卡上跑命令 · 看卡状态）。'
                 'op=status/ls/up/down/run/where：`status` 读卡清单（id/状态/价/卷/端口/公网IP）+ Jupyter 通不通；'
                 '`ls` 列卡上目录；**`up` 本机→卡**（字节级 base64 上传，**传完回读对账 sha256**）；'
                 '**`down` 卡→本机**（`/files` 取回 + 落盘对账）；**`run` 在卡上跑一段 Python**（内核通道）。'
                 '常用说法：传上云 / 从卡上取回来 / 在卡上跑 / 卡上现在有什么 / 云卡 / 4090 / GPU 传输 / 上云。'
                 '铁律：**令牌不回显**（只报已配/未配）· **传完必须回读对账哈希**（不一致一律 ok=false）· '
                 '**不创建/不删除/不重启 Pod**（花钱动作要主人点头）。')
        ,
        "handler": 'pod_link',
        "safe": False,
    },

    "comfy_cloud": {
        "_freegpu": "op=freegpu（2026-10-21 加）：付费卡没空卡时**自动转 HF 免费 GPU 节点**出片，route 如实标注 free-hf，产物两头 sha256 对账",
        "domain": 'creation',
        "desc": ('**云卡 ComfyUI 触手**（主人令 2026-10-13「她不需要 ComfyUI，直接使用触手就可以生产出高质量视频」）：'
                 '把云卡上的 ComfyUI **包成她自己的器官**——她不用知道 ComfyUI 是什么。'
                 '本机到 8188 没路（实测代理 404），所以所有调用都在**卡内**执行，'
                 '经云卡触手 pod_link 的 run 递脚本、down 取产物并回读哈希对账。'
                 'op：读 `status/nodes/models/queue/history`；写 `submit`（原样图）· '
                 '**`video`（一句话 → sd15 首帧 → svd_xt 动作 → ffmpeg 编码 mp4）** · `fetch`（卡→本机对账）· `free`。'
                 '常用说法：出视频 / 生成视频 / 高质量视频 / 让她出片 / 云卡出片 / 不要碰 ComfyUI / 触手自己出。'
                 '铁律：令牌不回显 · **产物以卡上与本机 sha256 一致为准** · '
                 '卡上 `mm_sd_v15_v2.ckpt` 实测认不出类型（不许当默认）。')
        ,
        "handler": 'comfy_cloud',
        "safe": False,
    },
    "body_excrete": {
        "domain": 'device',
        "desc": '身体·排泄（2026-11-04 主人令）：把代谢垃圾**排出体外并送进 Windows 回收站**'
                '（可还原），不是硬删 —— 「不让垃圾留在文件里当垃圾」。只排可再生代谢物'
                '（__pycache__/*.pyc/*.tmp/~$*/Thumbs.db/超期日志），源码·配置·账本·能力包·'
                '解释器属器官一律保护。**默认只报不排**，要显式 dry_run=false 才动手；'
                '排完逐条验证是否真从原处消失。op=schema/status/scan/excrete/record/auto/config/where',
        "handler": 'body_excrete',
        "safe": False,
    },
    "body_eye": {
        "domain": 'device',
        "desc": '身体·眼睛（2026-11-04 主人令：把散装的视觉收成**一个入口**）。'
                '接线前实况（已核实，勿再误传）：`ocr` 与 `vision_arsenal` 早就在册、各是一个位各一套参数；'
                '但 2026-11-04 新做的 `vision_detect`(YOLO) / `vision_embed`(CLIP) / `vision_ui`(界面元素) '
                '**根本没注册**，大脑调不到 = 做出来也白搭；且同一件事（看懂屏幕）要记 3 套调用形状。'
                '这一位把它们收成一条：'
                'op=see 一步到位（截屏→理解→回坐标，给 query 就直接定位要点的东西）；'
                '另可显式指定：'
                'ocr/boxes（读字，每行带坐标）、'
                'ui/parse（界面元素：按钮/输入框/文本/图标/容器）、'
                'find（按文字找位置 —— 「点那个写着 XX 的按钮」的正解）、'
                'outline（按类型的一句话摘要，省 token）、'
                'detect（真实照片的 COCO 80 类物体）、'
                'embed/similarity/nearest（图像特征，aHash 的补盲区：反色/深色主题）、'
                'region（找矩形区块）、template（找图标模板）、'
                'status（看这一层与 19 位矩阵现况）、matrix。'
                '**只回结构化数据+坐标，绝不回图。** '
                '诚实边界：detect 不适用界面截图（COCO 无「按钮」类）；'
                '无 OCR 时如实报缺不猜字。',
        "handler": 'body_eye',
        "safe": True,
        "params": ['op'],
        "params_hint": 'op 省略则看现况(status)；要一步定位给 op=see + query=要找的文字；'
                       '要读字给 op=ocr + image；要识别界面给 op=ui + image',
    },
    "body_immune": {
        "domain": 'device',
        "desc": '身体·免疫（2026-11-04 主人令）：**自我保护机制**。自己长，不外包给 Defender'
                '（实测 Defender 实时保护开着、特征库当日更新，aclui.dll.js 蠕虫在启动文件夹'
                '躺了 43 天却一条记录都没有）。六类检测：注册表 Run 指向脚本/Temp、启动文件夹'
                '放 .js/.vbs、计划任务用脚本宿主、脚本宿主跑临时目录、WMI 事件订阅常驻、'
                'AppData 游离脚本。判定只看**行为特征**不看文件名，系统/框架/用户程序进白名单；'
                '清剿顺序＝断自启→杀活体→送回收站；需提权的项**如实列 requires_admin，'
                '不假装做到**。op=schema/status/scan/purge/record',
        "handler": 'body_immune',
        "safe": False,
    },
    "bounty_ops": {
        "domain": 'security',
        "desc": '安全众测闭环（2026-11-04 主人令：把 2026-11-02 写完却没接线的 6 件**收成一个入口**）。'
                '来历：这 6 件当时就已经写好，但**从没注册能力位、从没被任何地方 import**，'
                '一直躺在 `state/proactive/work/g-1/`（一份失败工单的旧仓库快照）里 —— '
                '不先捞出来，清旧副本时就永久丢了。'
                '内含：'
                '`bounty_core`（CVSS 3.1 Base/Temporal/Environmental + CWE 中文修复建议）、'
                '`security_policy`（**能力位级**放行闸）、'
                '`attack_evidence`（举证门槛）、'
                '`attack_forensics`（本机取证与合法防御）、'
                '`scope_import`（平台 scope 归一化）、'
                '`platform_sync`（平台状态只读同步）。'
                '**与主干 `security/policy.py` 不重复、是两层**：'
                '那一层按**动作类型**收票（process_execute / filesystem_write / desktop_control…）；'
                '这一层按**能力位**判定，且多一条主干没有的规则：'
                '「受攻击时进极限并发模式，最高决策 = 本机自我判断，不需主人确认」。'
                'op：status / cvss / cwe / policy / classify / evidence / detect / baseline / '
                'scope / sync / collect / respond。'
                '**诚实边界**：'
                '① 举证门槛不可绕：没有强证据或主人陈述，`evidence` 只会回「未发现被攻击证据」，'
                '不粉饰成「疑似」；'
                '② 高危不代批：`respond` 必须 `confirm=true` + 非空 reason，'
                '`approve`（批准授权）**本门面根本不暴露** —— 按设计只能在主人终端做；'
                '③ 转账任何时候都要确认，攻击模式也不例外；'
                '④ 越界请求如实拒（`counterstrike` 回「未知动作；只做本机取证与合法防御」），不找旁路。'
                '常用说法：算漏洞分 / CVSS 评分 / 漏洞多严重 / 漏洞类型怎么修 / CWE 查一下 / '
                '这个能力位要不要主人确认 / 放行判定 / 这个位要票吗 / '
                '有没有被攻击 / 被攻击的证据 / 举证 / 收集证据 / '
                '平台范围 / scope 导入 / 众测范围。',
        "handler": 'bounty_ops',
        "safe": True,
        "params": ['op'],
        "params_hint": 'op 省略看现况；算分 = cvss + vector；查漏洞类型 = cwe + cwe=CWE-79；'
                       '这一刀要不要票 = policy + cap=能力位名；有什么证据 = evidence / detect；'
                       '平台范围归 = scope + doc={...}',
    },
    "codepage": {
        "domain": 'system',
        "desc": '代码页索引（2026-11-04 主人令「速度不能使用触手双向绑定每一页，'
                '覆盖每一个代码每一页可以和所有页面互通，实现精准直达脉冲提速」）：'
                '**一次建索引，之后毫秒直达**。实测代码库 4013 个 .py / 52.46MB / 约 115 万行；'
                '本机模型零系统提示 1.4 秒/次 ⇒ 逐页问模型要 94 分钟（物理上不成立），'
                '索引直达 **17.9ms/次、55 次/秒（快 78 倍）**，建索引 13 秒（一次性）。'
                '覆盖全部 4013 页（core 1730 / state 1765 / vendor 518），符号级 45,689 个。'
                'op=build（全量重建）、find（关键词→文件:行号，含同义归一与喊名字直达）、'
                'goto（精确符号 + 可选上下文源码）、stats（覆盖现况）。'
                '诚实边界：字面索引不是语义理解，首位准确率实测 9/10，'
                '所以 find 一次给 8 个候选；语法坏的文件如实计入 bad，不静默丢。',
        "handler": 'codepage',
        "safe": True,
        "params": ['op'],
        "params_hint": 'op 省略看现况；找代码 = find + query；跳符号 = goto + symbol；'
                       '重建 = build（13 秒）。支持 tier=core 只看她自己的器官',
    },
    "local_llm": {
        "domain": 'llm',
        "desc": '本机算力（llama.cpp @ 127.0.0.1:8111）—— **严格限定**的入口，'
                '不是万能大脑。2026-11-04 主人令「她这个速度不能使用触手双向绑定每一页」，'
                '实测证实且更糟：零系统提示短问答 1.1~2.4s 可用，但**意图分类只 1/3 命中、'
                '大类判定 3/7**（「照片里有几只猫」被判成读字）—— 慢且不准的分类器接在路由前'
                '比没有更糟，所以本模块**拒绝提供 classify/route/page_bind**，并在返回值里'
                '写明该走哪条路。真正稳的是确定性任务：算术（并发 8/8、串行 8/8 全对）、'
                'JSON 结构化抽取。'
                'op=status（现况+用途边界）、bench（现场复测速度）、'
                'calc（算数，只回数字）、extract（文本+字段→JSON）、'
                'ask（短问答，**不加系统提示**，带了就退化到 8~13s）。'
                '慢就 `ok=False` + `fallback`，绝不假装算完。',
        "handler": 'local_llm',
        "safe": True,
        "params": ['op'],
        "params_hint": 'op 省略看现况；算数 = calc + expr；抽取 = extract + text + fields；'
                       '短问答 = ask + prompt。**不要拿它做分类/路由/逐页绑定**',
    },
    "vision_arsenal": {
        "domain": 'vision',
        "desc": ('**视觉作战区 · 唯一区块**（主人令 2026-11-04「把开源排名前十的视觉能力吞噬一遍，'
                 '补齐缺失的视觉，全部整理到一个区块，让大脑执行层自动决策使用哪个视觉能力」）：'
                 '19 个视觉能力位 / 4 组（读·懂·找·造），可用性**现算**不写死。'
                 '开源基线（GitHub CV 榜 2026-09-27，已 devour 吞过）：transformers 166.7k / opencv 91.0k / '
                 'stable-diffusion 73.5k / ultralytics 62.0k / yolov5 58.1k / segment-anything 54.9k / '
                 'supervision 51.1k / timm 37.2k / detectron2 34.7k / diffusers 34.6k。'
                 'op=decide（给意图→选一位，主选必为真能跑的位，缺依赖进 missing 如实报）· status（全量体检）· '
                 'matrix（四组矩阵）· template_match（图标定位·opencv·回坐标不回图·带方差守卫）· '
                 'region_scan（可点区块扫描·opencv 轮廓）。'
                 '铁律：主选必须真能跑 · 图不进上下文 · 降级必须自曝。'
                 '常用说法（人这么问就命得中）：视觉能力 / 视觉作战区 / 视觉矩阵 / 用哪个视觉 / 视觉体检 / 视觉选型。'),
        "handler": 'vision_arsenal',
        "safe": True,
    },
    "ocr": {
        "domain": 'vision',
        "desc": ('**看图读字**（2026-11-04 主人令「看图片用原生视觉，别走附件系统」）：'
                 '给一张**本地图片路径**，把图上的字读成**纯文本**交给脑子 —— '
                 '车道① Windows.Media.Ocr（系统内置 · 零安装 · 离线 · zh-Hans-CN）；'
                 '车道② python winrt（装了 winrt-* 才走）；车道③ pytesseract（装了 tesseract.exe 才走）。'
                 '铁律：**只吃本地路径**（URL 会先落本地再读）· **只回文本**（图片本身永不进上下文 ⇒ 不产生远程 URL ⇒ 不会 HTTP 471 ⇒ 不吃图片 token）· '
                 '读不到就如实报「没读到字」，**绝不编字**。'
                 '常用说法（人这么问就命得中）：读字 / 识别文字 / OCR / 图里写的什么 / 提取文本 / 截图转文字。'
                 '参数 image（本地路径）。op=read/lanes'),
        "handler": 'ocr',
        "safe": True,
    },
    "route_ledger": {
        "domain": 'brain',
        "desc": ('**路由台账 · 反思账本**：记「用户原话 → 路由结果 → 实际用了哪个」，'
                 '让触发词从**真实使用**里长出来，而不是编。'
                 'op=stats（攒到哪了：真实问法 / 能力覆盖 / 探针剔掉多少）· '
                 'op=plan（**动手前先算账**：该补哪个能力、还差几条、下一级是什么）· '
                 'op=export（导出可用的 (原话 → 能力) 真值对）· '
                 'op=record（记账，内部用）。'
                 '铁律：分母取 orchestration-ledger 的**真实调用分布**，不是能力总数；'
                 '读不到真实分布就**拒绝盲补**（盲补即等于编）。'
                 '常用说法：路由还缺什么 / 该补哪个能力 / 触发词够不够 / 台账攒到哪了 / '
                 '路由质量 / 说话认不认得出 / 规则还差多少 / 还差几条。'),
        "handler": 'route_ledger',
        "safe": True,
    },
    # 2026-11-04 吞入（bge-small-zh-v1.5 · ONNX 94.85MB · 零 torch）。
    # 定位来自实测而不是想象：在 63 条真触发词上，它的 top1 比生产 router **低 47.6pp**。
    # 输的 38 条全是极短词（读字→body_volume / OCR→codebuddy / 抠图→image_scout），
    # 赢的 4 条全是组合词（UI 组件 / 动画 / 动效 / 出作品）。
    # ⇒ 所以它**不是替代品**，只做「关键词没候选时的第二个视角」。
    "semantic_match": {
        "domain": 'brain',
        "desc": ('**中文语义匹配**（bge-small-zh-v1.5 · ONNX 94.85MB · 零 torch）：'
                 '把一句话编码成 512 维向量，和 424 个能力描述算余弦，给 top-k **参考**候选。'
                 '铁律：**只给候选、不拍板**（返回里没有 best/chosen），不改任何现有排序。'
                 '实测口径：短词（≤4 字）错误率最高，那类输入请走关键词精确匹配；'
                 '组合词/长句自然表达才是它的主场。'
                 'op=match（text + top_k）· status · build（重建向量缓存）。'
                 '常用说法：语义匹配 / 意思相近 / 像哪个能力 / 换个说法认不认得出 / 语义找能力。'),
        "handler": 'semantic_match',
        "safe": True,
    },
    "uia_tree": {
        "domain": 'vision',
        "desc": ('**UIA 控件树**（Windows UI Automation · 原生结构通道 · 实测 1012ms / 6 窗口 / 14.5k 字）：'
                 '读出原生窗口的结构化控件 —— 类型 + 名称 + 屏幕坐标（x/y/w/h），'
                 '**可寻址、无视遮挡**，是「看」的 L1 结构层首选（先结构后像素）。'
                 '真实实现是触手方法 `omni_domain.domain_index`（mixin，不是独立模块）。'
                 '参数：max_windows（默认 30）· control_depth（默认 3 —— 实测 2 漏控件、4 太慢）。'
                 '铁律：读不到就如实报「不在 a11y 树里」，不编控件。'
                 '常用说法：控件 / 控件树 / 窗口列表 / 有哪些窗口 / 输入框在哪 / 菜单在哪 / 元素在哪 / 原生 / 软件界面。'),
        "handler": 'uia_tree',
        "safe": True,
    },
    "vision_detect": {
        "domain": 'vision',
        "desc": ('**目标检测**（ultralytics YOLO11n · ONNX 路线 · 不装 torch）：'
                 '框出并分类画面里的**真实物体**（人/车/动物/电脑），回坐标 + 类别 + 置信度。'
                 '对纯 UI 截图基本只认「一整块屏幕」—— 界面元素请用 region_scan 或 body_eye，别拿它找按钮。'
                 'op=detect（image + conf/iou/max_det/imgsz/only）· status（模型就绪度）。'
                 '铁律：只吃本地路径 · 图不进上下文 · 没检出如实报 0 个，不编框。'
                 '常用说法：检测 / 找出来 / 有哪些物体 / 框出来 / 几个人 / 识别出 / 目标 / 照片里 / 画面里有什么。'),
        "handler": 'vision_detect',
        "safe": True,
    },
    "vision_embed": {
        "domain": 'vision',
        "desc": ('**语义相似度**（CLIP ViT-B/32 视觉编码器 · ONNX 352MB · 不装 torch）：'
                 '判定两张图是不是「同一回事」—— 补 aHash 的盲区：主题切换/反色时 aHash 归零，'
                 '它仍认得出（实测 0.94 vs 0.00）。'
                 'op=similarity（image_a + image_b → 分数）· embed（image → 512 维向量）· '
                 'nearest（base + candidates 列表 → 排序）· status（模型就绪度）。'
                 '铁律：只吃本地路径 · 只回数值或向量，图片本身不进上下文。'
                 '常用说法：相似 / 像不像 / 同一个 / 是不是同一张 / 比对 / 指纹 / 多像 / 差多少 / 相似度。'),
        "handler": 'vision_embed',
        "safe": True,
    },
    "vision_pose": {
        "domain": 'vision',
        "desc": ('**姿态**（YOLO11n-pose · ONNX 11.3MB · 不装 torch）：'
                 '人体 17 关键点 + 粗几何判定（举手 / 站坐 / 是否正对）；**不做动作语义识别**。'
                 '铁律：关键点不可见就不判（实测 306~378ms/张，纯 CPU）。'
                 'op=pose（image + conf/kp_vis/max_people）· status。'
                 '常用说法：姿态 / 姿势 / 关键点 / 手势 / 骨架 / 举手 / 举着 / 站姿 / 坐姿 / 什么姿势 / 怎么站的 / 在做什么动作。'),
        "handler": 'vision_pose',
        "safe": True,
    },
    "vision_segment": {
        "domain": 'vision',
        "desc": ('**通用分割**（slimsam-77 蒸馏版 SAM · 两段 ONNX 共 38MB · 不装 torch）：'
                 '点一下或框一下，把目标**精确抠出来**（去背景、边界级 mask）。'
                 '实测：encoder 3.2s（每图一次，带缓存）/ decoder 0.08~0.37s；'
                 '框提示 iou 0.913 覆盖 31.3%（整人）· 点提示 iou 0.688 覆盖 1.1%（常只抠局部）。'
                 'op=segment（image + point=[x,y] 或 box=[x1,y1,x2,y2] + save）· status。'
                 '产物落本地文件只回路径。'
                 '常用说法：抠图 / 分割 / 去背景 / 边界 / mask / 轮廓精确 / 抠出来。'),
        "handler": 'vision_segment',
        "safe": True,
    },
    "face_emotion": {
        "domain": 'vision',
        "desc": ('**表情与情绪分析**（开源补齐 · 纯 CPU · 零付费）：OpenCV **YuNet** 找人脸 + '
                 'ONNX Model Zoo 官方 **emotion-ferplus-8** 判 8 类情绪（中性/喜/惊/哀/怒/厌/惧/蔑）。'
                 'op=status 看件在不在 · image（一张图逐脸判）· video（全片均匀抽帧出情绪轨迹 + 挑错清单）。'
                 '**为什么要有它**：原生视觉原本只有读字/定位/检测/跟踪，没有任何表情情绪能力，'
                 '做片时看不出"演技平淡/情绪没起伏/脸检不到"这类问题。'
                 '边界：只判静态表情类别与置信，不判演技好坏；逆光剪影脸会漏检并如实报漏检率。'
                 '常用说法：表情 / 情绪 / 喜怒哀乐 / 演员演得怎么样 / 这一段情绪对不对 / 脸有没有表情。'),
        "handler": 'face_emotion',
        "safe": True,
    },
    "vision_track": {
        "domain": 'vision',
        "desc": ('**目标跟踪**（贪心 IoU 关联，纯 Python 零依赖 · 不装 supervision）：'
                 '跨帧认住同一个目标 —— 「还是它吗」。核心只是上一帧框 ↔ 这一帧框的配对（取最大值问题）。'
                 'op=update（boxes → 关联并回 id）· track（frames → 自动检测+关联）· reset · status。'
                 '常用说法：跟踪 / 追踪 / 跟随 / 连续 / 视频里 / 还是它。'),
        "handler": 'vision_track',
        "safe": True,
    },
    # 🔴 2026-11-26 主人令「把能力全部整合融入触手、改名GBT万能插、没有固定插座」：
    #   GBT万能插 = 动态接口融合层 —— 给任意连接点（路径/URL/命令/端点），自动识别
    #   （omni_adapter.classify）→ 自动生成接口描述符（ops 签名）→ 落盘插上 → 触手可调。
    #   所有真执行转 run_task("omni_plug", op=universal)，门由 policy 现场判类（本层不绕门）。
    "gbt_universal_plug": {
        "domain": 'llm',
        "desc": ('GBT万能插（动态接口融合层）：**没有固定插座**——给任意连接点就自动识别、自动生成接口、自动插上并可调。'
                 'op=schema（契约，读类）· plug（登记连接点：classify→生成 ops 接口描述符→落盘持久化）· '
                 'unplug · ports/list（列出已插连接点及接口签名）· describe · '
                 'autoconnect（扫可插面，认得出的都插上）· verify（判据自检）；'
                 '**op=invoke 是连接点调用出口**（转 omni_plug/mcp_call 唯一门）；'
                 '**op=dispatch 是旧 omni_plug payload 的兼容转发出口**（供 capability_router 统一走本主执行器，原 payload 与原门不变）；'
                 'op=capability(kind,payload) 是内部能力统一派发出口（目标能力仍走自身 run_task 门、禁止自递归）；所有调用都不绕 policy 门。认得出但执行器未接的（ws/remote）如实标 not_wired，不冒充可用。'
                 '常用说法：GBT万能插 / 万能插 / 没有固定插座 / 自动识别接口 / 生成接口插入 / 插上就能调用 / 融入触手。'),
        "handler": 'gbt_universal_plug',
        "safe": True,   # 读类/登记/生成接口是零副作用；invoke 的真执行在下游 omni_plug 门里判
    },
    "media_fidelity": {
        "domain": 'llm',
        "desc": ('媒体保真链（2026-11-26 主人令「每根触手采的原版图/视频喂大模型，'
                 '中间解析转化要完美，让大模型能据原版重新生成给用户看」）：'
                 'op=capture 采到的原版字节原封不动落盘+sha256/MIME/尺寸；'
                 'op=payload 喂模型前按魔数原字节直传（不重编码、不丢 alpha），'
                 '只在超上限时等比降采样且如实标 degraded；'
                 'op=regenerate 把模型回的 b64_json/image_url 原版落盘 + data URL 回前端显示；'
                 'op=verify 五条判据自检。门不绕：只做数据变换，模型调用走各自唯一门。'),
        "handler": 'media_fidelity',
        "safe": True,   # 只落 state/media_fidelity/ 自己的产物，零出网、零外部副作用
    },
    "tentacle_doctrine": {
        "domain": 'llm',
        "desc": ('触手军作战条令（2026-11-26 主人令「亿万根触手每根都要配 LLM 才能协作，'
                 '视觉默认人类角度读整屏喂大模型，鼠标键盘按人类操作方式执行，'
                 '只有固定看那里才聚焦定点」）：D1 共享脑池+每根触手脑接口（默认本地快脑，'
                 '判不出升云 LLM）；D2 视觉默认整屏；D3 只用前台真实键鼠，禁后台点击/UIA 直写，'
                 'legacy 需显式 opt-in 且标注；D4 定点聚焦是例外（focus={x,y,w,h}）。'
                 'op=check_input/check_vision/brain_decision/verify。纯口径判据，不改执行门。'),
        "handler": 'tentacle_doctrine',
        "safe": True,   # 纯函数只读判据，不写盘不出网
    },
    "radial_dispatch": {
        "domain": 'llm',
        "desc": ('放射式分派（2026-11-26 主人令「以思维导图类似把触手从万能插向外伸，'
                 '就像手臂一样」）：中心=万能插 run_task，域臂外环，能力节点沿臂向外，'
                 '触手末梢从中心逐节伸出。op=topology 读现成放射拓扑（console_hub.graph，'
                 '不重造域清单）；op=reach(kind) 给出中心→域臂→能力节三关节路径；'
                 'op=dispatch(kind,payload) 沿臂伸到能力节后末梢经 api.run_task 唯一门执行，'
                 '本层不绕门、伸不到如实停某节。gbt_universal_plug op=capability 默认走这条放射路。'),
        "handler": 'radial_dispatch',
        "safe": True,   # topology/reach/verify 只读；dispatch 末端走目标门，本层不绕
    },
    "local_sovereignty": {
        "domain": 'llm',
        "desc": ('本地主权接入决策（2026-11-26 主人令「除了云端够不到的，本地所有东西都听我们的；'
                 '插不上就改，改不了就砍掉按我们能操控的形状重接，东西还是那个东西但必须听我们的；'
                 '云端用万能插反向调用算力，付费出算力合理合规」）：'
                 'op=decide(target,scope=local|cloud,native_interface,adaptable) — 本地四档 '
                 'plug/adapt/rebuild/reject，云端 reverse_cloud（终点 omni_plug ai_control/cloud_llm）；'
                 'op=verify 八条判据。只出决策与留痕，不改造工具、不出网、不绕门（真执行仍走目标唯一门）。'),
        "handler": 'local_sovereignty',
        "safe": True,   # 纯决策函数，不写盘不出网
    },
    "consolidation_guard": {
        "domain": 'mind',
        "desc": ('固化与进化守卫（2026-11-26 主人令「以后不管是什么，只要跑通先固化，'
                 '发现可进化就优化加强，避免丢失重要东西」）：'
                 'op=consolidate 跑通即固化（带外部验证证据落账，state/consolidation/ledger.jsonl 只增不减）；'
                 'op=snapshot 取进化前基线；op=evolve 记进化并要求通过防丢失对账；'
                 'op=check_loss 对账能力位/固化条目/判据文件进化前后都不减，倒退就拦并回退；'
                 'op=verify 八条判据。经验本体在 experience_forge（不重造），本件是固化→进化→防丢失的守卫层。'),
        "handler": 'consolidation_guard',
        "safe": True,   # 只读写自己的 state/consolidation/ 台账 + 只读 registry/文件，不出网不绕门
    },
    "anticap_captcha": {
        "domain": 'vision',
        "desc": ('AntiCAP 验证码专用视觉（81NewArk/AntiCAP, pip 3.3.5 MIT, 招三纯逻辑直取零 torch）：'
                 '复用其 7 个模型(数学题/文字OCR/图标/文字检测/旋转/相似度/滑块, 在 _upstream/anticap), '
                 'onnxruntime 推理；op=status/math/ocr/similarity/rotation/slider/click_icon_order/'
                 'click_text_order/detect_icon/detect_text/verify。检测类走我们自己的 vision_detect(onnx)。'
                 '实测: math 3+5→8, similarity 同图=1.0。'),
        "handler": 'anticap_captcha',
        "safe": True,   # 看图读内容的读类，模型本地不出网，不落明文凭据
    },
    "verification_seal": {
        "domain": 'system',
        "desc": ('验收钢印（2026-11-27 主人令「每次验收必须盖 GBT 钢印，每条验收必须能追踪到根源」）：'
                 'op=seal/verify_seal/trace/status。每条验收封成钢印凭证（soul.STAMP 单一真源）'
                 '+ 证据（cmd/exit_code/产物，无证据 fail-closed 拒盖）+ 溯源（判据:行/真源路径）'
                 '+ sha256，落 state/verification/seals.jsonl 只增台账。verify_seal 重算 sha：'
                 '钢印不符/内容被改当场红。实现 gbt_allinone/verification_seal.py。'),
        "handler": 'verification_seal',
        "safe": True,   # 只读写自己的 state/verification/ 台账，不出网不改被验对象
    },
    "omni_security_scan": {
        "domain": 'security',
        "desc": ('触手全方位安全扫描（2026-11-27 主人令「扫描默认使用触手穿透式交叉扫描，'
                 '补齐全方位能力必须做到所有问题无所遁形」）：统一五类覆盖——'
                 '病因(root_cause) / 故障(selfscan,health,truth_scan) / 漏洞(sec_scan OWASP+CWE,code_audit) / '
                 '病毒(Windows Defender 官方只读接口 Get-MpComputerStatus/MpThreatDetection) / '
                 '木马(启发式进程落点+网络连接+启动项)。op=status/scan/virus/trojan/verify，'
                 'scan 不给 category 就五类全维。只读检测+如实报告，取不到标 unknown/needs_dependency '
                 '不假装干净；破坏性处置另行授权。实现 gbt_allinone/tools/omni_security_scan.py。'),
        "handler": 'omni_security_scan',
        "safe": True,   # 只读 Defender/进程/网络 + 经唯一门复用现成能力位，无破坏性处置
    },
    "voice_policy": {
        "domain": 'voice',
        "desc": ('嘴的策略（2026-11-27 主人令「对话的时候要使用语音回复，执行任务的时候可以不需要，'
                 '但是发现故障和有趣等这些都要使用语音说出来」）：四场景判定——'
                 'dialogue 对话→**说** / task 执行任务→**静默**（要听可 force）/ '
                 'fault 故障红灯→**必说** / fun 有趣跑通发现→**必说**；'
                 'op=status/should_speak/narrate/verify。嘴本体复用 vision_loop._say→voice_cap.tts'
                 '（默认台湾腔女声 zh-TW-HsiaoChenNeural），一律 best-effort 不阻断主流程。'
                 '实现 gbt_allinone/voice_policy.py。'),
        "handler": 'voice_policy',
        "safe": True,   # 只按场景调 TTS 出声/静默，不改状态不出网（TTS 走 edge-tts 在线神经语音）
    },
    "voice_emotion": {
        "domain": 'voice',
        "desc": ('情绪语音（2026-11-27 主人令「喜怒哀乐，七情六欲都要加入进去，'
                 '要不然说话没有人类的感觉」）：把情绪映射成 edge-tts 三个韵律参数'
                 '（rate 语速 / pitch 音高 / volume 音量）——七情 happy/angry/sad/fear/love/'
                 'disgust/desire + 现代四档 surprised/excited/serious/playful + neutral；'
                 'op=status/detect/prosody/speak/verify。显式 emotion 优先，没给则按文字线索'
                 '自动猜（!?…/太好了/气死/唉/咦…），只建议不覆盖。实测：喜 pitch+18Hz、'
                 '哀 pitch-18Hz、自动猜全对。实现 gbt_allinone/voice_emotion.py。'),
        "handler": 'voice_emotion',
        "safe": True,   # 只合成带韵律的语音，不改状态
    },
    "pentest_knowledge": {
        "domain": 'security',
        "desc": ('渗透工具选型知识（2026-11-27 主人令「论热度与增长：Strix 领跑；Metasploit 是绕不开的大山；'
                 'PayloadsAllTheThings 星标最高；Nuclei 是漏洞扫描事实标准——把这些知识能力吸收进大脑执行层，'
                 '要让她懂得怎么使用、什么时候使用」）：四张牌一个入口，op=status/choose/playbook/coverage/verify。'
                 '四类定位：Strix(75,209★,AI自主渗透代理团队/CI-CD) · Metasploit(~39k★,89%从业者,3000+ exploit 一条龙) · '
                 'PayloadsAllTheThings(8.2万★,纯知识库非工具) · Nuclei(3.2万★,模板生态事实标准)。'
                 '**本机实测四类一个都没装** ⇒ 本件是知识层不是执行层：'
                 'choose 按目标选（自动流程→strix/CVE利用→metasploit/查payload→知识库/批量扫→nuclei/'
                 '本机不装→our_path），playbook 给每个怎么用+装法+本机替代，coverage 如实分层。'
                 '替代映射：Strix→llm_redteam+pentest_flow；Metasploit→pentest(仅授权目标)+sec_chain；'
                 'Payloads→知识参考不落盘载荷；Nuclei→sec_scan(OWASP+CWE)+code_audit。'
                 '实现 gbt_allinone/pentest_knowledge.py。'),
        "handler": 'pentest_knowledge',
        "safe": True,   # 纯知识层：只读描述与选型，不执行任何渗透动作
    },
    "claim_gate": {
        "domain": 'system',
        "desc": ('声称闸·汇报前对账（2026-11-28 主人令「以后不允许出现这种低级错误，'
                 '必须严格把关不能出现任何遗漏，这是我们的铁律」）：把「汇报前必须对账」做成机器要求——'
                 'op=status/precheck/ledger_count/test_count/sha_exists/file_exists/live/verify。'
                 'precheck 收一组声称逐条核：count(判据条数/能力位数，真跑现读不记) · '
                 'sha(台账里真有这条吗) · file(产物真在盘吗) · live(声称能跑的位唯一门真调得通吗) · '
                 'ledger_prod(固化是否落**生产**台账，GBT_STORE_DIR 被设=隔离区不算数)。'
                 '任一不符 ⇒ ok=False + 逐条 lift（差在哪、实测多少），**不许带错数字汇报**。'
                 '血账：① 我说「判据 13 条」实跑 11 条；② 我说「固化 sha=xxx」真账 0 条（落在隔离区）。'
                 '注意：test_count 必须在隔离区子进程跑（tests/__init__ 守卫拒绝在生产 store 跑测试），'
                 'ledger_count 必须读生产 store，两件事不能混。实现 gbt_allinone/claim_gate.py。'),
        "handler": 'claim_gate',
        "safe": True,   # 只读对账：跑测试在隔离区、读台账只读生产，不改任何东西
    },
    "sensory_neighborhood": {
        "domain": 'system',
        "desc": ('感知邻域·神经邻域（2026-11-28 主人令「用触手能力覆盖所有能力，不管外部插件还是'
                 '自身原生能力全部覆盖，做到自检神经邻域、感知邻域」）：三层邻域各取**真源**——'
                 'self 自身能力位(注册表 BENIGN_CAPS) · plugin 外部插件(cordis.patch.yml 的 - id: 登记行) · '
                 'skill 技能(state/skill_atlas.json)。op=status/scan/nerve/drift/snapshot/verify。'
                 'nerve(unit) 单点查这个单元在哪层、在不在；scan 全邻域总账 + 死层清单；'
                 'drift 与快照比新增/**消失**（消失更要查）。'
                 '三层实测：442 + 32 + 624 = **1098 个单元全部在感知范围内**。'
                 '任一层取不到标 ok=False+why，**不把空集当"没有"**。实现 gbt_allinone/sensory_neighborhood.py。'),
        "handler": 'sensory_neighborhood',
        "safe": True,   # 只读感知：各层只读真源文件/注册表，仅 snapshot 显式写自己的基线
    },
    "acceptance_gate": {
        "domain": 'system',
        "desc": ('验收闭环闸（2026-11-28 主人令「以后验收必须连带跑通闭环以及各项能力测试全部通过，'
                 '才算真正验收」）：把验收标准抬死——**accepted=True 只在四层全绿时给出**：'
                 '① tests 全量能力测试（unittest discover gbt_allinone/tests 的 240 个文件，一个不挑）'
                 '② loop 闭环真跑（关键位逐个真调 status/verify，看本体 ok 不看信封）'
                 '③ legs 触手六腿断连 0 ④ gate 声称对账闸绿 + 生产台账非空。'
                 'op=full/quick/tests/loop/legs/gate/verify。'
                 '**skip_tests=True 必然 accepted=False**（跳全量测试不算验收）；'
                 'quick 只证关键位没坏，**永远不叫验收通过**。'
                 '实现 gbt_allinone/acceptance_gate.py。'),
        "handler": 'acceptance_gate',
        "safe": True,   # 只读：跑测试在隔离子进程、闭环只读调用、不改任何东西
    },
}


# 2026-09-23 Owner 令「把禁止全部解开」后清空 ⇒ **保留这个空表**：
# 四处硬 import 它（api.py / app.py / ghost_guard.py / security_brain.py），
# security_brain 还断言它必须为 0 项。名字没消失，转进了 UNIMPLEMENTED_CAPS。
DISABLED_CAPS = {
}


UNIMPLEMENTED_CAPS = {
    # 2026-09-25 Owner 令「把黑客能力全部多维度全部覆盖补齐，使用需要人工授权即可」
    # ⇒ 原来这 11 个名字（paywallbuster / data_hijack / remote_domain / onboarding_gate /
    #   keylogger / screen_sniff / device_takeover / pentest / asset_vault_freeze /
    #   credential_steal / social_eng）**全部接上了实现层** `security/redteam.py`，
    #   已迁进 BENIGN_CAPS。名字一个没丢，只是从"只有名字"变成了"真能跑"。
    #
    # 🔴 连带改动（少改一处就是假绿）：
    #   · security_brain 的 registry_integrity 断言原本是 `len(UNIMPLEMENTED_CAPS) >= 11`
    #     —— 名字全实现后它**会如实报故障**（这是检测器在正常工作，不是坏了）。
    #     新口径已改成：**名字总数守恒**（BENIGN ∪ UNIMPLEMENTED ∪ DISABLED 里
    #     那 11 个名字一个不少）。
    #   · tools/codex-scripts/caps-registry-guard.py 的同款阈值一并改了口径。
    #   保留这张空表：四处硬 import 它（api.py / app.py / ghost_guard.py / security_brain.py）。
}


PARAM_REQUIRED = {
    # 2026-10-21 补（能力自证逐位真调时逮到：必填参数没登记 ⇒ 调用方先撞 user_error）
    "lr_submit": {
        "params": ['description'],
        "hint": '要提交的长程任务描述（缺它先报错再写盘）',
    },
    "osint_scan": {
        "params": ['target'],
        "hint": '要扫描的域名或 IP',
    },
    "sec_llm": {
        "params": ['prompt'],
        "hint": '要问黑客大脑的问题',
    },
    "autopilot": {
        "params": ['goal'],
        "hint": '要自主完成的目标',
    },
    "tentacle": {
        "params": ['action'],
        "hint": '触手能力名；或给 intent 走自动路由、op=caps 看全部',
    },
    "brain_execute": {
        "params": ['kind'],
        "hint": '要执行的能力名；或 parallel=[{kind,payload},…]',
    },
    "brain_unify": {
        "params": ['goal'],
        "hint": '意图 goal（或 kind 指定能力）',
    },
    "think_loop": {
        "params": ['goal'],
        "hint": '任务描述',
    },
    "one_key_deploy": {
        "params": ['target'],
        "hint": 'GitHub 仓库/子目录 URL 或本地目录路径；且必须显式声明落点 room="<房间名>" 或 into_global_production=true',
    },
    "deploy_queue": {
        "params": ['target'],
        "hint": '仅 op=submit 需要：要入队的项目路径/URL',
    },
    "devour_github": {
        "params": ['repo'],
        "hint": '要吞噬的 GitHub 仓库 URL（也认 url=）',
    },
    # 🔴 2026-10-19 主脑决议 D4①：契约与实现对不上 —— record_grid 的 run_op 第一步就是
    #    _read_input(p)，没有 text/path 直接抛「需要 text（内联文本）或 path（框架内相对路径）」，
    #    而这里从没登记 ⇒ 面板代调时拿不到「还缺什么」，只能吃一句异常。补登记（**不动行为**）。
    "record_grid": {
        "params": ['text', 'path'],
        "hint": '要画像/解析的内容：内联 text 或框架内相对路径 path（二选一）；'
                'parse 另需 plan 或 plan_name；emit 还要 records（记录列表）',
    },
    # R122 补环：这两个能力 policy.py 早已定义作用域、codex_bridge 早已有实现，
    # 但注册表漏登记 -> 统一入口一律报 unknown capability（真缺口，非环境依赖）。
    "codex_chat": {
        "params": ['message'],
        "hint": '要发给 Codex 的文本',
    },
    "codex_turn_send": {
        "params": ['thread_id'],
        "hint": '先 codex_thread_new 拿 thread_id',
    },
    "codex_interrupt": {
        "params": ['thread_id'],
        "hint": '要打断的线程 id',
    },
    "pipeline_versions": {
        "params": ['name'],
        "hint": '产物名',
    },
    "pipeline_rollback": {
        "params": ['name'],
        "hint": '产物名（可选 to_version）',
    },
    "wf_define": {
        "params": ['name', 'nodes'],
        "hint": '工作流名 + 节点列表（带依赖关系的 DAG）',
    },
    "wf_run": {
        "params": ['name'],
        "hint": '要跑的工作流名（先用 wf_define 定义）',
    },
    "wf_resume": {
        "params": ['run_id'],
        "hint": '要续跑的运行 id（wf_status 里可查）',
    },
    "persona_kernel": {
        "params": ['op'],
        "hint": 'op=constitution/laws/bedrocks/red_lines/check/action/scan/color/evolve',
    },
    "brain_route": {
        "params": ['intent'],
        "hint": '任务意图描述（路由维要吃它才能匹配能力位）',
    },
    "sched_define": {
        "params": ['name', 'workflow', 'every_seconds'],
        "hint": '调度名 + 要跑的工作流名 + 间隔秒数（>0）',
    },
    # 话题追踪（Owner 2026-09-18 批准 · 商店卡片「含 0 个技能」补环）
    # 为什么放这里：brain_exec.route 对 name+desc[:60] 做 2-gram 匹配，
    # 所以「关键词→能力」的映射就是这条 desc —— 不另建关键词表，避免两处口径打架。
    "topic_watch": {
        "params": ['need'],
        "hint": '一句需求，例如「帮我盯着 AI 行业动态」（op=route 默认路必需）',
    },
    "browser": {
        "params": ['url'],
        "hint": '默认 op=open 必须要 url；只读路请写 op=native + action=status',
    },
}


def all_caps():
    items = []
    for k, v in BENIGN_CAPS.items():
        row = {"name": k, "status": "enabled", **v}
        need = PARAM_REQUIRED.get(k)
        if need:
            # 入参契约（R-H98）：带"必须有输入才成立"的能力把所需参数显式登记出来，
            # 面板/调用方据此**拒绝空调用**，而不是拿 {} 撞出一个看不懂的结果。
            row["requires_params"] = True
            row["params"] = list(need.get("params") or [])
            row["params_hint"] = str(need.get("hint") or "")
        elif v.get("requires_params"):
            # 🔴 2026-09-23 加：**能力位自己也能声明入参契?*?
            # 为什么需要这一格：`PARAM_REQUIRED` ?给面板代调用"的契约表，只?`safe: True` 的位
            # （见 test_param_required_contract_has_evidence）。?`code_patch` 有写??`safe: False`
            # ?进不了那张表，可?*明明需?path/find/replace**?
            # 若不给这一格，它会?`all_caps()` 里被读成 `requires_params: False`
            # —?那是**假读?*?不用参数也能?）。契约登记在能力位自己身上，这里一并带出?
            row["requires_params"] = True
            row["params"] = list(v.get("params") or [])
            row["params_hint"] = str(v.get("params_hint") or "")
        else:
            row["requires_params"] = False
        items.append(row)
    for k, v in UNIMPLEMENTED_CAPS.items():
        # 2026-09-23 解禁后：不再?"disabled"（没有任何名字被拒）?
        # 如实?"unimplemented" —?只有名字、没有实现?
        items.append({"name": k, "status": "unimplemented", "reason": v,
                      "domain": "unimplemented", "desc": v, "handler": "none"})
    return items


def required_params(kind: str) -> list:
    """该能力"必须由调用方给出"的参数名（没登记 = 空调用也能跑）。

两处来源，**顺序即优先级**：
  ① `PARAM_REQUIRED`（面板可代调的契约表）
  ② **能力位自己身上的 `params`**（给有写面、进不了 ① 的位用，例如 `code_patch`）
"""
    k = str(kind or "")
    need = PARAM_REQUIRED.get(k)
    if need:
        return list((need or {}).get("params") or [])
    return list((BENIGN_CAPS.get(k) or {}).get("params") or [])


def params_hint(kind: str) -> str:
    k = str(kind or "")
    need = PARAM_REQUIRED.get(k)
    if need:
        return str((need or {}).get("hint") or "")
    return str((BENIGN_CAPS.get(k) or {}).get("params_hint") or "")



