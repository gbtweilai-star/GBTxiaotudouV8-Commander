# -*- coding: utf-8 -*-
"""全能力「真调用」扫（caps_sweep）—— 每一项能力都过门调一次，逐项记读数。

主人令（2026-10-09）：「她的每一项能力你都要调用跑通闭环才算完成」。

口径：
  · **真调用**：每个能力位都走 gbt_allinone.run_task（唯一门），不是静态审计、不是看图鉴；
  · **逐项**：一位一条读数，**不报合计**（本仓旧训：报一个总数不算读数）；
  · **隔离**：每个能力位跑在**独立子进程**里，带超时 —— 一个挂死/崩溃不许拖垮整轮；
  · **诚实分类**（六类，一位只归一档）：
      通        status=ok 且本体没明说失败
      如实拒    denied=true（缺票）—— 门在正常工作，不是坏
      要参数    本体 user_error / 缺必填参数
      缺依赖    needs_dependency / unavailable
      超时      到点没回
      真坏      抛异常 / traceback / 退出码异常
用法：
  py -3.14 -X utf8 tools/codex-scripts/caps_sweep.py            # 全扫（默认每位 45s）
  py -3.14 -X utf8 tools/codex-scripts/caps_sweep.py --timeout 30 --skip sec_scan,media_run
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / ".scratch" / "_caps_sweep.jsonl"

CHILD = r'''
import json, sys
sys.path.insert(0, r"%s")
from gbt_allinone import run_task
kind = sys.argv[1]
payload = json.loads(sys.argv[2])

# 🔴 2026-11-28 根因修复（又一类假红）：**不是每个位都有 `status` op**。
#   实测 `ocr` 只支持 read/boxes/lanes ⇒ 固定用 {"op":"status"} 探会拿到
#   `{ok:false, status:"unknown_op"}`，而且 reason/error 为空（原因在 `known` 列表里），
#   于是 classify 把它判成「真坏」。book_skill / forge_mastery / music_auto /
#   offense_ops / pro_director 全是这样被误判的。
#   ⇒ 自适应：status 不认就**从 known 里挑一个只读 op** 重试。
#   只读白名单写死，**绝不**挑到写/执行类 op（探测不许有副作用）。
_READONLY = {"status", "read", "list", "get", "info", "schema", "verify", "report",
             "where", "peek", "inspect", "describe", "show", "catalog", "ports",
             "caps", "health", "config", "dump", "stats", "summary", "manifest"}

def _probe(pl):
    env = run_task(kind, pl)
    b = env.get("gbt_result", env)
    res = b.get("result") if isinstance(b, dict) else None
    if isinstance(res, dict) and isinstance(res.get("result"), dict):
        inner = res["result"]
        merged = dict(res)
        for k in ("ok", "status", "message", "error_class"):
            merged.setdefault(k, inner.get(k))
        if inner.get("ok") is not None:
            merged["ok"] = inner.get("ok")
        res = merged
    return env, b, res

env = run_task(kind, payload)
b = env.get("gbt_result", env)
res = b.get("result") if isinstance(b, dict) else None
# 自适应重试：只在「不认识这个 op」时发生
_retried = None
if isinstance(res, dict) and str(res.get("status") or "") == "unknown_op":
    _known = [x for x in (res.get("known") or []) if isinstance(x, str)]
    _cand = next((x for x in _known if x.lower() in _READONLY), None)
    if _cand:
        env, b, res = _probe({"op": _cand})
        _retried = _cand

out = {"kind": kind, "env_status": b.get("status") if isinstance(b, dict) else None,
       "denied": bool(b.get("denied")) if isinstance(b, dict) else False,
       "missing_scopes": (b.get("missing_scopes") or []) if isinstance(b, dict) else [],
       "stamp": b.get("stamp") if isinstance(b, dict) else None,
       "auth_consumed": b.get("auth_consumed") if isinstance(b, dict) else None,
       "op_retried": _retried}
# 有些能力位把内层信封塞在 result 下面（实测 brain_execute）—— 得挖深一层才看得见真错类
if isinstance(res, dict) and isinstance(res.get("result"), dict):
    inner = res["result"]
    merged = dict(res)
    for k in ("ok", "status", "message", "error_class"):
        merged.setdefault(k, inner.get(k))
    if inner.get("ok") is not None:
        merged["ok"] = inner.get("ok")
    res = merged
if isinstance(res, dict):
    out["ok"] = res.get("ok")
    out["result_status"] = res.get("status")
    out["unavailable"] = res.get("unavailable")
    out["error"] = str(res.get("error") or res.get("why") or res.get("message") or "")[:220]
    out["error_class"] = res.get("error_class")
    out["keys"] = sorted(res)[:12]
    # 把「为什么 ok=false」的理由也抓下来 —— 否则报表层分不清「如实否」与「真坏」
    # 🔴 2026-11-28 真 bug 修复：这个列表**漏了 `reason` 本身**（最常见的字段名！）。
    #   实测 book_skill / forge_mastery / music_auto / ocr / offense_ops / pro_director
    #   全都只回 `{ok, reason, how}` ⇒ 理由抓不到 ⇒ classify 认为"无理由" ⇒ 判「真坏」。
    #   这六个位其实都在**如实说**（reason 里写着"未知 op: status（支持 read/boxes/lanes）"这类），
    #   属「要参数」，不是坏。
    for k in ("reason", "note", "reason_code", "verdict", "why", "message", "blockers",
              "error", "degraded_reason", "failed", "rules"):
        if res.get(k):
            out["reason"] = str(res.get(k))[:200]
            out["reason_field"] = k
            break
    # 🔴 2026-11-28 第二层修复：理由**不一定在顶层** —— 实测
    #   commander 在 `weights.reason`（盘上没有 .gguf）、
    #   local_llm 在 `health.reason`（本地 LLM 未运行 10061）、
    #   mirror_scan 在 `checks.<名>.detail`（0 文件）。
    #   顶层既无 reason 也无 error ⇒ 旧分类一律判「真坏」，三个都在如实说话却被当坏。
    #   ⇒ 顶层没理由时，**下潜一层**（dict 与 list 都走），把最深处的有理字段捞上来。
    if not out.get("reason") and isinstance(res, dict):
        def _dig(o, path="", depth=0):
            if depth > 3:
                return None
            if isinstance(o, dict):
                for kk in ("reason", "error", "why", "message", "detail", "note"):
                    v = o.get(kk)
                    if isinstance(v, str) and v.strip() and v.strip() not in ("无", "-", "ok"):
                        return path + v.strip()
                for kk, vv in o.items():
                    if isinstance(vv, (dict, list)):
                        r = _dig(vv, path + str(kk) + ".", depth + 1)
                        if r:
                            return r
                # 检查类结构：{check: {ok:false, detail:"..."}}
                for kk, vv in o.items():
                    if isinstance(vv, dict) and vv.get("ok") is False:
                        r = _dig(vv, path + str(kk) + ".", depth + 1)
                        if r:
                            return "检查未过 " + path + r
            elif isinstance(o, list):
                for vv in o[:5]:
                    r = _dig(vv, path, depth + 1)
                    if r:
                        return r
            return None
        deep = _dig(res)
        if deep:
            out["reason"] = deep[:200]
            out["reason_field"] = "nested"
    # unknown_op 时把 known 带出来（若它在 reason 文本里，也算有理由）
    if (str(res.get("status") or "") == "unknown_op"
            or "未知 op" in str(out.get("reason") or "")
            or "unknown_op" in str(out.get("reason") or "")):
        out["known_ops"] = [x for x in (res.get("known") or []) if isinstance(x, str)][:12]
    # 🔴 2026-11-28 第三层：**状态布尔也是理由**。
    #   实测 lobehub 顶层没有 reason/error，但摆着 `installed:false` + `exe_source:"未找到"`
    #   —— 那已经说得很清楚了（能力位在、后端没装）。这不是"坏"，是**缺依赖**。
    #   这里把这类布尔事实记成理由，供 classify 归「缺依赖」。
    if not out.get("reason") and isinstance(res, dict):
        for bk in ("installed", "running", "up", "available", "ready", "present"):
            if res.get(bk) is False:
                hint = ""
                for hk in ("exe_source", "exe", "base", "endpoint", "note", "reason", "detail"):
                    if isinstance(res.get(hk), str) and res.get(hk):
                        hint = res.get(hk)
                        break
                out["reason"] = ("状态布尔 " + bk + "=false") + ((" ｜ " + hint) if hint else "")
                out["reason_field"] = "state_bool"
                out["state_bool"] = bk
                break
else:
    out["ok"] = None
    out["raw_type"] = type(res).__name__
    out["raw"] = str(res)[:160]
print("@@SWEEP@@" + json.dumps(out, ensure_ascii=False))
''' % str(ROOT)


def classify(o: dict, timed_out: bool = False) -> str:
    if timed_out:
        return "超时"
    if o.get("denied"):
        return "如实拒"
 # 先认本体自己报的错类（error_class），**不要拿 env_status==error 当崩**：
    #    实测 browser 无参就是 `status:error + message:'缺少 url' + error_class:'user_error'` —— 那叫「要参数」。
    ec = str(o.get("error_class") or "")
    rs = str(o.get("result_status") or "")
    es = str(o.get("env_status") or "")
    if "Traceback" in str(o.get("error", "")):
        return "真坏"
    # 🔴 2026-11-28 修：`unknown_op` 是「**这个位没有 status op**」，不是它坏了。
    #   实测 ocr 只支持 read/boxes/lanes；book_skill/forge_mastery/music_auto/
    #   offense_ops/pro_director 同类。它们原来被判「真坏」纯属**探针选错 op**。
    #   归「要参数」（要的是**对的 op**），并在账里留 known_ops 供人看。
    if str(o.get("result_status") or "") == "unknown_op" or "unknown_op" in str(o.get("reason", "")):
        return "要参数"
    # 状态布尔（installed/running/up/available/ready/present = false）⇒ 能力在、后端不在
    #   ⇒ 「缺依赖」，不是「真坏」（实测 lobehub 未装、local_llm 没起都是这一类）。
    if o.get("state_bool"):
        return "缺依赖"
    if ec == "user_error" or rs == "user_error" or es == "user_error":
        return "要参数"
    if ec in ("needs_dependency", "unavailable") or o.get("unavailable") or rs == "needs_dependency":
        return "缺依赖"
    if o.get("ok") is False and not ec:
 # 实测：mcp_tools / prompt_bridge / train_recipe 无参都返回 ok=false，但**每条都带着理由**
        #    （note / reason_code / verdict+blockers）—— 那叫「如实否」，不是崩。
        #    只有**连理由都没有**的 ok=false 才配叫真坏（本仓旧训：不许只灰不解释）。
        if o.get("reason") or o.get("error"):
            return "如实否"
        return "真坏"
    if es == "ok" and o.get("ok") is not False:
        return "通"
    if es == "error" and o.get("error"):
        return "要参数"
    return "真坏"


def main() -> int:
    ap = argparse.ArgumentParser(description="全能力真调用扫")
    ap.add_argument("--timeout", type=float, default=45.0)
    ap.add_argument("--only", default="")
    ap.add_argument("--skip", default="")
    ap.add_argument("--out", default=str(OUT))
    # 第二阶段用：按位喂最小真实 payload（JSON 文件 {kind: {...}}）——好让「要参数」的位也能跑通闭环。
 # 只用**真能表达业务**的最小值；编不出来的位如实留在「要参数」，**不许为凑绿编假输入**。
    ap.add_argument("--payloads", default="")
    a = ap.parse_args()

    sys.path.insert(0, str(ROOT))        # 本件在 tools/ 下，得先把仓根挂上才 import 得到
    from gbt_allinone import caps_registry as CR
    kinds = sorted(CR.BENIGN_CAPS)
    if a.only:
        want = {x.strip() for x in a.only.split(",") if x.strip()}
        kinds = [k for k in kinds if k in want]
    skip = {x.strip() for x in a.skip.split(",") if x.strip()}
    kinds = [k for k in kinds if k not in skip]

    pays = {}
    if a.payloads:
        pays = json.loads(Path(a.payloads).read_text(encoding="utf-8"))
    outp = Path(a.out)
    outp.parent.mkdir(parents=True, exist_ok=True)
    tally, rows = {}, []
    with outp.open("w", encoding="utf-8") as f:
        for i, kind in enumerate(kinds, 1):
            t0 = time.time()
            to = False
            try:
 # 2026-10-10 根因修复（全量扫报 5 个「真坏」**全是假的**）：
                #    子进程用 `sys.executable -c` 起、**不带 -X utf8** ⇒ 它在 GBK 控制台上打
                #    中文与「⇒」(U+21D2) 直接 UnicodeEncodeError 崩掉 ⇒ 被上层判成"真坏"。
                #    实测原文：UnicodeEncodeError: 'gbk' codec can't encode character '\u21d2'。
                #    这是本会话**第三次**撞同一个根因（checkup 一次、这里一次）——
                #    凡"派子进程"的地方都必须带 utf8 总开关。
                cp = subprocess.run([sys.executable, "-X", "utf8", "-c", CHILD, kind,
                                     json.dumps(pays.get(kind), ensure_ascii=False) if kind in pays else "{}"],
                                    capture_output=True, timeout=a.timeout)
                txt = (cp.stdout or b"").decode("utf-8", "replace")
                line = next((x for x in txt.splitlines() if x.startswith("@@SWEEP@@")), "")
                if line:
                    o = json.loads(line[len("@@SWEEP@@"):])
                else:
                    o = {"kind": kind, "env_status": "failed",
                         "error": ((cp.stderr or b"").decode("utf-8", "replace")[-220:])}
            except subprocess.TimeoutExpired:
                o, to = {"kind": kind, "env_status": "timeout", "error": "到点没回"}, True
            o["ms"] = int((time.time() - t0) * 1000)
            o["verdict"] = classify(o, to)
            tally[o["verdict"]] = tally.get(o["verdict"], 0) + 1
            rows.append(o)
            f.write(json.dumps(o, ensure_ascii=False) + "\n")
            f.flush()
            first = (o.get("error") or o.get("raw") or "")[:70].replace("\n", " ")
            print("%3d/%-3d %-22s %-6s %6dms %s" % (i, len(kinds), kind, o["verdict"], o["ms"], first),
                  flush=True)

    print("\n========== 分类账（逐项已落 %s）==========" % outp)
    for k in ("通", "如实否", "如实拒", "要参数", "缺依赖", "超时", "真坏"):
        if tally.get(k):
            print("  %-6s %d" % (k, tally[k]))
    for k in ("超时", "真坏"):
        bad = [r["kind"] for r in rows if r["verdict"] == k]
        if bad:
            print("\n  %s 明细：%s" % (k, "、".join(bad)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
