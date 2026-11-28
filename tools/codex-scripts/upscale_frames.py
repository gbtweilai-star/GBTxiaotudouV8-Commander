# -*- coding: utf-8 -*-
"""用 Real-ESRGAN（ncnn-vulkan，AMD 可跑）把关键帧超分到真 1080×1920。

链路：
  832×1248 原图
    → Real-ESRGAN x4 → 3328×4992（真实细节，不是插值）
    → cover 裁切成 9:16 → 缩到 1080×1920

为什么必须超分：agnes 出图上限就是 832×1248，直接放大到 1080×1920 是插值糊；
超分是"补出细节"，是唯一能把 832 源的画质抬到 1080P 的办法。

用法：python tools/codex-scripts/upscale_frames.py --ep 1
"""
from __future__ import annotations

import argparse
import pathlib
import subprocess
import time

ROOT = pathlib.Path(r"C:\Users\ADMIN\Desktop\GBTxiaotudouV8-Commander")
ESRGAN = ROOT / "external" / "realesrgan" / "realesrgan-ncnn-vulkan.exe"
TARGET_W, TARGET_H = 1080, 1920


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ep", type=int, default=1)
    ap.add_argument("--scale", type=int, default=4)
    ap.add_argument("--model", default="realesrgan-x4plus")
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()

    if not ESRGAN.is_file():
        print(f"[ERR] 找不到 {ESRGAN}")
        return 2

    src_dir = ROOT / "state" / "ep_keyframes" / f"ep{a.ep:02d}"
    out_dir = ROOT / "state" / "ep_keyframes" / f"ep{a.ep:02d}_1080p"
    out_dir.mkdir(parents=True, exist_ok=True)

    frames = sorted([p for p in src_dir.glob("cut??.png") if "_base" not in p.name])
    if a.limit:
        frames = frames[: a.limit]
    print(f"待超分 {len(frames)} 张 -> {out_dir}")

    from PIL import Image
    import shutil

    ok = 0
    for i, p in enumerate(frames, 1):
        t0 = time.time()
        tmp_sr = out_dir / f".sr_{p.stem}.png"
        dst = out_dir / p.name
        cmd = [str(ESRGAN), "-i", str(p), "-o", str(tmp_sr), "-n", a.model, "-s", str(a.scale)]
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if not tmp_sr.is_file():
            print(f"[{i}/{len(frames)}] {p.name} 超分失败: {(r.stderr or '')[-120:]}")
            continue
        try:
            with Image.open(tmp_sr) as im:
                im = im.convert("RGB")
                # cover 裁切成 9:16
                w, h = im.size
                want_ratio = TARGET_W / TARGET_H
                cur_ratio = w / h
                if cur_ratio > want_ratio:
                    new_w = int(h * want_ratio)
                    left = (w - new_w) // 2
                    im = im.crop((left, 0, left + new_w, h))
                else:
                    new_h = int(w / want_ratio)
                    top = (h - new_h) // 2
                    im = im.crop((0, top, w, top + new_h))
                im = im.resize((TARGET_W, TARGET_H), Image.LANCZOS)
                im.save(dst, optimize=True)
            tmp_sr.unlink(missing_ok=True)
            ok += 1
            print(f"[{i}/{len(frames)}] {p.name} ok {time.time()-t0:.1f}s", flush=True)
        except Exception as e:
            print(f"[{i}/{len(frames)}] {p.name} 裁切失败: {e}")

    print(f"=== 完成 {ok}/{len(frames)} -> {out_dir} ===")
    # 报告
    sizes = {}
    for p in sorted(out_dir.glob("cut??.png")):
        with Image.open(p) as im:
            sizes[im.size] = sizes.get(im.size, 0) + 1
    for s, n in sizes.items():
        print(f"  {s[0]}x{s[1]}: {n} 张")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
