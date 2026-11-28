# -*- coding: utf-8 -*-
# gbt-capability: filesystem_write  ⏻ 开发者：自由的风 · GBT小土豆V8 · 永久钢印
"""固化与进化守卫（2026-11-26 主人令）。

主人原话：「以后不管是什么，只要跑通先固化，发现可进化就优化加强，
记住这条守则，避免丢失重要东西。」

三条纪律做成可机检的动作：
  ① 跑通即固化 consolidate —— 收外部验证证据（cmd/exit_code/证据），
     落进 state/consolidation/ledger.jsonl（只增不减），带 sha256，可追溯。
     注：本模块记**固化事实的台账**；真正的经验库在 experience_forge（带 verify 证据），
     两者不重复造——本模块只做「跑通→落账→进化前后对账」的守卫层。
  ② 可进化即加强 evolve_ok —— 记一次进化（改了什么、为什么更强），
     并要求 evolve 后通过对账（见③），否则不许标记完成。
  ③ 绝不丢失 check_loss —— 进化前后对账三样：
     · 能力位（BENIGN_CAPS）只增不减
     · 固化台账条目只增不减（旧 sha 都在）
     · 关键判据文件还在（传 paths）
     任何一样倒退 ⇒ ok=False + lost 清单，进化必须回退。

门不绕：本模块只读写自己的 state/consolidation/ 台账 + 只读 registry/文件，
不执行任意命令、不改能力实现、不出网。
"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

from ._paths import STORE_DIR as _STORE_DIR   # 跟随 GBT_STORE_DIR（测试隔离）
_LEDGER = _STORE_DIR / "consolidation" / "ledger.jsonl"
_EVOLVE = _STORE_DIR / "consolidation" / "evolutions.jsonl"


def _read_jsonl(p: Path) -> list:
    if not p.is_file():
        return []
    out = []
    try:
        for line in p.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            if isinstance(row, dict):
                out.append(row)
    except Exception:                                          # noqa: BLE001
        return []
    return out


def _append(p: Path, row: dict) -> bool:
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        return True
    except Exception:                                          # noqa: BLE001
        return False


def _cap_names() -> list[str]:
    try:
        from .caps_registry import BENIGN_CAPS
        return sorted(str(x) for x in (BENIGN_CAPS or {}))
    except Exception:                                          # noqa: BLE001
        return []


def consolidate(name: str, *, evidence: dict | None = None,
                artifact: str = "", rehearsed: bool = False,
                deploy_note: str = "") -> dict:
    """跑通即固化：记一条带证据的固化事实（台账只增不减）。

    🔴 2026-11-26 主人令补：固化必须按 V8 部署法走镜像排练，不直接写生产。
    `rehearsed=True` 表示声明已走 mirror_space + deployment_rehearsal 全绿；
    默认 False ⇒ 台账标 `deploy_status=UNREHEARSED`，不冒充已部署（诚实边界）。
    """
    n = str(name or "").strip()
    if not n:
        return {"ok": False, "status": "missing_name", "why": "固化什么，得先说清名字"}
    ev = evidence if isinstance(evidence, dict) else {}
    exit_code = ev.get("exit_code")
    # 外部验证证据：要么给了 exit_code=0，要么明确给了证据路径/摘要
    has_verify = (exit_code == 0) or bool(ev.get("evidence_path") or ev.get("evidence"))
    row = {"at": time.time(), "name": n, "artifact": str(artifact or ""),
           "evidence": ev, "has_verify": bool(has_verify),
           "rehearsed": bool(rehearsed),
           "deploy_status": ("REHEARSED" if rehearsed else "UNREHEARSED"),
           "deploy_note": str(deploy_note or ""),
           "sha": hashlib.sha256((n + str(artifact or "")).encode()).hexdigest()[:16]}
    ok = _append(_LEDGER, row)
    return {"ok": ok, "op": "consolidate", "record": row,
            "why": ("跑通即固化：已落账（只增不减）" if ok else "落账失败"),
            "note": ("有外部验证证据" if has_verify else
                     "未提供外部验证证据——本条只是登记，真固化请走 experience_forge.record")}


def evolve(name: str, *, change: str = "", reason: str = "",
           before: dict | None = None) -> dict:
    """可进化即加强：记一次进化，并要求通过对账（check_loss）。"""
    n = str(name or "").strip()
    if not n:
        return {"ok": False, "status": "missing_name", "why": "进化什么，得先说清名字"}
    loss = check_loss(before or {})
    row = {"at": time.time(), "name": n, "change": str(change)[:400],
           "reason": str(reason)[:400], "loss_ok": loss.get("ok"),
           "lost": loss.get("lost") or []}
    if not loss.get("ok"):
        row["status"] = "blocked_loss"
        _append(_EVOLVE, row)
        return {"ok": False, "op": "evolve", "status": "blocked_loss",
                "lost": loss["lost"], "record": row,
                "why": "进化前后有东西丢了 ⇒ 拦下并回退，不许标记完成"}
    ok = _append(_EVOLVE, row)
    return {"ok": ok, "op": "evolve", "record": row,
            "why": "进化已记并通过防丢失对账（能力/判据/台账都不减）"}


def check_loss(before: dict | None = None) -> dict:
    """防丢失对账：能力位不减、固化台账不减、指定判据文件都还在。"""
    b = before if isinstance(before, dict) else {}
    lost: list[str] = []

    # ① 能力位只增不减
    old_caps = set(b.get("capabilities") or [])
    now_caps = set(_cap_names())
    if old_caps and old_caps - now_caps:
        lost.append("能力位丢了: %s" % sorted(old_caps - now_caps)[:8])

    # ② 固化台账条目只增不减（旧 sha 必须还在）
    old_shas = set(b.get("consolidation_sha") or [])
    now_rows = _read_jsonl(_LEDGER)
    now_shas = {str(r.get("sha")) for r in now_rows if r.get("sha")}
    if old_shas and old_shas - now_shas:
        lost.append("固化台账条目丢了: %s" % sorted(old_shas - now_shas)[:8])

    # ③ 关键判据文件还在（传 paths）
    for rel in (b.get("paths") or []):
        p = Path(str(rel))
        if not p.is_file():
            lost.append("判据文件不在了: %s" % str(rel)[:100])

    return {"ok": not lost, "op": "check_loss", "lost": lost,
            "counts": {"capabilities": len(now_caps),
                       "consolidation": len(now_rows),
                       "evolutions": len(_read_jsonl(_EVOLVE))},
            "why": ("防丢失对账通过：重要的东西都在" if not lost
                    else "发现丢失 ⇒ 进化必须回退")}


def snapshot() -> dict:
    """取当前基线快照（进化前调这个，进化后把结果喂给 check_loss/evolve）。"""
    return {"at": time.time(),
            "capabilities": _cap_names(),
            "consolidation_sha": [str(r.get("sha")) for r in _read_jsonl(_LEDGER) if r.get("sha")],
            "counts": {"capabilities": len(_cap_names()),
                       "consolidation": len(_read_jsonl(_LEDGER))}}


def verify() -> dict:
    checks = []
    def ck(n, c, got=None):
        checks.append({"name": n, "ok": bool(c), "got": got})

    ck("有能力位基线", len(_cap_names()) > 0)
    s = snapshot()
    ck("快照带能力位", len(s["capabilities"]) > 0)
    ck("无丢失→通过", check_loss({"capabilities": s["capabilities"],
                                   "consolidation_sha": s["consolidation_sha"]}).get("ok") is True)
    bad = check_loss({"capabilities": ["cap_never_existed_xyz"],
                      "consolidation_sha": ["deadbeef"],
                      "paths": ["no/such/criterion.py"]})
    ck("丢能力被抓", any("能力位丢了" in x for x in bad["lost"]))
    ck("丢台账被抓", any("台账条目丢了" in x for x in bad["lost"]))
    ck("丢判据被抓", any("判据文件不在了" in x for x in bad["lost"]))
    ck("空名拒", consolidate("").get("ok") is False)
    # 进化带丢失 → 必须拦
    ev_bad = evolve("probe", change="x", before={"capabilities": ["cap_never_existed_xyz"]})
    ck("进化丢东西被拦", ev_bad.get("ok") is False and ev_bad.get("status") == "blocked_loss")
    return {"ok": all(c["ok"] for c in checks), "checks": len(checks),
            "failed": [c for c in checks if not c["ok"]]}


def run(op: str = "status", **kw) -> dict:
    op = str(op or "status").strip().lower()
    if op == "status":
        return {"ok": True, "op": "status",
                "ops": ["consolidate", "evolve", "check_loss", "snapshot", "verify"],
                "ledger": str(_LEDGER),
                "contract": "跑通即固化·可进化即加强·绝不丢失（进化前后对账，倒退就拦）"}
    if op == "consolidate":
        return consolidate(str(kw.get("name") or ""), evidence=kw.get("evidence"),
                           artifact=str(kw.get("artifact") or ""),
                           rehearsed=bool(kw.get("rehearsed", False)),
                           deploy_note=str(kw.get("deploy_note") or ""))
    if op == "evolve":
        return evolve(str(kw.get("name") or ""), change=str(kw.get("change") or ""),
                      reason=str(kw.get("reason") or ""), before=kw.get("before"))
    if op == "check_loss":
        return check_loss(kw.get("before"))
    if op == "snapshot":
        s = snapshot(); s["ok"] = True; return s
    if op == "verify":
        return verify()
    return {"ok": False, "error": "不认的 op: %s" % op}


if __name__ == "__main__":
    import json
    print(json.dumps(run("verify"), ensure_ascii=False, indent=2))
