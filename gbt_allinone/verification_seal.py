# gbt-capability: verification_seal  ⛔ 开发者：自由的风 · GBT小土豆V8 · 永久钢印
"""验收钢印（2026-11-27 主人令：每次验收必须盖 GBT 钢印，每条可追根源）。

为什么要有这个：
  - 以前验收就是「命令跑绿、口头说 OK」——没钢印、没证据、事后追不到是谁在什么时候
    用什么判据验的，更查不出「验完之后判据/产物被改过」。
  - 本件把**每一条验收**封成一张凭证：钢印（soul.STAMP）+ 证据（cmd/exit_code/产物）
    + 溯源（判据文件:行/函数、数据真源路径）+ sha256，落只增台账。
  - 验钢印时**重算 sha**：钢印对不上 = 伪造，内容被改 = 篡改，都当场红。
  - fail-closed：没有外部验证证据（exit_code/产物路径）⇒ 拒绝盖钢印，不造假。

门：读写都在自己的 state/verification_seals.jsonl（跟随 GBT_STORE_DIR），不出网、不改被验对象。
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path

from ._paths import STORE_DIR as _STORE_DIR
from .soul import STAMP, DEVELOPER  # 复用钢印真源，不另造

def _ledger_path() -> Path:
    """运行时解析台账路径——跟随 GBT_STORE_DIR（隔离测试/多 store 不串台）。

    不能在 import 时固化：那样改了环境变量也会写到旧台账（实测 trace 串了 4 条）。
    """
    return Path(os.environ.get("GBT_STORE_DIR") or str(_STORE_DIR)) / "verification" / "seals.jsonl"


def _read() -> list:
    p = _ledger_path()
    if not p.is_file():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
            if isinstance(row, dict):
                out.append(row)
        except Exception:                                       # noqa: BLE001
            pass
    return out


def _append(row: dict) -> bool:
    try:
        p = _ledger_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
        return True
    except Exception:                                           # noqa: BLE001
        return False


def _content_sha(payload: dict) -> str:
    """对凭证的**实质内容**算 sha（不含 sha 字段本身）。"""
    core = {k: v for k, v in payload.items() if k != "sha256"}
    return hashlib.sha256(json.dumps(core, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def seal(name: str, verdict: str, evidence: dict | None = None,
         source: dict | None = None) -> dict:
    """给一条验收盖 GBT 钢印并落账。

    verdict: "ok" / "red / 已修复" / "待验" 等如实结论。
    evidence: 必须有 exit_code==0 或 artifact/proof 路径，否则 fail-closed 拒盖。
    source: 判据/真源的溯源（如 {"criterion":"tests/test_x.py::test_y", "data":"state/x.json"}）。
    """
    n = str(name or "").strip()
    if not n:
        return {"ok": False, "status": "missing_name", "why": "验收项要有名字"}
    ev = evidence if isinstance(evidence, dict) else {}
    has_proof = (ev.get("exit_code") == 0) or bool(ev.get("artifact") or ev.get("proof"))
    if not has_proof:
        # fail-closed：没证据不盖钢印（不造假）
        return {"ok": False, "status": "no_evidence",
                "why": "没有外部验证证据（exit_code=0 或 artifact/proof），拒绝盖钢印"}
    if str(verdict or "").strip().lower() in ("", "ok", "true", "pass") and not ev.get("exit_code") == 0:
        return {"ok": False, "status": "verdict_needs_proof",
                "why": "报 ok 但没给 exit_code=0 —— 不许无证据的绿"}

    seq = len(_read()) + 1
    proof = {
        "id": "GBT-SEAL-%05d" % seq,
        "at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "name": n,
        "verdict": str(verdict),
        "evidence": ev,
        "source": source if isinstance(source, dict) else {},
        "gbt_stamp": dict(STAMP),  # 钢印来自 soul.py 单一真源
        "sealed_by": DEVELOPER,
    }
    proof["sha256"] = _content_sha(proof)
    ok = _append(proof)
    return {"ok": ok, "seal": proof,
            "why": "已盖 GBT 钢印并落只增台账，可 trace/verify 追根源" if ok else "落账失败"}


def verify_seal(seal_id: str = "") -> dict:
    """验一张钢印：重算 sha（内容被改当场红）+ 钢印字段完整性。"""
    rows = _read()
    if not rows:
        return {"ok": False, "status": "no_seals", "why": "台账为空"}
    targets = [r for r in rows if not seal_id or r.get("id") == seal_id]
    if seal_id and not targets:
        return {"ok": False, "status": "not_found", "why": "没有这张钢印: %s" % seal_id}
    bad = []
    for r in targets:
        stamp = r.get("gbt_stamp") or {}
        stamp_ok = (stamp.get("mark") == STAMP["mark"]
                    and stamp.get("developer") == STAMP["developer"]
                    and stamp.get("ownership") == STAMP["ownership"])
        sha_ok = r.get("sha256") == _content_sha(r)
        if not (stamp_ok and sha_ok):
            bad.append({"id": r.get("id"),
                        "reason": ("钢印不符" if not stamp_ok else "") +
                                  ("；内容被改(sha不符)" if not sha_ok else "")})
    return {"ok": not bad, "checked": len(targets), "tampered": bad,
            "why": "钢印与 sha 全部对得上" if not bad else "发现伪造/篡改"}


def trace(name: str = "") -> dict:
    """追根源：按验收项名列出它所有历史钢印（时间、结论、证据、溯源、sha）。"""
    rows = [r for r in _read() if not name or r.get("name") == name]
    return {"ok": bool(rows), "count": len(rows), "seals": rows,
            "why": "按名字追到 %d 张钢印" % len(rows) if rows else "没有该验收项的钢印"}


def run(op: str = "status", **kw) -> dict:
    op = str(op or "status").strip().lower()
    if op == "status":
        rows = _read()
        return {"ok": True, "op": "status", "ledger": str(_ledger_path()),
                "seals": len(rows), "stamp": dict(STAMP),
                "ops": ["seal", "verify_seal", "trace", "status"]}
    if op == "seal":
        return seal(kw.get("name", ""), kw.get("verdict", ""),
                    kw.get("evidence"), kw.get("source"))
    if op == "verify_seal":
        return verify_seal(kw.get("id", ""))
    if op == "trace":
        return trace(kw.get("name", ""))
    return {"ok": False, "reason": "未知 op: %s（支持 seal/verify_seal/trace/status）" % op}


if __name__ == "__main__":
    import json
    print(json.dumps(run("status"), ensure_ascii=False, indent=2))
