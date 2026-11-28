# gbt-capability: claim_gate  ⛔ 开发者：自由的风 · GBT小土豆V8 · 永久钢印
"""声称闸（2026-11-28 主人令：不允许出现这种低级错误，必须严格把关，不能出现任何遗漏——铁律）。

为什么要它（血账，都是我自己犯的）：
  ① **数字说错**：我说「判据 13 条」，实跑是 11 条 —— 凭记忆报数，没数。
  ② **固化落错区**：我一堆轮次说「固化 ok=True sha=xxx」，真账 0 条 —— 因为跑测试时
     设了临时 `GBT_STORE_DIR`，固化也写进隔离区，生产台账里一条没有。
  ③ 这两类的共同点：**汇报用的是"我以为"，不是"我数过"**。

本闸把「汇报前必须对账」做成机器要求。给一组声称，逐条对实测：
  · count    判据条数 / 能力位数 / 步数 / 条数 —— 实跑或现读，不许记
  · sha      台账里真有这条 sha 吗
  · file     声称的产物真在盘吗
  · ledger   固化是否落**生产**台账（GBT_STORE_DIR 被设 = 隔离区 = 不算数）
  · live     声称"能跑/可用"的位真能被 run_task 调通吗

任一不符 ⇒ ok=False + 逐条 lift（差在哪、实测是多少），**不许带着错数字汇报**。
"""
from __future__ import annotations

import importlib
import json
import os
import subprocess
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_PY = sys.executable


def _prod_store() -> Path:
    """生产 store = **不设 GBT_STORE_DIR** 时的默认落点（隔离区不算生产）。"""
    env = os.environ.get("GBT_STORE_DIR")
    if env:
        return Path(env)          # 调用方自己在隔离区里跑，如实返回（下面会判"不算生产"）
    return _ROOT / "gbt_allinone" / "store"


def is_isolated() -> dict:
    """现在是不是在临时隔离区跑？是 ⇒ 固化/台账都**不算落地**。"""
    env = os.environ.get("GBT_STORE_DIR")
    return {"isolated": bool(env), "store": str(_prod_store()),
            "env": env,
            "why": ("在隔离区（GBT_STORE_DIR=%s）⇒ 这里的固化/台账都不算生产落地" % env)
                   if env else "生产 store（未设 GBT_STORE_DIR）"}


def ledger_count() -> dict:
    """生产固化台账条数（不设 env 时读 gbt_allinone/store/consolidation/ledger.jsonl）。"""
    iso = is_isolated()
    p = Path(iso["store"]) / "consolidation" / "ledger.jsonl"
    n = 0
    shas = []
    if p.is_file():
        for line in p.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
                n += 1
                if row.get("sha"):
                    shas.append(str(row["sha"]))
            except Exception:                                     # noqa: BLE001
                pass
    return {"ok": True, "count": n, "shas": shas, "path": str(p),
            "isolated": iso["isolated"], "note": iso["why"]}


def cap_count() -> dict:
    sys.path.insert(0, str(_ROOT))
    from gbt_allinone.caps_registry import BENIGN_CAPS
    return {"ok": True, "count": len(BENIGN_CAPS)}


def test_count(module: str) -> dict:
    """真跑一遍拿判据条数（不用 unittest 的 loader 猜，直接数 Ran N）。

    🔴 关键：`gbt_allinone/tests/__init__.py` 有守卫——**拒绝在绑定生产 store 的进程里
    跑测试**（防测试污染生产）。所以数条数必须**在隔离区子进程里跑**（给临时
    GBT_STORE_DIR），读台账才用生产 store。这两件事不能混在一个进程里做。
    """
    m = str(module or "").strip()
    if not m:
        return {"ok": False, "why": "要给 module"}
    import tempfile
    env = dict(os.environ)
    env["GBT_STORE_DIR"] = tempfile.mkdtemp(prefix="claimgate_")
    # 防递归：像 test_acceptance_gate 这种「自身会再跑一批测试」的模块，被 claim_gate 数
    # 条数时若照常跑全套会连锁爆炸（实测把一次对账拖成十几分钟）。给它一个标记，
    # 让被数的模块知道"现在是被人数字，别展开自己"。
    env["GBT_CLAIM_GATE_COUNTING"] = "1"
    try:
        r = subprocess.run([_PY, "-m", "unittest", m, "-v"],
                           cwd=str(_ROOT), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=900, env=env,
                           stdin=subprocess.DEVNULL)   # 别让交互式测试等输入卡死
    except Exception as e:                                        # noqa: BLE001
        return {"ok": False, "why": "%s: %s" % (type(e).__name__, e)}
    out = (r.stdout or "") + (r.stderr or "")
    import re
    mm = re.search(r"Ran (\d+) tests?", out)
    n = int(mm.group(1)) if mm else None
    return {"ok": n is not None, "count": n, "rc": r.returncode,
            "verdict": "OK" if r.returncode == 0 else "FAILED",
            "note": "在隔离区子进程里跑（生产 store 不许跑测试）",
            "tail": out.strip().splitlines()[-1][:120] if out.strip() else ""}


def sha_exists(sha: str, in_ledger: bool = True) -> dict:
    """台账里真有这条 sha 吗（生产账）。"""
    s = str(sha or "").strip()
    lc = ledger_count()
    if not s:
        return {"ok": False, "why": "要给 sha"}
    return {"ok": s in lc["shas"], "sha": s, "found": s in lc["shas"],
            "ledger_count": lc["count"], "path": lc["path"],
            "why": ("台账里有" if s in lc["shas"] else
                    "台账里**没有**这条 sha（当时可能落在隔离区或压根没固化）")}


def file_exists(path: str) -> dict:
    p = Path(str(path or "")).expanduser()
    return {"ok": p.is_file(), "path": str(p),
            "why": "在盘" if p.is_file() else "**不在盘**"}


def live(kind: str, op: str = "status") -> dict:
    """声称"能跑"的位真能被唯一门调通吗。"""
    sys.path.insert(0, str(_ROOT))
    try:
        from gbt_allinone import api
        r = api.run_task(str(kind), {"op": op})
        b = r.get("gbt_result") if isinstance(r, dict) else None
        b = b if isinstance(b, dict) else r
        res = b.get("result") if isinstance(b, dict) else None
        res = res if isinstance(res, dict) else b
        return {"ok": bool(res.get("ok")), "kind": kind, "op": op,
                "why": "唯一门调通" if res.get("ok") else "调不通: %s" % str(res)[:120]}
    except Exception as e:                                        # noqa: BLE001
        return {"ok": False, "kind": kind, "why": "%s: %s" % (type(e).__name__, e)}


def precheck(claims: list | None = None) -> dict:
    """**汇报前对账**：给一组声称，逐条核。任一不符就红，不许带错数字汇报。

    claims 形状：[{"kind":"count","name":"判据条数","claimed":13,"module":"gbt_allinone.tests.x"},
                  {"kind":"count","name":"能力位","claimed":441},
                  {"kind":"sha","name":"固化","claimed":"43a2..."},
                  {"kind":"file","name":"产物","claimed":"gbt_allinone/x.py"},
                  {"kind":"live","name":"能跑","claimed":"voice_policy"},
                  {"kind":"ledger_prod","name":"固化落生产","claimed":True}]
    """
    items = []
    for c in (claims or []):
        if not isinstance(c, dict):
            continue
        k = str(c.get("kind") or "").lower()
        name = str(c.get("name") or k)
        claimed = c.get("claimed")
        if k == "count":
            if c.get("module"):
                real = test_count(str(c["module"]))
                actual = real.get("count")
            else:
                actual = cap_count()["count"]
            items.append({"name": name, "claimed": claimed, "actual": actual,
                          "ok": claimed == actual,
                          "why": "" if claimed == actual else
                                 "声称 %s ≠ 实测 %s" % (claimed, actual)})
        elif k == "sha":
            r = sha_exists(str(claimed or ""))
            items.append({"name": name, "claimed": claimed, "actual": r.get("found"),
                          "ok": r["ok"], "why": r.get("why")})
        elif k == "file":
            r = file_exists(str(claimed or ""))
            items.append({"name": name, "claimed": claimed, "actual": r["ok"],
                          "ok": r["ok"], "why": r.get("why")})
        elif k == "live":
            r = live(str(claimed or ""), str(c.get("op") or "status"))
            items.append({"name": name, "claimed": claimed, "actual": r["ok"],
                          "ok": r["ok"], "why": r.get("why")})
        elif k == "ledger_prod":
            lc = ledger_count()
            ok = bool(claimed) and (not lc["isolated"]) and lc["count"] > 0
            items.append({"name": name, "claimed": claimed, "actual": lc["count"],
                          "ok": ok,
                          "why": ("" if ok else
                                  ("在隔离区 ⇒ 不算生产落地" if lc["isolated"]
                                   else "生产台账 %d 条（应为 >0）" % lc["count"]))})
        else:
            items.append({"name": name, "claimed": claimed, "actual": None,
                          "ok": False, "why": "不认的 kind: %s" % k})
    bad = [x for x in items if not x["ok"]]
    return {"ok": not bad, "checked": len(items), "failed": bad,
            "items": items,
            "verdict": ("全部对得上，可以汇报" if not bad else
                        "**有 %d 条对不上，不许带错数字汇报**" % len(bad))}


def verify() -> dict:
    checks = []

    def ck(n, c, got=None):
        checks.append({"name": n, "ok": bool(c), "got": got})

    lc = ledger_count()
    ck("能读生产台账", isinstance(lc["count"], int), lc["path"])
    ck("隔离区判定可用", isinstance(is_isolated()["isolated"], bool))
    ck("能力位数可现读", cap_count()["count"] > 0, cap_count()["count"])
    # 证伪：声称一个错数字必须被抓
    bad = precheck([{"kind": "count", "name": "假数字", "claimed": 99999}])
    ck("错数字必被抓", bad["ok"] is False, bad.get("verdict"))
    # 证伪：声称一个不存在的 sha 必须被抓
    bad2 = precheck([{"kind": "sha", "name": "假sha", "claimed": "deadbeefdeadbeef"}])
    ck("假 sha 必被抓", bad2["ok"] is False)
    # 证伪：声称不存在的文件必被抓
    bad3 = precheck([{"kind": "file", "name": "假文件", "claimed": "no/such/file.py"}])
    ck("假文件必被抓", bad3["ok"] is False)
    # 对得上要绿
    good = precheck([{"kind": "count", "name": "能力位", "claimed": cap_count()["count"]}])
    ck("对的要绿", good["ok"] is True)
    ck("未知 kind fail-closed", precheck([{"kind": "nope"}])["ok"] is False)
    return {"ok": all(c["ok"] for c in checks), "checks": len(checks),
            "failed": [c for c in checks if not c["ok"]]}


def status() -> dict:
    return {"ok": True, "op": "status", "ledger": ledger_count(),
            "isolated": is_isolated(), "caps": cap_count()["count"],
            "ops": ["status", "precheck", "ledger_count", "test_count", "sha_exists",
                    "file_exists", "live", "verify"],
            "铁律": "汇报前必须 precheck 对账；数字/ sha / 文件 / 生产台账任一不符，不许汇报"}


def run(op: str = "status", **kw) -> dict:
    op = str(op or "status").strip().lower()
    table = {
        "status": status,
        "precheck": lambda: precheck(kw.get("claims")),
        "ledger_count": ledger_count,
        "test_count": lambda: test_count(kw.get("module", "")),
        "sha_exists": lambda: sha_exists(kw.get("sha", "")),
        "file_exists": lambda: file_exists(kw.get("path", "")),
        "live": lambda: live(kw.get("kind", ""), kw.get("op_name") or "status"),
        "verify": verify,
    }
    f = table.get(op)
    if not f:
        return {"ok": False, "reason": "未知 op: %s（支持 %s）" % (op, "/".join(table))}
    return f()


if __name__ == "__main__":
    import json as _j
    print(_j.dumps(run("verify"), ensure_ascii=False, indent=2))
