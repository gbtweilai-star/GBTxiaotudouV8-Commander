# -*- coding: utf-8 -*-
"""binding_hook.py —— 新能力位六腿挂钩（test_native_growth_stack::TestBindingHook 判据）。

主人令 2026-10-19：「记住从现在开始不管新增能力全部都要与触手双向绑定，确保触手
随时使用不会有故障和断连」—— 新增一个能力位 = 六条腿一起长齐：
  ① 登记（caps_registry 有它）
  ② 分派（api.py 有它的分支；**成组元组 `kind in ("a","b")` 也算**——与
     tools/framework_state.py 同一把尺，只认 `kind ==` 会把 25 条报成"没分派"）
  ③ 台账（cap-bindings.json 里有它，带 carrier/binding/承载）
  ④ 资产（asset_bindings.json 至少一件绑它）
  ⑤ 页面（page-bindings.json 逐页里有它；brain/caps/<kind>.html 一页一位也算）
  ⑥ 记忆页（obsidian_vaults.json 索引里认得它 —— 「她记得住」）

用法：
  py tools/binding_hook.py legs --kind <kind>          # 看六腿齐不齐
  py tools/binding_hook.py after-add --kind <kind>     # 补登钩子（未登记 ⇒ fail-closed 拒）
  py tools/binding_hook.py verify                       # 全体检 + 台账行数
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / "state"
LEDGER = STATE / "binding-hook.jsonl"
# 与 framework_state.py 同一把尺：显式 kind== 与成组 kind in (...) 都算分派
LEG_KEYS = ("①登记", "②分派", "③台账", "④资产", "⑤页面", "⑥记忆页")


def _json(p):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None


def _caps() -> dict:
    sys.path.insert(0, str(ROOT))
    from gbt_allinone.caps_registry import BENIGN_CAPS
    return dict(BENIGN_CAPS)


def _dispatch_kinds() -> set:
    text = (ROOT / "gbt_allinone" / "api.py").read_text(encoding="utf-8", errors="replace")
    out = set(re.findall(r'kind\s*==\s*"([A-Za-z0-9_]+)"', text))
    for grp in re.findall(r'kind\s+in\s+\(([^)]*)\)', text):
        out |= set(re.findall(r'"([A-Za-z0-9_]+)"', grp))
    return out


def _ledger_rows() -> dict:
    d = _json(STATE / "cap-bindings.json") or {}
    rows = d.get("caps") if isinstance(d, dict) else None
    if not isinstance(rows, list):
        return {}
    out = {}
    for r in rows:
        if isinstance(r, dict) and r.get("name"):
            out[str(r["name"])] = r
    return out


def _asset_bound() -> set:
    d = _json(STATE / "asset_bindings.json") or {}
    out = set()
    if isinstance(d, dict):
        for meta in d.values():
            for t in (meta or {}).get("tentacles") or []:
                out.add(str(t))
    return out


def _page_bound() -> set:
    d = _json(STATE / "page-bindings.json") or {}
    out = set()
    rows = d.get("逐页") or []
    if isinstance(rows, dict):
        rows = [{"page": k, **(v if isinstance(v, dict) else {})} for k, v in rows.items()]
    for r in rows:
        if not isinstance(r, dict):
            continue
        kinds = r.get("正向_能力位") or r.get("kinds") or r.get("caps") or r.get("能力位") or []
        if isinstance(kinds, str):
            kinds = [kinds]
        out |= {str(k) for k in kinds}
    caps_dir = ROOT / "holo_pet_w3" / "brain" / "caps"
    if caps_dir.is_dir():
        for p in caps_dir.glob("*.html"):
            out.add(p.stem)
    return out


def _vault_caps() -> set:
    d = _json(STATE / "obsidian_vaults.json") or {}
    text = json.dumps(d, ensure_ascii=False)[:4_000_000]
    return set(re.findall(r"[A-Za-z][A-Za-z0-9_]{2,40}", text))


def legs(kind: str = "", **_kw) -> dict:
    """六腿齐不齐（逐腿布尔）。取不到 = False（不许静默当绿）。"""
    caps = _caps()
    disp = _dispatch_kinds()
    led = _ledger_rows()
    assets = _asset_bound()
    pages = _page_bound()
    vault = _vault_caps()
    row = led.get(kind) or {}
    return {
        "①登记": kind in caps,
        "②分派": kind in disp,
        "③台账": kind in led and bool(row.get("carrier") or row.get("binding") or row.get("承载")),
        "④资产": kind in assets,
        "⑤页面": kind in pages,
        "⑥记忆页": kind in vault,
    }


def after_add(kind: str = "", note: str = "", **_kw) -> dict:
    """新能力位补登钩子。**没登记的东西不许'办'**（fail-closed）。"""
    if not kind:
        return {"ok": False, "fail_closed": True, "error": "要给 kind"}
    caps = _caps()
    if kind not in caps:
        return {"ok": False, "fail_closed": True, "error": f"没登记的东西竟然被钩子'办'了：{kind} 不在注册表"}
    L = legs(kind)
    missing = [k for k, v in L.items() if not v]
    _log({"event": "after_add", "kind": kind, "missing": missing, "note": note[:120]})
    if missing:
        return {"ok": False, "op": "after_add", "kind": kind, "missing": missing,
                "how": {
                    "②分派": "补 api.py 分派分支（kind == 或成组 kind in 均可）",
                    "③台账": "补 cap-bindings.json 的 caps 行（带 carrier/binding）",
                    "④资产": "tools/tentacle_bind.py bind <资产> <kind>",
                    "⑤页面": "page-bindings.json 逐页补一条；或 brain/caps/<kind>.html",
                    "⑥记忆页": "obsidian_vault.provision 补触手库",
                }}
    return {"ok": True, "op": "after_add", "kind": kind, "missing": []}


def verify(**_kw) -> dict:
    """全体检：能力位数 + 六腿缺数 + 钩子台账行数（不空转）。"""
    caps = _caps()
    per_leg = {k: 0 for k in LEG_KEYS}
    for k in caps:
        L = legs(k)
        for key, v in L.items():
            if not v:
                per_leg[key] += 1
    return {"ok": True, "op": "verify", "caps": len(caps),
            "ledger_rows": _ledger_count(), "per_leg_missing": per_leg,
            "_口径": "取不到 = 未验 = 红；本件只读不写生产面"}


def _ledger_count() -> int:
    if not LEDGER.is_file():
        return 0
    n = 0
    for ln in LEDGER.read_text(encoding="utf-8", errors="replace").splitlines():
        if ln.strip():
            n += 1
    return n


def _log(row: dict) -> None:
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    import time
    with open(LEDGER, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"at": time.strftime("%Y-%m-%dT%H:%M:%S"), **row}, ensure_ascii=False) + "\n")


def main() -> int:
    ap = argparse.ArgumentParser(description="新能力位六腿挂钩")
    ap.add_argument("cmd", choices=["legs", "after-add", "verify"])
    ap.add_argument("--kind", default="")
    a = ap.parse_args()
    if a.cmd == "legs":
        print(json.dumps(legs(a.kind), ensure_ascii=False, indent=1))
        return 0
    if a.cmd == "after-add":
        r = after_add(a.kind)
        print(json.dumps(r, ensure_ascii=False, indent=1))
        return 0 if r.get("ok") else 1
    r = verify()
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
