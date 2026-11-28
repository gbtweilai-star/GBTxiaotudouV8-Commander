# -*- coding: utf-8 -*-
# gbt-capability: filesystem_write  ⏻ 开发者：自由的风 · GBT小土豆V8 · 永久钢印
"""本地主权接入决策（2026-11-26 主人令）。

主人原话（逐字要点）：
  「除了云端上我们够不到的，只要是在本地的所有东西都是我们说了算」
  「插不上就改，改不了就砍掉，按照我们能操控的做一个接上，东西还是这个东西，
   但必须是听我们的」
  「其他就使用万能插的能力反向调用云端算力驱动什么东西不行？
   我付费云端大模型出算力合理合规」

一句话：**本地的东西控制权必须在我们手里；够不到的云端用万能插反向借算力。**

决策树（本地）：
  native_interface 能直接插  → plug（按原样接，仍听我们的：走唯一门）
  插不上但可改造（垫片/改接口）→ adapt（垫片代偿，不改第三方源码，框架里早有先例：
                                  gs_h3_cap 40 行垫片、machine_cap 本机 playwright）
  改不了 → rebuild（砍掉原接法，按我们能操控的形状重接同一个东西；东西不变、控制权变）
  都不行 → reject（如实说接不上，不许假装成功）

决策树（云端，够不到本体）：
  reverse_cloud —— 万能插反向调用云端算力（付费大模型出算力、合理合规；
                   借的是算力，跑的是我们的权重/我们的任务）。终点真实能力：
                   `omni_plug op=ai_control` / `cloud_llm` / `cloud_llm_cap`。

硬纪律：本模块只出**决策与留痕**，不实际改造任何工具、不出网、不绕门。
真执行仍走目标唯一门；"听我们的"靠的是决策口径 + 门，不是绕过。
"""
from __future__ import annotations

import time

# 决策口径常量（供判据/文档/回执引用，单一真源）
PRINCIPLES = {
    "local_sovereignty": "本地所有东西都听我们的：插不上就改，改不了就砍掉按我们能操控的形状重接；东西还是那个东西",
    "cloud_reverse": "够不到的云端用万能插反向调用算力（付费出算力合理合规），借算力跑我们的东西",
    "no_bypass": "决策不等于免检：真执行仍走目标唯一门，本模块不绕门、不伪造",
}

_LOCAL_VERDICTS = ("plug", "adapt", "rebuild", "reject")
_CLOUD_VERDICTS = ("reverse_cloud",)


def decide(target: str, *, scope: str = "local",
           native_interface: bool | None = None,
           adaptable: bool | None = None) -> dict:
    """对接入目标出决策（纯函数，不执行、不出网）。

    scope=local  : native_interface 能插→plug；否且 adaptable→adapt；否则→rebuild。
    scope=cloud  : 一律 reverse_cloud（够不到本体，反向借算力）。
    """
    t = str(target or "").strip()
    if not t:
        return {"ok": False, "status": "missing_target", "why": "要接入什么，得先说清目标"}
    s = str(scope or "local").strip().lower()
    if s not in ("local", "cloud"):
        return {"ok": False, "status": "bad_scope", "why": "scope 只认 local / cloud"}
    trail = [{"step": 0, "at": time.time(), "what": "判归属",
              "result": "本地" if s == "local" else "云端（够不到本体）"}]

    if s == "cloud":
        trail.append({"step": 1, "at": time.time(), "what": "够不到云本体→反向借算力",
                      "result": "reverse_cloud"})
        return {"ok": True, "op": "decide", "target": t, "scope": s,
                "verdict": "reverse_cloud", "trail": trail,
                "endpoint": "omni_plug op=ai_control / cloud_llm / cloud_llm_cap",
                "why": PRINCIPLES["cloud_reverse"],
                "note": "借算力跑我们的东西；付费大模型出算力合理合规；门照旧"}

    # 本地：能插→plug；插不上但可改→adapt；改不了→按我们的形状重接→rebuild
    if native_interface is True:
        verdict = "plug"
        why = "有原生接口，按原样接；但控制权仍在我们（走唯一门、听调度）"
    elif adaptable is True:
        verdict = "adapt"
        why = "插不上但可垫片代偿：改我们这侧的接头，不改第三方源码（gs_h3_cap/machine_cap 同款）"
    elif native_interface is False and adaptable is False:
        verdict = "rebuild"
        why = "插不上也改不了：砍掉原接法，按我们能操控的形状重接同一个东西；东西不变、控制权变"
    else:
        verdict = "rebuild"
        why = "没给足读数（native_interface/adaptable 未知）：按最稳的『按我们能操控的形状重接』走，不盲插"
    trail.append({"step": 1, "at": time.time(), "what": "本地接入决策",
                  "native_interface": native_interface, "adaptable": adaptable,
                  "result": verdict})
    return {"ok": True, "op": "decide", "target": t, "scope": s,
            "verdict": verdict, "trail": trail, "why": why,
            "note": PRINCIPLES["local_sovereignty"] + "；" + PRINCIPLES["no_bypass"]}


def verify() -> dict:
    checks = []
    def ck(n, c, got=None):
        checks.append({"name": n, "ok": bool(c), "got": got})

    ck("三原则齐全", set(PRINCIPLES) == {"local_sovereignty", "cloud_reverse", "no_bypass"}
        and "听我们的" in PRINCIPLES["local_sovereignty"]
        and "合理合规" in PRINCIPLES["cloud_reverse"]
        and "唯一门" in PRINCIPLES["no_bypass"])
    a = decide("some-app", scope="local", native_interface=True)
    ck("本地原生→plug", a.get("verdict") == "plug")
    b = decide("some-app", scope="local", native_interface=False, adaptable=True)
    ck("插不上可改→adapt", b.get("verdict") == "adapt")
    c = decide("some-app", scope="local", native_interface=False, adaptable=False)
    ck("改不了→rebuild", c.get("verdict") == "rebuild")
    d = decide("some-cloud-api", scope="cloud")
    ck("云端→反向算力", d.get("verdict") == "reverse_cloud" and "ai_control" in d.get("endpoint", ""))
    ck("每步留痕", all(len(x.get("trail") or []) >= 2 for x in (a, b, c, d)))
    ck("空目标拒", decide("").get("ok") is False)
    ck("坏 scope 拒", decide("x", scope="bogus").get("ok") is False)
    return {"ok": all(c["ok"] for c in checks), "checks": len(checks),
            "failed": [c for c in checks if not c["ok"]]}


def run(op: str = "status", **kw) -> dict:
    op = str(op or "status").strip().lower()
    if op == "status":
        return {"ok": True, "op": "status", "principles": PRINCIPLES,
                "ops": ["decide", "verify"],
                "verdicts": {"local": list(_LOCAL_VERDICTS), "cloud": list(_CLOUD_VERDICTS)}}
    if op == "decide":
        return decide(str(kw.get("target") or ""), scope=str(kw.get("scope") or "local"),
                      native_interface=kw.get("native_interface"),
                      adaptable=kw.get("adaptable"))
    if op == "verify":
        return verify()
    return {"ok": False, "error": "不认的 op: %s" % op}


if __name__ == "__main__":
    import json
    print(json.dumps(run("verify"), ensure_ascii=False, indent=2))
