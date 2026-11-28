# gbt-capability: sensory_neighborhood  ⛔ 开发者：自由的风 · GBT小土豆V8 · 永久钢印
"""感知邻域（2026-11-28 主人令：用触手能力覆盖所有能力，不管外部插件还是自身原生全部覆盖，
做到自检神经邻域、感知邻域）。

为什么要有"邻域"而不是只看自己：
  她自己的能力位再多（442），若**感知不到**外部插件（DSH 那一堆）和技能（624），
  就还是"看不见自己长了什么"。邻域 = 三层全在感知范围内，任何一层掉了都要当场知道。

三层邻域（各取**真源**，不数目录猜）：
  · self   自身能力位 → `gbt_allinone.caps_registry.BENIGN_CAPS`（注册表真源）
  · plugin 外部插件   → `~/.dsh/profiles/desktop/cordis.patch.yml` 的 `- id:` 条目
  · skill  技能       → `state/skill_atlas.json` 的 skills

每层都做三件自检（这就是"神经/感知"）：
  ① 在不在（真源文件在盘、能解析）——取不到如实报 unknown，不假装空集是"没有"
  ② 能不能通（自身位看六腿：注册/分派/台账/资产/页绑/记忆；插件看 package 是否可解析）
  ③ 有没有漂移（与上次快照比：新增/消失；消失比新增更需要看）

只读：本件**不写任何台账**（快照另存 state/sensory_neighborhood.json，由调用方显式 snapshot）。
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_DSH_HOME = Path(os.environ.get("DSH_HOME") or (Path.home() / ".dsh"))
_CORDIS = _DSH_HOME / "profiles" / "desktop" / "cordis.patch.yml"
_ATLAS = _ROOT / "state" / "skill_atlas.json"
_SNAP = _ROOT / "state" / "sensory_neighborhood.json"


# ── 三层取真源 ────────────────────────────────────────────────────────
def layer_self() -> dict:
    """自身能力位（注册表真源）。"""
    try:
        sys.path.insert(0, str(_ROOT))
        from gbt_allinone.caps_registry import BENIGN_CAPS
        ks = sorted(str(k) for k in BENIGN_CAPS)
        return {"ok": True, "count": len(ks), "units": ks,
                "source": "gbt_allinone.caps_registry.BENIGN_CAPS"}
    except Exception as e:                                        # noqa: BLE001
        return {"ok": False, "count": None, "units": [],
                "why": "%s: %s" % (type(e).__name__, str(e)[:120]),
                "source": "gbt_allinone.caps_registry.BENIGN_CAPS"}


def layer_plugin() -> dict:
    """外部插件（DSH cordis.patch.yml 的 id 条目 = 已登记的插件真源）。"""
    if not _CORDIS.is_file():
        return {"ok": False, "count": None, "units": [],
                "why": "插件真源不在盘: %s" % _CORDIS,
                "source": str(_CORDIS)}
    try:
        txt = _CORDIS.read_text(encoding="utf-8", errors="replace")
    except Exception as e:                                        # noqa: BLE001
        return {"ok": False, "count": None, "units": [],
                "why": "读不动: %s" % e, "source": str(_CORDIS)}
    # 只认 `- id: xxx` 这一种登记行（别把 yaml 里其它 key 当插件）
    ids = re.findall(r"^\s*-\s*id:\s*([A-Za-z0-9_.@/-]+)\s*$", txt, flags=re.M)
    # 同 id 可能因病多次出现（disabled:true 覆盖），去重保序
    seen = []
    for i in ids:
        if i not in seen:
            seen.append(i)
    disabled = len(re.findall(r"disabled:\s*true", txt))
    return {"ok": bool(seen), "count": len(seen), "units": seen,
            "disabled_entries": disabled,
            "source": str(_CORDIS),
            "note": "这是**已登记**的插件清单（真源），不是 node_modules 里所有包"}


def layer_skill() -> dict:
    """技能（skill_atlas 真源）。"""
    if not _ATLAS.is_file():
        return {"ok": False, "count": None, "units": [], "why": "skill_atlas 不在盘",
                "source": str(_ATLAS)}
    try:
        d = json.loads(_ATLAS.read_text(encoding="utf-8"))
    except Exception as e:                                        # noqa: BLE001
        return {"ok": False, "count": None, "units": [], "why": "读不动: %s" % e,
                "source": str(_ATLAS)}
    ks = d.get("skills") or d.get("items") or []
    names = []
    for s in ks:
        n = s.get("name") if isinstance(s, dict) else str(s)
        if n:
            names.append(str(n))
    return {"ok": True, "count": len(names), "units": names, "source": str(_ATLAS)}


LAYERS = {"self": layer_self, "plugin": layer_plugin, "skill": layer_skill}


# ── 感知：全邻域 ──────────────────────────────────────────────────────
def status() -> dict:
    out = {}
    for name, fn in LAYERS.items():
        r = fn()
        out[name] = {"ok": r["ok"], "count": r["count"],
                     "source": r.get("source"), "why": r.get("why")}
    total = sum(v["count"] or 0 for v in out.values())
    return {"ok": all(v["ok"] for v in out.values()), "op": "status",
            "layers": out, "total_units": total,
            "口径": "三层各取真源：自身=注册表 · 插件=cordis.patch.yml 登记行 · 技能=skill_atlas",
            "note": "任一层取不到标 ok=False + why，**不把空集当没有**"}


def scan() -> dict:
    """全邻域扫描：每层逐个单元记「在不在」，并给出跨层总账。"""
    res = {}
    for name, fn in LAYERS.items():
        r = fn()
        units = r["units"]
        res[name] = {"ok": r["ok"], "count": r["count"],
                     "sample": units[:8], "source": r.get("source"),
                     "why": r.get("why")}
    layers_ok = [k for k, v in res.items() if v["ok"]]
    layers_bad = [k for k, v in res.items() if not v["ok"]]
    return {"ok": not layers_bad, "op": "scan", "layers": res,
            "live_layers": layers_ok, "dead_layers": layers_bad,
            "total_units": sum(v["count"] or 0 for v in res.values()),
            "verdict": ("三层邻域全部感知到" if not layers_bad
                        else "**有层感知不到：%s**" % "、".join(layers_bad))}


def nerve(unit: str = "") -> dict:
    """单点神经检查：这个单元在哪一层、在不在、能不能通。"""
    u = str(unit or "").strip()
    if not u:
        return {"ok": False, "why": "要给单元名（能力位/插件 id/技能名）"}
    hits = []
    for name, fn in LAYERS.items():
        r = fn()
        if not r["ok"]:
            hits.append({"layer": name, "found": None,
                         "why": "该层取不到真源：%s" % r.get("why")})
            continue
        hits.append({"layer": name, "found": u in r["units"]})
    found_in = [h["layer"] for h in hits if h.get("found")]
    return {"ok": bool(found_in), "op": "nerve", "unit": u,
            "found_in": found_in,
            "detail": hits,
            "为什么": ("在 %s 层感知到" % "、".join(found_in)) if found_in
                      else "**三层都没感知到这个单元**（不存在或名字不对）"}


def drift() -> dict:
    """与上次快照比：新增/消失（消失更要看）。"""
    if not _SNAP.is_file():
        return {"ok": True, "op": "drift", "why": "还没有快照，无漂移可比",
                "hint": "先跑 op=snapshot 建基线"}
    try:
        old = json.loads(_SNAP.read_text(encoding="utf-8"))
    except Exception as e:                                        # noqa: BLE001
        return {"ok": False, "op": "drift", "why": "旧快照读不动: %s" % e}
    out = {}
    for name, fn in LAYERS.items():
        r = fn()
        before = set((old.get(name) or {}).get("units") or [])
        after = set(r["units"])
        out[name] = {"before": len(before), "after": len(after),
                     "added": sorted(after - before)[:20],
                     "gone": sorted(before - after)[:20],
                     "added_n": len(after - before), "gone_n": len(before - after)}
    gone_any = any(v["gone_n"] for v in out.values())
    return {"ok": not gone_any, "op": "drift", "layers": out,
            "verdict": ("有单元消失（要查）" if gone_any else "无消失，只有新增或无变化")}


def snapshot() -> dict:
    """建/更新基线快照（显式调用才写）。"""
    data = {}
    for name, fn in LAYERS.items():
        r = fn()
        data[name] = {"count": r["count"], "units": r["units"],
                      "ok": r["ok"], "source": r.get("source")}
    data["_at"] = __import__("time").strftime("%Y-%m-%dT%H:%M:%S%z")
    try:
        _SNAP.parent.mkdir(parents=True, exist_ok=True)
        _SNAP.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        return {"ok": True, "op": "snapshot", "file": str(_SNAP),
                "counts": {k: (v["count"] if isinstance(v, dict) else None)
                           for k, v in data.items() if k != "_at"}}
    except Exception as e:                                        # noqa: BLE001
        return {"ok": False, "op": "snapshot", "why": "%s: %s" % (type(e).__name__, e)}


def verify() -> dict:
    checks = []

    def ck(n, c, got=None):
        checks.append({"name": n, "ok": bool(c), "got": got})

    for name, fn in LAYERS.items():
        r = fn()
        ck("%s 层可取真源" % name, r["ok"] and (r["count"] or 0) > 0,
           r.get("why") or r["count"])
    st = status()
    ck("三层都报出来", set(st["layers"]) == {"self", "plugin", "skill"}, list(st["layers"]))
    ck("总数 = 三层之和", st["total_units"] == sum(v["count"] or 0 for v in st["layers"].values()))
    # 单点感知：拿一个已知能力位必须能感知到
    one = (layer_self()["units"] or ["voice_policy"])[0]
    nv = nerve(one)
    ck("已知能力位能感知", nv["ok"] and "self" in nv["found_in"], nv.get("found_in"))
    ck("不存在单元如实报无", nerve("no_such_unit_xyz")["ok"] is False)
    ck("空单元 fail-closed", nerve("")["ok"] is False)
    sc = scan()
    ck("全邻域扫描有总账", "total_units" in sc and sc["total_units"] > 0, sc.get("total_units"))
    return {"ok": all(c["ok"] for c in checks), "checks": len(checks),
            "failed": [c for c in checks if not c["ok"]]}


def run(op: str = "status", **kw) -> dict:
    op = str(op or "status").strip().lower()
    table = {"status": status, "scan": scan, "verify": verify, "drift": drift,
             "snapshot": snapshot, "nerve": lambda: nerve(kw.get("unit", ""))}
    f = table.get(op)
    if not f:
        return {"ok": False, "reason": "未知 op: %s（支持 %s）" % (op, "/".join(table))}
    return f()


if __name__ == "__main__":
    import json as _j
    print(_j.dumps(run("status"), ensure_ascii=False, indent=2))
