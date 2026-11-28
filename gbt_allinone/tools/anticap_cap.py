# gbt-capability: anticap_captcha
# 开发者：自由的风 · GBT小土豆V8 · 永久钢印 · 2026-11-27
"""AntiCAP 验证码视觉能力封装（招三：手用我们自己的，零 torch）。

外部件 AntiCAP 3.3.5（81NewArk/AntiCAP, PyPI 免费 MIT）自带 7 个模型
（数学题/文字OCR/图标检测/文字检测/旋转/相似度/滑块），是"看清所有验证内容"
的专用视觉能力。但它的 manager.py 顶层 import torch（要 2.7，几百 MB 垃圾）——
本封装按 gbt-vendor-intake 招三：**规则用它的，推理用我们的**：

  · 不 import AntiCAP.core / manager（避开 torch + ultralytics）
  · 只加载它的纯逻辑模块（ocr/math_solver/similarity/rotation/slider/click，
    这些只 import numpy/re/Pillow + 自建 LiteManager）
  · LiteManager 提供 onnxruntime.InferenceSession 缓存（我们已有 ort 1.32）
  · 模型从 _upstream/anticap/AntiCAP/AntiCAP-Models/ 读（离线，不走它的网络下载）
  · 检测类（Detection_Icon/Text 用 .pt + YOLO）→ 重定向到我们已有的
    gbt_allinone.vision_detect（yolo11n.onnx + onnxruntime），零 torch

op：status / math / ocr / similarity / rotation / slider / detect_icon / detect_text / verify
门：全部是"看图读内容"的读类，免写门；不出网（模型本地），不落明文凭据。
"""
from __future__ import annotations

import base64
import importlib.util
import os
import sys
import types
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
_UPSTREAM = _ROOT / "_upstream" / "anticap" / "AntiCAP"
_MODELS = _UPSTREAM / "AntiCAP-Models"

STATUS = {
    "cap": "anticap_captcha",
    "tier": "vendor",
    "domain": "vision",
    "ops": ["status", "math", "ocr", "similarity", "rotation", "slider",
            "click_icon_order", "click_text_order", "detect_icon", "detect_text", "verify"],
    "upstream": "https://github.com/81NewArk/AntiCAP (MIT, pip anticap==3.3.5)",
    "models": str(_MODELS),
    "engine": "onnxruntime（零 torch）",
}


class LiteManager:
    """替代 AntiCAP.utils.manager.ModelManager：只提供纯逻辑模块要用的两样。"""

    def __init__(self):
        self.models: dict = {}
        self.charsets: dict = {}
        import onnxruntime as ort
        ort.set_default_logger_severity(3)

    def get_onnx_session(self, model_path, use_gpu=False):
        key = (str(model_path), bool(use_gpu))
        if key not in self.models:
            import onnxruntime as ort
            self.models[key] = ort.InferenceSession(str(model_path), providers=["CPUExecutionProvider"])
        return self.models[key]

    def get_charset(self, charset_path):
        p = str(charset_path)
        if p not in self.charsets:
            self.charsets[p] = Path(p).read_text(encoding="utf-8")
        return self.charsets[p]


_MGR: LiteManager | None = None
_MODS: dict = {}


def _load_modules() -> dict:
    """按包壳加载 AntiCAP 纯逻辑模块，绕开 core/manager 的 torch 依赖。"""
    global _MODS
    if _MODS:
        return _MODS
    if not _MODELS.is_dir():
        return {}
    pkg = types.ModuleType("AntiCAP"); pkg.__path__ = [str(_UPSTREAM)]
    sys.modules.setdefault("AntiCAP", pkg)
    utils = types.ModuleType("AntiCAP.utils"); utils.__path__ = [str(_UPSTREAM / "utils")]
    sys.modules.setdefault("AntiCAP.utils", utils)
    mods = types.ModuleType("AntiCAP.modules"); mods.__path__ = [str(_UPSTREAM / "modules")]
    sys.modules.setdefault("AntiCAP.modules", mods)

    def _mod(name, rel):
        full = "AntiCAP.modules." + name
        if full in sys.modules:
            return sys.modules[full]
        spec = importlib.util.spec_from_file_location(full, _UPSTREAM / rel)
        m = importlib.util.module_from_spec(spec)
        sys.modules[full] = m
        spec.loader.exec_module(m)
        return m

    # common 先加载（各模块依赖它）
    cspec = importlib.util.spec_from_file_location("AntiCAP.utils.common", _UPSTREAM / "utils" / "common.py")
    common = importlib.util.module_from_spec(cspec)
    sys.modules["AntiCAP.utils.common"] = common
    cspec.loader.exec_module(common)
    _MODS["common"] = common
    for n in ("ocr", "math_solver", "similarity", "rotation", "slider", "click"):
        try:
            _MODS[n] = _mod(n, f"modules/{n}.py")
        except Exception:
            pass
    return _MODS


def _manager() -> LiteManager:
    global _MGR
    if _MGR is None:
        _MGR = LiteManager()
    return _MGR


def _img_b64(path_or_b64: str) -> str:
    """入参是文件路径就转 base64，否则原样当 base64。"""
    p = Path(path_or_b64)
    if p.is_file():
        return base64.b64encode(p.read_bytes()).decode("ascii")
    return path_or_b64


def status() -> dict:
    models = sorted(p.name for p in _MODELS.glob("*")) if _MODELS.is_dir() else []
    mods = _load_modules()
    try:
        import onnxruntime as ort
        ort_ok = ort.__version__
    except Exception as e:
        ort_ok = "缺: %s" % e
    return {"ok": _MODELS.is_dir() and len(models) > 0, "op": "status",
            "model_dir": str(_MODELS), "models": models,
            "modules": sorted(mods.keys()), "onnxruntime": ort_ok,
            "note": "纯逻辑直取 + onnxruntime 推理，零 torch；检测类走 vision_detect(onnx)"}


def _call(module: str, fn: str, *args, **kwargs) -> dict:
    mods = _load_modules()
    m = mods.get(module)
    if m is None or not hasattr(m, fn):
        return {"ok": False, "reason": "AntiCAP 模块不可用: %s.%s" % (module, fn)}
    try:
        return getattr(m, fn)(_manager(), *args, **kwargs)
    except Exception as e:
        return {"ok": False, "reason": "%s.%s 失败: %s: %s" % (module, fn, type(e).__name__, e)}


def math(path_or_b64: str = "") -> dict:
    return _call("math_solver", "solve_math", _img_b64(path_or_b64))


def ocr(path_or_b64: str = "", png_fix: bool = False) -> dict:
    return _call("ocr", "solve_ocr", _img_b64(path_or_b64), False, png_fix)


def similarity(img1: str, img2: str) -> dict:
    return _call("similarity", "solve_compare_image_similarity", _img_b64(img1), _img_b64(img2))


def rotation(path_or_b64: str = "") -> dict:
    return _call("rotation", "solve_single_rotate", _img_b64(path_or_b64))


def slider(target: str, background: str) -> dict:
    return _call("slider", "solve_slider_match", _img_b64(target), _img_b64(background))


def click_icon_order(order: str, target: str) -> dict:
    """按序点图标：order=顺序提示图, target=目标图（返回该点哪个图标的坐标）"""
    return _call("click", "solve_click_icon_order", _img_b64(order), _img_b64(target))


def click_text_order(order: str, target: str) -> dict:
    """按序点文字：order=顺序提示图, target=目标图"""
    return _call("click", "solve_click_text_order", _img_b64(order), _img_b64(target))


def _detect_via_ours(path_or_b64: str) -> dict:
    """检测类用我们已有的 yolo11n.onnx（零 torch），不用 AntiCAP 的 .pt。"""
    raw = _img_b64(path_or_b64)
    import tempfile
    fd, p = tempfile.mkstemp(suffix=".png")
    try:
        os.write(fd, base64.b64decode(raw)); os.close(fd)
        from gbt_allinone import vision_detect as VD
        return VD.detect(p)
    finally:
        Path(p).unlink(missing_ok=True)


def detect_icon(path_or_b64: str = "") -> dict:
    return _detect_via_ours(path_or_b64)


def detect_text(path_or_b64: str = "") -> dict:
    # 文字检测先走 region_scan（cv2，专扫 UI 文字块），再兜 yolo
    import tempfile
    from gbt_allinone import vision_arsenal as VA
    raw = _img_b64(path_or_b64)
    fd, p = tempfile.mkstemp(suffix=".png")
    try:
        os.write(fd, base64.b64decode(raw)); os.close(fd)
        r = VA.run("region_scan", image=p)
        if r.get("ok"):
            return r
        return _detect_via_ours(path_or_b64)
    finally:
        Path(p).unlink(missing_ok=True)


def verify() -> dict:
    checks = []
    def ck(name, cond, got=None):
        checks.append({"name": name, "ok": bool(cond), "got": got})
    s = status()
    ck("模型目录在位", s.get("ok"), len(s.get("models") or []))
    ck("7个模型齐全", len(s.get("models") or []) >= 7, s.get("models"))
    ck("纯逻辑模块加载", "math_solver" in s.get("modules", []), s.get("modules"))
    ck("onnxruntime 就绪", isinstance(s.get("onnxruntime"), str) and not s["onnxruntime"].startswith("缺"), s.get("onnxruntime"))
    return {"ok": all(c["ok"] for c in checks), "checks": len(checks),
            "failed": [c for c in checks if not c["ok"]]}


def run(op: str = "status", **kw) -> dict:
    op = str(op or "status").strip().lower()
    handlers = {
        "status": lambda: status(),
        "math": lambda: math(kw.get("image", "")),
        "ocr": lambda: ocr(kw.get("image", ""), bool(kw.get("png_fix", False))),
        "similarity": lambda: similarity(kw.get("image1", ""), kw.get("image2", "")),
        "rotation": lambda: rotation(kw.get("image", "")),
        "slider": lambda: slider(kw.get("target", ""), kw.get("background", "")),
        "click_icon_order": lambda: click_icon_order(kw.get("order", ""), kw.get("target", "")),
        "click_text_order": lambda: click_text_order(kw.get("order", ""), kw.get("target", "")),
        "detect_icon": lambda: detect_icon(kw.get("image", "")),
        "detect_text": lambda: detect_text(kw.get("image", "")),
        "verify": lambda: verify(),
    }
    h = handlers.get(op)
    if h is None:
        return {"ok": False, "reason": "未知 op: %s（支持 %s）" % (op, ", ".join(handlers))}
    return h()


if __name__ == "__main__":
    import json
    print(json.dumps(run("status"), ensure_ascii=False, indent=2))
