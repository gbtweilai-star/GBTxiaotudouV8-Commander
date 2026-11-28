# -*- coding: utf-8 -*-
"""按成片真实时间轴生成 VO 配音 + 字幕（v2 修正版）。

修正点：
  - 时间轴来自 film.html 的真实 at（成片 98.9s），不是 storyboard 规划（105.9s）
  - VO→cut 用「文本匹配 frame」定位，不用 beat 编号（两套编号不通用）
  - 旁白允许跨 clip 延续（旁白本就连续），不强行压进单个 cut

输出 vo/ep01/narr_NN.mp3 + .vtt（OpenFilm 按同名 vtt 自动对齐）
"""
from __future__ import annotations

import asyncio
import json
import pathlib
import re
import subprocess

ROOT = pathlib.Path(r"C:\Users\ADMIN\Desktop\九道神龙诀")
PROJ = pathlib.Path(r"C:\Users\ADMIN\Desktop\GBTxiaotudouV8-Commander\state\openfilm_ep01")
SCRIPT = ROOT / "九道神龙诀-script.json"
STORYBOARD = ROOT / "九道神龙诀-storyboard.json"
FILM = PROJ / "film.html"
OUT = PROJ / "vo" / "ep01"
VOICE = "zh-CN-YunxiNeural"


def dur(p: pathlib.Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "csv=p=0", str(p)], capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except Exception:
        return 0.0


def srt_time(t: float) -> str:
    h = int(t // 3600); m = int((t % 3600) // 60); s = t % 60
    return f"{h:02d}:{m:02d}:{s:06.3f}".replace(".", ",")


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)

    # 1) 成片真实时间轴：从 film.html 读每个 clip 的 at 与源文件
    html = FILM.read_text(encoding="utf-8")
    clips = []   # (cut_no, dur, at)
    # 两种 clip 都匹配：img 与 video；src 可能是 _base.png / .png / _locked.mp4
    for m in re.finditer(r'src="assets/cut(\d+)[^"#]*#t=0,([\d.]+)" at="([\d.]+)"', html):
        clips.append((int(m.group(1)), float(m.group(2)), float(m.group(3))))
    clips.sort(key=lambda x: x[2])
    # clips 元组是 (cut_no, dur, at)——注意 dur 在前、at 在后，别对调
    at_by_cut = {no: (at_time, dur) for no, dur, at_time in clips}
    print(f"film.html clips: {len(clips)}，总时长 {max(a+d for _,a,d in clips):.1f}s")

    # 2) storyboard 每个 cut 的 frame 文本（用于 VO 文本匹配）
    sb = json.loads(STORYBOARD.read_text(encoding="utf-8"))
    frames = {}
    idx = 0
    for e in sb["episodes"]:
        if int(e.get("ep", 0)) != 1:
            continue
        for seg in e["segments"]:
            for c in seg["cuts"]:
                idx += 1
                frames[idx] = c.get("frame", "") or ""
    print(f"storyboard cuts: {len(frames)}")

    # 3) script 第1集 VO 文本
    sc = json.loads(SCRIPT.read_text(encoding="utf-8"))
    vo_lines = []
    for e in sc["episodes"]:
        if int(e.get("ep", 0)) != 1:
            continue
        for s in e["scenes"]:
            for f in s.get("flow", []):
                if f.get("speaker") == "VO" and f.get("line"):
                    vo_lines.append(f["line"])
    print(f"VO 条数: {len(vo_lines)}")

    # 4) 每条 VO 用文本匹配定位 cut（取 VO 前 8 字在 frame 中找）
    def find_cut(line: str) -> int | None:
        # 用 VO 中间一段独特文字匹配 frame（开头可能被「夜风」截断，结尾可能有标点）
        for key_len in (10, 8, 6):
            key = line[:key_len]
            for no, frame in frames.items():
                if key in frame:
                    return no
        # 退而求其次：逐字重叠比例
        best, bestn = None, 0
        for no, frame in frames.items():
            n = sum(1 for ch in line[:12] if ch in frame)
            if n > bestn:
                best, bestn = no, n
        return best if bestn >= 7 else None

    import edge_tts
    async def gen(text, path):
        await edge_tts.Communicate(text, VOICE).save(str(path))

    rows = []
    for i, line in enumerate(vo_lines, 1):
        no = find_cut(line)
        if no is None or no not in at_by_cut:
            print(f"[{i}] 未定位 cut: {line[:20]}")
            continue
        start, cut_dur = at_by_cut[no]
        mp3 = OUT / f"narr_{i:02d}.mp3"
        vtt = OUT / f"narr_{i:02d}.vtt"
        if not mp3.is_file():
            asyncio.run(gen(line, mp3))
        actual = dur(mp3)
        vtt.write_text(f"WEBVTT\n\n00:00:00.000 --> {srt_time(actual)}\n{line}\n", encoding="utf-8")
        rows.append({"i": i, "cut": no, "at": round(start, 2), "dur": round(actual, 2),
                     "end": round(start + actual, 2), "mp3": mp3.name, "vtt": vtt.name,
                     "text": line[:40]})
        print(f"[{i:02d}] cut{no:02d} @{start:6.2f}s 配音{actual:5.2f}s -> {start+actual:6.2f}s  {line[:22]}")

    (OUT / "timeline.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"=== 完成 {len(rows)}/{len(vo_lines)} 条 VO ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
