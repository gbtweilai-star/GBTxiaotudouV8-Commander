# -*- coding: utf-8 -*-
# gbt-capability: filesystem_write  ⏻ 开发者：自由的风 · GBT小土豆V8 · 永久钢印
"""放射式分派（radial dispatch）· 2026-11-26 主人令。

主人心智模型（原话）：
  「我们操作是以思维导图类似把触手从万能插向外伸就像手臂一样」

即执行拓扑不是平铺的 `run_task(kind, payload)` 一把抓，而是：

       [中心 · 万能插 run_task]
          │        │        │
      感知臂     桌面臂     信息臂 ...（域节点，外环 ring 0）
          │        │
      cap 节    cap 节 ...（能力节点，沿臂向外 ring 1）
          │
       触手末梢（具体方法/执行器）

一条请求从中心出发，**沿臂逐节伸出**，每节留痕（像手臂的关节），末端才落真执行。
亿万根触手 = 中心 → 多臂 → 多节 → 多末梢的放射展开，不是散点名单。

关键纪律：
  · 拓扑**读现成**（`console_hub.graph()` 的 domain/cap/member 边），不重造域清单；
  · 末梢执行仍走目标唯一门（`api.run_task`），本层只负责"伸到哪、怎么伸"，不绕门；
  · 断在哪一节就如实报停在哪节（像手臂断了就是断了，不假装伸到了）。
"""
from __future__ import annotations

import time

_ROOT = __import__("pathlib").Path(__file__).resolve().parent.parent


def _hub():
    import importlib.util
    sp = importlib.util.spec_from_file_location("radial_hub", _ROOT / "gbt_allinone" / "tools" / "console_hub.py")
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


def topology() -> dict:
    """读现成放射拓扑：中心 → 域臂 → 能力节（不重造，读 console_hub.graph）。"""
    g = _hub().graph()
    nodes = g.get("nodes") or []
    edges = g.get("edges") or []
    doms = [n for n in nodes if n.get("type") == "domain"]
    caps = [n for n in nodes if n.get("type") == "cap"]
    arms = {}
    for e in edges:
        if e.get("kind") == "member":
            arm = str(e.get("from") or "").replace("domain:", "")
            cap = str(e.get("to") or "").replace("cap:", "")
            arms.setdefault(arm, []).append(cap)
    return {"ok": True, "op": "topology", "center": "run_task",
            "arms": sorted(doms, key=lambda x: str(x.get("label"))),
            "nodes": len(caps), "member_edges": sum(len(v) for v in arms.values()),
            "by_arm": {k: sorted(v) for k, v in sorted(arms.items())},
            "note": "中心=万能插 run_task；域臂外环；能力节点沿臂向外（读 console_hub.graph，不重造）"}


def reach(kind: str) -> dict:
    """从中心沿臂伸到某个能力节：返回完整到达路径（中心→域臂→能力节）。"""
    k = str(kind or "").strip()
    if not k:
        return {"ok": False, "status": "missing_kind", "why": "要伸到哪根触手，得先给能力名"}
    t = topology()
    arm = None
    for d, members in (t.get("by_arm") or {}).items():
        if k in members:
            arm = d
            break
    path = [
        {"joint": 0, "name": "中心", "node": "run_task", "at": time.time()},
        {"joint": 1, "name": "域臂", "node": ("domain:" + arm) if arm else None,
         "at": time.time()},
        {"joint": 2, "name": "能力节", "node": ("cap:" + k) if arm else None,
         "at": time.time()},
    ]
    if not arm:
        return {"ok": False, "status": "arm_not_found", "kind": k, "path": path,
                "why": "这根触手不在任何域臂上（可能是幽灵能力或没登记）——像手臂伸不到，如实说"}
    return {"ok": True, "op": "reach", "kind": k, "arm": arm,
            "path": path, "joints": len(path),
            "why": "中心 → %s 臂 → %s 节，逐节伸出到位" % (arm, k)}


def dispatch(kind: str, payload: dict | None = None) -> dict:
    """沿臂分派真执行：先 reach 出路径，末端落 api.run_task 唯一门（不绕门）。"""
    r = reach(kind)
    if not r.get("ok"):
        return r
    from . import api
    env = api.run_task(kind, dict(payload or {}))
    return {"ok": True, "op": "dispatch", "kind": kind, "arm": r.get("arm"),
            "path": r.get("path"),
            "envelope": env,
            "note": "中心出发沿臂伸到能力节，末梢经 api.run_task 唯一门执行；本层不绕门"}


def verify() -> dict:
    checks = []
    def ck(n, c, got=None):
        checks.append({"name": n, "ok": bool(c), "got": got})
    t = topology()
    ck("中心是万能插", t.get("center") == "run_task")
    ck("有域臂", bool(t.get("arms")))
    ck("有能力节沿臂", int(t.get("member_edges") or 0) > 0)
    r = reach("count_words")
    ck("能伸到已知能力", r.get("ok") is True and r.get("joints") == 3)
    ck("路径三段齐全", [j["joint"] for j in r.get("path", [])] == [0, 1, 2])
    bad = reach("cap_never_exists_xyz")
    ck("伸不到如实报", bad.get("ok") is False and bad.get("status") == "arm_not_found")
    return {"ok": all(c["ok"] for c in checks), "checks": len(checks),
            "failed": [c for c in checks if not c["ok"]]}


def run(op: str = "status", **kw) -> dict:
    op = str(op or "status").strip().lower()
    if op == "status":
        return {"ok": True, "op": "status", "center": "run_task",
                "ops": ["topology", "reach", "dispatch", "verify"],
                "contract": "中心→域臂→能力节→触手末梢，逐节伸出，末梢走唯一门"}
    if op == "topology":
        return topology()
    if op == "reach":
        return reach(str(kw.get("kind") or ""))
    if op == "dispatch":
        return dispatch(str(kw.get("kind") or ""), kw.get("payload"))
    if op == "verify":
        return verify()
    return {"ok": False, "error": "不认的 op: %s" % op}


if __name__ == "__main__":
    import json
    print(json.dumps(run("verify"), ensure_ascii=False, indent=2))
