# gbt-capability: suite-scan  ⛔ 开发者：自由的风 · GBT小土豆V8 · 永久钢印
"""逐文件跑测试并落清单（2026-11-28：整体 discover 会卡死，改逐文件+超时）。

为什么要它：
  `unittest discover` 一次跑 240 个文件会**卡死在某个文件上**（实测超 80 分钟无结论，
  首次只要 35 分钟）。整体跑还拿不到"哪个文件卡住"。逐文件跑：
    · 每文件独立超时（默认 180s），卡住就记 timeout 继续下一个
    · 落 JSON（文件/rc/耗时/Ran N/失败项），可反复对比
    · 能按耗时排序，找出慢文件

用法：
  python tools/codex-scripts/suite-scan.py                 # 全部
  python tools/codex-scripts/suite-scan.py --top 20        # 只看最慢/最多的 20 个红
  python tools/codex-scripts/suite-scan.py --only test_claim_gate.py
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
_TESTS = _ROOT / "gbt_allinone" / "tests"
_PY = sys.executable
_OUT = _ROOT / "state" / "suite_scan.json"


def scan_one(path: Path, timeout: int, store: str) -> dict:
    """跑一个测试文件。

    🔴 2026-11-28 根因修复：仓里测试两种风格共存——
      unittest（class XxxTest）与 **pytest 函数式**（`import pytest` + `def test_x(fixture)`）。
    `unittest` 对函数式文件只会 `NO TESTS RAN (rc=5)`（没装 pytest 时是 ImportError），
    以前一律记成红 ⇒ 那 10 个文件**永久假红**。
    ⇒ 顺序：先 unittest；rc==5（no tests ran）或 import 失败时**改用 pytest 重跑**。
    """
    env = dict(os.environ)
    env["GBT_STORE_DIR"] = store
    t0 = time.time()

    def _u():
        return subprocess.run([_PY, "-m", "unittest", "gbt_allinone.tests.%s" % path.stem],
                              cwd=str(_ROOT), capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=timeout,
                              env=env, stdin=subprocess.DEVNULL)

    def _p():
        return subprocess.run([_PY, "-m", "pytest", str(path), "-q", "--no-header",
                               "-p", "no:cacheprovider"],
                              cwd=str(_ROOT), capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=timeout,
                              env=env, stdin=subprocess.DEVNULL)

    try:
        runner = "unittest"
        r = _u()
        out = (r.stdout or "") + (r.stderr or "")
        rc = r.returncode
        runner = "unittest"
        # unittest 认不出（rc=5 无测试）或导入失败 ⇒ 换 pytest
        if rc == 5 or "NO TESTS RAN" in out or "Failed to import test module" in out:
            if "No module named pytest" not in out:
                r = _p()
                out = (r.stdout or "") + (r.stderr or "")
                rc = r.returncode
                runner = "pytest"
    except subprocess.TimeoutExpired:
        return {"file": path.name, "rc": -9, "timeout": True, "runner": runner,
                "seconds": round(time.time() - t0, 1), "ran": None,
                "fails": [], "why": "超时 %ss（可能卡在交互/网络）" % timeout}
    except Exception as e:                                         # noqa: BLE001
        return {"file": path.name, "rc": -1, "timeout": False, "runner": "?",
                "seconds": round(time.time() - t0, 1), "ran": None,
                "fails": [], "why": "%s: %s" % (type(e).__name__, str(e)[:120])}

    m = re.search(r"Ran (\d+) tests?", out)
    ran = int(m.group(1)) if m else None
    skipped_n = 0
    if ran is None:                                # pytest 口径
        mp = re.search(r"(\d+) passed", out)
        ran = int(mp.group(1)) if mp else None
        ms = re.search(r"(\d+) skipped", out)
        skipped_n = int(ms.group(1)) if ms else 0
        if ran is None and skipped_n:              # 全是 skip（缺依赖）⇒ 未验不红
            ran = 0
    fails = re.findall(r"^(?:FAIL|ERROR):\s+(\S+)", out, flags=re.M)
    if not fails:                                  # pytest 口径：FAILED test_x.py::test_y
        fails = re.findall(r"^FAILED\s+(\S+)", out, flags=re.M)
    details = re.findall(r"^(?:FAIL|ERROR):\s+(\S+).*?\n-+\n(.*?)(?:\n\n|\Z)",
                         out, flags=re.M | re.S)
    first_lines = {}
    for name, body in details:
        ln = [x.strip() for x in body.splitlines() if x.strip() and not x.startswith("Traceback")]
        attr = [x for x in body.splitlines() if "Error" in x or "assert" in x.lower()]
        first_lines[name] = (attr[0][:160] if attr else (ln[0][:160] if ln else ""))
    if not first_lines and fails:                  # pytest：把 E 行摘要捞出来
        for line in out.splitlines():
            if line.startswith("E ") and len(first_lines) < len(fails):
                first_lines["pytest_%d" % len(first_lines)] = line[2:162]
    # pytest 的 rc=5 且确实一条都没跑 ⇒ 如实标未验（不是通过）
    if rc == 5 or (ran == 0 and runner == "pytest" and "no tests ran" in out.lower()):
        return {"file": path.name, "rc": rc, "timeout": False, "runner": runner,
                "seconds": round(time.time() - t0, 1), "ran": 0,
                "ok": False, "fails": [], "fails_n": 0, "first_lines": {},
                "why": "两种 runner 都跑不出用例（如实标未验）"}
    return {"file": path.name, "rc": rc, "timeout": False, "runner": runner,
            "seconds": round(time.time() - t0, 1),
            "ran": ran, "ok": rc == 0, "skipped_n": skipped_n,
            "fails": fails[:30], "fails_n": len(fails),
            "first_lines": first_lines,
            "why": ("全 %d 条 skip（缺依赖，未验不红）" % skipped_n if skipped_n and not fails
                    else ("" if rc == 0 else "%d 条红" % len(fails)))}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--timeout", type=int, default=180)
    ap.add_argument("--only", default="")
    ap.add_argument("--top", type=int, default=0)
    ap.add_argument("--out", default=str(_OUT))
    a = ap.parse_args(argv)
    files = sorted(_TESTS.glob("test_*.py"))
    if a.only:
        files = [f for f in files if a.only in f.name]
    if not files:
        print("没找到测试文件")
        return 1
    store = tempfile.mkdtemp(prefix="suitescan_")
    rows = []
    t_all = time.time()
    for i, f in enumerate(files, 1):
        r = scan_one(f, a.timeout, store)
        rows.append(r)
        mark = "✅" if r.get("ok") else ("⏱" if r.get("timeout") else "🔴")
        print("%3d/%d %s %-52s %6.1fs %s"
              % (i, len(files), mark, f.name, r["seconds"],
                 ("%d 红" % r.get("fails_n", 0)) if not r.get("ok") else ""), flush=True)
    red = [r for r in rows if not r.get("ok")]
    timeouts = [r for r in rows if r.get("timeout")]
    total_ran = sum(r.get("ran") or 0 for r in rows)
    total_fails = sum(r.get("fails_n") or 0 for r in rows)
    summary = {"at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
               "files": len(rows), "seconds": round(time.time() - t_all, 1),
               "red_files": len(red), "timeouts": len(timeouts),
               "total_tests": total_ran, "total_fails": total_fails,
               "rows": rows}
    try:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps(summary, ensure_ascii=False, indent=1),
                               encoding="utf-8")
    except Exception as e:                                         # noqa: BLE001
        print("落盘失败: %s" % e)
    print("\n=== 汇总 ===")
    print("  文件 %d · 判据 %d · 红文件 %d · 红判据 %d · 超时 %d · 墙钟 %.0fs"
          % (len(rows), total_ran, len(red), total_fails, len(timeouts),
             time.time() - t_all))
    if timeouts:
        print("  ⏱ 卡死文件（超时）: %s" % "、".join(r["file"] for r in timeouts))
    if red and not a.top:
        print("  🔴 红文件:")
        for r in sorted(red, key=lambda x: -(x.get("fails_n") or 0))[:30]:
            print("     %-50s %d 红  %s"
                  % (r["file"], r.get("fails_n") or 0,
                     "；".join(list((r.get("first_lines") or {}).values())[:1])[:80]))
    print("  清单: %s" % a.out)
    return 0 if not red else 1


if __name__ == "__main__":
    sys.exit(main())
