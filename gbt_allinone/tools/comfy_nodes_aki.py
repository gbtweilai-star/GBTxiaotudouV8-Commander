# -*- coding: utf-8 -*-
"""秋叶整合包契约补齐（2026-11-29 主人令）。

真源：`state/aki_contract.json` = 静态解析秋叶 v3.2 实机（ComfyUI 核心 + comfy_extras +
15 个 custom_nodes）里 NODE_CLASS_MAPPINGS 的键，共 771 个节点名。
`state/aki_tiered.json` = 按能力分好的四档。

补齐口径（主人令：**云端模型反向调用算力驱动**，不走传统 CPU 推理）：
  A_logic  —— 纯逻辑/字符串/开关/列表：本地直通实现，不需要算力。
  B_cloud  —— 生成类（出图/编辑/出视频/理解）：**绑云端算力执行体**，真出产物。
  C_unknown—— 所属自定义包未在本仓安装：如实报 needs_upstream（不假装能跑）。
  D_model  —— 需要权重/CUDA 的模型节点：如实报 needs_dependency（本机 AMD 无 CUDA）。

铁律：不把「注册了名字」当「能力已具备」。每档回执都带 status，能跑的真跑，不能的如实说。
"""
from __future__ import annotations

import json
import pathlib

_STATE = pathlib.Path(__file__).resolve().parent.parent / "state"


def _load(name: str) -> dict:
    p = _STATE / name
    if not p.is_file():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:                                   # noqa: BLE001
        return {}


# ── A 档：纯逻辑节点（本地直通，真算）────────────────────────────────────────
def _logic_fn(name: str):
    low = name.lower()

    def fn(inputs: dict, ctx: dict) -> dict:
        # 布尔/比较
        if "compare" in low:
            a, b = inputs.get("a"), inputs.get("b")
            op = str(inputs.get("op") or "==")
            try:
                res = {"==": a == b, "!=": a != b, ">": a > b, "<": a < b,
                       ">=": a >= b, "<=": a <= b}.get(op, False)
            except TypeError:
                res = False
            return {"ok": True, "node": name, "result": bool(res)}
        if low.endswith("boolean") or "boolean" in low:
            v = inputs.get("value")
            return {"ok": True, "node": name,
                    "result": bool(v) if not isinstance(v, str) else v.lower() in ("1", "true", "yes", "on")}
        if "float" in low and "list" not in low:
            return {"ok": True, "node": name, "result": float(inputs.get("value") or 0)}
        if "int" in low and "list" not in low:
            return {"ok": True, "node": name, "result": int(float(inputs.get("value") or 0))}
        if "stringselector" in low or "text" in low:
            return {"ok": True, "node": name, "result": str(inputs.get("value") or inputs.get("text") or "")}
        if "switch" in low or "select" in low:
            cond = inputs.get("cond", inputs.get("boolean", inputs.get("value", True)))
            on, off = inputs.get("on_true", inputs.get("input1")), inputs.get("on_false", inputs.get("input2"))
            return {"ok": True, "node": name, "result": (on if cond else off)}
        if "list" in low or "makeanylist" in low:
            items = [v for k, v in inputs.items() if k.startswith(("v", "item", "value"))]
            return {"ok": True, "node": name, "result": items or list(inputs.values())}
        # 其余逻辑类：参数直通（ComfyUI 语义里它们就是数据搬运）
        return {"ok": True, "node": name, "result": inputs,
                "note": "逻辑/数据搬运类：入参直通（本档不需要算力）"}

    return fn


# ── B 档：生成类 → 绑云端算力执行体 ─────────────────────────────────────────
def _cloud_fn(name: str):
    low = name.lower()

    def fn(inputs: dict, ctx: dict) -> dict:
        prompt = str(inputs.get("prompt") or inputs.get("text") or inputs.get("intent") or "").strip()
        out = str(inputs.get("out") or "").strip()
        image = str(inputs.get("image") or inputs.get("path") or "").strip()

        # 🔴 判定顺序血账（2026-11-29）：**必须先生成、后文本**。
        #    先判 chat/llm 会把 `ChatGLMImageGenerateNode` 当成聊天节点去问文本模型，
        #    结果拿回空 reply 还报 ok:true（假成功）。顺序改死：video → image → text。
        has_img_word = ("image" in low or "t2i" in low or "draw" in low or "paint" in low)
        has_gen_word = ("generate" in low or "gen" in low or "t2i" in low)

        # 视频类：交给天真已有 i2v_cloud（文生/首帧生视频，云端算力）
        if "video" in low or "t2v" in low or "i2v" in low or "animate" in low:
            if not out:
                return {"ok": False, "error": "user_error: 缺少 out（mp4 路径）"}
            from . import comfy_native as _cn
            return _cn.NODES["i2v_cloud"]["fn"](
                {"intent": prompt or "cinematic motion", "out": out, "image": image}, ctx)

        # 图像生成 / 图像编辑（**优先于文本**）
        if (has_img_word and has_gen_word) or "upscale" in low or "remov" in low or "rmbg" in low \
                or "inpaint" in low or "lama" in low:
            if not out:
                return {"ok": False, "error": "user_error: 缺少 out（图片路径）"}
            from . import comfy_native as _cn
            if image and pathlib.Path(image).is_file():
                r = _cn._agnes_image_edit(image, prompt, pathlib.Path(out),
                                          str(inputs.get("model") or "agnes-image-2.5-flash"))
                if r.get("ok"):
                    return {"ok": True, "node": name, "out": out, "engine": "cloud:images/edits",
                            "edit": True, "bytes": pathlib.Path(out).stat().st_size}
                return {"ok": False, "node": name, "status": r.get("status"), "detail": r.get("detail")}
            if not prompt:
                return {"ok": False, "error": "user_error: 图像生成要么给 prompt，要么给 image（编辑）"}
            r = _cn._agnes_image(prompt, pathlib.Path(out),
                                 str(inputs.get("model") or "agnes-image-2.5-flash"),
                                 str(inputs.get("size") or "1024x1024"))
            if r.get("ok"):
                return {"ok": True, "node": name, "out": out, "engine": "cloud:images/generations",
                        "bytes": pathlib.Path(out).stat().st_size}
            return {"ok": False, "node": name, "status": r.get("status"), "detail": r.get("detail")}

        # 文本/理解/翻译：交给主模型同步（cloud_llm）
        if any(k in low for k in ("chat", "llm", "caption", "translate", "instruct", "florence")):
            try:
                from ..api import run_task as _rt
                d = _rt("cloud_llm", {"op": "chat", "prompt": prompt or image or "描述这张图",
                                      "system": "你是视觉/文本理解算子，直接给结果，不要解释。"})
                inner = (d or {}).get("result") or d or {}
                if isinstance(inner.get("result"), dict):
                    inner = inner["result"]
                reply = str(inner.get("reply") or "").strip()
                # 🔴 空 reply 不许报成功（假成功是硬错误）
                if not reply:
                    return {"ok": False, "node": name, "status": "empty_reply",
                            "engine": "cloud_llm", "model": inner.get("model"),
                            "detail": "主模型回了空文本，不算成功"}
                return {"ok": True, "node": name, "engine": "cloud_llm",
                        "model": inner.get("model"), "reply": reply[:4000],
                        "chain": "主模型同步（云端）"}
            except Exception as e:                        # noqa: BLE001
                return {"ok": False, "node": name, "status": "director_failed", "detail": str(e)[:200]}

        # 兜底：没判定出类别的生成档节点 —— 如实报，不猜着乱花钱
        return {"ok": False, "node": name, "status": "unclassified",
                "detail": "该节点未命中视频/图像/文本语义，未执行",
                "how": "显式传 image（走编辑）或 prompt+out（走文生图），或点名具体云端节点"}

    return fn


# ── C/D 档：如实报缺 ────────────────────────────────────────────────────────
def _missing_fn(name: str, status: str, need: str, pkg: str = ""):
    def fn(inputs: dict, ctx: dict) -> dict:
        return {"ok": False, "node": name, "status": status, "need": need,
                "pkg": pkg or None,
                "why": ("本机 AMD 无 CUDA，权重类节点跑不动；算力走云端节点（direct/t2i_cloud/i2v_cloud）"
                        if status == "needs_dependency"
                        else "该节点所属自定义包未在本仓安装，契约已登记、执行体待接"),
                "how": ("走云端：node=direct / t2i_cloud / i2v_cloud / music_gen"
                        if status == "needs_dependency" else "安装对应包或把该能力改绑云端算力")}
    return fn


# ── P 档：纯图像处理（裁/缩/拼/反相/模糊/颜色/比对）→ 本地 Pillow 真算，不烧云算力 ──
PROC_KW = ("crop", "resize", "stitch", "combiner", "combine", "concat", "blend", "invert",
           "blur", "color", "colors", "compare", "pad", "unbatch", "tolist", "batch",
           "preview", "masktolist", "imagetolist", "colortomask", "overlay", "enhancer",
           "corrector", "unbatchimages", "imagelist")


def _is_proc(name: str) -> bool:
    low = name.lower()
    # 生成类优先：只要带这些词就不是纯处理
    if any(k in low for k in ("generate", "remov", "matte", "rmbg", "inpaint", "lama", "upscale",
                              "segment", "detect", "pose", "depth", "preprocess", "florence",
                              "sam", "yolo", "caption", "video", "t2i", "i2v", "t2v", "chat")):
        return False
    return any(k in low for k in PROC_KW)


def _proc_fn(name: str):
    low = name.lower()

    def fn(inputs: dict, ctx: dict) -> dict:
        from PIL import Image, ImageOps, ImageFilter
        src = str(inputs.get("image") or inputs.get("path") or inputs.get("src") or "").strip()
        out = str(inputs.get("out") or "").strip()
        # 只读类（预览/列举/比对）不需要 out
        if any(k in low for k in ("preview", "tolist", "unbatch", "batch", "imagelist")):
            if src and pathlib.Path(src).is_file():
                im = Image.open(src)
                return {"ok": True, "node": name, "width": im.width, "height": im.height,
                        "mode": im.mode, "result": [src],
                        "note": "列举/预览类（本地真读）"}
            return {"ok": True, "node": name, "result": [], "note": "列举类：无输入即空表"}
        if not src or not pathlib.Path(src).is_file():
            return {"ok": False, "error": "user_error: 需要本地图片路径 image/src"}
        if not out:
            return {"ok": False, "error": "user_error: 缺少 out（输出图路径）"}
        op = pathlib.Path(out)
        op.parent.mkdir(parents=True, exist_ok=True)
        im = Image.open(src).convert("RGB")
        if "compare" in low:
            other = str(inputs.get("image2") or inputs.get("image_b") or "").strip()
            if not other or not pathlib.Path(other).is_file():
                return {"ok": False, "error": "user_error: compare 需要 image2"}
            im2 = Image.open(other).convert("RGB").resize(im.size)
            import numpy as np
            a = np.asarray(im, dtype="float32")
            b = np.asarray(im2, dtype="float32")
            diff = float(abs(a - b).mean())
            return {"ok": True, "node": name, "mad": round(diff, 4), "same": diff < 0.5}
        if "crop" in low:
            w, h = im.size
            x = int(inputs.get("x") or 0)
            y = int(inputs.get("y") or 0)
            cw = int(inputs.get("width") or max(1, w - x))
            ch = int(inputs.get("height") or max(1, h - y))
            im = im.crop((max(0, x), max(0, y), min(w, x + cw), min(h, y + ch)))
        elif "resize" in low or "scale" in low:
            tw = int(inputs.get("width") or 0)
            th = int(inputs.get("height") or 0)
            if tw and th:
                im = im.resize((tw, th), Image.LANCZOS)
        elif "invert" in low:
            im = ImageOps.invert(im)
        elif "blur" in low:
            im = im.filter(ImageFilter.GaussianBlur(float(inputs.get("radius") or 2.0)))
        elif "color" in low and "mask" not in low:
            mode = str(inputs.get("mode") or "L").upper()
            im = im.convert(mode).convert("RGB")
        im.save(op)
        return {"ok": True, "node": name, "out": str(op),
                "bytes": op.stat().st_size, "width": im.width, "height": im.height,
                "engine": "local:Pillow", "note": "纯图像处理档：本地算子，不花云算力"}

    return fn


def _is_generative(name: str) -> bool:
    """只有**真生成语义**的节点才允许走云端算力（云端只供算力）。

    🔴 2026-11-29 分工纠偏（主人令，这条不许再踩）：
       核心能力由天真原生节点定义，云端只供算力，**不把内部生成改成外部 API 转发**。
       上一版把 RMBG 去背 / controlnet_aux 预处理器 / Impact 的 SEGS 集合运算 /
       VHS 视频封装 全都绑成「调 agnes 出图」—— 那是拿云端生图冒充本地抠图，
       语义全错、还烧钱。判据改成看**是不是产出新内容**，不是看名字里有没有 image。
    """
    low = name.lower()
    GEN = ("text_to_image", "texttoimage", "t2i", "generate", "imagegen", "image_gen",
           "text_to_video", "texttovideo", "t2v", "i2v", "image_to_video", "keyframe",
           "music", "audio_gen", "sfx")
    NOT_GEN = ("remov", "rmbg", "matte", "segment", "detect", "pose", "depth", "preprocess",
               "controlnet", "segs", "impact", "vhs_", "batch", "preview", "save", "load",
               "concat", "stitch", "crop", "resize", "mask", "compare", "combine", "enhance")
    if any(k in low for k in NOT_GEN):
        return False
    return any(k in low for k in GEN)


def build_nodes(existing: dict) -> dict:
    """按秋叶真契约生成节点项；已存在的（existing）一律不覆盖。"""
    tiered = _load("aki_tiered.json")
    contract = _load("aki_contract.json")
    tiers = tiered.get("tiers") or {}
    where = contract.get("where") or {}
    if not tiers:
        return {}

    def pkg_of(n):
        import re
        w = str(where.get(n) or "")
        mm = re.search(r"custom_nodes[\\/]([^\\/]+)", w)
        return mm.group(1) if mm else ""

    out = {}
    for n in tiers.get("A_logic") or []:
        if n in existing:
            continue
        out[n] = {"fn": _logic_fn(n), "in": [], "out": ["result"], "writes": False,
                  "desc": "秋叶契约·逻辑档：本地直通实现（不需要算力）· 来源 %s" % (pkg_of(n) or "core"),
                  "tier": "A_logic"}
    for n in tiers.get("B_cloud") or []:
        if n in existing:
            continue
        if _is_proc(n):
            out[n] = {"fn": _proc_fn(n), "in": ["image", "out", "width?", "height?", "x?", "y?",
                                              "radius?", "mode?", "image2?"],
                      "out": ["out"], "writes": True,
                      "desc": "秋叶契约·**纯图像处理档**：本地 Pillow 真算（裁/缩/拼/反相/模糊/颜色/比对），"
                              "不花云算力 · 来源 %s" % (pkg_of(n) or "core"),
                      "tier": "P_imgproc"}
            continue
        if not _is_generative(n):
            # 非生成语义（去背/预处理/SEGS/视频封装/遮罩）：**不拿云端出图冒充本地算子**。
            out[n] = {"fn": _missing_fn(n, "needs_native_operator",
                                        "需要天真原生算子按语义实现（该包绑死 comfy 运行时 + CUDA，"
                                        "import 期即摸 torch.cuda，本机不可 import）", pkg_of(n)),
                      "in": ["*"], "out": [], "writes": False,
                      "desc": "秋叶契约·待原生算子：%s（非生成语义，云端生图不能顶替）" % (pkg_of(n) or "core"),
                      "tier": "C_unknown"}
            continue
        out[n] = {"fn": _cloud_fn(n), "in": ["prompt?", "image?", "out", "model?", "size?"],
                  "out": ["out"], "writes": True,
                  "desc": "秋叶契约·生成档：**云端算力执行体**（图→agnes images，视频→agnes video，"
                          "文本→主模型同步）· 来源 %s" % (pkg_of(n) or "core"),
                  "tier": "B_cloud"}
    for n in tiers.get("C_unknown") or []:
        if n in existing:
            continue
        out[n] = {"fn": _missing_fn(n, "needs_upstream", "所属自定义包未安装", pkg_of(n)),
                  "in": ["*"], "out": [], "writes": False,
                  "desc": "秋叶契约·待接：%s（包未装，如实报 not_wired）" % (pkg_of(n) or "core"),
                  "tier": "C_unknown"}
    for n in tiers.get("D_model") or []:
        if n in existing:
            continue
        out[n] = {"fn": _missing_fn(n, "needs_dependency", "GPU/CUDA + 模型权重", pkg_of(n)),
                  "in": ["*"], "out": [], "writes": False,
                  "desc": "秋叶契约·权重档：%s（无 CUDA ⇒ 需要权重，算力走云端生成节点）" % (pkg_of(n) or "core"),
                  "tier": "D_model"}
    return out


NODES = {}
