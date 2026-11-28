# -*- coding: utf-8 -*-
"""视频超分（x4plus 4x 写实，质量优先）：抽帧→超分→重组1080P→三检。
单条约 45 分钟（124帧×22s）。带日志+DONE，供定时任务/后台跑。
"""
from __future__ import annotations

import json
import pathlib
import shutil
import subprocess
import time

ROOT = pathlib.Path(r"C:\Users\ADMIN\Desktop\GBTxiaotudouV8-Commander")
ESRGAN = ROOT / "external" / "realesrgan" / "realesrgan-ncnn-vulkan.exe"
SRC = ROOT / "state" / "t2v" / "ep01" / "cut05_locked.mp4"
WORK = ROOT / "state" / "sr_pipeline" / "cut05"
OUT = ROOT / "state" / "sr_pipeline" / "cut05_1080p.mp4"
DONE = ROOT / "state" / "sr_pipeline" / "DONE_cut05.flag"


def run(a, **kw):
    return subprocess.run(a, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", **kw)


def log(m):
    with (WORK / "log.txt").open("a", encoding="utf-8") as f:
        f.write(f"{time.strftime('%H:%M:%S')} {m}\n")
    print(m, flush=True)


def main() -> int:
    DONE.unlink(missing_ok=True)
    WORK.mkdir(parents=True, exist_ok=True)
    (WORK / "log.txt").write_text("", encoding="utf-8")
    frames = WORK / "frames"; sr = WORK / "sr"
    frames.mkdir(exist_ok=True); sr.mkdir(exist_ok=True)

    log("=== 1) 抽帧 ===")
    r = run(["ffmpeg", "-y", "-i", str(SRC), str(frames / "f%06d.png")])
    nf = len(list(frames.glob("*.png")))
    log(f"帧数 {nf}")
    if nf == 0:
        DONE.write_text("FAIL 抽帧失败", encoding="utf-8"); return 2

    log("=== 2) x4plus 4x 超分（约45分钟）===")
    t0 = time.time()
    r = run([str(ESRGAN), "-i", str(frames), "-o", str(sr),
             "-n", "realesrgan-x4plus", "-s", "4", "-f", "png"])
    nsr = len(list(sr.glob("*.png")))
    log(f"超分 {nsr} 帧，耗时 {round((time.time()-t0)/60,1)} 分钟")

    log("=== 3) 重组 1080x1920 + 三检 ===")
    # 4x 输出 2560x1440，cover 裁 9:16 到 1080x1920
    cmd = ["ffmpeg", "-y", "-framerate", "24", "-i", str(sr / "f%06d.png"),
           "-i", str(SRC), "-map", "0:v:0", "-map", "1:a:0?",
           "-vf", "scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:1920",
           "-c:v", "libx264", "-profile:v", "main", "-level", "4.2", "-pix_fmt", "yuv420p", "-bf", "0",
           "-x264-params", "colorprim=bt709:transfer=bt709:colormatrix=bt709:range=tv",
           "-crf", "20", "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2",
           "-movflags", "+faststart", "-shortest", str(OUT)]
    r = run(cmd)
    if not OUT.is_file():
        DONE.write_text(f"FAIL 重组失败 {(r.stderr or '')[-300:]}", encoding="utf-8"); return 3

    data = OUT.read_bytes()
    moov, mdat = data.find(b"moov"), data.find(b"mdat")
    probe = run(["ffprobe", "-v", "error", "-select_streams", "v:0",
                 "-show_entries", "stream=width,height,color_range,color_space",
                 "-of", "default=noprint_wrappers=1", str(OUT)]).stdout
    dec = run(["ffmpeg", "-v", "error", "-i", str(OUT), "-f", "null", "-"])
    result = (f"OK {OUT.stat().st_size/1024/1024:.2f}MB | "
              f"faststart={'YES' if 0<moov<mdat else 'NO'} | "
              f"decode={'OK' if not dec.stderr.strip() else 'ERR'} | {probe.strip()}")
    log(result)
    DONE.write_text(result, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
