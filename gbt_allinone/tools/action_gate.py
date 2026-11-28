# gbt-capability: action_gate
"""先看 → 动脑 → 执行 前置闸（主人令 2026-09-27）。

主人原话：「实现自我进化做事拥有**先看在动脑执行**，**拒绝所有的无脑操作以及盲猜**。」

## 为什么要有这道闸（不是流程装饰）

本仓的翻车史里，最贵的三类全是"没看就动手"：
- 出货前没看图 ⇒ 做旧的片子交成樱花少女（`brain-eye-hand-sync` 记着）；
- ffmpeg 两轮白跑没看报错（静默失败还报完成）；
- 拿 `-c "…"` 当探针，经 `.cmd` 被转义吃掉 ⇒ 探出 0 键还当"装了"。

所以这道闸把「先看」变成**机器要求**，通不过就不许动：

| 规矩 | 判定 | 拒不拒 |
|---|---|---|
| **先看** | `evidence` 非空，且每条证据**真在盘上**（path 存在） | 空 ⇒ 拒（无脑操作） |
| **看的是新的** | 证据龄 ≤ `fresh_s`（默认 600s），或显式声明 `stale_ok` + 理由 | 旧 ⇒ 拒（拿旧读数当现状） |
| **动脑** | `hypothesis` 必填，且 ≥8 字（写出"我预期发生什么"） | 缺/太短 ⇒ 拒（盲猜） |
| **有票** | 写/执行类动作（`scope` 给了或能力位权限类是 `owner`）要有许可 | 没票 ⇒ 拒，并给出准确授权命令 |

通过后发一个**闸号**（`gate_id`）并落台账 `state/action_gate.jsonl`；动作做完回填结果（`close`），
台账就是"先看→动脑→执行→看到结果"的完整一轮。**只读动作也要证据**（看图、读报错同样是"看"）。

op=observe / preflight / close / status / verify / where
"""
from __future__ import annotations
from gbt_allinone.tools._opcall import call as _oc_call

import hashlib
import json
import os
import sys
import time
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
_STATE = _ROOT / "state"
_LEDGER = _STATE / "action_gate.jsonl"
_EVIDENCE = _STATE / "action_evidence.jsonl"
FRESH_S = 600                      # 证据默认新鲜度窗口
MIN_HYPOTHESIS = 8                 # 盲猜闸：少于这么多字不算"动过脑"
# ── 铁律14·先看再动手（不懂必取证）——主人令 2026-11-27 ─────────────────────
# 「不管做什么在使用万能插动手的时候必须先看在动手，如果不懂的东西必须精准抓取
#  核心资料以及全网搜索在分析真实度以及关键细节要点在开始，严禁无脑操作」
# 现有四查（先看/看的是新的/动脑/有票）管的是**盘上证据**；这一条管的是**认知面**：
# 对「陌生面」（没做过、没查过、没登记过的域），光看盘上文件不够 —— 必须带
# `research`（外部取证）参数：核心资料抓取 + 全网搜索 + 真实度/关键细节分析，
# 三样都有记录（research 字段 JSON：sources/citations/analysis）才放行。
# 判定「陌生」的机器口径：action/能力位/域名在 state/action-gate-domains.json
# 的 familiar 列表之外（首次做就是陌生，做熟了由 close 回填登记转熟）。
_FAMILIAR = _STATE / "action-gate-domains.json"
_GATED_SCOPES = {"filesystem_write", "process_execute", "deploy_publish", "remote_device",
                 "external_llm", "data_export", "desktop_control", "device_control",
                 "browser_control", "network_private", "owner_control"}


def _log(row: dict) -> None:
    _LEDGER.parent.mkdir(parents=True, exist_ok=True)
    with open(_LEDGER, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"at": time.strftime("%Y-%m-%dT%H:%M:%S"), **row}, ensure_ascii=False) + "\n")


def _sha(p: Path) -> str:
    try:
        h = hashlib.sha256()
        with open(p, "rb") as fh:
            h.update(fh.read(1 << 20))
        return h.hexdigest()[:16]
    except OSError:
        return ""


def observe(paths: str = "", note: str = "", **_kw) -> dict:
    """**先看**这一步本身：把读到的证据（路径 + sha + 龄）记下来，返回证据捆。"""
    want = [x.strip() for x in (paths or "").split(",") if x.strip()]
    if not want:
        return {"ok": False, "op": "observe", "fail_closed": True,
                "error": "要给 paths（逗号分隔）—— 没看什么就没证据，后面不许动手"}
    now = time.time()
    ev = []
    for w in want:
        p = Path(w)
        if not p.is_absolute():
            p = _ROOT / w
        if not p.exists():
            ev.append({"path": str(p), "exists": False, "why": "**证据不在盘上** ⇒ 这条不算看"})
            continue
        mt = p.stat().st_mtime
        ev.append({"path": str(p), "exists": True, "sha": _sha(p) if p.is_file() else "",
                   "mtime": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(mt)),
                   "age_s": int(now - mt)})
    bundle = hashlib.sha256(json.dumps(ev, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]
    row = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "at_ts": now, "event": "observe", "bundle": bundle,
           "paths": len(ev), "missing": sum(1 for x in ev if not x.get("exists")), "note": note[:200],
           "evidence": ev}
    with open(_EVIDENCE, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    return {"ok": True, "op": "observe", "bundle": bundle, "evidence": ev,
            "missing": row["missing"]}


def _recently_observed(path: str, fresh_s: int, now: float) -> bool:
    """这条证据最近被 `observe` 过、而且**之后没被改过**（sha 不变）⇒ 算新鲜。

    为什么要有这条：内容龄 ≠ 认知龄。只看 mtime 的话，"我刚看过它"这个动作等于没用，
    而主人要的恰恰是**先看**这件事本身被机器认账。
    """
    if not _EVIDENCE.is_file():
        return False
    latest = None
    for ln in _EVIDENCE.read_text(encoding="utf-8", errors="replace").splitlines()[-400:]:
        try:
            r = json.loads(ln)
        except json.JSONDecodeError:
            continue
        if r.get("event") != "observe":
            continue
        for e in (r.get("evidence") or []):
            if e.get("path") == path and e.get("exists"):
                latest = (r.get("at_ts") or 0, e.get("sha") or "")
    if not latest:
        return False
    at_ts, sha = latest
    if (now - float(at_ts)) > fresh_s:
        return False
    return sha == _sha(Path(path))


def _scope_needed(kind: str, scope: str) -> list:
    """这个动作要哪些票：显式 scope + 能力位权限类（owner ⇒ 要主人许可）。"""
    need = [s for s in (scope or "").split(",") if s.strip()]
    if not kind:
        return need
    try:
        import importlib.util as _iu
        sp = _iu.spec_from_file_location("ct_ag", _ROOT / "gbt_allinone" / "tools" / "cap_tags.py")
        ct = _iu.module_from_spec(sp)
        sp.loader.exec_module(ct)
        c = ct.check(kind=kind)
        if c.get("allowed") is False:
            need.append("owner_permit")
    except Exception:                                          # noqa: BLE001
        need.append("unknown_permission")                      # 读不出来 ⇒ 严
    return need


def _familiar_domains() -> set:
    """读熟域登记表（没有就空集 ⇒ 全部按陌生处理，严方向）。"""
    d = {}
    if _FAMILIAR.is_file():
        try:
            d = json.loads(_FAMILIAR.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            return set()
    return set(d.get("familiar") or [])


def _mark_familiar(domain: str) -> None:
    """close 回填成功后把本次域转熟（追加式，不删）。"""
    d = {}
    if _FAMILIAR.is_file():
        try:
            d = json.loads(_FAMILIAR.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            d = {}
    fam = set(d.get("familiar") or [])
    if domain and domain not in fam:
        fam.add(domain)
        d["familiar"] = sorted(fam)
        d.setdefault("_口径", "铁律14：在 familiar 里的域=做过且 close 回填过；不在的=陌生面，preflight 要求 research 取证")
        tmp = _FAMILIAR.with_name(_FAMILIAR.name + ".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, _FAMILIAR)


def _domain_of(action: str, kind: str) -> str:
    """动作域：显式 kind 优先，否则取 action 前 24 字做域键（足够区分陌生/熟）。"""
    k = (kind or "").strip()
    if k:
        return k
    return (action or "").strip()[:24]


def _research_ok(research) -> tuple:
    """research 取证质量判定：(ok, 缺什么)。
    要求 JSON 形状（或 JSON 字符串）：{query(s), sources[citations], analysis} ——
    三样齐 = 精准抓资料 + 全网搜索 + 真实度/关键细节分析。sources ≥1 且 analysis ≥30 字。"""
    if isinstance(research, str):
        try:
            research = json.loads(research)
        except (ValueError, TypeError):
            return False, ["research 不是 JSON 且不是 JSON 字符串（要 {query, sources, analysis}）"]
    if not isinstance(research, dict):
        return False, ["research 要是 dict {query, sources, analysis}"]
    missing = []
    if not (str(research.get("query") or research.get("queries") or "").strip()):
        missing.append("query（搜了什么——精准抓取的核心问题）")
    src = research.get("sources") or research.get("citations") or []
    if not isinstance(src, list) or len(src) < 1:
        missing.append("sources（取证来源 ≥1 条——全网搜索的出处）")
    ana = str(research.get("analysis") or "").strip()
    if len(ana) < 30:
        missing.append("analysis（真实度+关键细节分析 ≥30 字）")
    return (not missing), missing


def preflight(action: str = "", evidence: str = "", hypothesis: str = "",
              scope: str = "", kind: str = "", fresh_s: int = FRESH_S,
              stale_ok: bool = False, research=None,
              verify_steps=None, strict_goal: bool = False, **_kw) -> dict:
    """动手前过闸：先看（证据）→ 动脑（假设）→ 有票（授权）→ 成功判据（K4）→ 发闸号。

    K4 口径（2026-11-28 主人令「融合进大脑执行层」）：`verify_steps` 给了就按
    `coding_discipline.gate_goal` 严检 —— 每步必须有可跑的 verify，弱判据（"能跑"/
    "看起来对"）按缺判据算，红就不过闸。`strict_goal=True` 时才强制要求给
    （默认不强制，避免切断既有动作；写/改代码类动作按 dialog_defaults 锚点必带）。
    """
    if not action.strip():
        return {"ok": False, "op": "preflight", "fail_closed": True, "error": "要给 action（你要干什么）"}
    checks, refuses, checks_note = [], [], []
    # ① 先看
    if not (evidence or "").strip():
        refuses.append({"rule": "无脑操作", "why": "没给 evidence ⇒ 先跑 observe 把读到的东西记下来"})
    else:
        ev = [x.strip() for x in evidence.split(",") if x.strip()]
        missing, stale = [], []
        now = time.time()
        for e in ev:
            p = Path(e)
            if not p.is_absolute():
                p = _ROOT / e
            if not p.exists():
                missing.append(e)
                continue
            age = int(now - p.stat().st_mtime)
            if age > fresh_s and not stale_ok:
                # ② "看过且没变"也算新鲜：**内容龄 ≠ 认知龄**。
                #    一份 40 分钟前写下的读数，我 10 秒前刚看过、且它没再被改过 —— 这就是现状。
                #    （血账：早先只比文件 mtime，把"刚看过的旧文件"判成"拿旧读数当现状"，
                #      于是"先看"这个动作本身变得没用。）
                if _recently_observed(str(p), fresh_s, now):
                    checks_note.append(f"{e}=看过且没变")
                else:
                    stale.append(f"{e}(龄 {age}s > {fresh_s}s，且没有近期观察记录)")
        if missing:
            refuses.append({"rule": "证据不在盘上", "why": f"这些读不到：{missing[:4]}"})
        if stale:
            refuses.append({"rule": "拿旧读数当现状", "why": f"{stale[:3]} ⇒ 先 observe 一次（**看过且没变就算新鲜**），或 stale_ok=true 并说理由"})
        checks.append({"rule": "先看", "ok": not (missing or stale), "n": len(ev),
                       "note": checks_note})
    # ② 动脑
    if len(hypothesis.strip()) < MIN_HYPOTHESIS:
        refuses.append({"rule": "盲猜", "why": f"hypothesis 太短/为空（<{MIN_HYPOTHESIS} 字）⇒ 写出你预期会发生什么"})
    else:
        checks.append({"rule": "动脑", "ok": True, "chars": len(hypothesis.strip())})
    # ②′ 铁律14：陌生面必须取证（精准抓资料 + 全网搜索 + 真实度分析）
    # 口径（主人令逐字：「在使用万能插**动手**的时候」）：只对**有副作用的动作**拦截——
    # 判据与 preflight 自身的授权闸同口径（要票 = 有副作用）；纯读类动作放行不索证。
    dom = _domain_of(action, kind)
    need_tickets = bool(_scope_needed(kind, scope))
    if dom and (need_tickets or scope.strip()) and dom not in _familiar_domains():
        rok, rmiss = _research_ok(research)
        if rok:
            checks.append({"rule": "陌生面取证", "ok": True, "domain": dom[:24]})
        else:
            refuses.append({"rule": "陌生面没取证",
                            "why": (f"「{dom[:24]}」是陌生面（不在熟悉域登记表）⇒ 主人令 2026-11-27："
                                    "不懂的东西必须先精准抓取核心资料 + 全网搜索 + 分析真实度与关键细节再动手。"
                                    f"research 缺：{rmiss}"),
                            "research_shape": "{query, sources[citations], analysis}"})
    # ③ 有票
    need = _scope_needed(kind, scope)
    if need:
        try:
            sys.path.insert(0, str(_ROOT))
            from gbt_allinone import auth_gate as ag
            sc = (ag.status() or {}).get("scopes") or {}
            lack = [s for s in need
                    if s in _GATED_SCOPES and not (sc.get(s) or {}).get("grants_available")]
            if lack:
                refuses.append({"rule": "没票", "why": f"缺授权：{lack}",
                                "how_to_grant": [f"python -m gbt_allinone auth grant --scope {s} --ttl 600"
                                                 for s in lack if s in _GATED_SCOPES],
                                "owner_permit": ("owner 类能力位要主人的调用许可："
                                                 "python -m gbt_allinone.tools.cap_tags permit --tag <TAG>"
                                                 if "owner_permit" in need else "")})
            else:
                checks.append({"rule": "有票", "ok": True, "scopes": need})
        except Exception as exc:                               # noqa: BLE001
            refuses.append({"rule": "票查不到", "why": f"{type(exc).__name__}: {str(exc)[:80]} ⇒ 按没票算"})
    # ③′ K4 成功判据（编码行为纪律 · 2026-11-28 主人令「融合进大脑执行层」）
    # 口径：verify_steps 给了就严检（弱判据按缺判据算）；没给时只有 strict_goal 才拒。
    # 为什么不默认强制：现行 240 个能力测试与所有既有动作都不带这个参数，一刀切强拒
    # 会把整条链切断 —— 那不是加能力，是加障碍。强制由提示词层（dialog_defaults 锚点）
    # 承担，闸层负责「传了就别想糊弄」。
    if verify_steps is not None or strict_goal:
        try:
            sys.path.insert(0, str(_ROOT))
            from gbt_allinone.coding_judges import gate_goal
            gv = gate_goal(verify_steps)
            if gv["ok"]:
                checks.append({"rule": "成功判据", "ok": True, "steps": gv["count"]})
            else:
                refuses.append({"rule": "没有可验证的成功判据",
                                "why": "K4：" + "；".join(gv["missing"][:4]),
                                "verify_shape": '[{"step": "干什么", "verify": "怎么证明干成了（命令/断言/阈值）"}]'})
        except Exception as exc:                               # noqa: BLE001
            refuses.append({"rule": "判据查不动", "why": f"{type(exc).__name__}: {str(exc)[:80]} ⇒ 按没判据算"})
    gid = hashlib.sha256(f"{action}|{evidence}|{hypothesis}|{time.time()}".encode()).hexdigest()[:12]
    verdict = {"ok": not refuses, "op": "preflight", "gate_id": gid if not refuses else "",
               "action": action[:160], "hypothesis": hypothesis.strip()[:200],
               "checks": checks, "refuses": refuses,
               "note": ("过了闸：带着 gate_id 去动手，做完用 close 回填结果"
                        if not refuses else "**没过闸，不许动手**")}
    _log({"event": "preflight", "gate_id": verdict["gate_id"], "action": action[:160],
          "ok": verdict["ok"], "rules": [r["rule"] for r in refuses]})
    return verdict


def close(gate_id: str = "", result: str = "", saw: str = "", kind: str = "", action: str = "",
          diff: str = "", touched_files=None, **_kw) -> dict:
    """做完回填：**结果 + 看到了什么**（"看到"这一栏不许空 —— 又是一次"先看"）。
    成功回填把本次域转熟（铁律14：做过且看到结果 = 以后不再算陌生面）。

    K3 口径（编码行为纪律 · 2026-11-28 主人令「融合进大脑执行层」）：给了 `diff` 就按
    `coding_discipline.gate_surgical` 逐 hunk 归因 —— 越界文件 / 纯格式化 hunk 任一出现
    就算**这一轮没干完**（`ok=False`，且**不转熟**），因为改动指不回请求等于没按请求做。
    不给 `diff` 时行为与旧版完全一致（不猜仓库状态、不替调用方跑 git）。
    """
    if not gate_id or not result.strip():
        return {"ok": False, "op": "close", "fail_closed": True, "error": "gate_id 与 result 都要给"}
    if not saw.strip():
        return {"ok": False, "op": "close", "fail_closed": True,
                "error": "saw 空 ⇒ 做完没看结果。exit 0 不算完成，写你**亲眼看到的**"}
    k3 = None
    if (diff or "").strip():
        try:
            sys.path.insert(0, str(_ROOT))
            from gbt_allinone.coding_judges import gate_surgical
            k3 = gate_surgical(diff, touched_files)
        except Exception as exc:                               # noqa: BLE001
            k3 = {"ok": False, "principle": "K3_surgical_changes",
                  "why": f"判据查不动 {type(exc).__name__}: {str(exc)[:80]} ⇒ 按没归因算"}
        _log({"event": "close_surgical", "gate_id": gate_id, "ok": k3.get("ok"),
              "orphans": (k3.get("orphans") or [])[:6],
              "formatting_noise": len(k3.get("formatting_noise") or [])})
        if not k3.get("ok"):
            return {"ok": False, "op": "close", "gate_id": gate_id, "fail_closed": True,
                    "surgical": k3,
                    "error": "K3 没过：改动指不回本次请求 ⇒ 这一轮不算干完，也不转熟",
                    "fix": "把顺手的改动还原 / 或把该文件写进 touched_files 并说明它是请求的一部分"}
    _log({"event": "close", "gate_id": gate_id, "result": result[:300], "saw": saw[:300]})
    dom = _domain_of(action or gate_id, kind)
    _mark_familiar(dom)
    out = {"ok": True, "op": "close", "gate_id": gate_id, "familiar_now": dom[:24]}
    if k3 is not None:
        out["surgical"] = k3
    return out


# 测试夹具动作（不该让生产闸判红，也不该被 close 冒充完成）。
# 2026-11-28 主人选「2」：实测 72 条未回填里 15 条是铁律14负控探针、26 条是新鲜度探针、
# 22 条是改闸自身的开发动作 —— 全是测试/探针留下的，不是真实失误。
TEST_FIXTURE_RX = __import__("re").compile(
    r"铁律14负控|探针|读一个文件|有意用旧读数|按刚看过的旧文件动手|负控专用")


def status(limit: int = 8, full: bool = True, **_kw) -> dict:
    """台账读数。**全量口径**（full=True，默认）：不再只截最后 200 行，
    避免「窗口内 44 条」与「全量 72 条」两套数字混用。

    未回填按性质拆成两个桶（2026-11-28 主人选 2）：
      · `open_unclosed`     真实动作过了闸没 close —— **这个才判红**
      · `open_test_fixture` 测试夹具/探针/改闸自身留下的 —— 单独报数，不判红
    """
    rows = []
    if _LEDGER.is_file():
        lines = _LEDGER.read_text(encoding="utf-8", errors="replace").splitlines()
        for ln in (lines if full else lines[-200:]):
            try:
                rows.append(json.loads(ln))
            except json.JSONDecodeError:
                continue
    windows = [r for r in rows if r.get("event") == "preflight" and r.get("gate_id")]
    # 已了结 = close（真做完回填） ∪ close_dropped（确认为测试夹具/无法确认落地，如实标记不冒充）
    # 2026-11-28：原来只认 close，导致 drop 掉的条目永远算未回填，清账清不干净。
    closed = {r.get("gate_id") for r in rows
              if r.get("event") in ("close", "close_dropped") and r.get("gate_id")}
    refusals = [r for r in rows if r.get("event") == "preflight" and not r.get("ok")]
    by_rule = {}
    for r in refusals:
        for rule in (r.get("rules") or []):
            by_rule[rule] = by_rule.get(rule, 0) + 1

    real, fixture = {}, {}
    for r in windows:
        gid = r.get("gate_id")
        if gid in closed:
            continue
        act = str(r.get("action") or "")
        (fixture if TEST_FIXTURE_RX.search(act) else real)[gid] = act

    return {"ok": True, "op": "status",
            "rows_total": len(rows),
            "preflights": len(windows), "closed": len(closed),
            "open_unclosed": len(real),
            "open_test_fixture": len(fixture),
            "open_unclosed_actions": [v[:60] for v in list(real.values())[-5:]],
            "refused": len(refusals), "refused_by_rule": by_rule, "tail": rows[-limit:],
            "_口径": ("被拒次数是这个闸的价值（拒掉的都是无脑/盲猜）；open_unclosed=真实动作过了闸没 close"
                      "（**判红**）；open_test_fixture=测试夹具/探针留下的（**不判红**，单独报）；"
                      "rows 全量扫描，不再截窗口")}


UNCLOSED_MIN = 8          # 未回填条数下限（低于它按样本太小不判）
# 2026-11-28 二次收紧（主人选「3」）：0.30 在 44/147=29.93% 时判绿，差 0.07 个点就翻绿 ⇒
# 「过了闸不回填」几乎无约束力。降到 0.05：29.93% 必然报红，持续红到清账至 <=7 条。
UNCLOSED_RATIO = 0.05     # 未回填占 preflight 的比例阈值


def verify(**_kw) -> dict:
    problems = []
    st = status()
    if st["preflights"] and st["closed"] == 0:
        problems.append("过了闸却一次都没回填（close 没用起来 ⇒ 台账只剩前半轮）")
    # 2026-11-28 收紧（主人问「你能不能先看清楚再动手」）：原来只在 closed==0 时红，
    # 于是 45 条过了闸不回填照样 ok=True —— 闸空转了还报绿。现在按比例+绝对数双阈值判，
    # 并把没回填的 gate_id 摆出来（可追到具体动作），不再只给一个数字。
    opens = st.get("open_unclosed") or 0
    tot = st.get("preflights") or 0
    if tot and opens >= UNCLOSED_MIN and (opens / tot) > UNCLOSED_RATIO:
        # 样本直接取 status 已分好的「真实未回填」动作（夹具不算，避免拿探针充数）
        sample = st.get("open_unclosed_actions") or []
        problems.append(
            "过了闸没回填 %d/%d 条（%.0f%% > %.0f%%）⇒ close 没跟上；真实未回填动作样本：%s"
            "（测试夹具 %d 条另计，不判红）"
            % (opens, tot, 100.0 * opens / tot, UNCLOSED_RATIO * 100, sample or "-",
               st.get("open_test_fixture") or 0))
    return {"ok": not problems, "op": "verify", "problems": problems, "status": {
        k: v for k, v in st.items() if k not in ("tail", "_口径")},
        "rules": {"fresh_s": FRESH_S, "min_hypothesis": MIN_HYPOTHESIS,
                  "unclosed_min": UNCLOSED_MIN, "unclosed_ratio": UNCLOSED_RATIO},
        "_口径": ("闸本身不许空转：真实动作有 preflight 就该有 close，超阈值即红；"
                  "测试夹具/探针留下的未回填单独报 open_test_fixture，不判红也不冒充完成")}


def where(**_kw) -> dict:
    return {"ok": True, "op": "where", "kind": "action_gate", "tentacle": "action_gate",
            "entry": "run_task('action_gate', {...})",
            "ops": ["observe", "preflight", "close", "status", "verify", "where"],
            "三步": ["observe(paths) 先看 → preflight(action, evidence, hypothesis[, scope|kind][, verify_steps]) 动脑+有票+成功判据",
                     "动手 → close(gate_id, result, saw[, diff, touched_files]) 看到结果+改动归因"],
            "refuse_rules": ["无脑操作（没证据）", "证据不在盘上", "拿旧读数当现状", "盲猜（没写预期）",
                             "陌生面没取证（铁律14：不懂必须先抓资料+全网搜索+真实度分析）", "没票",
                             "没有可验证的成功判据（K4：verify_steps 给了就严检，弱判据按缺算）",
                             "改动指不回请求（K3：越界文件 / 纯格式化 hunk）"],
            "coding_discipline": {
                "why": "2026-11-28 主人令「直接把这个能力融合进万能插的大脑执行层」——"
                       "只吸收 Karpathy 四条里能机检的两条，另两条走 dialog_defaults 常驻注入",
                "K3_surgical_changes": "close(diff=真跑的 git diff, touched_files=本次声明改的文件) "
                                       "→ 越界文件/纯格式化 hunk 任一出现即 ok=False 且不转熟",
                "K4_goal_driven_execution": "preflight(verify_steps=[{step, verify}]) "
                                            "→ 每步必须有可跑 verify，弱判据（能跑/看起来对/make it work）按缺算",
                "prompt_only": ["K1_think_before_coding", "K2_simplicity_first"],
                "module": "gbt_allinone/coding_judges.py（判据层） + "
                          "gbt_allinone/coding_discipline.py（提示词层，原有不许削弱）",
            },
            "ledger": str(_LEDGER.relative_to(_ROOT)),
            "contract": [
                {"op": "observe", "params": "paths=逗号分隔", "returns": "bundle + 每条证据的 sha/龄"},
                {"op": "preflight", "params": "action + evidence + hypothesis + (scope|kind) + research（陌生面必带：{query, sources, analysis}）"
                                              " + verify_steps（写/改类动作必带：[{step, verify}]）",
                 "returns": "gate_id 或 refuses"},
                {"op": "close", "params": "gate_id + result + saw + diff（改过代码就带真 diff）+ touched_files",
                 "returns": "回填确认 + 域转熟 + surgical 归因结果"},
            ]}


def run_op(op: str = "status", **params) -> dict:
    op = (op or "status").lower()
    for name, fn in (("observe", observe), ("preflight", preflight), ("close", close),
                     ("status", status), ("verify", verify), ("where", where)):
        if op == name:
            return _oc_call(fn, params)
    return {"ok": False, "fail_closed": True,
            "error": f"未知 op:{op}（observe/preflight/close/status/verify/where）"}
