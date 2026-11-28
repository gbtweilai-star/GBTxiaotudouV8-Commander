# -*- coding: utf-8 -*-
"""把第 N 集的锁脸关键帧按 storyboard 时长装进 OpenFilm 的 film.html。

规则（照 openfilm-edit 规范）：
  · 每个 <section> 是一条轨；这里全部同轨（都是图片片段，不重叠）
  · <img src="assets/xx.png#t=0,seconds" at="累计秒">
  · 时长取 storyboard 里该 cut 的 seconds（真实分镜时长）
跑法：python tools/codex-scripts/build_film_html.py --ep 1
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import shutil

ROOT = pathlib.Path(r"C:\Users\ADMIN\Desktop\GBTxiaotudouV8-Commander")
NOVEL = pathlib.Path(r"C:\Users\ADMIN\Desktop\九道神龙诀")
STORYBOARD = NOVEL / "九道神龙诀-storyboard.json"


def load_cut_seconds(ep: int) -> list[float]:
    sb = json.loads(STORYBOARD.read_text(encoding="utf-8"))
    for e in sb["episodes"]:
        if int(e.get("ep", 0)) == ep:
            out = []
            for seg in e["segments"]:
                for c in seg["cuts"]:
                    out.append(float(c.get("seconds") or 2.5))
            return out
    return []


def build_audio_sections(assets: pathlib.Path, total: float) -> str:
    """生成音轨：**一条轨一件事**（规范：同一轨道上的 clip 不许重叠）。

    · 配乐一条轨，循环铺满全片
    · 风效一条轨，按情绪点散布
    音量按 -14 LUFS 交付线调（实测 0.35 只有 -27.5 LUFS，太轻）。
    """
    music = sorted(assets.glob("*guqin*.mp3")) + sorted(assets.glob("*music*.mp3"))
    wind = sorted(assets.glob("*wind*.mp3"))
    out: list[str] = []

    # ① 配乐轨
    if music:
        m = music[0]
        lines, at = [], 0.0
        while at < total - 1:
            dur = min(56.0, total - at)
            lines.append(
                f'    <audio src="assets/{m.name}#t=0,{dur:.2f}" at="{at:.2f}" volume="1"></audio>'
            )
            at += dur
        if lines:
            out.append("  <section>\n" + "\n".join(lines) + "\n  </section>\n")

    # ② 风效轨（独立 section，避免与配乐重叠）
    if wind:
        w = wind[0]
        lines = []
        for at in (0.0, 28.0, 60.0, 88.0):
            if at >= total - 0.5:
                break
            dur = min(12.0, total - at)
            lines.append(
                f'    <audio src="assets/{w.name}#t=0,{dur:.2f}" at="{at:.2f}" volume="0.85"></audio>'
            )
        if lines:
            out.append("  <section>\n" + "\n".join(lines) + "\n  </section>\n")

    return "".join(out)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ep", type=int, default=1)
    ap.add_argument("--project", default=None, help="OpenFilm 项目目录，默认 state/openfilm_epNN")
    a = ap.parse_args()

    proj = pathlib.Path(a.project) if a.project else ROOT / "state" / f"openfilm_ep{a.ep:02d}"
    assets = proj / "assets"
    assets.mkdir(parents=True, exist_ok=True)

    kf = ROOT / "state" / "ep_keyframes" / f"ep{a.ep:02d}"
    # 优先用超分后的 1080p 成图（真细节），其次锁脸图，最后回退底图
    kf_hd = ROOT / "state" / "ep_keyframes" / f"ep{a.ep:02d}_1080p"
    # 真动态视频（有就用视频，这是最终形态）
    t2v_dir = ROOT / "state" / "t2v" / f"ep{a.ep:02d}"
    secs_all = load_cut_seconds(a.ep)
    n_cuts = len(secs_all)
    picked: list[tuple[pathlib.Path, str]] = []   # (路径, 类型 video/image)
    FACE_CLOSE_CUTS = {8, 9, 20, 23, 27, 28}  # 近景特写：强制用正脸打光清晰图，脸和眉毛优先
    for i in range(1, n_cuts + 1):
        vid = t2v_dir / f"cut{i:02d}_locked.mp4"
        face = kf / f"cut{i:02d}_face.png"
        hd = kf_hd / f"cut{i:02d}.png"
        fin = kf / f"cut{i:02d}.png"
        base = kf / f"cut{i:02d}_base.png"
        if i in FACE_CLOSE_CUTS and face.is_file():
            picked.append((face, "image"))     # 清晰正脸近景优先于动态视频
        elif vid.is_file() and vid.stat().st_size > 10000:
            picked.append((vid, "video"))
        elif hd.is_file():
            picked.append((hd, "image"))
        elif fin.is_file():
            picked.append((fin, "image"))
        elif base.is_file():
            picked.append((base, "image"))
    if not picked:
        print(f"[ERR] 没有可用画面：{kf}")
        return 2
    finals = [p for p, _ in picked]
    n_video = sum(1 for _, k in picked if k == "video")
    n_image = len(picked) - n_video
    print(f"镜头 {len(finals)} 个（真动态 {n_video}，关键帧 {n_image}）；分镜 {n_cuts} 条")

    # 清掉旧素材（只清我们自己的 cut 图，别动别的）
    for old in assets.glob("cut*.png"):
        old.unlink()

    sections = []
    at = 0.0
    used = 0
    for p, kind in picked:
        m = re.match(r"cut(\d+)", p.stem)
        idx = int(m.group(1)) - 1 if m else -1
        dur = secs_all[idx] if 0 <= idx < len(secs_all) else 2.5
        dst = assets / p.name
        if not dst.is_file() or dst.stat().st_size != p.stat().st_size:
            shutil.copyfile(p, dst)
        if kind == "video":
            # 视频源可能只有 5.16s，取 min(片段时长, 分镜时长)，避免超出文件长度报错
            clip_dur = min(dur, 5.1)
            sections.append(
                f'  <section>\n'
                f'    <video src="assets/{p.name}#t=0,{clip_dur:.2f}" at="{at:.2f}" '
                f'style="left:0;top:0;width:1080px;height:1920px;object-fit:cover"></video>\n'
                f'  </section>\n'
            )
            at += clip_dur
        else:
            sections.append(
                f'  <section>\n'
                f'    <img src="assets/{p.name}#t=0,{dur:.2f}" at="{at:.2f}" '
                f'style="left:0;top:0;width:1080px;height:1920px;object-fit:cover">\n'
                f'  </section>\n'
            )
            at += dur
        used += 1

    audio_html = build_audio_sections(assets, at)

    html = (
        '<!doctype html>\n<html><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=1080, height=1920">'
        "<title>九道神龙诀 · EP" + str(a.ep) + " · GBT天真</title>\n"
        "<style>body{margin:0;background:#000}</style>\n"
        "</head><body>\n" + "".join(sections) + audio_html + "</body></html>\n"
    )
    (proj / "film.html").write_text(html, encoding="utf-8")

    n_audio = audio_html.count("<audio")
    print(f"film.html 写好：{used} 个画面镜头，总 {at:.1f} 秒，{n_audio} 条音轨")
    print(f"项目目录：{proj}")
    print(f"素材：{assets}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())




