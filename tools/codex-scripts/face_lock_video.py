# -*- coding: utf-8 -*-
"""对一段视频逐帧贴锚脸，保证整片角色不漂（批量版，模型只加载一次）。

为什么要批量：face_lock.py 每张图都要重新加载 insightface+inswapper（约 3s），
120 帧就是 6 分钟纯加载。本脚本一次加载，逐帧处理，120 帧约 20-30s。

必须由 pwsh 直接调 .venv_face 的 python（子进程）；脚本内部再调 ffmpeg 属于正常子进程。

用法：
  .venv_face\\Scripts\\python.exe tools\\codex-scripts\\face_lock_video.py \
      --video in.mp4 --face anchor.png --out out.mp4 --json

判据：逐帧统计换脸成功数与 cos 均值；低于阈值如实报（不假装整片锁住了）。
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

import cv2
import numpy as np


def _find_models() -> tuple[str, str]:
    """inswapper 与 insightface 根（优先 temp，沙箱下读 Desktop 会 Errno 22）。"""
    cands = [
        os.path.join(tempfile.gettempdir(), "gbt_face_models", "inswapper_128.onnx"),
        r"C:\Users\ADMIN\Desktop\九道神龙诀\free_pipeline\models\inswapper_128.onnx",
    ]
    swap = next((c for c in cands if pathlib.Path(c).is_file()), "")
    root = pathlib.Path(tempfile.gettempdir()) / "gbt_face_models" / "insightface"
    if not (root / "models").is_dir():
        root = pathlib.Path.home() / ".insightface"
    return swap, str(root)


def _cos(a, b) -> float:
    a = np.asarray(a, dtype=np.float64).ravel()
    b = np.asarray(b, dtype=np.float64).ravel()
    na, nb = np.linalg.norm(a), np.linalg.norm(b)
    if na == 0 or nb == 0:
        return 0.0
    return float(np.dot(a, b) / (na * nb))


def _lab_match(roi: np.ndarray, ref: np.ndarray) -> np.ndarray:
    lab = cv2.cvtColor(roi, cv2.COLOR_BGR2LAB).astype(np.float32)
    rlab = cv2.cvtColor(ref, cv2.COLOR_BGR2LAB).astype(np.float32)
    for i in range(3):
        lm, ls = lab[..., i].mean(), lab[..., i].std() + 1e-6
        rm, rs = rlab[..., i].mean(), rlab[..., i].std() + 1e-6
        lab[..., i] = (lab[..., i] - lm) * (rs / ls) + rm
    return cv2.cvtColor(np.clip(lab, 0, 255).astype(np.uint8), cv2.COLOR_LAB2BGR)


def _ff(bin_name: str) -> str:
    """找 ffmpeg/ffprobe：优先项目内，其次 PATH。"""
    p = shutil.which(bin_name)
    return p or bin_name


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--face", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--blend", type=float, default=0.85)
    ap.add_argument("--feather", type=int, default=9)
    ap.add_argument("--min-cos", type=float, default=0.60)
    ap.add_argument("--sample", type=int, default=1, help="每 N 帧处理一次（1=逐帧）")
    ap.add_argument("--portrait", action="store_true",
                    help="输出竖屏：按 9:16 cover 裁切后再编码")
    ap.add_argument("--sr", action="store_true",
                    help="抽帧后先用 Real-ESRGAN 超分（脸变大，贴脸更容易命中）")
    ap.add_argument("--sr-scale", type=int, default=2, help="超分倍数（2/3/4）")
    ap.add_argument("--sr-model", default="realesr-animevideov3", help="超分模型")
    ap.add_argument("--out-w", type=int, default=720, help="竖屏输出宽（默认 720）")
    ap.add_argument("--out-h", type=int, default=1280, help="竖屏输出高（默认 1280）")
    ap.add_argument("--det-size", type=int, default=640,
                    help="RetinaFace 检测输入尺寸；远景小脸用 1536（默认 640）")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    swap_path, model_root = _find_models()
    if not swap_path:
        print(json.dumps({"ok": False, "status": "needs_dependency",
                          "missing": "inswapper_128.onnx"}, ensure_ascii=False))
        return 2
    for f in (a.video, a.face):
        if not pathlib.Path(f).is_file():
            print(json.dumps({"ok": False, "status": "user_error", "detail": f"不在: {f}"},
                             ensure_ascii=False))
            return 2

    os.environ.setdefault("INSIGHTFACE_HOME", model_root)
    from insightface.app import FaceAnalysis
    from insightface.model_zoo import get_model

    print(f"[load] insightface …", flush=True)
    fa = FaceAnalysis(name="buffalo_l", root=model_root, providers=["CPUExecutionProvider"])
    # 🔴 小脸模式：远景镜头里人脸像素小，640 检测不到；1536 能检出（业界已知解法）
    fa.prepare(ctx_id=-1, det_size=(a.det_size, a.det_size))
    swapper = get_model(swap_path, providers=["CPUExecutionProvider"])

    src = cv2.imdecode(np.fromfile(a.face, dtype=np.uint8), cv2.IMREAD_COLOR)
    f_src = fa.get(src)
    if not f_src:
        print(json.dumps({"ok": False, "status": "no_face_in_anchor"}, ensure_ascii=False))
        return 3
    src_face = max(f_src, key=lambda f: (f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1]))

    work = pathlib.Path(tempfile.mkdtemp(prefix="flv_"))
    frames_dir = work / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)

    ff = _ff("ffmpeg")
    print(f"[cut] 抽帧 …", flush=True)
    p = subprocess.run([ff, "-y", "-i", a.video, "-vsync", "0",
                        str(frames_dir / "%06d.png")],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.returncode != 0:
        print(json.dumps({"ok": False, "status": "ffmpeg_extract_failed",
                          "tail": (p.stderr or "")[-300:]}, ensure_ascii=False))
        return 2

    frames = sorted(frames_dir.glob("*.png"))
    total = len(frames)
    print(f"[frame] {total} 帧", flush=True)

    # 先超分：脸变大，贴脸命中率与相似度都会更高（视频里人脸常偏小）
    if a.sr:
        esrgan = pathlib.Path(r"C:\Users\ADMIN\Desktop\GBTxiaotudouV8-Commander\external\realesrgan\realesrgan-ncnn-vulkan.exe")
        if esrgan.is_file():
            sr_out = work / "sr"
            sr_out.mkdir(parents=True, exist_ok=True)
            print(f"[sr] Real-ESRGAN {a.sr_model} x{a.sr_scale} …", flush=True)
            ps = subprocess.run([str(esrgan), "-i", str(frames_dir), "-o", str(sr_out),
                                 "-n", a.sr_model, "-s", str(a.sr_scale), "-f", "png"],
                                capture_output=True, text=True, encoding="utf-8", errors="replace")
            sr_frames = sorted(sr_out.glob("*.png"))
            if sr_frames:
                for f in frames:
                    f.unlink(missing_ok=True)
                for i, f in enumerate(sr_frames, 1):
                    f.rename(frames_dir / f"{i:06d}.png")
                frames = sorted(frames_dir.glob("*.png"))
                print(f"[sr] 超分完成 {len(frames)} 帧", flush=True)
            else:
                print(f"[sr] 超分失败，用原帧: {(ps.stderr or '')[-120:]}", flush=True)
        else:
            print("[sr] 找不到 realesrgan，跳过", flush=True)

    done = 0
    no_face = 0
    coss = []
    for i, fp in enumerate(frames):
        if a.sample > 1 and (i % a.sample) != 0:
            continue
        img = cv2.imdecode(np.fromfile(str(fp), dtype=np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            continue
        faces = fa.get(img)
        if not faces:
            no_face += 1
            continue
        dst_face = max(faces, key=lambda f: (f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1]))
        swapped = swapper.get(img, dst_face, src_face, paste_back=True)

        x1, y1, x2, y2 = [int(v) for v in dst_face.bbox]
        pad = max(8, int(0.35 * max(x2 - x1, y2 - y1)))
        H, W = img.shape[:2]
        bx1, by1 = max(0, x1 - pad), max(0, y1 - pad)
        bx2, by2 = min(W, x2 + pad), min(H, y2 + pad)
        roi_new, roi_old = swapped[by1:by2, bx1:bx2], img[by1:by2, bx1:bx2]
        if roi_new.size and roi_old.size:
            roi_new = _lab_match(roi_new, roi_old)
            mask = np.zeros((by2 - by1, bx2 - bx1), np.uint8)
            cx = int(dst_face.kps[:, 0].mean()) - bx1
            cy = int(dst_face.kps[:, 1].mean()) - by1
            ax, ay = max(8, (bx2 - bx1) // 2), max(8, (by2 - by1) // 2)
            cv2.ellipse(mask, (cx, cy), (ax, ay), 0, 0, 360, 255, -1)
            if a.feather > 0:
                k = a.feather * 2 + 1
                mask = cv2.GaussianBlur(mask, (k, k), 0)
            m3 = (mask.astype(np.float32) / 255.0)[..., None] * a.blend
            out = img.copy()
            out[by1:by2, bx1:bx2] = np.clip(
                roi_old.astype(np.float32) * (1 - m3) + roi_new.astype(np.float32) * m3, 0, 255
            ).astype(np.uint8)
        else:
            out = swapped

        ok_w, buf = cv2.imencode(".png", out)
        if ok_w:
            buf.tofile(str(fp))
            done += 1
            # 🔴 2026-11-28 修：相似度必须用**换脸后**的图重新检测，
            # 拿换脸前的脸去跟锚脸比会得出 cos≈0.04 的假失败。
            f_out = fa.get(out)
            if f_out:
                ref = max(f_out, key=lambda f: (f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1]))
                coss.append(_cos(ref.normed_embedding, src_face.normed_embedding))
        if (i + 1) % 20 == 0:
            print(f"  {i+1}/{total}", flush=True)

    print(f"[done] 换脸 {done} 帧，无脸 {no_face} 帧", flush=True)

    # 重组：保留原音轨
    # 🔴 2026-11-28 两次踩坑后定稿的编码参数（照 OpenFilm 的 h264_amf 输出对齐，那份 Windows 能播）：
    #   ① `-movflags +faststart`：moov 必须在 mdat 之前，否则播放器报"文件已损坏"；
    #   ② `-color_range tv -colorspace bt709 -color_primaries bt709 -color_trc bt709`：
    #      不标色彩空间时 ffprobe 读出来是 unknown，Windows 播放器会拒绝；
    #   ③ `-level 4.2`、`-bf 0`、`-ar 48000`：与 OpenFilm 输出一致，最保守兼容。
    out_p = pathlib.Path(a.out)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    staged = pathlib.Path(tempfile.gettempdir()) / f"face_video_{int(__import__('time').time())}.mp4"
    venc = ["-c:v", "libx264", "-profile:v", "main", "-level", "4.2",
            "-pix_fmt", "yuv420p", "-bf", "0",
            # 色彩标记必须走 x264 原生参数，ffmpeg 的 -color_trc 在这里不落到码流里
            "-x264-params", "colorprim=bt709:transfer=bt709:colormatrix=bt709:range=tv",
            "-crf", "20"]
    # 竖屏：9:16 cover 裁切（放大部分别丢，lanczos 采样）
    vf = []
    if a.portrait:
        w, h = a.out_w, a.out_h
        vf = ["-vf", f"scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos,crop={w}:{h}"]
    cmd = [ff, "-y", "-framerate", "24", "-i", str(frames_dir / "%06d.png"),
           "-i", a.video, "-map", "0:v:0", "-map", "1:a:0?", *vf, *venc,
           "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2",
           "-movflags", "+faststart", "-shortest", str(staged)]
    p2 = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p2.returncode != 0:
        # 没音轨时重试一次（仍带 faststart + 色彩标记）
        cmd2 = [ff, "-y", "-framerate", "24", "-i", str(frames_dir / "%06d.png"),
                *vf, *venc, "-movflags", "+faststart", str(staged)]
        p2 = subprocess.run(cmd2, capture_output=True, text=True, encoding="utf-8", errors="replace")
    final = staged
    if p2.returncode == 0:
        try:
            shutil.copyfile(staged, out_p)
            final = out_p
        except Exception:
            pass

    mean_cos = float(np.mean(coss)) if coss else 0.0
    res = {
        "ok": p2.returncode == 0 and done > 0 and mean_cos >= a.min_cos,
        "out": str(final), "requested_out": str(out_p),
        "staged": str(final) != str(out_p),
        "frames_total": total, "frames_swapped": done, "frames_no_face": no_face,
        "cos_mean": round(mean_cos, 4),
        "cos_min": round(min(coss), 4) if coss else None,
        "cos_max": round(max(coss), 4) if coss else None,
        "min_cos": a.min_cos,
        "bytes": final.stat().st_size if final.is_file() else 0,
        "note": "逐帧cos均值过线才算整片锁住；无脸帧保持原样（远景/背影正常）",
    }
    print(json.dumps(res, ensure_ascii=False))
    return 0 if res["ok"] else 4


if __name__ == "__main__":
    sys.exit(main())
