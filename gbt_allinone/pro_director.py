# -*- coding: utf-8 -*-
# GBT小土豆V8 永久钢印 · 开发者：自由的风 · 守护者：公主土豆
"""pro_director —— 职业导演（主人令 2026-11-26：把全网热度第一的 AI 短剧导演项目蒸进来）

热度榜第一：HBAI-Ltd/Toonflow-app（MIT · TypeScript · 22,906★ · 4,175 forks · 0 open issues ·
pushed 2026-11-20 · homepage toonflow.net）。只蒸思想不搬代码。

与本地 shot_director（Emily2040/seedance-2.0 · v6.7.0 血统）同源合并：
  shot_director 的十大坑→十修法原样保留（同一 Seedance Skill-OS 谱系），
  上叠 Toonflow 的完整导演链——A0 剧情保真锁（只导演不编剧）· A3 时长批次 ·
  A4 资产与出镜时间轴 · A5 世界/画面双层站位 · A6 表演层 ·
  A9.1 2.0 分镜模板 / A9.2 2.5 Objective 模板 · A12 交付前穿帮审计；
  再挂四方法库：故事开发 10 法 · 视觉设计 8 法 · 色彩光影 9 法 · 屏幕改编 11 法。

op（全只读 · 零作用域 · 不出网）：
  plan / brief / timeline / assets / staging / performance /
  prompt20 / prompt25 / audit / methods / story / visual / color / adapt / check / route
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = ROOT / "_upstream" / "toonflow-app"
SKILL = UPSTREAM / "packages" / "skills" / "workflow" / "SKILL.md"
METHODS = UPSTREAM / "packages" / "skills" / "workflow" / "references" / "methods"
OPS = ("plan", "brief", "timeline", "assets", "staging", "performance",
       "prompt20", "prompt25", "audit", "methods", "story", "visual", "color", "adapt",
       "check", "route")
GATE = "five-dim.py cap pro_director"

# ---- A0 剧情保真锁（只导演，不编剧）----
FIDELITY_LOCKS = [
    "只导演不编剧：可做拆分/合段/计时/镜头化/站位化/把已有动作写得可见/补不改变剧情的物理摄影细节。",
    "五类绝对禁止改动：不新增（开盖/抽纸/起身/递给/回头）、不删除、不替换（A 动作改 B）、"
    "不改归属（父母/家长/成人不得擅自指定为爸爸/妈妈）、不改顺序与因果。",
    "剧情事实来源优先级：用户最新明确修改指令 > 用户当前原始剧情/脚本/时间轴 > "
    "用户明确提供的角色/场景/道具资产设定 > AI 之前生成的提示词（AI 自己补的永远不能升级成剧情事实）。",
    "不补前史不追溯来源：时间块开头给什么状态就从什么状态开始；不得为道具「总要有来源」补拿取过程。",
    "模糊信息保持模糊：泛称保持泛称、一只手不推断左右、拿道具不推断第几件。",
    "空缺不编桥接（用 HARD CUT / 新时间块从下一个已知状态开始）；矛盾不自行选版（按最新修正优先，否则标源文本冲突）。",
    "源剧情缺口时的具体化边界：只允许直接包含在原动作物理执行中的细节；删除后剧情事实完全不变。",
]
# ---- A0 输入判定 ----
A0_CHECKS = [
    "目标模型：未指定时必须先用一次简短提问确认 Seedance 2.0 还是 2.5（2.0 单段最长 15s；2.5 单段最长 30s）。",
    "总时长：给严格总时长按 A3 做预算；没给由剧情自然节奏估算。",
    "叙事规模：先规划全片再决定分几批交付；分批只是交付容量管理，不等于删剧情。",
    "原始时间码：用户给的时间块视为参考时间轴，除非明确「严格锁死」。",
    "资产参考库：有→直接引用；无→从剧情文本抽取只登记本集真实出现的资产。",
    "画面文字：区分后期字幕/标题 与 场景内实体文字/产品包装文字。",
]
# ---- A3 时长与批次 ----
BATCH_LIMITS = {
    "2.0": {"max_segment_seconds": 15, "max_batch_segments": 6, "shots_per_segment": "通常 1–2 个主要镜头，内容极轻可 3 个"},
    "2.5": {"max_segment_seconds": 30, "max_batch_segments": 3, "shots_per_segment": "通常 2–4 个主要镜头"},
}
# ---- A4 出镜状态词表 ----
APPEARANCE_STATES = [
    "实际出镜并说话", "实际出镜但不说话", "仅面部局部出镜", "仅手部出镜", "仅肩后出镜",
    "仅背影出镜", "仅脚部出镜", "完全画外｜仅同期对白", "完全画外｜无声音",
]
# ---- A5 站位双层 ----
STAGING_BLOCKS = [
    "世界坐标·轴线与地标：角色相对门/桌/窗/走廊的真实位置（与机位无关）。",
    "画面坐标·当前镜头左右/前后/遮挡：随当前机位重新声明。",
    "光源方向·世界层+画面层：只在同一连续光照条件下继承。",
    "道具绝对位置与状态：含本段移动路径。",
    "本段结束状态：下一段必须重写成绝对初始状态，不写「延续上一段」。",
]
# ---- A6 表演层 ----
PERFORMANCE_RULES = [
    "情绪 = 行为的副产品：不写「他很难过」，写他在做什么；情绪从动作的微小偏差里泄露。",
    "目标指向对象：只有原剧情能明确看出目标才整理为可执行目标；不得自行推断动机/隐藏目的。",
    "关键因果动作必须保留过程：拿取/放下/倒液体/开门/换手/坐下/起身/走位不能瞬移。",
    "微表情必须有源剧情依据 + trigger：写成 [已有反应的可见微表情] + [原文触发条件]；"
    "不得因镜头近就自行添加皱眉/抿嘴/脸红/吞咽/苦笑。",
    "mask 只整理用户已给出的表面状态；crack 只在源剧情支持时写。",
]
# ---- A9.2 2.5 白名单字段 ----
PROMPT25_FIELDS = ["Objective", "Reference binding（仅存在真实参考资产时出现，否则整节省略）",
                   "Immutable locks", "Target duration", "Timeline", "Visual direction",
                   "Audio direction", "Preserve", "Avoid"]
# ---- A12.18.1 穿帮审计 ----
AUDIT_ITEMS = [
    "建立每段起态/末态快照：人物世界位置、姿态、朝向、出镜状态、手部占用。",
    "道具连续性：持有人/使用手/绝对位置/可见遮挡/数量/朝向/开合/液面/损耗/污渍/段末去向；"
    "笔仍握在手里没有放下动作，下一时刻不能凭空消失；已放下的道具不能无过程回手。",
    "禁止无因恢复或重置：喝过的杯子突然满、擦开的污渍复原、打开的门无动作闭合。",
    "首帧锁定：每镜首帧写清 站/坐/蹲/躺、画面左右、相对距离、身体朝向、视线初始落点、手里拿什么、"
    "关键道具位置、摄影机距离高度、前中后景。",
    "出镜锁定按镜头执行：本镜不该出现的角色显式写「完全不出镜/不出现脸/身体/肩膀/手/倒影/影子/焦外人形」；"
    "只画外同期对白要明确「只有声音」。",
    "光学写可见结果不依赖镜头型号：❌85mm f/1.4 → ✅短焦肖像感视角，面部透视自然，背景轻度虚化。",
    "摄影机矛盾检查：每镜只保留一个主要运动逻辑（禁止「完全固定同时缓慢横移」）。",
    "光线一致性：同一连续场景保持主光方向/色温/曝光；换场按 A5.5 重新建立；"
    "禁止仅因剧情重要就突然加轮廓光/眼神光。",
    "声音：默认只保留真实同期对白与环境/动作声；BGM 以用户要求为准，未要求不自动添加。",
    "对白原文照抄：不改词/不换句式/不加语气词/不重复/不即兴；不用加快语速解决时长。",
    "参考图片绑定完整性（2.5）：每段保留本段需要的真实节点/句柄；不得因上一段绑过就删；"
    "不把「仅站位参考」扩大为外观参考。",
    "统一限制按需添加：不增加人物/道具/对白/剧情动作 · 不无故越轴 · 不做 MV 式快剪 · "
    "不做无风格依据的广告式补光/磨皮。不机械粘贴与当前镜头无关的限制。",
]
# ---- 四方法库索引 ----
METHODS_INDEX = {
    "story": "故事开发 10 法（storyDevelopment.md · 157 行）：事实/提案/未知 → 命题 → 诊断 → "
             "人物目标与缺陷选择 → 因果升级 → 代价选择 → 时间分配 → 大纲 → 续作 → 内部判断→成果",
    "visual": "视觉设计 8 法（visualDesign.md · 151 行）：事实约束提案 / 角色功能→造型 / 基础态与累积变体 / "
              "群像共同规则 / 场景空间母版与子区域 / 行动动线→可见构图 / 关键道具功能→形制 / 设计压缩成资产依据",
    "color": "色彩与光线 9 法（colorAndLight.md · 144 行）：先写观众此刻需要看见什么 / 物体本色·环境受光·后期观感三层分开 / "
             "从画面问题选调色手段 / 数值只在含义明确时使用 / 用光先有动机再有关注层次 / 按媒介换控制对象 / "
             "用少数风格关系选择方案 / 让场内稳定·场间有依据地变化 / 合入提示词并检查实际结果",
    "adapt": "屏幕改编 11 法（screenAdaptation.md · 178 行）：原文依据映射到视听表达 / 区分场景任务与人物目标 / "
             "从后续行为反查心理变化证据 / 安排信息差与揭示时机 / 用潜台词写有目的的对白 / 让道具与空间成为行动资源 / "
             "以行动与反应组织场景节奏 / 按实际展开估时 / 压缩时保住选择依据与后果 / 写清可制作事件与连续性 / "
             "交付前做一次连续阅读",
}


def plan(idea: str = "", model: str = "") -> dict:
    i = (idea or "").strip()
    m = (model or "").strip()
    if not i:
        return {"ok": False, "reason": "need_idea", "how": "给一句话想法/原文剧情，例：公司年会上她被当众质疑数据造假"}
    steps = [
        {"n": 1, "what": "A0 输入判定", "judge": "目标模型 / 总时长 / 叙事规模 / 原始时间码 / 资产参考库 / 画面文字来源"},
        {"n": 2, "what": "剧情保真锁检查", "judge": "只导演不编剧：五类绝对禁止改动，事实来源优先级"},
        {"n": 3, "what": "A3 时长预算与批次", "judge": "2.0 单段≤15s · 单批≤6 段；2.5 单段≤30s · 单批≤3 段；全局段号连续"},
        {"n": 4, "what": "A4 资产与出镜时间轴", "judge": "角色出镜状态词表 + 6 类信息；场景 4 类；道具 4 类"},
        {"n": 5, "what": "A5 站位双层", "judge": "世界坐标 + 画面坐标 5 块自包含；轴线；状态链"},
        {"n": 6, "what": "A6 表演层", "judge": "情绪=行为副产品；关键因果动作保留过程；微表情必须有源依据"},
        {"n": 7, "what": "A9 分段提示词", "judge": "2.0 用 A9.1 分镜模板；2.5 用 A9.2 Objective 白名单架构"},
        {"n": 8, "what": "A12 交付前穿帮审计", "judge": "起态末态快照 / 道具连续性 / 首帧锁定 / 光线一致 / 文字锁"},
    ]
    return {"ok": True, "op": "plan", "kind": "pro_director", "idea": i,
            "model": m or "未指定（必须先确认 2.0 还是 2.5）",
            "steps": steps, "skill": str(SKILL), "source_repo": "HBAI-Ltd/Toonflow-app（MIT · 22,906★，只蒸思想）"}


def brief() -> dict:
    return {"ok": True, "op": "brief", "kind": "pro_director",
            "locks": FIDELITY_LOCKS, "input_judgement": A0_CHECKS,
            "core": "只导演，不编剧：可拆分、合段、计时、镜头化、站位化、把已有动作写得可见；"
                    "不可新增/删除/替换剧情事件、不可改变事件先后与归属、不可补写前史因果。"}


def timeline(model: str = "", total_seconds: float = 0) -> dict:
    m = (model or "2.5").strip()
    cfg = BATCH_LIMITS.get(m, BATCH_LIMITS["2.5"])
    out = {"ok": True, "op": "timeline", "kind": "pro_director", "model": "2.5" if m not in BATCH_LIMITS else m,
           "rules": [
               "每段时间码从 00:00 重新开始（便于单独投喂）；全片总览另写全局时间范围。",
               "并行动作可重叠时间窗但要明确「同时」；串行动作必须前后衔接。",
               "2–3 分钟剧情完全允许 2、3、4 个甚至更多批次；分批不改段号、不重算前面的段号。",
               "一段为了装下剧情需要持续高频 HARD CUT 时，优先拆段而不是继续塞镜头。",
               "默认禁止：不叠化、不闪白、不甩镜、不做无剧情依据的速度变化；不新增 VO/旁白/台词；"
               "不自动添加 BGM；不生成后期字幕/标题/说明卡/UI 叠字/水印（场景内实体文字按 A1.3 保持参考外观）。",
           ]}
    if m in BATCH_LIMITS:
        out.update({"max_segment_seconds": cfg["max_segment_seconds"],
                    "max_batch_segments": cfg["max_batch_segments"],
                    "shots_per_segment": cfg["shots_per_segment"]})
    if total_seconds > 0:
        seg = cfg["max_segment_seconds"]
        out["estimate"] = {"total_seconds": total_seconds,
                           "min_segments": max(1, int(-(-total_seconds // seg))),
                           "note": "仅下限估算；实际段数由 A2/A3 按节拍与单段容量决定"}
    return out


def assets() -> dict:
    return {"ok": True, "op": "assets", "kind": "pro_director",
            "appearance_states": APPEARANCE_STATES,
            "rule": "同一角色一段内有两种以上出镜状态 → 必须列时间轴，不能只写一个模糊总状态。",
            "character_fields": ["身份+外观锚点（只引用用户已给定信息）", "每镜出镜状态时间轴",
                                 "世界坐标+画面坐标", "特殊状态（脏污/伤口/湿度/情绪外显等本段会变化的）",
                                 "本段重点表演 + 3–5 条可见表演要求", "同期台词原文（若有）"],
            "scene_fields": ["场景锚点", "摄影机位置+朝向+高度", "前景/中景/后景", "人物/地标空间关系与轴线"],
            "prop_fields": ["段首绝对位置/使用者/状态", "本段时间轴动作（谁、何时、怎么动）",
                            "段末状态", "禁止项；包装文字按 A1.3 保持参考资产，不新增/改写/重绘"],
            "forbidden": ["不复制整套角色档案只留本段锚点", "不写未出现的资产",
                          "不把资产标识写成重复一遍完整剧情", "不用互相冲突的总括写法"]}


def staging() -> dict:
    return {"ok": True, "op": "staging", "kind": "pro_director",
            "core": "每一段生成时模型看不到任何上一段画面，也不依赖上一段尾帧参考 → 每段必须自包含。",
            "blocks": STAGING_BLOCKS,
            "state_chain": "同一连续场景：上一段结束状态 → 下一段重写成绝对初始状态 → 本段动作 → 本段结束状态；"
                           "继承：位置/身体朝向/道具位置与持有者/伤势服装湿度/主光方向色温。",
            "movement": "人物移动只服从源剧情：原文写「起身走到门口」必须保留过程；"
                        "下一节拍直接写「已经站在门口」则把站在门口作为既定初始状态，不补起身走过去。",
            "axis": "同一连续对话默认维持 180° 轴线；需越轴时用中性机位/过轴移动/建立镜头让空间变化可理解；"
                    "禁止无提示跳轴（「不越轴」不等于摄影机永远不能换位置）。",
            "reset": "换场/时间跳跃时重新锚定：新场景重建坐标/轴线/光线；服装伤势随身道具按剧情时间连续性决定继承。"}


def performance() -> dict:
    return {"ok": True, "op": "performance", "kind": "pro_director", "rules": PERFORMANCE_RULES,
            "micro_expression_format": "[已有反应的可见微表情] + [原文触发条件]"}


def prompt20() -> dict:
    return {"ok": True, "op": "prompt20", "kind": "pro_director", "model": "Seedance 2.0",
            "structure": [
                "段头：G0N｜Batch X / 段 N｜目标模型：Seedance 2.0｜本段时长：Xs｜全局时间：MM:SS–MM:SS",
                "资产标识（显式输出）：涉及角色（出镜时间轴）/ 涉及场景 / 关键道具",
                "镜头表：镜头 N｜00:XX–00:XX｜Xs｜主体 + 景别 + 角度 …",
                "光线：主光源世界方向 + 画面方向 + 曝光逻辑 + 与前段连续",
                "声音：真实环境音 + 同期对白原文；BGM 服从用户要求",
                "正向锁：人物绝对位置 / 道具持有 / 视线 / 连续状态 / 本镜不该出现的人物",
                "文字锁：无字幕、无额外屏幕文字；实体包装文字仅保持参考资产",
            ],
            "note": "2.0 对应本仓 shot_director（seedance-2.0 血统）可无缝衔接；完整 2.0 模板见 SKILL.md A9.1（含摄影机与构图/首帧锁定/动作时间轴/表演/物理/光线/声音）。"}


def prompt25() -> dict:
    return {"ok": True, "op": "prompt25", "kind": "pro_director", "model": "Seedance 2.5",
            "hard_gate": "最终交付只能使用 A9.2 白名单顶层字段；出现白名单之外的顶层结构即判定格式失败，必须本轮直接改写。",
            "fields": PROMPT25_FIELDS,
            "timeline_rule": "Timeline 用【0:00-0:XX】时间块 + 连续自然语言；镜头变化嵌在对应时间块的自然语言中，"
                             "不另立镜头编号体系；每块 1 个自然段、信息够用即可、块数不固定；"
                             "台词直接嵌在动作发生位置，不在 Timeline 后重复；描述重点是「这一刻成片实际看见什么」。",
            "reference_rule": "A4 信息已被压入 Reference binding / Immutable locks / Timeline / Preserve；"
                              "不再重复一整套资产标识。参考资产逐段自包含，禁止「同上/沿用上一段」；"
                              "无真实参考则整节省略，禁止编造节点/句柄。",
            "immutable_locks": "只写影响生成稳定性的不可变条件：角色身份/服装、关键世界位置与左右关系、"
                               "连续场景光线逻辑、关键道具状态、产品结构、对白原文与口型、必要画外锁定；不抄整段剧情。",
            "audio_default": "无背景音乐，仅保留真实同期声与环境音（用户明确要求配乐时才写配乐）。"}


def audit() -> dict:
    return {"ok": True, "op": "audit", "kind": "pro_director", "items": AUDIT_ITEMS,
            "discipline": "A12 只执行一次、单向审计：不返回 A11、不触发第二轮 A12；"
                          "普通表达问题直接修；结构级硬冲突按 A12.19 处理，不递归返回。"}


def methods(name: str = "") -> dict:
    n = (name or "").strip().lower()
    if not n:
        return {"ok": True, "op": "methods", "kind": "pro_director", "index": METHODS_INDEX,
                "dir": str(METHODS)}
    if n not in METHODS_INDEX:
        return {"ok": False, "reason": "unknown_method", "known": list(METHODS_INDEX)}
    return {"ok": True, "op": "methods", "kind": "pro_director", "method": n, "summary": METHODS_INDEX[n],
            "file": str(METHODS / {"story": "storyDevelopment.md", "visual": "visualDesign.md",
                                   "color": "colorAndLight.md", "adapt": "screenAdaptation.md"}[n])}


def story() -> dict:
    return methods("story")


def visual() -> dict:
    return methods("visual")


def color() -> dict:
    return methods("color")


def adapt() -> dict:
    return methods("adapt")


def check() -> dict:
    return {"ok": True, "op": "check", "kind": "pro_director",
            "rules": [
                "MIT ⇒ 只蒸思想不搬代码（Toonflow-app MIT · 22,906★；与 shot_director 同源合并不重复建设）",
                "纯逻辑只读分派：不引云、不装依赖、不出网、零作用域；全仓安全面已扫（无 eval/exec/网络调用）",
                "不代付生成费（生成与费用归视频提供方，同 shot_director）",
                "不编证据：每条规则标可指回出处（SKILL.md A0–A12 与 references/methods 四文件）",
                "落点只走我们自己的目录；参考资产句柄原样保留不编造",
            ],
            "skill": str(SKILL), "methods_dir": str(METHODS),
            "verify": f"上游文件存在性：SKILL.md={SKILL.exists()} · methods={METHODS.exists()}"}


def route(idea: str = "") -> dict:
    return {"ok": True, "op": "route", "kind": "pro_director", "idea": (idea or "").strip(),
            "path": ["一句想法/原文剧情", GATE, "A0 判定(必问 2.0/2.5)", "brief 保真锁",
                     "timeline 批次", "assets 出镜时间轴", "staging 双层站位", "performance 表演层",
                     "prompt20/prompt25 分段提示词", "audit 穿帮审计", "提交给视频提供方（云端 LLM → ComfyUI）"],
            "direct": True}


def run(op: str = "plan", **kw) -> dict:
    o = (op or "plan").strip().lower()
    if o == "plan":
        return plan(kw.get("idea") or "", kw.get("model") or "")
    if o == "brief":
        return brief()
    if o == "timeline":
        return timeline(kw.get("model") or "", float(kw.get("total_seconds") or 0))
    if o == "assets":
        return assets()
    if o == "staging":
        return staging()
    if o == "performance":
        return performance()
    if o == "prompt20":
        return prompt20()
    if o == "prompt25":
        return prompt25()
    if o == "audit":
        return audit()
    if o == "methods":
        return methods(kw.get("name") or "")
    if o == "story":
        return story()
    if o == "visual":
        return visual()
    if o == "color":
        return color()
    if o == "adapt":
        return adapt()
    if o == "check":
        return check()
    if o == "route":
        return route(kw.get("idea") or "")
    return {"ok": False, "reason": "unknown_op", "op": o, "known": list(OPS)}