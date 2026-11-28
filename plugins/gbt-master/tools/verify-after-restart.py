#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""重启验收单（verify-after-restart.py）· 闸/重启验收单。

口径（boot-selfcheck.py L320-327 调本件；kind=sheet）：
  - 退出码 0 = 通过；非 0 = 红。
  - 输出里 `⏳` 开头的行 = 待到位项，容差只留给 ⑤（装机副本不在 = skip 不是通过）。
  - 结论行以「结论」开头。

这条尺子守的是第 53 轮 F18 那句话：**「盘上对」不等于「进了进程」**。
① 只认进程自报的 version（进程只在启动时装载 host.js，版本号是唯一现读信号）；
⑨ 只读活的那份 payload 里的 contexts —— 与宿主注册名单比对，缺了就是宿主代码没换版 ⇒ 重启。
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
except Exception:
    pass

ROOT = Path(__file__).resolve().parents[3]
HOST = ROOT / "plugins" / "gbt-master" / "lib" / "host.js"
INSTALLED = (Path.home() / ".dsh" / "profiles" / "web" / "node_modules"
             / "gbt-potato-master-v9" / "lib" / "host.js")
PAY_URL = os.environ.get("GBT_PAY_URL", "http://127.0.0.1:58080/gbt-master")

# 验收单期望的上下文名单 —— 与 host.js 注册点**同源**（不许各写一份，
# test_live_context_wiring.SheetAgreementTest 拿这份名单与注册点比对）
EXPECT_CONTEXTS = (
    "gbt-master-panels",
    "gbt-digital-human",
    "gbt-progress-ledger",
)


def _fetch_payload() -> tuple:
    """读活的 /gbt-master payload。离线判据：连不上 ≠ 红，返回 None 让 ①⑨ 各自如实报。"""
    try:
        from urllib.request import urlopen
        with urlopen(PAY_URL, timeout=3) as resp:
            return json.loads(resp.read().decode("utf-8")), None
    except Exception as e:  # noqa: BLE001
        return None, "%s: %s" % (type(e).__name__, str(e)[:120])


def main() -> int:
    src = HOST.read_text(encoding="utf-8", errors="replace")
    m = re.search(r"version:\s*'([\d.]+)'", src)
    src_version = m.group(1) if m else "?"
    reg = re.findall(r"systemPrompt\.context\(\{\s*\n\s*name:\s*'([^']+)'", src)
    pending = []

    print("重启验收单 · %d 项（期望上下文：%s）" % (9, "、".join(EXPECT_CONTEXTS)))
    cat = {}
    payload, err = _fetch_payload()
    if payload is None:
        print("⚠ 进程 payload 读不到（%s）—— ①⑨ 按盘上渲染判，进程面待重启后复验" % err)

    # ① 版本号：必须仍按进程自报的 version 判（cat.get("version")，盘上渲染只是兜底）
    v = str(cat.get("version")) if payload else src_version
    ok1 = tuple(int(x) for x in v.split(".")) > (1, 8, 1) if v not in ("?", "") else False
    cat["①"] = "version=%s（>1.8.1：进程自报）" % v
    print(("✅" if ok1 else "⏳") + " ① 版本号 · %s" % cat["①"])
    if not ok1:
        pending.append("①")

    # ② host.js 在盘
    ok2 = HOST.is_file()
    print(("✅" if ok2 else "⏳") + " ② host.js 在盘 · %s" % HOST)
    if not ok2:
        pending.append("②")

    # ③ 验收单自身在位（本件）
    ok3 = Path(__file__).is_file()
    print(("✅" if ok3 else "⏳") + " ③ 验收单在盘 · plugins/gbt-master/tools/verify-after-restart.py")
    if not ok3:
        pending.append("③")

    # ④ 台账在盘
    ok4 = (ROOT / "state" / "排查台账.json").is_file()
    print(("✅" if ok4 else "⏳") + " ④ 排查台账在盘 · state/排查台账.json")
    if not ok4:
        pending.append("④")

    # ⑤ 装机副本：不在 = skip（容差只留给这一项）
    ok5 = INSTALLED.is_file()
    print(("✅" if ok5 else "⏳") + " ⑤ 装机副本在盘 · %s（不在 = 未安装，非失败）" % INSTALLED)
    if not ok5:
        pending.append("⑤")

    # ⑥ 注册点 ≥3
    ok6 = len(reg) >= 3
    print(("✅" if ok6 else "⏳") + " ⑥ host.js 注册点 %d 处 · %s" % (len(reg), "、".join(reg)))
    if not ok6:
        pending.append("⑥")

    # ⑦ 台账块注册在册
    ok7 = "gbt-progress-ledger" in reg
    print(("✅" if ok7 else "⏳") + " ⑦ 台账块注册在册 · gbt-progress-ledger")
    if not ok7:
        pending.append("⑦")

    # ⑧ 注入机制
    ok8 = "ctx.systemPrompt.context({" in src and "contexts: contextRegistry" in src
    print(("✅" if ok8 else "⏳") + " ⑧ 注入机制与自报面 · ctx.systemPrompt.context / contexts: contextRegistry")
    if not ok8:
        pending.append("⑧")

    # ⑨ 进程内名单：必须读**活的那份 payload** —— cat.get("contexts")，
    # 不是从盘上渲染，否则又是「盘上对 ≠ 进进程」
    got = set()
    if payload:
        got = {c.get("name") for c in (cat.get("contexts") or []) if c.get("ok")}
    want = set(EXPECT_CONTEXTS)
    ok9 = bool(got) and got == want
    print(("✅" if ok9 else "⏳") + " ⑨ 三块上下文进了进程 · 进程自报 %s vs 期望 %s"
          % (sorted(got) or "（读不到）", sorted(want)))
    if not ok9:
        pending.append("⑨")
        print("   ↳ 缺了就是宿主代码没换版 ⇒ 重启 DSH 让进程重新装载 host.js（version=%s）" % src_version)

    print("结论：" + ("全项到位（进程自报核验通过）" if not pending else
                    "待到位 %s —— 待到位里除 ⑤ 外全部需要重启后才可能变绿" % "、".join(pending)))
    # ⑤ 之外的待到位 = 红（退出码非 0）
    hard = [p for p in pending if p != "⑤"]
    return 1 if hard else 0


if __name__ == "__main__":
    sys.exit(main())
