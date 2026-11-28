# gbt-capability: voice_policy  ⛔ 开发者：自由的风 · GBT小土豆V8 · 永久钢印
"""嘴的策略（2026-11-27 主人令：对话时说、执行任务时不必说、发现故障和有趣必说）。

为什么要有策略而不是「一律说」：
  执行任务时每步都念一遍，人听不下去也会盖掉真正的消息；一律不说又丢了故障告警。
  ⇒ 按**场景**定，四个场景写死：

    dialogue 对话         → **说**（回答完把结论讲出来）
    task     执行任务     → **不说**（默认静默，避免噪音；要听可显式 force）
    fault    故障/红灯     → **必说**（不能静默让主人错过）
    fun      有趣/跑通/发现 → **必说**（值得讲的事没人听太可惜）

嘴本体复用 `vision_loop._say` → `voice_cap.tts`（默认台湾腔女声 zh-TW-HsiaoChenNeural）。
说话一律 best-effort：说不动（缺包/断网/缺票）只如实回报，**绝不阻断主流程**。
"""
from __future__ import annotations

import time

SCENES = {
    "dialogue": {"speak": True, "why": "对话：把结论讲给主人听", "emotion": ""},
    "report": {"speak": True, "why": "汇报：任务做完要把结果讲出来（2026-11-27 主人令「汇报都要说出来」）",
               "emotion": ""},
    "task": {"speak": False, "why": "执行任务：默认静默，避免噪音盖掉真消息", "emotion": ""},
    "fault": {"speak": True, "why": "故障/红灯：必须说出来，不能静默错过", "emotion": "serious"},
    "fun": {"speak": True, "why": "有趣/跑通/发现：值得讲的事要说", "emotion": "excited"},
}
_DEFAULT = "task"          # 没给场景按「执行任务」处理（静默，最保守）
MAX_LEN = 300              # 一次最多说这么多字，长文只念开头（避免念稿马拉松）


def should_speak(scene: str = "") -> dict:
    s = str(scene or _DEFAULT).strip().lower()
    spec = SCENES.get(s)
    if not spec:
        return {"ok": True, "scene": s, "speak": False,
                "why": "不认识的场景「%s」按任务处理（静默）；支持 %s"
                       % (s, "/".join(SCENES))}
    return {"ok": True, "scene": s, "speak": bool(spec["speak"]), "why": spec["why"]}


def _clip(text: str) -> str:
    t = " ".join(str(text or "").split())
    if len(t) <= MAX_LEN:
        return t
    return t[:MAX_LEN] + "…（后面还长，先讲这些）"


def narrate(scene: str = "task", text: str = "", force: bool = False,
            play: bool = True, emotion: str = "") -> dict:
    """按场景决定说或不说；说了就**带情绪**真出声（台湾腔女声）。

    情绪来源：显式 `emotion` > 场景默认（fault=serious / fun=excited）> 按文字自动猜。
    force=True 才允许任务场景也说话。返回 `decided` 让调用方知道嘴有没有动。
    """
    d = should_speak(scene)
    say = bool(d["speak"] or force)
    body = _clip(text)
    if not say:
        return {"ok": True, "scene": d["scene"], "decided": "silent",
                "why": d["why"] + "（要听可 force=True）", "text": body[:80]}
    if not body:
        return {"ok": True, "scene": d["scene"], "decided": "silent",
                "why": "没内容不说", "text": ""}
    t0 = time.time()
    # 情绪：显式 > 场景默认 > 自动猜（都交给 voice_emotion 统一处理）
    emo = str(emotion or (SCENES.get(d["scene"]) or {}).get("emotion") or "")
    try:
        from . import voice_emotion as _ve
        r = _ve.speak(body, emotion=emo, play=bool(play))
    except Exception as e:                                        # noqa: BLE001
        return {"ok": False, "scene": d["scene"], "decided": "failed",
                "why": "%s: %s" % (type(e).__name__, str(e)[:120]),
                "text": body[:80]}
    return {"ok": bool(r.get("ok")), "scene": d["scene"],
            "decided": "spoken" if r.get("ok") else "failed",
            "voice": r.get("voice"), "backend": r.get("backend"),
            "file": r.get("file"), "ms": int((time.time() - t0) * 1000),
            "emotion": r.get("emotion"), "emotion_source": r.get("source"),
            "rate": r.get("rate"), "pitch": r.get("pitch"), "volume": r.get("volume"),
            "text": body[:120], "why": r.get("why") or ""}


def status() -> dict:
    return {"ok": True, "op": "status", "scenes": SCENES, "default": _DEFAULT,
            "max_len": MAX_LEN,
            "ops": ["status", "should_speak", "narrate"],
            "voice": "台湾腔女声 zh-TW-HsiaoChenNeural + 情绪韵律（voice_emotion 七情+现代四档）",
            "policy": "对话说 · 汇报说 · 任务静默 · 故障必说 · 有趣必说；情绪：显式>场景默认>自动猜；一律 best-effort 不阻断主流程"}


def verify() -> dict:
    checks = []

    def ck(name, cond, got=None):
        checks.append({"name": name, "ok": bool(cond), "got": got})

    ck("四场景齐", set(SCENES) == {"dialogue", "report", "task", "fault", "fun"}, sorted(SCENES))
    ck("对话说", should_speak("dialogue")["speak"] is True)
    ck("汇报说", should_speak("report")["speak"] is True)
    ck("任务不说", should_speak("task")["speak"] is False)
    ck("故障必说", should_speak("fault")["speak"] is True)
    ck("有趣必说", should_speak("fun")["speak"] is True)
    ck("未知场景静默", should_speak("no_such")["speak"] is False)
    # 静默路径不调嘴
    r = narrate("task", "这句不该被念出来")
    ck("任务静默不调嘴", r["decided"] == "silent", r.get("decided"))
    # 空文本即便 fault 也不空说
    r2 = narrate("fault", "")
    ck("空文本拒说", r2["decided"] == "silent", r2.get("decided"))
    return {"ok": all(c["ok"] for c in checks), "checks": len(checks),
            "failed": [c for c in checks if not c["ok"]]}


def run(op: str = "status", **kw) -> dict:
    op = str(op or "status").strip().lower()
    if op == "status":
        return status()
    if op == "should_speak":
        return should_speak(kw.get("scene", ""))
    if op == "narrate":
        return narrate(kw.get("scene", "task"), kw.get("text", ""),
                       force=bool(kw.get("force", False)),
                       play=bool(kw.get("play", True)),
                       emotion=kw.get("emotion", ""))
    if op == "verify":
        return verify()
    return {"ok": False, "reason": "未知 op: %s（支持 status/should_speak/narrate/verify）" % op}


if __name__ == "__main__":
    import json
    print(json.dumps(run("status"), ensure_ascii=False, indent=2))
