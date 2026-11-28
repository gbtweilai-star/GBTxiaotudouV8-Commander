# -*- coding: utf-8 -*-
# gbt-capability: filesystem_write  ⏻ 开发者：自由的风 · GBT小土豆V8 · 永久钢印
"""触手军作战条令（2026-11-26 主人令）。

主人原话拆成四条口径：
  ① 亿万根触手，每根都配 LLM 才能协作完成高质量任务
     ⇒ 落地为**共享脑池 + 每根触手有脑接口**：每根触手执行前经统一脑接口取一次决策，
       默认本地快脑（control_loop.fast_policy），拿不准才升云 LLM（brain_exec.route 语义主路）。
       不是每根各起一个模型实例（那是成本灾难），但每根都**真的能取到脑**。
  ② 分工协作：默认视觉以人类角度读取**整个显示屏**内容，传输回去喂大模型
     ⇒ vision_loop.look / tentacle see 默认整屏（1920x1080 全帧），不裁小块。
  ③ 其他触手操控鼠标/键盘按**人类操作方式**执行，不是传统方式
     ⇒ 只用前台真实键鼠（SendInput 模拟人看→移→点→敲）；
       `click_window_occluded`（后台 PostMessage 点击）、`_uia_set_value_*`（UIA 直写）
       这类"传统/后台"方式**默认禁用**，仅显式 opt-in 且回执标 legacy。
  ④ 只有固定看那里时才聚焦定点看
     ⇒ 视觉默认全景；`focus={"x","y","w","h"}` 显式给了才裁剪局部，回执标 `focused=True`。

本模块只做**口径与判据**（纯函数、只读），真执行仍走各触手/脑的唯一门，不绕门。
"""
from __future__ import annotations

# ── 四条口径的机器可读表述（单一真源，供判据/文档/回执引用）──
DOCTRINE = {
    "D1_brain_per_tentacle": (
        "每根触手执行前经统一脑接口取决策：默认本地快脑，拿不准升云 LLM；"
        "共享脑池，不是每根各起一个模型实例"),
    "D2_vision_full_screen": (
        "视觉触手默认以人类角度读整块显示屏 → 原版全帧喂大模型；"
        "只有显式 focus 时才定点聚焦"),
    "D3_human_style_input": (
        "鼠标键盘只用前台真实键鼠（看→移→点→敲），禁后台 PostMessage 点击与 UIA 直写；"
        "legacy 方式必须显式 opt-in 且回执标注"),
    "D4_focus_is_exception": (
        "定点聚焦是例外：给了 focus={x,y,w,h} 才裁局部，默认全景"),
}

# 传统/后台方式的方法名（D3 默认禁用清单）——名字来自真实触手方法表，不猜。
_LEGACY_INPUT_METHODS = frozenset({
    "click_window_occluded", "click_occluded", "type_occluded",
    "type_to_window", "domain_type",     # UIA 直写族的入口
    "act_window",                        # 窗口后台动作
})


def is_legacy_input(method: str) -> bool:
    """这个操控方法是不是"传统/后台"方式（D3 默认禁用）。"""
    return str(method or "").strip() in _LEGACY_INPUT_METHODS


def check_input(method: str, *, allow_legacy: bool = False) -> dict:
    """D3 硬闸：默认拒传统操控；显式 opt-in 才放行且标 legacy。"""
    m = str(method or "").strip()
    legacy = is_legacy_input(m)
    if legacy and not allow_legacy:
        return {"ok": False, "status": "legacy_input_denied", "method": m,
                "why": ("D3 人类操作口径：%s 属后台/UIA 传统方式，默认禁用。"
                        "要用须显式 allow_legacy=True，且回执会标 legacy" % m)}
    return {"ok": True, "method": m, "legacy": legacy,
            "style": "legacy" if legacy else "human",
            "why": ("显式放行的传统方式（已标 legacy）" if legacy
                    else "人类操作方式：前台真实键鼠")}


def check_vision(focus: dict | None = None) -> dict:
    """D2+D4：默认整屏；给了合法 focus 才定点。"""
    if focus is None:
        return {"ok": True, "mode": "full_screen", "focused": False,
                "why": "D2+D4：默认以人类角度读整块显示屏，原版全帧喂模型"}
    try:
        f = {k: int(focus.get(k, 0)) for k in ("x", "y", "w", "h")}
    except Exception:                                        # noqa: BLE001
        return {"ok": False, "status": "bad_focus", "why": "focus 必须是 {x,y,w,h} 整数"}
    if f["w"] <= 0 or f["h"] <= 0 or f["x"] < 0 or f["y"] < 0:
        return {"ok": False, "status": "bad_focus", "why": "focus 的 w/h 必须 >0，x/y >=0"}
    return {"ok": True, "mode": "focused", "focused": True, "focus": f,
            "why": "D4：显式给了 focus ⇒ 定点聚焦（例外，不是默认）"}


def brain_decision(intent: str, *, context: dict | None = None) -> dict:
    """D1 脑接口：每根触手执行前经此取一次决策。

    默认本地快脑（control_loop.fast_policy）；快脑判不出（BLOCKED）时升云 LLM
    （brain_exec.route 的语义主路）。共享脑池，不新起模型实例。
    """
    goal = str(intent or "").strip()
    if not goal:
        return {"ok": False, "status": "missing_intent", "why": "脑接口需要 intent"}
    out = {"ok": True, "op": "brain_decision", "intent": goal,
           "pool": "shared", "via": "tentacle.brain_interface"}
    # 共享脑池唯一接口：brain_exec.route 内部已含「本地单遍打分车道(operator_index.gate)
    # → 云语义主路 → 本地启发式降级」三档，path 字段如实标走哪条。
    # 不另套 fast_policy（那是视觉动作点/敲专用，不判能力位路由）。
    try:
        from . import brain_exec
        rt = brain_exec.route(goal)
        path = str(rt.get("path") or "")
        out.update({
            "brain": "local_fast" if path in ("operator", "heuristic", "tentacle") else "cloud_semantic",
            "path": path or "unknown",
            "degraded": bool(rt.get("degraded")),
            "decision": rt,
            "escalated": path not in ("operator", "heuristic", "tentacle"),
        })
    except Exception as exc:                                  # noqa: BLE001
        out.update({"ok": False, "status": "brain_unavailable",
                    "why": "共享脑池取不到决策: %s" % str(exc)[:120]})
    return out


def verify() -> dict:
    """可机检判据：四条口径都在、D3 默认拒、D4 默认全景。"""
    checks = []
    def ck(name, cond, got=None):
        checks.append({"name": name, "ok": bool(cond), "got": got})

    ck("D1 四口径齐全", len(DOCTRINE) == 4
        and "脑接口" in DOCTRINE["D1_brain_per_tentacle"]
        and "整块显示屏" in DOCTRINE["D2_vision_full_screen"]
        and "前台真实键鼠" in DOCTRINE["D3_human_style_input"]
        and "聚焦" in DOCTRINE["D4_focus_is_exception"])
    ck("D2 默认整屏", check_vision()["mode"] == "full_screen")
    ck("D4 定点需显式 focus", check_vision({"x": 1, "y": 2, "w": 30, "h": 40})["focused"] is True)
    ck("D4 坏 focus 拒", check_vision({"x": -1, "y": 0, "w": 10, "h": 10})["ok"] is False)
    ck("D3 默认拒后台点击", check_input("click_window_occluded")["ok"] is False)
    ck("D3 默认拒 UIA 直写", check_input("type_to_window")["ok"] is False)
    ck("D3 人类方式放行", check_input("click")["style"] == "human")
    ck("D3 opt-in 标 legacy", check_input("click_window_occluded", allow_legacy=True)["legacy"] is True)
    bd = brain_decision("统计词数")
    ck("D1 脑接口可取决策", bd.get("ok") is True and bool(bd.get("brain")))
    return {"ok": all(c["ok"] for c in checks), "checks": len(checks),
            "failed": [c for c in checks if not c["ok"]]}


def run(op: str = "status", **kw) -> dict:
    op = str(op or "status").strip().lower()
    if op == "status":
        return {"ok": True, "op": "status", "doctrine": DOCTRINE,
                "ops": ["check_input", "check_vision", "brain_decision", "verify"]}
    if op == "check_input":
        return check_input(str(kw.get("method") or ""), allow_legacy=bool(kw.get("allow_legacy")))
    if op == "check_vision":
        return check_vision(kw.get("focus"))
    if op == "brain_decision":
        return brain_decision(str(kw.get("intent") or ""), context=kw.get("context"))
    if op == "verify":
        return verify()
    return {"ok": False, "error": "不认的 op: %s" % op}


if __name__ == "__main__":
    import json
    print(json.dumps(run("verify"), ensure_ascii=False, indent=2))
