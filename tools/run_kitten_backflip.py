# -*- coding: utf-8 -*-
"""run_kitten_backflip —— 天真出一条「小猫后空翻 5 秒」视频（一步跑完）

用法（在 GBT 仓库根目录开 pwsh）：

    python tools\\run_kitten_backflip.py

它会做四件事，每件事都打印原始读数：
  1) 列出天真里所有 视频/图生视频 节点（不猜节点名）
  2) 选出节点（优先 i2v_cloud，其次名字含 video/i2v 的第一个），并打印它的契约 in/out
  3) 按契约**自适应**组装 inputs（只填契约里真的有的键，不硬塞）
  4) 真跑并把回执、产物路径、文件大小、能不能解码 一起报出来

纪律：
  · 导演走 cloud_llm（自动跟随对话框主模型），算力走云端，本地只落盘。
  · 不打印任何 key；不改任何业务代码。
  · 拿不到产物就如实报「没拿到 + 原因」，不做二次假装。
"""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

OUT = pathlib.Path(r"C:\Users\ADMIN\Desktop\九道神龙诀\out\kitten_backflip_5s.mp4")

PROMPT = (
    "a cute orange tabby kitten doing a full backflip in mid air, "
    "slow motion, soft cinematic lighting, clean simple background, "
    "5 seconds, smooth motion, continuous shot"
)


def main() -> int:
    from gbt_allinone import api
    from gbt_allinone.tools import comfy_native as C

    # ── 1) 列节点 ────────────────────────────────────────────────────────
    keys = [k for k in C.NODES
            if any(t in k.lower() for t in ("video", "i2v", "zhipu", "cog"))]
    print("=== 1) 天真视频类节点 ===")
    for k in keys:
        spec = C.NODES[k]
        print("  %-16s in=%s" % (k, spec.get("in")))
    if not keys:
        print("  没有视频节点 —— 契约里没这一位，先补节点再谈生成。")
        return 2

    node = "i2v_cloud" if "i2v_cloud" in C.NODES else keys[0]
    spec = C.NODES[node]
    print("\n=== 2) 选中的节点 ===")
    print("  node =", node)
    print("  in   =", spec.get("in"))
    print("  out  =", spec.get("out"))
    print("  desc =", str(spec.get("desc"))[:160])

    # ── 3) 自适应组装 inputs（只填契约里存在的键）───────────────────────
    declared = [str(x) for x in (spec.get("in") or [])]
    cand = {
        "prompt": PROMPT,
        "intent": PROMPT,
        "out": str(OUT),
        "duration": 5,
        "duration_seconds": 5,
        "seconds": 5,
        "resolution": "720p",
        "aspect": "9:16",
        "aspect_ratio": "9:16",
        "fps": 24,
        "seed": 42,
    }
    inputs = {}
    for name in declared:
        bare = name.rstrip("?")
        if bare in cand:
            inputs[bare] = cand[bare]

    print("\n=== 3) 组装好的 inputs ===")
    print(json.dumps(inputs, ensure_ascii=False, indent=2))

    missing = [k for k in ("out",) if k not in inputs]
    need_prompt = "prompt" not in inputs and "intent" not in inputs
    if missing or need_prompt:
        print("\n  !! 契约里没有 %s，停止（不硬塞字段）" % (missing or "prompt/intent"))
        return 2

    OUT.parent.mkdir(parents=True, exist_ok=True)

    # ── 4) 真跑 ────────────────────────────────────────────────────────
    print("\n=== 4) 真跑 api.run_task('comfy_native') ===")
    r = api.run_task("comfy_native", {"op": "node", "node": node, "inputs": inputs})
    print(json.dumps(r, ensure_ascii=False, indent=2)[:8000])

    print("\n=== 5) 产物核对 ===")
    if OUT.is_file():
        size = OUT.stat().st_size
        print("  OK  路径=%s" % OUT)
        print("      大小=%d B (%.2f MB)" % (size, size / 1048576.0))
        try:
            data = OUT.read_bytes()[:64]
            head = data[4:8]
            print("      容器=%s" % ("mp4" if head == b"ftyp" else repr(head)))
        except Exception as e:                              # noqa: BLE001
            print("      读头失败：%s" % e)
        return 0
    print("  BAD 没落盘：%s" % OUT)
    print("      以上面的回执为准 —— 回执里 status/error/缺失 字段就是真实原因。")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
