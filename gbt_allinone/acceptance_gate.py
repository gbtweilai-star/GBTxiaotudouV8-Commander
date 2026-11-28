# gbt-capability: acceptance_gate  ⛔ 开发者：自由的风 · GBT小土豆V8 · 永久钢印
"""验收闭环闸（2026-11-28 主人令：以后验收必须连带跑通闭环以及各项能力测试全部通过，
才算真正验收）。

以前的"验收"太松：跑一条判据绿了就说"验收通过"。主人这句把标准抬死了：

  **验收通过 = ① 闭环真跑通 + ② 各项能力测试全部通过。缺一不可。**

所以本闸不产出"看起来绿"的结论，它只回答一个二值问题：
  `accepted: True/False` —— 只有**每一层都绿**才给 True；任何一层红就 False + 逐层 lift。

四层（全部必过，不许挑着跑）：
  · tests  全量能力测试：`unittest discover -s gbt_allinone/tests`（240 个文件全部）
  · loop   闭环真跑：万能插 verify + 感知邻域 status + 关键位 live 真调（不是只看 status）
  · legs   触手六腿齐：tentacle-trunk-check 断连 0
  · gate   声称对账：claim_gate verify（数字/sha/文件/生产台账）

为什么必须四层：单元测试绿 ≠ 闭环通（接线断了测试照样绿）；闭环通 ≠ 全量绿
（只跑一条也算"通"）；腿断连 ≠ 看不出来（要专器查）。四层是四个不同角度，缺一层就是盲区。

口径：本件只读（跑测试在隔离子进程、查台账读生产），不改任何东西。
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_PY = sys.executable
_TESTS = _ROOT / "gbt_allinone" / "tests"

# 闭环必须真调通的关键位（不是只看 status，要能真跑出 ok）
LOOP_UNITS = ("verification_seal", "claim_gate", "sensory_neighborhood",
              "voice_policy", "omni_security_scan", "penetrating_cross_scan")


def _run(argv: list, timeout: int = 3600, env: dict | None = None) -> dict:
    try:
        r = subprocess.run(argv, cwd=str(_ROOT), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout,
                           env=env or dict(os.environ))
        out = (r.stdout or "") + (r.stderr or "")
        return {"rc": r.returncode, "out": out, "tail": out.strip().splitlines()[-3:]}
    except subprocess.TimeoutExpired:
        return {"rc": -9, "out": "", "tail": ["超时 %ss" % timeout]}
    except Exception as e:                                        # noqa: BLE001
        return {"rc": -1, "out": "", "tail": ["%s: %s" % (type(e).__name__, e)]}


# ── 四层检查 ──────────────────────────────────────────────────────────
# 进程内缓存：同一进程只跑一次（腿/闭环/对账都是子进程级操作，重复跑纯浪费；
# 实测同一批测试各条都去起六腿检查 ⇒ 从 30 秒拖成 10 分钟）。
_CACHE: dict = {}


def _cached(key: str, fn):
    if key not in _CACHE:
        _CACHE[key] = fn()
    return _CACHE[key]


def layer_tests(pattern: str = "test_*.py", timeout: int = 3600) -> dict:
    """全量能力测试：**一个文件都不许挑**。

    🔴 2026-11-28 根因修复（重要）：仓里测试有**两种风格**——
      ① unittest（`class XxxTest(unittest.TestCase)`）
      ② pytest 函数式（`import pytest` + `def test_xxx(fixture)`）
    `unittest discover` **只认①**：pytest 风格的文件要么 ImportError（没装 pytest），
    要么 `NO TESTS RAN (rc=5)`。以前只跑 unittest ⇒ 那 10 个文件**永久假红**，
    验收永远不可能通过。

    ⇒ 正确做法：**两套都跑**，结果合并。
       unittest：`discover` 全量
       pytest  ：`-q` 全量（pytest 会跳过 unittest 风格的重复执行吗？不会——它也会跑，
                 所以两边都跑能覆盖全部；重复执行的代价可接受，漏跑不可接受）
    """
    if not _TESTS.is_dir():
        return {"ok": False, "why": "测试目录不在: %s" % _TESTS}
    n_files = len(list(_TESTS.glob(pattern)))
    if n_files == 0:
        return {"ok": False, "why": "没找到测试文件（pattern=%s）" % pattern}
    import re
    import tempfile
    env = dict(os.environ)
    env["GBT_STORE_DIR"] = tempfile.mkdtemp(prefix="accept_")

    # ① unittest 全量
    ru = _run([_PY, "-m", "unittest", "discover", "-s", "gbt_allinone/tests",
               "-t", ".", "-p", pattern], timeout=timeout, env=env)
    mu = re.search(r"Ran (\d+) tests?", ru["out"])
    ran_u = int(mu.group(1)) if mu else 0
    fails_u = re.findall(r"^(?:FAIL|ERROR):\s+(\S+)", ru["out"], flags=re.M)

    # ② pytest 全量（覆盖函数式风格；缺 pytest 就如实标，不算通过）
    rp = _run([_PY, "-m", "pytest", "gbt_allinone/tests", "-q", "--no-header",
               "-p", "no:cacheprovider"], timeout=timeout, env=env)
    mp = re.search(r"(\d+) passed", rp["out"])
    ran_p = int(mp.group(1)) if mp else 0
    mf = re.search(r"(\d+) failed", rp["out"])
    fails_p_n = int(mf.group(1)) if mf else 0
    pytest_missing = "No module named pytest" in rp["out"]

    total_ran = ran_u + ran_p
    all_fails = fails_u + (["pytest:%d failed" % fails_p_n] if fails_p_n else [])
    ok = (not fails_u) and fails_p_n == 0 and not pytest_missing and total_ran > 0
    return {"ok": ok, "files": n_files,
            "unittest": {"ran": ran_u, "rc": ru["rc"], "fails_n": len(fails_u)},
            "pytest": {"passed": ran_p, "failed": fails_p_n, "rc": rp["rc"],
                       "missing": pytest_missing},
            "ran": total_ran,
            "failed": all_fails[:20], "failed_n": len(all_fails),
            "tail": (ru["tail"] or []) + (rp["tail"] or []),
            "why": ("两套全绿：unittest %d 条 + pytest %d 条（文件 %d 个）"
                    % (ran_u, ran_p, n_files) if ok else
                    "unittest 红 %d / pytest 失败 %d%s"
                    % (len(fails_u), fails_p_n,
                       "（pytest 缺失！那些函数式测试本轮**未验**）" if pytest_missing else ""))}


def layer_loop() -> dict:
    """闭环真跑：关键位逐个 live 调，看本体 ok 而不是信封 ok。"""
    sys.path.insert(0, str(_ROOT))
    results = {}
    try:
        from gbt_allinone import api
    except Exception as e:                                        # noqa: BLE001
        return {"ok": False, "why": "api 导不进: %s" % e}
    for kind in LOOP_UNITS:
        def _unwrap(r):
            b = r.get("gbt_result") if isinstance(r, dict) else None
            b = b if isinstance(b, dict) else r
            res = b.get("result") if isinstance(b, dict) else None
            return res if isinstance(res, dict) else (b if isinstance(b, dict) else {})

        def _unknown_op(res) -> bool:
            txt = "%s %s %s" % (res.get("reason"), res.get("error"), res.get("why"))
            return "未知 op" in txt or "不认的 op" in txt

        try:
            # 先用 status（每位都有）——这才是个位「活着」的可靠信号
            r = api.run_task(kind, {"op": "status"})
            res = _unwrap(r)
            # 有位若 status 也未知，再试 verify；都没有就如实判断
            if _unknown_op(res):
                r = api.run_task(kind, {"op": "verify"})
                res = _unwrap(r)
            ok = bool((res or {}).get("ok")) and not _unknown_op(res)
            results[kind] = {"ok": ok, "readout": str(res)[:120]}
        except Exception as e:                                    # noqa: BLE001
            results[kind] = {"ok": False, "readout": "%s: %s" % (type(e).__name__, e)}
    # 万能插自检
    try:
        from gbt_allinone import universal_plug as U
        uv = U.run("verify")
        up_ok = bool((uv or {}).get("ok"))
        results["universal_plug"] = {"ok": up_ok, "readout": str(uv)[:120]}
    except Exception as e:                                        # noqa: BLE001
        results["universal_plug"] = {"ok": False, "readout": str(e)[:120]}
    bad = [k for k, v in results.items() if not v["ok"]]
    return {"ok": not bad, "units": len(results), "results": results,
            "failed": bad,
            "why": ("闭环 %d 个位全部真调通" % len(results) if not bad
                    else "闭环断在：%s" % "、".join(bad))}


def layer_legs() -> dict:
    """触手六腿：断连必须 0。

    ⚠️ **必须在生产 store 下跑**（不设 GBT_STORE_DIR）：六腿靠的是生产台账
    （cap-bindings / asset_bindings / page-bindings / 记忆页）。放到隔离区跑会因为
    台账为空而误报断连——那是测量错，不是腿真的断。检查本身只读，不污染。
    """
    p = _ROOT / "tools" / "codex-scripts" / "tentacle-trunk-check.py"
    if not p.is_file():
        return {"ok": False, "why": "六腿检查器不在盘"}
    env = dict(os.environ)
    env.pop("GBT_STORE_DIR", None)          # 读生产台账
    r = _run([_PY, str(p)], timeout=600, env=env)
    import re
    m = re.search(r"断连\s*(\d+)", r["out"])
    broken = int(m.group(1)) if m else None
    ok = r["rc"] == 0 and broken == 0
    return {"ok": ok, "rc": r["rc"], "broken": broken,
            "tail": r["tail"],
            "why": ("六腿全绿断连 0" if ok else "断连 %s 条" % broken)}


def layer_gate() -> dict:
    """声称对账：claim_gate 自检 + **生产台账**非空。

    ⚠️ 与 legs 同理：这里要判的是"生产台账有没有落地"，属**全局事实**，
    不是"当前进程在不在隔离区"。所以显式读生产 store（临时 pop 掉 env 再查，查完还原），
    否则在隔离区里跑验收会把自己判成"没落地"——那是测量错。
    """
    sys.path.insert(0, str(_ROOT))
    old = os.environ.pop("GBT_STORE_DIR", None)
    try:
        from gbt_allinone import claim_gate as CG
        v = CG.verify()
        lc = CG.ledger_count()
        ok = bool(v.get("ok")) and lc["count"] > 0 and not lc["isolated"]
        return {"ok": ok, "verify": v.get("ok"), "ledger": lc["count"],
                "isolated": lc["isolated"],
                "why": ("对账闸绿 + 生产台账 %d 条" % lc["count"] if ok
                        else "对账闸 %s / 台账 %d 条 / 隔离区 %s"
                             % (v.get("ok"), lc["count"], lc["isolated"]))}
    except Exception as e:                                        # noqa: BLE001
        return {"ok": False, "why": "%s: %s" % (type(e).__name__, e)}
    finally:
        if old is not None:
            os.environ["GBT_STORE_DIR"] = old


# ── 总验收 ────────────────────────────────────────────────────────────
def full(pattern: str = "test_*.py", skip_tests: bool = False) -> dict:
    """**真正的验收**：四层全绿才 accepted=True。"""
    t0 = time.time()
    layers = {}
    layers["tests"] = ({"ok": False, "skipped": True,
                        "why": "调用方要求跳过全量测试 ⇒ **这种不算完整验收**"}
                       if skip_tests else _cached("full_tests_%s" % pattern,
                                                  lambda: layer_tests(pattern)))
    layers["loop"] = _cached("loop", layer_loop)
    layers["legs"] = _cached("legs", layer_legs)
    layers["gate"] = _cached("gate", layer_gate)
    bad = [k for k, v in layers.items() if not v.get("ok")]
    return {"ok": not bad, "accepted": not bad, "op": "full",
            "layers": layers, "failed_layers": bad,
            "seconds": round(time.time() - t0, 1),
            "verdict": ("**验收通过**：闭环通 + 全量测试全绿 + 六腿齐 + 对账绿"
                        if not bad else
                        "**不算验收通过**：%s 层没绿（%s）"
                        % ("、".join(bad), "；".join(str(layers[k].get("why"))[:80] for k in bad))),
            "口径": "验收=闭环真跑通 + 各项能力测试全部通过；缺一层就是盲区，不许挑着跑"}


def _run_key_tests() -> dict:
    """快验：直接点名关键判据模块（glob 大括号 Python 不支持，别用它）。"""
    mods = ["gbt_allinone.tests.test_verification_seal",
            "gbt_allinone.tests.test_claim_gate",
            "gbt_allinone.tests.test_sensory_neighborhood",
            "gbt_allinone.tests.test_voice_policy",
            "gbt_allinone.tests.test_voice_emotion",
            "gbt_allinone.tests.test_omni_security_scan",
            "gbt_allinone.tests.test_pentest_knowledge",
            "gbt_allinone.tests.test_brain_eye_hand_mouth",
            "gbt_allinone.tests.test_capability_manifest",
            "gbt_allinone.tests.test_capability_registry"]
    import tempfile
    env = dict(os.environ)
    env["GBT_STORE_DIR"] = tempfile.mkdtemp(prefix="acceptkey_")
    r = _run([_PY, "-m", "unittest"] + mods, timeout=900, env=env)
    import re
    m = re.search(r"Ran (\d+) tests?", r["out"])
    ran = int(m.group(1)) if m else None
    ok = r["rc"] == 0
    fails = re.findall(r"^(?:FAIL|ERROR):\s+(\S+)", r["out"], flags=re.M)
    return {"ok": ok, "rc": r["rc"], "modules": len(mods), "ran": ran,
            "failed": fails[:20], "failed_n": len(fails), "tail": r["tail"],
            "why": ("关键 %d 模块 / %s 条判据全绿" % (len(mods), ran) if ok
                    else "有 %d 条红：%s" % (len(fails), "、".join(fails[:6])))}


def quick() -> dict:
    """快验：只跑关键子集 + 闭环 + 腿 + 对账（**不是**完整验收，如实标明）。

    🔴 防递归：`claim_gate` 数本模块判据条数时会设 `GBT_CLAIM_GATE_COUNTING=1`。
    那时若照常跑 10 个模块会连锁爆炸（把一次对账拖十几分钟）。
    ⇒ 被数字时只跑闭环/腿/对账三层的轻检查，**不展开子测试**，并在读数里标明。
    """
    counting = bool(os.environ.get("GBT_CLAIM_GATE_COUNTING"))
    layers = {}
    if counting:
        layers["tests_key"] = {"ok": True, "skipped": True,
                              "why": "正被 claim_gate 数字（GBT_CLAIM_GATE_COUNTING=1）"
                                     "⇒ 不展开子测试，避免连锁"}
    else:
        layers["tests_key"] = _cached("key_tests", _run_key_tests)
    layers["loop"] = _cached("loop", layer_loop)
    layers["legs"] = _cached("legs", layer_legs)
    layers["gate"] = _cached("gate", layer_gate)
    bad = [k for k, v in layers.items() if not v.get("ok")]
    return {"ok": not bad, "accepted": False,     # 快验一律不叫"验收通过"
            "op": "quick", "layers": layers, "failed_layers": bad,
            "counting_mode": counting,
            "verdict": ("快验各层绿（**但仍不算完整验收**——没跑全量 240 个文件）"
                        if not bad else
                        "快验有层没绿：%s（**仍不算完整验收**）" % "、".join(bad)),
            "口径": "快验只证「关键位没坏」，不等于验收；真验收用 op=full"}


def verify() -> dict:
    """**轻量自检**：只看"闸的规则与结构"，**不跑测试、不起子进程**。

    🔴 2026-11-28 根因修复（我自己造成的超时）：
      原来 verify 里调 `full(skip_tests=True)` 和 `quick()` —— 那会真的去跑
      `_run_key_tests()`（10 个测试模块）与 legs（子进程 30s+）。
      实测 `verify()` **超过 600 秒**，于是 `caps_sweep`（--timeout 30）把它判成「超时」，
      连带 `test_delivery_gate` 报"真坏/超时一条都不许有"。
      ⇒ verify 的职责是「这条闸自己有没有被改坏」，不是「把验收跑一遍」。
        真跑属于 `full` / `quick`；**verify 必须轻**，否则它会被自己的探活杀掉。
    """
    checks = []

    def ck(n, c, got=None):
        checks.append({"name": n, "ok": bool(c), "got": got})

    import inspect
    src_tests = inspect.getsource(layer_tests)
    src_quick = inspect.getsource(quick)
    src_full = inspect.getsource(full)
    ck("测试目录在盘", _TESTS.is_dir())
    ck("测试文件够多（≥200）", len(list(_TESTS.glob("test_*.py"))) >= 200,
       len(list(_TESTS.glob("test_*.py"))))
    ck("闭环位清单非空", len(LOOP_UNITS) >= 5, len(LOOP_UNITS))
    # 证伪①：规则必须写死"跳全量测试 ⇒ 不算验收"（看 full() 源码，不真跑）
    ck("skip_tests 规则在（源码级）",
       "skip_tests" in src_full and '"ok": False' in src_full,
       "full() 里对 skip_tests 的分支")
    # 证伪②：quick 必须永远 accepted=False（源码级）
    ck("quick 永不叫验收（源码级）", '"accepted": False' in src_quick)
    # 证伪③：双 runner 必须在（否则全量验收必假红）
    ck("双 runner 在（unittest+pytest）",
       "pytest" in src_tests and "unittest" in src_tests)
    # 结构：四层声明齐
    ck("四层声明", all(k in src_tests or k in src_quick or k in inspect.getsource(full)
                       for k in ("tests", "loop", "legs", "gate")))
    # 轻量读数：不启动子进程
    ck("测试文件计数可现读", len(list(_TESTS.glob("test_*.py"))) > 0)
    return {"ok": all(c["ok"] for c in checks), "checks": len(checks),
            "failed": [c for c in checks if not c["ok"]],
            "口径": "verify 只查闸的规则与结构，不跑测试（真跑用 full/quick）"}


def status() -> dict:
    """口径说明（轻量，不起子进程）——给 live 探活用。"""
    return {"ok": True, "op": "status",
            "layers": ["tests", "loop", "legs", "gate"],
            "ops": ["status", "verify", "full", "quick", "tests", "loop", "legs", "gate"],
            "accepted_rule": "四层全绿才 accepted=True；skip_tests 必 False；quick 永不叫验收",
            "test_files": len(list(_TESTS.glob("test_*.py"))) if _TESTS.is_dir() else None,
            "口径": "验收=闭环真跑通 + 各项能力测试全部通过；缺一层就是盲区"}


def run(op: str = "verify", **kw) -> dict:
    op = str(op or "verify").strip().lower()
    table = {
        "status": status,
        "verify": verify,
        "full": lambda: full(kw.get("pattern") or "test_*.py",
                             skip_tests=bool(kw.get("skip_tests"))),
        "quick": quick,
        "tests": lambda: layer_tests(kw.get("pattern") or "test_*.py"),
        "loop": layer_loop,
        "legs": layer_legs,
        "gate": layer_gate,
    }
    f = table.get(op)
    if not f:
        return {"ok": False, "reason": "未知 op: %s（支持 %s）" % (op, "/".join(table))}
    return f()


if __name__ == "__main__":
    import json as _j
    print(_j.dumps(run("quick"), ensure_ascii=False, indent=2))
