# -*- coding: utf-8 -*-
"""ffmpeg 直接混旁白（绕开 OpenFilm 渲染，防会话重启打断）。

输入：state/openfilm_ep01/openfilm_ep01.mp4（16:20 的 39.77MB，无声旁白）
      vo/ep01/narr_NN.mp3 + timeline.json（9 条，at 已对齐成片时间轴）
输出：桌面《九道神龙诀_EP1_旁白定稿.mp4》
判据：loudnorm -14 LUFS、三检全过、旁白可听
"""
from __future__ import annotations

import json
import pathlib
import subprocess

PROJ = pathlib.Path(r"C:\Users\ADMIN\Desktop\GBTxiaotudouV8-Commander\state\openfilm_ep01")
SRC = PROJ / "openfilm_ep01.mp4"
TL = PROJ / "vo" / "ep01" / "timeline.json"
OUT = PROJ / "EP1_VO_FFMPEG.mp4"
DESK = pathlib.Path(r"C:\Users\ADMIN\Desktop\九道神龙诀_EP1_旁白定稿.mp4")


def run(args, **kw):
    return subprocess.run(args, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", **kw)


def main() -> int:
    if not SRC.is_file():
        print("[ERR] 源成片不存在")
        return 2
    tl = json.loads(TL.read_text(encoding="utf-8"))
    print(f"旁白 {len(tl)} 条")

    # 构建 ffmpeg filter_complex：视频原样 + 9 条旁白按 at 延迟混入 + loudnorm
    inputs = ["-i", str(SRC)]
    filters = []
    labels = []
    for i, r in enumerate(tl, 1):
        mp3 = PROJ / "vo" / "ep01" / r["mp3"]
        if not mp3.is_file():
            print(f"[WARN] {mp3.name} 缺，跳过")
            continue
        inputs += ["-i", str(mp3)]
        ms = int(round(r["at"] * 1000))
        filters.append(f"[{i}:a]adelay={ms}|{ms},volume=0.8[a{i}]")
        labels.append(f"[a{i}]")

    # 源音轨（配乐+风声）降音量让位旁白；旁白混音后整体 loudnorm
    # 注意：每个 filter 必须完整定义再引用；[bed] 在这里定义，amix 里引用
    filters.append("[0:a]volume=0.25[bed]")
    n = len(labels) + 1
    amix_in = "[bed]" + "".join(labels)
    filters.append(amix_in + f"amix=inputs={n}:duration=longest:dropout_transition=0[mixed]")
    filters.append("[mixed]loudnorm=I=-14:TP=-1.5:LRA=11[aout]")

    fc = ";".join(filters)
    args = ["ffmpeg", "-y", *inputs,
            "-filter_complex", fc,
            "-map", "0:v:0", "-map", "[aout]",
            "-c:v", "copy",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
            "-movflags", "+faststart", str(OUT)]
    print("开始混音（视频 stream copy，秒级）...", flush=True)
    r = run(args, timeout=600)
    if r.returncode != 0 or not OUT.is_file():
        print("[ERR] ffmpeg 失败:", (r.stderr or "")[-600:])
        return 3
    print(f"输出 {OUT.stat().st_size/1024/1024:.2f}MB", flush=True)

    # 三检
    probe = run(["ffprobe", "-v", "error", "-select_streams", "v:0",
                 "-show_entries", "stream=width,height,color_range,color_space",
                 "-of", "default=noprint_wrappers=1", str(OUT)]).stdout
    print("三检 probe:\n" + probe)
    data = OUT.read_bytes()
    moov, mdat = data.find(b"moov"), data.find(b"mdat")
    print(f"faststart: {'YES' if 0 < moov < mdat else 'NO'} (moov@{moov} mdat@{mdat})")
    dec = run(["ffmpeg", "-v", "error", "-i", str(OUT), "-f", "null", "-"])
    print("解码:", "零错误" if not dec.stderr.strip() else dec.stderr[-300:])

    DESK.write_bytes(OUT.read_bytes())
    print(f"已交付: {DESK}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
