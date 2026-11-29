# -*- coding: utf-8 -*-
"""vision_arsenal -- 视觉作战区（唯一区块 · 大脑执行层的视觉选型入口）

来源：2026-11-04 主人令「把开源仓库排名前十的视觉能力吞噬一遍，补齐缺失的视觉，
      全部整理到一个区块，让大脑执行层自动决策使用哪个视觉能力」。

开源基线（GitHub Computer Vision 星标榜 · 2026-09-27 快照，已用 devour_github 吞过）
  1  huggingface/transformers      166,700   图文理解 / VLM
  2  opencv/opencv                  90,973   图像处理基础库
  3  CompVis/stable-diffusion       73,479   文生图
  4  ultralytics/ultralytics        62,028   检测 / 分割 / 姿态
  5  ultralytics/yolov5             58,089   检测（前代）
  6  facebookresearch/segment-anything 54,943 通用分割 SAM
  7  roboflow/supervision           51,054   检测结果标注 / 跟踪
  8  huggingface/pytorch-image-models 37,171 视觉骨干 timm
  9  facebookresearch/detectron2    34,735   检测/分割框架
 10  huggingface/diffusers          34,611   扩散管线

── 铁律（与 vision_grounding 同源，不许破）────────────────────────────
1. **先结构后像素**：能用 uia_tree / cdp_dom 就别用像素。
2. **主选必须真能跑**：needs_dependency 的位只进 alternatives，并在 `missing` 里
   写明缺什么 —— **绝不把"装了但其实跑不了"当主选**。
3. **图不进上下文**：所有像素类能力只回坐标/文本/数值，绝不回图片本体。
4. **降级必须自曝**：`degraded=True` + `degraded_reason`，不冒充完整能力。

对外三门：`status()` 全量体检 · `matrix()` 决策矩阵 · `decide(intent)` 选型
外加两个本机真能跑的新位：`template_match()` 图标定位 · `region_scan()` 可点区块扫描
"""
from __future__ import annotations

import importlib.util
import os
import time  # 2026-11-28 补：cloud_t2i/img_edit 落盘用时间戳
import pathlib  # 2026-11-28 补：cloud_understand 用了 pathlib 却没导入（实测 NameError）

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ────────────────────────── 依赖探测 ──────────────────────────
_PKG_CACHE: dict = {}


def _has(pkg: str) -> bool:
    if pkg not in _PKG_CACHE:
        try:
            _PKG_CACHE[pkg] = bool(importlib.util.find_spec(pkg))
        except Exception:
            _PKG_CACHE[pkg] = False
    return _PKG_CACHE[pkg]


# ────────────────────────── 能力位表 ──────────────────────────
# status 由 _resolve_status() 现算，不写死。
POSITIONS = [
    # ===== A 读：本机真能跑 =====
    {
        "id": "ocr", "cn": "读字", "group": "读", "kind": "ocr",
        "src": "Windows.Media.Ocr（系统内置）", "repo": None, "stars": None,
        "need": [], "weights": None,
        "use": "图里有文字要抄 / 看报错文案 / 读界面标签 / 截图转文字",
        "kw": ["文字", "文本", "ocr", "读字", "读图", "图里", "图上", "截图转文字",
               "报错", "文案", "写的什么", "写了什么", "抄下来", "识别文字",
               # 2026-11-04 决策接入：实测「读屏幕上的字」原来落到 vision_grounding 降级，
               # 因为 kw 里只有「读字」，而口语常把「屏幕」插在中间。
               "读屏幕", "屏幕上的字", "屏幕的字", "屏幕文字", "读出来", "认字"],
        "cost": "低（只回文本，几百 token）",
        "fallback": [],
    },
    {
        "id": "template_match", "cn": "图标定位", "group": "读", "kind": "vision_arsenal",
        # 2026-11-04：多位共用一个 kind 时，光给 kind 等于没说清怎么调
        # （decide 说 region_scan，调用方拿到 vision_arsenal 还得再猜 op）。
        "op": "template_match",
        "src": "opencv.matchTemplate", "repo": "opencv/opencv", "stars": 90973,
        "need": ["cv2", "numpy"], "weights": None,
        "use": "拿一张小图（图标/按钮）在整屏里找坐标，用于点击；不改动画面",
        "kw": ["图标", "按钮在哪", "找到这个", "模板", "定位", "坐标", "在哪里", "点哪", "匹配"],
        "cost": "低（只回坐标列表）",
        "fallback": ["region_scan", "uia_tree"],
    },
    {
        "id": "region_scan", "cn": "可点区块", "group": "读", "kind": "vision_arsenal",
        "op": "region_scan",
        "src": "opencv 轮廓/边缘", "repo": "opencv/opencv", "stars": 90973,
        "need": ["cv2", "numpy"], "weights": None,
        "use": "无 a11y 时扫出画面里像按钮/输入框/卡片的矩形块，给可点坐标与排序",
        "kw": ["可点", "区块", "布局", "界面结构", "有哪些按钮", "格子", "区域", "元素在哪",
                 # 2026-11-04：「有什么按钮」= 不知道有哪些要扫，与「找这个特定图标」是两回事
                 "有什么按钮", "按钮有哪些", "有哪些输入", "有哪些控件", "哪里能点",
                 # 2026-11-04 端到端实测补：说「界面上有哪些能点的地方」原来**没进视觉车道**
                 # （落到通用主路 impact_check）—— 缺的是「能点的地方」这个口语说法本身。
                 "能点的地方", "能点的", "可以点的", "能点啥", "哪里可以点"],
        "cost": "低（只回矩形列表）",
        "fallback": ["uia_tree"],
    },
    {
        "id": "pixel_stats", "cn": "像素统计", "group": "读", "kind": "vision",
        # 真实落地是 vision_cap 的 analyze（本地 PIL：尺寸/亮度/对比度/边缘密度/主色/网格），
        # 实测 brightness 29.4 / contrast 53.7 / edge_density 4.0 —— 不是图像识别。
        "op": "analyze",
        "src": "PIL / opencv", "repo": "opencv/opencv", "stars": 90973,
        "need": ["PIL"], "weights": None,
        "use": "亮度/对比度/边缘密度/主色/网格亮度 —— 判断「是不是同一个画面」「变化了没有」",
        "kw": ["亮度", "对比度", "颜色", "主色", "变了没", "变化", "一样吗", "差异", "统计"],
        "cost": "极低（纯数值）",
        "fallback": [],
    },
    {
        "id": "uia_tree", "cn": "控件树", "group": "读", "kind": "uia_tree",
        "src": "Windows UIA", "repo": None, "stars": None,
        # 2026-11-04 修：这里原来是 `need: []`，于是 arsenal 永远把它标成 available ——
        # 实测调 domain_index 直接 ModuleNotFoundError: uiautomation。
        # 「静态推断看不到的缺件」正是虚报的来源，所以把它列进 need。
        "need": ["uiautomation"], "weights": None,
        "use": "原生窗口的结构化控件（可寻址、无视遮挡）—— 最优先的结构通道",
        "kw": ["控件", "窗口", "元素", "输入框", "菜单", "原生", "软件界面",
               # 2026-11-04：与 template_match 的「在哪里」冲突 —— 复合词命中 2 项才能压过它
               "菜单在哪", "菜单在哪里", "控件在哪"],
        "cost": "低（实测 1012ms / 6 窗口 / 14.5k 字）",
        "fallback": ["region_scan"],
    },
    {
        "id": "cdp_dom", "cn": "页面 DOM", "group": "读", "kind": "browser",
        "src": "Chrome DevTools Protocol", "repo": None, "stars": None,
        "need": [], "weights": None,
        "use": "网页内的元素/文本/点击 —— 页面级可寻址，遮挡无关",
        "kw": ["网页", "页面", "dom", "浏览器", "html", "链接", "表单"],
        "cost": "低",
        "fallback": ["region_scan"],
    },
    # ===== B 懂：需模型 =====
    {
        "id": "vlm_understand", "cn": "图文理解", "group": "懂", "kind": "vision",
        "src": "huggingface/transformers", "repo": "huggingface/transformers", "stars": 166700,
        "need": ["torch", "transformers"], "weights": "需下载 VLM 权重（1~16GB）",
        "cloud_ok": True,   # 2026-11-28：本机装不下权重，云端多模态可顶（只花 token）
        "use": "回答「这张图是什么意思」「这个界面在干什么」 —— 语义级理解",
        "kw": ["看懂", "什么意思", "在干什么", "内容是什么", "理解", "描述这张", "语义", "为什么报错"],
        "cost": "高（图片进上下文，吃 token）",
        "fallback": ["ocr", "pixel_stats"],
    },
    {
        "id": "caption", "cn": "图像描述", "group": "懂", "kind": "vision",
        "src": "transformers (BLIP)", "repo": "huggingface/transformers", "stars": 166700,
        "need": ["torch", "transformers"], "weights": "需下载 BLIP 权重（~1GB）",
        "cloud_ok": True,   # 同上：云端可出 caption
        "use": "给一张图生一句话描述（无需提问）",
        "kw": ["描述图片", "说明这张图", "图里有什么", "caption"],
        "cost": "中",
        "fallback": ["ocr"],
    },
    {
        "id": "feature_embed", "cn": "语义相似度", "group": "懂", "kind": "vision_embed",
        "src": "CLIP ViT-B/32 视觉编码器（ONNX · 352MB · 不装 torch）",
        "repo": "huggingface/transformers", "stars": 166700,
        "need": ["onnxruntime", "numpy", "PIL"], "model": "state/models/clip_vision.onnx",
        "use": "两张图是不是「同一回事」的语义判定 —— 补 aHash 的盲区：主题切换/反色时 aHash 归零，它仍认得出（实测 0.94 vs 0.00）",
        "kw": ["相似", "像不像", "同一个", "是不是同一张", "比对", "指纹", "特征",
                 "换了没", "还是刚才那个",
                 # 2026-11-04：「有多像」「差多少」是同一件事的口语说法
                 "多像", "差多少", "一样不一样", "相似度"],
        "cost": "中（CPU 约 0.35~0.4 秒/张）",
        "fallback": ["pixel_stats"],
    },
    # ===== C 找：需模型 =====
    {
        "id": "detect", "cn": "目标检测", "group": "找", "kind": "vision_detect",
        "src": "ultralytics YOLO11n（ONNX 路线 · 不装 torch）",
        "repo": "ultralytics/ultralytics", "stars": 62028,
        "need": ["onnxruntime", "numpy", "cv2"], "model": "state/models/yolo11n.onnx",
        "use": "框出并分类画面里的真实物体（人/车/动物/电脑）；对纯 UI 截图基本只认「一整块屏幕」，界面请用 region_scan",
        "kw": ["检测", "找出来", "有哪些物体", "框出来", "几个人", "识别出", "目标", "照片里", "画面里有什么"],
        "cost": "中（CPU 约 0.5~0.9 秒）",
        "fallback": ["region_scan"],
    },
    {
        "id": "segment", "cn": "通用分割", "group": "找", "kind": "vision_segment",
        "src": "facebookresearch/segment-anything", "repo": "facebookresearch/segment-anything", "stars": 54943,
        # 2026-11-04 落地：不用 torch —— slimsam-77（SAM 蒸馏版）有现成 ONNX，两段共 38MB，
        # onnxruntime 早就在。实测：encoder 3.2s（每图一次，缓存）/ decoder 0.08~0.37s。
        # 框提示 iou .913 覆盖 31.3%（整人）；点提示 iou .688 覆盖 1.1%（常只抠局部）。
        "need": [], "model": "state/models/slimsam_encoder.onnx",
        "use": "点一下/框一下把目标抠出来（去背景、精确边界）；产物落本地文件只回路径",
        "kw": ["抠图", "分割", "去背景", "边界", "mask", "轮廓精确", "抠出来"],
        "cost": "中（首点 3.3s 含 encoder，同图再点 0.1~0.4s）",
        "fallback": ["region_scan"],
    },
    {
        "id": "pose", "cn": "姿态", "group": "找", "kind": "vision_pose",
        "src": "ultralytics/ultralytics", "repo": "ultralytics/ultralytics", "stars": 62028,
        # 2026-11-04 落地：不走 torch —— YOLO11n-pose 的 onnx 只有 11.3MB，
        # onnxruntime 早就在，和 vision_detect 同一条路。所以 need 清空、改看模型文件。
        "need": [], "model": "state/models/yolo11n-pose.onnx",
        "use": "人体 17 关键点 + 粗几何判定（举手 / 站坐 / 是否正对）；不做动作语义识别",
        "kw": ["姿态", "关键点", "手势", "骨架", "举手", "站姿", "坐姿",
                 # 2026-11-04：口语说「姿势」比「姿态」多，缺了这一个问法就落到降级
                 "姿势", "动作", "什么姿势", "怎么站的", "在做什么动作",
                 # 2026-11-04：实测「他举着手吗」原来降级到 vision_grounding，因为只有「举手」没有「举着」
                 "举着", "手举", "举起", "举手吗", "坐着", "站着", "坐着还是站着"],
        "cost": "中（306~378ms/张，纯 CPU）",
        "fallback": [],
    },
    {
        "id": "track", "cn": "目标跟踪", "group": "找", "kind": "vision_track",
        "src": "roboflow/supervision", "repo": "roboflow/supervision", "stars": 51054,
        # 2026-11-04 落地：不装 supervision —— 跟踪的核心只是「上一帧的框↔这一帧的框怎么配对」，
        # 是取最大值问题。贪心 IoU 实现约 100 行纯 Python，零依赖。实测帧2/帧3 id 稳定。
        "need": [], "weights": None,
        "use": "跨帧跟踪同一目标（视频/连续截图里的「还是它」）：给 boxes 就关联，给 frames 就自动检测+关联",
        "kw": ["跟踪", "追踪", "跟随", "连续", "视频里", "还是它"],
        "cost": "低（纯计算，毫秒级）",
        "fallback": ["pixel_stats"],
    },
    # ===== D 造：需模型（本机可降级到 comfy_native）=====
    {
        "id": "t2i", "cn": "文生图", "group": "造", "kind": "comfy_native",
        "src": "CompVis/stable-diffusion · huggingface/diffusers",
        "repo": "CompVis/stable-diffusion", "stars": 73479,
        "need": ["torch", "diffusers"], "weights": "需下载 SD 权重（2~7GB）",
        "cloud_ok": True,   # 2026-11-28 实测：云端文生图有 url 回包，本地不装 diffusers 也能出图
        "use": "文字生成图片（本地 SD 需 diffusers；云端 agnes 文生图实测可用）",
        "kw": ["生成图", "画一张", "文生图", "出图", "作图"],
        "cost": "高",
        "fallback": ["comfy_native"],
    },
    {
        "id": "img_edit", "cn": "图生图 / 修复", "group": "造", "kind": "comfy_native",
        "src": "huggingface/diffusers", "repo": "huggingface/diffusers", "stars": 34611,
        "need": ["torch", "diffusers"], "weights": "需下载权重（2~7GB）",
        "cloud_ok": True,   # multipart 契约已探明；上游后端 503 时如实报，不假装改图
        "use": "改图 / 局部重绘 / 放大洗图（云端 /images/edits · multipart）",
        "kw": ["改图", "重绘", "修复", "放大", "高清", "锐化", "洗图", "4k"],
        "cost": "高",
        "fallback": ["comfy_native"],
    },
    # ===== E 既有触手位：保留，作为契约与闭环 =====
    {
        "id": "vision_grounding", "cn": "分层契约", "group": "读", "kind": "vision_grounding",
        "src": "触手自有", "repo": None, "stars": None,
        "need": [], "weights": None,
        "use": "查「看」的分层规矩，动手前先读它",
        "kw": ["怎么看看", "分层", "规矩", "契约", "视觉方案"],
        "cost": "极低",
        "fallback": [],
    },
    {
        "id": "vision_loop", "cn": "四觉闭环", "group": "读", "kind": "vision_loop",
        "src": "触手自有", "repo": None, "stars": None,
        "need": [], "weights": None,
        "use": "眼耳嘴手同步的连续观察闭环",
        "kw": ["闭环", "连续看", "边看边做", "四觉"],
        "cost": "中",
        "fallback": ["vision_grounding"],
    },
    {
        "id": "vlx_flow", "cn": "流式观察", "group": "读", "kind": "vlx_flow",
        "src": "om-ai-lab/VLX-Flow", "repo": None, "stars": None,
        "need": [], "weights": None,
        "use": "流式观察 + 两层记忆（长操作过程的记忆）",
        "kw": ["流式", "持续观察", "记住过程", "两层记忆"],
        "cost": "中",
        "fallback": ["vision_loop"],
    },
    {
        "id": "vision_print", "cn": "视觉打印", "group": "读", "kind": "vision_print",
        "src": "触手自有", "repo": None, "stars": None,
        "need": ["cv2"], "weights": None,
        "use": "看到的东西原样以代码打印并渲染（see→print→render→diff→judge）",
        "kw": ["打印界面", "还原页面", "复刻", "渲染出来", "代码还原"],
        "cost": "中",
        "fallback": ["region_scan"],
    },
]

_BY_ID = {p["id"]: p for p in POSITIONS}


def _model_path(rel: str) -> str:
    return os.path.join(_ROOT, *rel.split("/"))


def _cloud_vision_ready() -> tuple:
    """云端视觉能不能顶上来（本地缺权重时的合法退路）。

    返回 (ok, why)。判据：agnes 通道配了 base+key **且** 有一个多模态模型。
    为什么要有这条路：本机无 CUDA、可用内存 0.8GB，VLM 权重（1~16GB）根本装不下，
    但「图文理解 / 图像描述」完全能由云端算力做（只花 token）——
    这是主人 2026-11-28 定的主线：「云端模型反向调用云端算力，本地只做契约与闸」。
    """
    try:
        from .tools.comfy_native import _agnes_conf
        conf = _agnes_conf()
        if conf.get("base") and conf.get("key"):
            return True, "云端 agnes 通道已配（只花 token）"
        return False, "云端通道未配（AGNES_BASE_URL / AGNES_API_KEY）"
    except Exception as e:                            # noqa: BLE001
        return False, "云端通道探不到：%s" % str(e)[:80]


def _resolve_status(pos: dict) -> tuple:
    """返回 (status, missing)。status ∈ available / needs_dependency / available_cloud

    模型类能力不靠「有没有写 weights」判断，而是**实地看模型文件在不在** ——
    文件在才叫可用，否则如实报缺哪个文件。这样「装了包但没模型」不会被当成可用。

    2026-11-28 加 `available_cloud`：本地缺权重/缺 torch 时，若该位声明了
    `cloud_ok=True` 且云端视觉通道就绪 ⇒ 标 `available_cloud`（**能产出视觉，但算力在云端**）。
    这不是把 needs_dependency 改绿 —— 本地确实没有，只是另有合法退路，口径分开算。
    """
    missing = [pkg for pkg in pos.get("need") or [] if not _has(pkg)]
    if missing:
        if pos.get("cloud_ok"):
            ok, why = _cloud_vision_ready()
            if ok:
                return "available_cloud", ["本地缺 %s（走云端：%s）" % ("/".join(missing), why)]
        return "needs_dependency", missing
    rel = pos.get("model")
    if rel:
        p = _model_path(rel)
        if not (os.path.exists(p) and os.path.getsize(p) > 1_000_000):
            return "needs_dependency", ["模型文件缺失（%s）" % rel]
        return "available", []
    if pos.get("weights"):
        if pos.get("cloud_ok"):
            ok, why = _cloud_vision_ready()
            if ok:
                return "available_cloud", ["本地无权重（走云端：%s）" % why]
        return "needs_dependency", ["模型权重"]
    return "available", []


# ────────────────────────── 1. 体检 ──────────────────────────
# 2026-11-04 加：区分「产出型」与「契约型」。
# 起因是主人问「视觉全部落实到位了吧」，我逐位真调才发现：
# vision_grounding / vision_loop / vlx_flow / vision_print 这 4 位 status=available，
# 但它们返回的是**通道契约 / 四觉口径 / 流程定义 / 五段链**（op=status），
# 实际不产出任何视觉结果。把它们算进「可用 15」是把数字说漂亮了，不是事实。
# 所以：available 只表示「依赖齐备」，能不能产出视觉要另算。
_EXEC_KINDS = {
    "ocr",              # 读字
    "vision_arsenal",   # template_match / region_scan
    "vision",           # pixel_stats
    "vision_embed",     # 特征向量
    "vision_detect",    # 目标检测
    "vision_segment",   # 分割
    "vision_pose",      # 姿态
    "vision_track",     # 跟踪
    "uia_tree",         # UIA 控件树（2026-11-04 建位：真实实现是触手方法
                        #   omni_domain.domain_index；原来这里写 kind="domain_index"
                        #   —— 那不是能力位也不是模块名，decide 指着它调不动）
    "browser",          # CDP DOM
    # t2i / img_edit 的 kind 是 comfy_native：它们**是产出型**（能真出图），
    # 只是本机不跑、走云卡 —— 别因为标成「契约型」让人误以为是流程定义。
    "comfy_native",
}


def status(group: str = "") -> dict:
    rows = []
    for p in POSITIONS:
        if group and p["group"] != group:
            continue
        st, missing = _resolve_status(p)
        rows.append({
            "id": p["id"], "cn": p["cn"], "group": p["group"], "kind": p["kind"],
            "status": st, "missing": missing,
            "repo": p.get("repo"), "stars": p.get("stars"),
            "need_weights": bool(p.get("weights")),
            "use": p["use"], "cost": p["cost"],
            "produces_vision": p["kind"] in _EXEC_KINDS,
        })
    avail = [r for r in rows if r["status"] == "available"]
    producing = [r for r in avail if r["produces_vision"]]
    contract = [r for r in avail if not r["produces_vision"]]

    # 2026-11-04 加：把「能力在位」与「环境就绪」分开。
    # cdp_dom 的通道是标准库实现的（transport=standard-library-rfc6455），代码完全不缺；
    # 但 Chrome 没开 --remote-debugging-port=9222 时，调用会回 needs_browser_debug。
    # 若把这种情况也算成 needs_dependency，会把「没开浏览器」误报成「能力缺失」——
    # 反过来若不管，又会像 uia_tree 那样虚报可用。所以单列 runtime_ready。
    runtime = {}
    try:
        import socket as _sk
        _s = _sk.socket(); _s.settimeout(0.3)
        try:
            _s.connect(("127.0.0.1", 9222))
            runtime["cdp_dom"] = True
        except Exception:                                          # noqa: BLE001
            runtime["cdp_dom"] = False
        finally:
            _s.close()
    except Exception:                                              # noqa: BLE001
        runtime["cdp_dom"] = None

    for r in rows:
        if r["id"] in runtime:
            r["runtime_ready"] = runtime[r["id"]]

    return {
        "ok": True, "total": len(rows), "available": len(avail),
        "needs_dependency": len(rows) - len(avail),
        # ⚠️ 只有这个才是「真能出视觉结果」的位数；available 含契约位，别混报
        "produces_vision": len(producing),
        "contract_only": [r["id"] for r in contract],
        "contract_only_note": "这几位 status=available 只表示依赖齐备，"
                              "调用返回的是契约/口径/流程定义，**不产出视觉结果**",
        "runtime": runtime,
        "runtime_note": "cdp_dom 通道代码不缺，但需 Chrome 开 --remote-debugging-port=9222；"
                        "未开时调用回 needs_browser_debug，属环境未就绪而非能力缺失",
        "positions": rows,
        "pkg": {k: _has(k) for k in ("cv2", "numpy", "PIL", "onnxruntime",
                                     "torch", "transformers", "ultralytics",
                                     "timm", "diffusers", "supervision",
                                     "segment_anything", "pytesseract",
                                     "uiautomation")},
    }


# ────────────────────────── 2. 决策矩阵 ──────────────────────────
def matrix() -> dict:
    """一眼看全：每组有哪些位、哪些能用、缺什么。"""
    out: dict = {}
    for p in POSITIONS:
        st, missing = _resolve_status(p)
        out.setdefault(p["group"], []).append({
            "id": p["id"], "cn": p["cn"], "status": st,
            "missing": missing, "kind": p["kind"],
            "src": p["src"], "stars": p.get("stars"),
        })
    return {"ok": True, "groups": ["读", "懂", "找", "造"], "matrix": out}


# ────────────────────────── 3. 选型 ──────────────────────────
def _score(intent: str) -> list:
    """按「命中关键词的总长度」打分 —— 长词更具体，短词更泛。

    为什么不用命中个数：只数个数会让「页面」(cdp_dom) 和「像不像」(feature_embed)
    打平，再靠字母序决出 cdp_dom —— 实测「刚才那个页面和现在像不像」就是这么错判的。
    改成按词长加权后，「像不像」(3) 压过「页面」(2)，判对。
    """
    q = (intent or "").lower()
    rows = []
    for p in POSITIONS:
        hits = [k for k in p["kw"] if k.lower() in q]
        if hits:
            rows.append((sum(len(k) for k in hits), len(hits), p["id"]))
    rows.sort(key=lambda r: (-r[0], -r[1], r[2]))
    return rows


# 🔴 2026-11-26 根因修复：OCR 的「文字/文本」关键词太泛，把明确的**文本统计**意图
# （统计一段文字的词数 / 数一下这段文本多少字）劫持进视觉车道，路由成 ocr 而非 count_words。
# 这些是本体能力位（count_words）的活儿，没有图、不需要读屏。反向门禁：命中此类
# 文本处理动词时，即便撞上「文字/文本」也不进视觉车道，交回通用主路的本体能力启发式。
_NONVISUAL_TEXT_OPS = ("词数", "字数", "统计一段文字", "数一下", "多少个词", "多少个字",
                        "统计词", "统计字", "计算词", "计算字", "words count")


def matched(intent: str) -> bool:
    """意图是否真的落在视觉作战区的词汇表里。

    给大脑车道做门禁：宁可漏判（交回通用主路），也不要用外挂提示词误劫持
    —— 实测「帮我写个 python 脚本读 csv」会被裸「读」误命中。
    """
    q = (intent or "").lower()
    # 明确的文本统计/处理意图 ⇒ 不是视觉活，交回本体能力主路（如 count_words）
    if any(op in q for op in _NONVISUAL_TEXT_OPS):
        return False
    return bool(_score(intent))


def decide(intent: str) -> dict:
    """大脑执行层问"这事该用哪个视觉能力"，这里给答案。

    主选永远给**本机真能跑**的位；想用但缺依赖的位进 alternatives 并在 missing 里
    写明缺什么 —— 不把跑不了的当主选。
    """
    intent = (intent or "").strip()
    if not intent:
        return {"ok": False, "reason": "需要 intent：说明你要看什么"}

    scored = _score(intent)
    if not scored:
        base = _BY_ID["vision_grounding"]
        return {"ok": True, "intent": intent[:120], "degraded": True,
                "degraded_reason": "没匹配到具体视觉位，回分层契约（先结构后像素）",
                "pick": {"id": base["id"], "cn": base["cn"], "kind": base["kind"],
                         "status": "available", "why": base["use"],
                         "cost": base["cost"], "chain": ["vision_grounding"]},
                "alternatives": [], "missing": []}

    avail, blocked = [], []
    for weight, nhits, pid in scored:
        p = _BY_ID[pid]
        st, missing = _resolve_status(p)
        item = {"id": pid, "cn": p["cn"], "kind": p["kind"],
                # op：多位共用同一个 kind 时，调用方照这个 op 调才落到**这一位**
                # （否则 decide 说 region_scan、调用方用 vision_arsenal 默认 op 会跑歪）
                "op": p.get("op"),
                "hits": nhits, "weight": weight,
                "status": st, "why": p["use"], "cost": p["cost"],
                "chain": [pid] + list(p["fallback"])}
        (avail if st == "available" else blocked).append((item, missing))

    missing_out = [{"id": it["id"], "cn": it["cn"], "need": m,
                    "repo": _BY_ID[it["id"]].get("repo"),
                    "stars": _BY_ID[it["id"]].get("stars")}
                   for it, m in blocked]

    if avail:
        pick = avail[0][0]
        return {"ok": True, "intent": intent[:120], "degraded": False,
                "pick": pick,
                "alternatives": [it for it, _ in avail[1:4]],
                "missing": missing_out}

    # 想用的都缺依赖 → 落到最近的可降级位，并如实自曝
    want = blocked[0][0]
    for cand in want["chain"][1:]:
        p = _BY_ID.get(cand)
        if p is None:
            # 降级目标是区外能力位（如 comfy_native）—— 不装作体检过，如实标 external
            return {"ok": True, "intent": intent[:120], "degraded": True,
                    "degraded_reason": "%s 缺依赖（%s），降级到区外能力位 %s —— 其可用性需现场确认"
                                        % (want["cn"], "、".join(blocked[0][1]), cand),
                    "pick": {"id": cand, "cn": cand, "kind": cand, "status": "external",
                             "why": "区外能力位（未纳入视觉作战区体检）",
                             "cost": "未知", "chain": [cand]},
                    "alternatives": [], "missing": missing_out, "wanted": want}
        st, _m = _resolve_status(p)
        if st == "available":
            return {"ok": True, "intent": intent[:120], "degraded": True,
                    "degraded_reason": "%s 缺依赖（%s），降级到 %s"
                                        % (want["cn"], "、".join(blocked[0][1]), p["cn"]),
                    "pick": {"id": p["id"], "cn": p["cn"], "kind": p["kind"],
                             "status": st, "why": p["use"], "cost": p["cost"],
                             "chain": list(p["fallback"]) and [p["id"]] + list(p["fallback"]) or [p["id"]]},
                    "alternatives": [], "missing": missing_out, "wanted": want}

    return {"ok": True, "intent": intent[:120], "degraded": True,
            "degraded_reason": "所有相关视觉位都缺依赖，本机暂不可达",
            "pick": None, "alternatives": [], "missing": missing_out, "wanted": want}


# ────────────────────────── 4. 两个新位（本机真跑）──────────────────────────
def _imread(path: str):
    """中文路径安全的读图。cv2.imread 在非 ASCII 路径上会直接返回 None。"""
    import cv2
    import numpy as np
    if not os.path.exists(path):
        raise FileNotFoundError("图片不存在: %s" % path)
    buf = np.fromfile(path, dtype=np.uint8)
    img = cv2.imdecode(buf, cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("解不开这张图（格式不支持？）: %s" % path)
    return img


def template_match(image: str, template: str, threshold: float = 0.80, max_hits: int = 5) -> dict:
    """在 image 里找 template 的所有位置。回坐标，不回图。"""
    import cv2
    if not image or not template:
        return {"ok": False, "reason": "需要 image 与 template 两个本地路径"}
    img, tpl = _imread(image), _imread(template)
    ih, iw = img.shape[:2]
    th, tw = tpl.shape[:2]
    if th > ih or tw > iw:
        return {"ok": False, "reason": "模板(%dx%d)比底图(%dx%d)还大" % (tw, th, iw, ih)}

    # 方差守卫：纯色/低纹理模板会让 matchTemplate 在任意位置都给出 1.0，是假阳性温床
    gray_tpl = cv2.cvtColor(tpl, cv2.COLOR_BGR2GRAY)
    tpl_std = float(gray_tpl.std())
    if tpl_std < 8.0:
        return {"ok": False, "template_std": round(tpl_std, 2),
                "reason": "模板太平（灰度标准差 %.1f，几乎纯色），匹配不可信 —— 换一块有字或有纹理的模板" % tpl_std}

    res = cv2.matchTemplate(img, tpl, cv2.TM_CCOEFF_NORMED)
    hits = []
    r = res.copy()
    for _ in range(max_hits):
        _min, maxv, _minloc, maxloc = cv2.minMaxLoc(r)
        if maxv < threshold:
            break
        x, y = int(maxloc[0]), int(maxloc[1])
        hits.append({"x": x, "y": y, "w": tw, "h": th,
                     "cx": x + tw // 2, "cy": y + th // 2,
                     "score": round(float(maxv), 4)})
        # 抑制邻域，避免同一个图标反复命中
        x0, y0 = max(0, x - tw // 2), max(0, y - th // 2)
        x1, y1 = min(r.shape[1], x + tw), min(r.shape[0], y + th)
        r[y0:y1, x0:x1] = -1.0
    return {"ok": True, "backend": "opencv.matchTemplate",
            "image_size": [iw, ih], "template_size": [tw, th],
            "template_std": round(tpl_std, 2),
            "threshold": threshold, "count": len(hits), "hits": hits}


def region_scan(image: str, min_area: int = 400, max_area: int = 400000,
                min_ratio: float = 0.15, max_ratio: float = 6.0,
                limit: int = 40) -> dict:
    """扫出画面里"像一块块"的矩形（按钮/输入框/卡片），按面积降序。不回图。"""
    import cv2
    if not image:
        return {"ok": False, "reason": "需要 image：本地截图路径"}
    img = _imread(image)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    gray = cv2.GaussianBlur(gray, (3, 3), 0)
    edges = cv2.Canny(gray, 40, 120)
    edges = cv2.dilate(edges, None, iterations=2)
    contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    rects = []
    for c in contours:
        x, y, w, h = cv2.boundingRect(c)
        area = w * h
        if area < min_area or area > max_area or h == 0:
            continue
        ratio = w / float(h)
        if ratio < min_ratio or ratio > max_ratio:
            continue
        rects.append({"x": x, "y": y, "w": w, "h": h,
                      "cx": x + w // 2, "cy": y + h // 2,
                      "area": area, "ratio": round(ratio, 2)})
    rects.sort(key=lambda r: -r["area"])
    rects = rects[:limit]
    return {"ok": True, "backend": "opencv.findContours",
            "image_size": [img.shape[1], img.shape[0]],
            "count": len(rects), "rects": rects}


# ────────────────────────── 5. 统一入口 ──────────────────────────
def run(op: str = "decide", **kw) -> dict:
    op = str(op or "decide")
    if op in ("decide", "pick", "route"):
        return decide(kw.get("intent") or kw.get("query") or "")
    if op in ("status", "health"):
        return status(kw.get("group") or "")
    if op in ("matrix", "table", "all"):
        return matrix()
    if op == "template_match":
        return template_match(kw.get("image"), kw.get("template"),
                              float(kw.get("threshold") or 0.80),
                              int(kw.get("max_hits") or 5))
    if op == "region_scan":
        return region_scan(kw.get("image"))
    if op == "detect":
        from . import vision_detect as VD
        return VD.run("detect", **kw)
    if op in ("similarity", "embed", "nearest"):
        from . import vision_embed as VE
        return VE.run(op, **kw)
    if op in ("understand", "vlm_understand", "caption"):
        return cloud_understand(kw.get("image") or kw.get("path") or "",
                                str(kw.get("prompt") or kw.get("q") or ""),
                                op)
    if op in ("t2i", "text2image", "generate"):
        return cloud_t2i(str(kw.get("prompt") or kw.get("q") or ""),
                         str(kw.get("out") or ""),
                         str(kw.get("size") or "1024x1024"))
    if op in ("img_edit", "edit", "inpaint"):
        return cloud_img_edit(kw.get("image") or kw.get("path") or "",
                              str(kw.get("prompt") or ""),
                              str(kw.get("out") or ""))
    return {"ok": False, "reason": "未知 op: %s（支持 decide/status/matrix/template_match/"
                                   "region_scan/detect/similarity/embed/nearest/"
                                   "understand/caption/t2i/img_edit）" % op}


def cloud_t2i(prompt: str, out: str = "", size: str = "1024x1024") -> dict:
    """**文生图（云端执行体）**—— 本地不装 diffusers 也能出图（只花 token）。

    实测（2026-11-28）：`POST /images/generations` 回 `data[0].url`，正常可用。
    """
    if not prompt.strip():
        return {"ok": False, "status": "user_error", "why": "缺 prompt"}
    ok, why = _cloud_vision_ready()
    if not ok:
        return {"ok": False, "status": "needs_dependency", "missing": [why]}
    try:
        from .tools.comfy_native import _agnes_image
        dst = pathlib.Path(out).expanduser() if out else (
            pathlib.Path("state") / "t2i_out" / ("cloud_%d.png" % int(time.time() * 1000)))
        r = _agnes_image(prompt=prompt, out=dst, model="agnes-image-2.5-flash", size=size)
        if not r.get("ok"):
            return dict(r, op="t2i")
        return {"ok": True, "op": "t2i", "prompt": prompt, "out": str(dst),
                "bytes": r.get("bytes"), "engine": "cloud", "model": r.get("model"),
                "local_weights": False,
                "note": "算力在云端（只花 token）；本地未装 diffusers"}
    except Exception as e:                            # noqa: BLE001
        return {"ok": False, "status": "cloud_error",
                "detail": "%s: %s" % (type(e).__name__, str(e)[:120])}


def cloud_img_edit(image: str, prompt: str, out: str = "") -> dict:
    """**图生图 / 修复（云端执行体）**—— 必须走 multipart 上传（实测契约）。

    实测（2026-11-28，三条硬证据）：
      · JSON 传 `image` 字符串 ⇒ 400 `'image' must be provided as a multipart file upload`
      · JSON 传 `images` 数组  ⇒ 500 `aimage_edit() missing 1 required positional argument`
      · multipart 传 `image` 文件 ⇒ 服务端接受，当前回
        `503 ServiceUnavailableError - no available server`（**上游图生图后端不可用**）
    所以：契约已接对，后端不可用时**如实报 503/upstream_down**，绝不返回假图。
    """
    p = pathlib.Path(str(image)).expanduser() if image else None
    if not p or not p.is_file():
        return {"ok": False, "status": "not_found", "path": str(image)}
    if not prompt.strip():
        return {"ok": False, "status": "user_error", "why": "缺 prompt"}
    ok, why = _cloud_vision_ready()
    if not ok:
        return {"ok": False, "status": "needs_dependency", "missing": [why]}
    import urllib.error
    import urllib.request
    import uuid
    from .tools.comfy_native import _agnes_conf
    conf = _agnes_conf()
    suf = p.suffix.lower().lstrip(".") or "png"
    mime = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg",
            "webp": "image/webp"}.get(suf, "application/octet-stream")
    bd = "----gbt" + uuid.uuid4().hex
    parts = []
    for k, v in (("model", "agnes-image-2.5-flash"), ("prompt", prompt),
                 ("output_format", "png")):
        parts.append(("--%s\r\n" % bd).encode())
        parts.append(('Content-Disposition: form-data; name="%s"\r\n\r\n' % k).encode())
        parts.append(str(v).encode("utf-8"))
        parts.append(b"\r\n")
    parts.append(("--%s\r\n" % bd).encode())
    parts.append(('Content-Disposition: form-data; name="image"; filename="%s"\r\n'
                  % p.name).encode())
    parts.append(("Content-Type: %s\r\n\r\n" % mime).encode())
    parts.append(p.read_bytes())
    parts.append(b"\r\n")
    parts.append(("--%s--\r\n" % bd).encode())
    body = b"".join(parts)
    req = urllib.request.Request(
        conf["base"].rstrip("/") + "/images/edits", data=body, method="POST",
        headers={"Content-Type": "multipart/form-data; boundary=%s" % bd,
                 "Authorization": "Bearer " + conf["key"]})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            raw = r.read()
    except urllib.error.HTTPError as e:
        det = e.read().decode("utf-8", "replace")[:300]
        st = "upstream_down" if e.code in (500, 502, 503, 504) else "http_error"
        return {"ok": False, "op": "img_edit", "status": st, "code": e.code,
                "detail": det,
                "note": ("multipart 契约已接对；上游图生图后端不可用（实测 503 no available server）"
                         if st == "upstream_down" else "请求被拒，见 detail")}
    except Exception as e:                            # noqa: BLE001
        return {"ok": False, "op": "img_edit", "status": "unreachable",
                "detail": "%s: %s" % (type(e).__name__, str(e)[:120])}
    import base64
    import json as _json
    try:
        d = _json.loads(raw.decode("utf-8", "replace"))
    except Exception:                                 # noqa: BLE001
        return {"ok": False, "op": "img_edit", "status": "not_json",
                "head": raw[:160].decode("latin-1", "replace")}
    item = (d.get("data") or [{}])[0] if isinstance(d.get("data"), list) else {}
    b64 = item.get("b64_json") or d.get("b64_json")
    url = item.get("url") or d.get("url")
    dst = pathlib.Path(out).expanduser() if out else (
        pathlib.Path("state") / "img_edit_out" / ("edit_%d.png" % int(time.time() * 1000)))
    dst.parent.mkdir(parents=True, exist_ok=True)
    try:
        if b64:
            dst.write_bytes(base64.b64decode(b64))
        elif url:
            with urllib.request.urlopen(urllib.request.Request(
                    url, headers={"User-Agent": "gbt/1.0"}), timeout=180) as r2:
                dst.write_bytes(r2.read())
        else:
            return {"ok": False, "op": "img_edit", "status": "bad_response",
                    "detail": "云端没给 url 也没给 b64", "keys": list(d)[:8]}
    except Exception as e:                            # noqa: BLE001
        return {"ok": False, "op": "img_edit", "status": "download_failed",
                "detail": "%s: %s" % (type(e).__name__, str(e)[:120])}
    return {"ok": True, "op": "img_edit", "src": str(p), "out": str(dst),
            "bytes": dst.stat().st_size, "engine": "cloud", "local_weights": False}


def cloud_understand(image: str, prompt: str = "", op: str = "understand") -> dict:
    """**图文理解 / 图像描述（云端执行体）**—— 本地无权重时的合法退路。

    2026-11-28 加：本机无 CUDA、可用内存 0.8GB，VLM/BLIP 权重（1~16GB）装不下；
    但「这张图是什么意思」「图里有什么」完全能由云端多模态算力做（只花 token，
    符合主人定的「云端模型反向调用云端算力，本地只做契约与闸」主线）。

    口径：
      · 缺通道 ⇒ 如实 needs_dependency（不假装看懂）；
      · 真看图 ⇒ 图以 data-URI 进多模态（不是只报文件名）；
      · 回 `engine=cloud` 并标 `local_weights=False`，让人知道算力在哪。
    """
    p = pathlib.Path(str(image)).expanduser() if image else None
    if not p or not p.is_file():
        return {"ok": False, "status": "not_found", "path": str(image)}
    ok, why = _cloud_vision_ready()
    if not ok:
        return {"ok": False, "status": "needs_dependency", "missing": [why],
                "how": "配 AGNES_BASE_URL / AGNES_API_KEY，或装本地权重"}
    import base64
    suf = p.suffix.lower().lstrip(".") or "png"
    mime = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg",
            "webp": "image/webp", "bmp": "image/bmp"}.get(suf, "application/octet-stream")
    uri = "data:%s;base64,%s" % (mime, base64.b64encode(p.read_bytes()).decode("ascii"))
    ask = prompt.strip() or ("用一句话描述这张图：画面主体、动作、场景、氛围。" if op == "caption"
                             else "这张图是什么意思？说清画面内容、可见文字与场景。")
    try:
        from .tools.comfy_native import _agnes_post
        r = _agnes_post("/chat/completions", {
            "model": "agnes-3.0-flash",
            "messages": [{"role": "user", "content": [
                {"type": "text", "text": ask},
                {"type": "image_url", "image_url": {"url": uri}}]}],
            "temperature": 0}, timeout=180)
    except Exception as e:                            # noqa: BLE001
        return {"ok": False, "status": "cloud_error",
                "detail": "%s: %s" % (type(e).__name__, str(e)[:120])}
    if not r.get("ok"):
        det = str(r.get("detail") or "")
        st = "rate_limited" if "rate limit" in det.lower() else (r.get("status") or "cloud_error")
        return {"ok": False, "status": st, "detail": det[:200],
                "retry_after_s": 60 if st == "rate_limited" else None}
    data = r.get("data") or {}
    try:
        txt = str((data.get("choices") or [{}])[0].get("message", {}).get("content", "")).strip()
    except Exception:                                 # noqa: BLE001
        txt = ""
    if not txt:
        return {"ok": False, "status": "empty_answer",
                "detail": "云端回了空内容（可能限流或图片过大）"}
    return {"ok": True, "op": op, "path": str(p), "text": txt, "description": txt,
            "engine": "cloud", "model": "agnes-3.0-flash", "local_weights": False,
            "note": "算力在云端（只花 token）；本地未装 VLM 权重", "ms": r.get("ms")}
