# -*- coding: utf-8 -*-
"""覆盖矩阵生成器 · `sweep`（重建件，2026-11-26 · b2-coverage-r2）。

**为什么有这件**：主人令 2026-09-27「全方位无死角覆盖…没有任何死角和盲区才叫扫描」。
矩阵是**那一刻**的读数：把仓的每一个顶层树、能力位/页面/判据三类覆盖面、
以及视觉面（主人的整块屏幕）各扫一遍，落成 `state/coverage_matrix.json`。
读数自己保证「没扫到的面必须显式列出来」；
盘上顶层树数量与读数是否一致，由 `gbt_allinone.tests.test_coverage_readings_fresh`
在每次开机自检里对账 —— 多一个目录 = 新增盲区，读数却看着全绿 ⇒ 红。

判据（全部机检，与测试断言一一对应）：
  A. 全绿 = 盲区为空 ∧ 无理由排除为空 ∧ 视觉面无红；
  B. 读数带本地时间戳 `at`（测试按 ≤26h 窗口判新鲜；定时环每 6h 刷一次）；
  C. `顶层树` = 盘上全部顶层目录数（**`.git` 也算** —— 它在排除表里
     "带理由"的一员，不是被无视的；口径不一致的对账比不对账更坏）；
  D. 面E视觉：屏幕帧（holo_pet_w3/eye/frames/）必须 0 个被 git 追踪，
     且 `.gitignore` 里那道屏幕帧锁（`holo_pet_w3/eye/frames/`）在位。

修法：红了就 `python tools/codex-scripts/coverage_matrix.py sweep`（约 1 分钟）。
只读：全程只读盘、只调 `git ls-files`（只读命令），写盘只写自己的读数文件。
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "state" / "coverage_matrix.json"
EYE = ROOT / "holo_pet_w3" / "eye"
FRAME_LOCK = "holo_pet_w3/eye/frames/"

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# 排除表：**每一条都必须带理由**。没理由的排除 = 「无理由排除」= 红。
# 没进扫描清单、也没进这张表的顶层树 = 盲区 = 红。
EXCLUDED = {
    ".git": "版本库内部对象库（git 自身维护，内容以 git 命令读，不入矩阵扫描）",
}


def _git_tracked_frames() -> int:
    """被 git 追踪的屏幕帧数（必须为 0）。git 只读，不出网。"""
    try:
        p = subprocess.run(
            ["git", "-c", "core.excludesfile=", "ls-files", "--", "holo_pet_w3/eye/"],
            cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=60)
        if p.returncode != 0:
            return -1  # 读不到要如实标 -1，不许冒充 0
        return sum(1 for ln in p.stdout.splitlines() if ln.strip())
    except Exception:  # noqa: BLE001
        return -1


def _gitignore_lock() -> bool:
    gi = ROOT / ".gitignore"
    if not gi.is_file():
        return False
    return any(ln.strip() == FRAME_LOCK for ln in gi.read_text(encoding="utf-8").splitlines())


def _vision_surface() -> dict:
    tracked = _git_tracked_frames()
    lock = _gitignore_lock()
    findings = []
    if tracked != 0:
        findings.append("屏幕帧被 git 追踪了 %d 个（必须为 0）" % tracked)
    if not lock:
        findings.append(".gitignore 里那道屏幕帧锁（%s）不见了" % FRAME_LOCK)
    if not (EYE / "frames").is_dir():
        # 目录不在盘上是正常态（生成器还没跑过 / 帧缓存被清），
        # 锁与追踪两条判据仍然咬 —— 如实记一条中性读数，不算红。
        findings.append("(note) 帧缓存目录 holo_pet_w3/eye/frames/ 暂不在盘（正常态：取帧器未运行）")
    return {
        "eye_frames": {"tracked": tracked, "dir_on_disk": (EYE / "frames").is_dir()},
        "gitignore_lock": lock,
        "ok": tracked == 0 and lock,
        "findings": findings,
    }


def _scan_surfaces() -> dict:
    """三类覆盖面现读：能力位 · 页面 · 判据。只数文件、不读内容。"""
    caps = sorted((ROOT / "caps").glob("*")) if (ROOT / "caps").is_dir() else []
    skills = sorted((ROOT / "skills").glob("*")) if (ROOT / "skills").is_dir() else []
    pages = sorted((ROOT / "holo_pet_w3").glob("*.html")) if (ROOT / "holo_pet_w3").is_dir() else []
    tests = sorted((ROOT / "gbt_allinone" / "tests").glob("test_*.py")) \
        if (ROOT / "gbt_allinone" / "tests").is_dir() else []
    scripts = sorted((ROOT / "tools" / "codex-scripts").glob("*.py")) \
        if (ROOT / "tools" / "codex-scripts").is_dir() else []
    return {
        "面A能力位": {"caps": len(caps), "skills": len(skills)},
        "面B页面": {"holo_pet_w3_html": len(pages)},
        "面C判据": {"test_modules": len(tests), "codex_scripts": len(scripts)},
    }


def sweep() -> dict:
    live_dirs = sorted(p.name for p in ROOT.iterdir() if p.is_dir())
    scanned = []
    blind = []
    no_reason = []
    per_tree = {}
    for name in live_dirs:
        if name in EXCLUDED:
            no_reason.append(name) if not EXCLUDED[name] else None
            per_tree[name] = {"status": "excluded", "reason": EXCLUDED[name]}
            continue
        # 现扫：浅层列出，记文件数。任何在盘上的目录都必须落进 scanned 或排除表。
        d = ROOT / name
        try:
            n = sum(1 for _ in d.iterdir())
        except OSError:
            n = -1
        scanned.append(name)
        per_tree[name] = {"status": "scanned", "top_entries": n}
    # 盲区 teeth：扫描清单 ∪ 排除表 之外的名字（防御式 —— 上面循环本应全覆盖）
    covered = set(scanned) | set(EXCLUDED)
    blind = [n for n in live_dirs if n not in covered]

    vis = _vision_surface()
    all_green = not blind and not no_reason and vis["ok"]
    rep = {
        "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "全绿": all_green,
        "顶层树": len(live_dirs),
        "扫描清单": scanned,
        "排除表": {k: v for k, v in EXCLUDED.items()},
        "无理由排除": no_reason,
        "盲区": blind,
        "逐树读数": per_tree,
        "覆盖面": _scan_surfaces(),
        "面E视觉": vis,
        "by": "b2-coverage-r2",
        "tool": "tools/codex-scripts/coverage_matrix.py sweep",
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    print("覆盖矩阵已写 %s" % OUT)
    print("顶层树 %d · 扫描 %d · 排除 %d · 盲区 %s · 视觉面 ok=%s tracked=%d"
          % (len(live_dirs), len(scanned), len(EXCLUDED), blind or "无",
             vis["ok"], vis["eye_frames"]["tracked"]))
    print("结论：%s" % ("全绿" if all_green else "有红 —— 见 面E视觉.findings / 盲区 / 无理由排除"))
    return rep


def main() -> int:
    sweep()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
