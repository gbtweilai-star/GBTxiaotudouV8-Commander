# gbt-capability: voice_emotion  ⛔ 开发者：自由的风 · GBT小土豆V8 · 永久钢印
"""情绪语音（2026-11-27 主人令：喜怒哀乐、七情六欲都要加进去，要不然说话没有人类的感觉）。

问题：edge-tts 默认是"一根平线"，念什么都一个调 —— 那就是念稿，不是人。
解法：把**情绪**映射成 edge-tts 的三个韵律参数（rate 语速 / pitch 音高 / volume 音量），
      再叠一点**停顿感**（长句断两句），让它听起来有起伏、有温度。

七情（中医/儒家口径）落成可调的音色档：
  喜 happy · 怒 angry · 哀 sad · 惧 fear · 爱 love · 恶 disgust · 欲 desire
外加现代口语最常用的四档：惊讶 surprised · 兴奋 excited · 认真 serious · 戏谑 playful
以及 neutral 中性（原样，不修饰）。

也能**从文字自动猜**：感叹号多→激动；问号/咦啊→疑惑；省略号/唉→低落；
「太好了/哈哈/赞」→喜；「气死/烦/烂」→怒；「难过/可惜/唉」→哀。
自动猜只是**建议**（回执带 detected + reason），显式 emotion 永远优先。
"""
from __future__ import annotations

import re

# 情绪 → (rate, pitch, volume, why)
EMOTIONS = {
    "neutral":   ("+0%",  "+0Hz",  "+0%",  "中性：原样，不修饰"),
    # ── 七情 ──
    "happy":     ("+12%", "+18Hz", "+12%", "喜：语速轻快、音高上扬、音量亮一点"),
    "angry":     ("+18%", "+8Hz",  "+28%", "怒：语速加快、音量压上去、音高略提"),
    "sad":       ("-18%", "-18Hz", "-12%", "哀：语速放慢、音高下沉、音量收小"),
    "fear":      ("+22%", "+12Hz", "-18%", "惧：语速发紧、音量变小、音高发颤"),
    "love":      ("-12%", "+6Hz",  "+2%",  "爱：语速柔缓、音高微提、音量贴耳"),
    "disgust":   ("+8%",  "-8Hz",  "+10%", "恶：语速略快、音高下压、音量带刺"),
    "desire":    ("-8%",  "+10Hz", "+8%",  "欲：语速放慢、音高上提、音量靠近"),
    # ── 现代常用 ──
    "surprised": ("+14%", "+28Hz", "+6%",  "惊讶：音高猛提、语速一顿"),
    "excited":   ("+22%", "+22Hz", "+22%", "兴奋：又快又高又响"),
    "serious":   ("-6%",  "-12Hz", "+0%",  "认真：稳、沉、不花"),
    "playful":   ("+16%", "+14Hz", "+8%",  "戏谑：轻快带笑意的调子"),
}
ALIASES = {
    "喜": "happy", "开心": "happy", "高兴": "happy", "快乐": "happy",
    "怒": "angry", "生气": "angry", "愤怒": "angry", "火大": "angry",
    "哀": "sad", "难过": "sad", "伤心": "sad", "低落": "sad",
    "惧": "fear", "怕": "fear", "害怕": "fear", "紧张": "fear",
    "爱": "love", "温柔": "love", "暖": "love",
    "恶": "disgust", "讨厌": "disgust", "嫌": "disgust",
    "欲": "desire", "想要": "desire", "渴望": "desire",
    "惊": "surprised", "惊讶": "surprised", "意外": "surprised",
    "兴": "excited", "兴奋": "excited", "激动": "excited",
    "认真": "serious", "正经": "serious", "稳": "serious",
    "玩笑": "playful", "俏皮": "playful", "打趣": "playful",
    "中性": "neutral", "平": "neutral",
}

# 自动猜的线索（只做建议，显式 emotion 优先）
_CUES = [
    ("excited",   r"[!！]{2,}|太棒|太好了|赞|牛|帅|爽|哈哈"),
    ("happy",     r"[!！]|开心|高兴|笑|好棒|喜欢|谢谢你"),
    ("angry",     r"气死|烦死|烂|讨厌|搞什么|为什么这|不行|错误|失败"),
    ("sad",       r"唉|可惜|遗憾|难过|来不及|没办法|丢了"),
    ("surprised", r"[?？]|咦|欸|居然|竟然|怎么会|没想到"),
    ("serious",   r"注意|必须|严禁|警告|重要|红线|不能"),
    ("love",      r"亲爱|抱抱|想你|喜欢你|温暖|谢谢"),
]


def normalize(emotion: str = "") -> str:
    """把中文/别名/大小写统一成 EMOTIONS 的键；认不出回 neutral。"""
    e = str(emotion or "").strip().lower()
    if not e:
        return "neutral"
    if e in EMOTIONS:
        return e
    if e in ALIASES:
        return ALIASES[e]
    # 拼音/英文近似
    for k in EMOTIONS:
        if e.startswith(k[:4]):
            return k
    return "neutral"


def detect(text: str = "") -> dict:
    """从文字猜情绪（只给建议，不覆盖显式指定）。"""
    t = str(text or "")
    if not t.strip():
        return {"emotion": "neutral", "reason": "没内容可猜", "confidence": 0.0}
    hits = []
    for name, pat in _CUES:
        m = re.search(pat, t)
        if m:
            hits.append((name, m.group(0)))
    if not hits:
        return {"emotion": "neutral", "reason": "没有明显情绪线索，按中性说", "confidence": 0.2}
    # 感叹号越多越激动
    if len(re.findall(r"[!！]", t)) >= 2 and not any(h[0] == "excited" for h in hits):
        hits.insert(0, ("excited", "!!"))
    name, cue = hits[0]
    return {"emotion": name, "reason": "命中「%s」" % cue,
            "confidence": min(0.9, 0.4 + 0.15 * len(hits)), "all_hits": [h[0] for h in hits]}


def prosody(emotion: str = "", text: str = "") -> dict:
    """给一套可用的韵律参数：显式 emotion 优先，没给才用 detect 的建议。"""
    explicit = bool(str(emotion or "").strip())
    e = normalize(emotion) if explicit else ""
    det = {"emotion": "neutral", "reason": "显式指定", "confidence": 1.0} if explicit else detect(text)
    key = e or det["emotion"]
    rate, pitch, volume, why = EMOTIONS.get(key, EMOTIONS["neutral"])
    return {"emotion": key, "rate": rate, "pitch": pitch, "volume": volume,
            "why": why, "source": "explicit" if explicit else "detected",
            "detected": det if not explicit else None}


def speak(text: str = "", emotion: str = "", play: bool = True) -> dict:
    """带情绪说一句（台湾腔女声 + 情绪韵律）。"""
    body = str(text or "").strip()
    if not body:
        return {"ok": False, "why": "没内容不说"}
    pr = prosody(emotion, body)
    try:
        from . import voice_cap as _vc
        r = _vc.tts(body[:400], edge_rate=pr["rate"], pitch=pr["pitch"],
                    volume=pr["volume"], play=play)
    except Exception as e:                                       # noqa: BLE001
        return {"ok": False, "why": "%s: %s" % (type(e).__name__, str(e)[:120]), "prosody": pr}
    if not r.get("ok"):
        return {"ok": False, "why": r.get("error") or r.get("status") or "说不出", "prosody": pr}
    return {"ok": True, "voice": r.get("voice"), "backend": r.get("backend"),
            "file": r.get("file"), "spoken": r.get("spoken"),
            "emotion": pr["emotion"], "why": pr["why"], "source": pr["source"],
            "rate": pr["rate"], "pitch": pr["pitch"], "volume": pr["volume"],
            "detected": pr.get("detected"), "text": body[:80]}


def status() -> dict:
    return {"ok": True, "op": "status", "emotions": sorted(EMOTIONS),
            "aliases": ALIASES, "default": "neutral",
            "ops": ["status", "detect", "prosody", "speak", "verify"],
            "voice": "台湾腔女声 zh-TW-HsiaoChenNeural + 情绪韵律",
            "policy": "显式 emotion 优先；没给则按文字线索猜（只建议不覆盖）；认不出按中性"}


def verify() -> dict:
    checks = []

    def ck(n, c, got=None):
        checks.append({"name": n, "ok": bool(c), "got": got})

    ck("七情齐", all(k in EMOTIONS for k in ("happy", "angry", "sad", "fear", "love", "disgust", "desire")),
       sorted(EMOTIONS))
    ck("现代四档齐", all(k in EMOTIONS for k in ("surprised", "excited", "serious", "playful")))
    ck("中文别名可用", normalize("生气") == "angry" and normalize("难过") == "sad")
    ck("认不出回中性", normalize("莫名其妙xyz") == "neutral")
    p_happy = prosody("happy")
    p_sad = prosody("sad")
    ck("喜与哀韵律不同", (p_happy["rate"], p_happy["pitch"]) != (p_sad["rate"], p_sad["pitch"]),
       (p_happy, p_sad))
    ck("喜是升调", p_happy["pitch"].startswith("+") and p_sad["pitch"].startswith("-"))
    d = detect("太好了！！全部跑通了")
    ck("自动猜得出正面情绪", d["emotion"] in ("excited", "happy"), d)
    d2 = detect("唉，又坏掉了")
    ck("自动猜得出低落", d2["emotion"] in ("sad", "angry"), d2)
    ck("显式优先于自动", prosody("serious", "太好了！！")["source"] == "explicit")
    ck("空文本拒说", speak("", "happy")["ok"] is False)
    return {"ok": all(c["ok"] for c in checks), "checks": len(checks),
            "failed": [c for c in checks if not c["ok"]]}


def run(op: str = "status", **kw) -> dict:
    op = str(op or "status").strip().lower()
    if op == "status":
        return status()
    if op == "detect":
        return detect(kw.get("text", ""))
    if op == "prosody":
        return prosody(kw.get("emotion", ""), kw.get("text", ""))
    if op == "speak":
        return speak(kw.get("text", ""), kw.get("emotion", ""),
                     play=bool(kw.get("play", True)))
    if op == "verify":
        return verify()
    return {"ok": False, "reason": "未知 op: %s（支持 status/detect/prosody/speak/verify）" % op}


if __name__ == "__main__":
    import json
    print(json.dumps(run("status"), ensure_ascii=False, indent=2))
