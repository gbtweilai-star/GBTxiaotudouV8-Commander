# -*- coding: utf-8 -*-
"""tz_sync_watch —— 天真 / 主模型 同步看门（只读 + 必要时对齐）

用途（主人令 2026-11-29）：「只要我这里切换模型，天真也跟着一起同步切换」。
这条命令用来**一眼验**它到底跟上了没有：

    python tools\\tz_sync_watch.py           # 只报告
    python tools\\tz_sync_watch.py --fix     # 不一致就当场对齐（调 model_sync.run("follow")）

判据三段（任何一段不绿就不算跟上）：
  ① dialog    DSH 对话框真源：read-receipts.readAt → 该会话 projcache 的 modelSelection
              （pending 优先，其次 lastUsed）
  ② truth     state/model_sync/current.json（天真导演/出图/出视频/音乐都读它）
  ③ match     两者 model + provider 一致 ⇒ 天真下一条生成就用新模型

只读不写代码、不碰任何密钥；--fix 只写 current.json 与台账，不调 LLM。
"""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from gbt_allinone import model_sync as MS  # noqa: E402


def _green(ok: bool) -> str:
    return "OK " if ok else "BAD"


def main(argv: list) -> int:
    fix = "--fix" in argv

    dialog = MS._dsh_dialog_selection()
    cur = MS._read(MS.CURRENT, {})

    d_model = (dialog.get("model") or "").strip()
    d_prov = (dialog.get("provider") or "").strip()
    c_model = (cur.get("model") or "").strip()
    c_prov = (cur.get("provider") or "").strip()

    print("=== ① DSH 对话框真源 ===")
    if d_model:
        print("  %s model=%s provider=%s" % (_green(True), d_model, d_prov))
        print("       session=%s" % dialog.get("session"))
        print("       title=%s" % dialog.get("title"))
        print("       at=%s" % dialog.get("at"))
    else:
        print("  %s 没读到对话框模型（readAt 里没有 6 小时内 UI 打开过的会话）" % _green(False))
        if dialog.get("error"):
            print("       error=%s" % dialog["error"])

    print("=== ② 天真真源 current.json ===")
    print("  %s model=%s provider=%s" % (_green(bool(c_model)), c_model, c_prov))
    print("       source=%s synced_at=%s" % (cur.get("source"), cur.get("synced_at")))

    print("=== ③ 一致性 ===")
    match = bool(d_model) and d_model == c_model and d_prov == c_prov
    print("  %s dialog(%s/%s) vs truth(%s/%s)"
          % (_green(match), d_model, d_prov, c_model, c_prov))

    if not match and fix:
        r = MS.run("follow")
        print("=== --fix 已执行 model_sync.run('follow') ===")
        print("  ok=%s model=%s provider=%s source=%s followed_dialog=%s"
              % (r.get("ok"), r.get("model"), r.get("provider"),
                 r.get("source"), r.get("followed_dialog")))
        cur = MS._read(MS.CURRENT, {})
        c_model = (cur.get("model") or "").strip()
        c_prov = (cur.get("provider") or "").strip()
        match = bool(d_model) and d_model == c_model and d_prov == c_prov
        print("  %s 对齐后 dialog(%s/%s) vs truth(%s/%s)"
              % (_green(match), d_model, d_prov, c_model, c_prov))

    print("=== 结论 ===")
    if match:
        print("  天真已跟随对话框主模型：%s / %s —— 主人现在切模型，下一条生成就用新的。" % (c_model, c_prov))
        return 0
    print("  还没跟上。跑 `python tools\\tz_sync_watch.py --fix`，或检查上面哪一段是 BAD。")
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
