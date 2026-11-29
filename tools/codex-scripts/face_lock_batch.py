# -*- coding: utf-8 -*-
"""face_lock 批量版：模型只加载一次，整目录逐帧贴脸（比逐帧起子进程快 30 倍）。

用法（必须用 .venv_face 的 python）：
  .venv_face\\Scripts\\python.exe tools\\codex-scripts\\face_lock_batch.py \
      --frames <输入帧目录> --face <锚脸> --out <输出帧目录> [--blend 1.0] [--feather 28]

背景：单图版 face_lock.py 每次调用都要起进程 + 加载 buffalo_l + inswapper（≈6.7s/帧），
      整段 243 帧要 27 分钟。本脚本进程内复用模型，实测降到 0.2s/帧量级。
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import sys
import time

import cv2
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from face_lock import _find_models, _safe_read, _safe_write, _cos, _lab_match  # noqa: E402


def swap_one(fa, swapper, src_face, dst, blend: float, feather: int):
    """把 src_face 贴到 dst 上；没有脸就返回 (原图, None)。"""
    f_dst = fa.get(dst)
    if not f_dst:
        return dst, None
    dst_face = max(f_dst, key=lambda f: (f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1]))
    swapped = swapper.get(dst, dst_face, src_face, paste_back=True)
    x1, y1, x2, y2 = [int(v) for v in dst_face.bbox]
    pad = max(8, int(0.35 * max(x2 - x1, y2 - y1)))
    H, W = dst.shape[:2]
    bx1, by1 = max(0, x1 - pad), max(0, y1 - pad)
    bx2, by2 = min(W, x2 + pad), min(H, y2 + pad)
    roi_new = swapped[by1:by2, bx1:bx2]
    roi_old = dst[by1:by2, bx1:bx2]
    out = swapped
    if roi_new.size and roi_old.size:
        roi_new = _lab_match(roi_new, roi_old)
        mask = np.zeros((by2 - by1, bx2 - bx1), np.uint8)
        cx = int(dst_face.kps[:, 0].mean()) - bx1
        cy = int(dst_face.kps[:, 1].mean()) - by1
        ax = max(8, (bx2 - bx1) // 2)
        ay = max(8, (by2 - by1) // 2)
        cv2.ellipse(mask, (cx, cy), (ax, ay), 0, 0, 360, 255, -1)
        if feather > 0:
            k = feather * 2 + 1
            mask = cv2.GaussianBlur(mask, (k, k), 0)
        alpha = (mask.astype(np.float32) / 255.0)[..., None] * float(blend)
        merged = roi_new.astype(np.float32) * alpha + roi_old.astype(np.float32) * (1 - alpha)
        out = swapped.copy()
        out[by1:by2, bx1:bx2] = np.clip(merged, 0, 255).astype(np.uint8)
    cos = _cos(src_face.normed_embedding,
               (max(fa.get(out), key=lambda f: (f.bbox[2]-f.bbox[0])*(f.bbox[3]-f.bbox[1]))
                .normed_embedding) if fa.get(out) else src_face.normed_embedding)
    return out, cos


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", required=True, help="输入帧目录")
    ap.add_argument("--face", required=True, help="锚脸")
    ap.add_argument("--out", required=True, help="输出帧目录")
    ap.add_argument("--blend", type=float, default=1.0)
    ap.add_argument("--feather", type=int, default=28)
    ap.add_argument("--limit", type=int, default=0, help="只处理前 N 帧（0=全部）")
    a = ap.parse_args()

    swap_path, model_root = _find_models()
    if not swap_path:
        print(json.dumps({"ok": False, "status": "needs_dependency",
                          "missing": "inswapper_128.onnx"}, ensure_ascii=False))
        return 2

    os.environ.setdefault("INSIGHTFACE_HOME", model_root)
    from insightface.app import FaceAnalysis
    from insightface.model_zoo import get_model

    t0 = time.time()
    fa = FaceAnalysis(name="buffalo_l", root=model_root, providers=["CPUExecutionProvider"])
    fa.prepare(ctx_id=-1, det_size=(640, 640))
    swapper = get_model(swap_path, providers=["CPUExecutionProvider"])
    print("模型加载 %.1fs" % (time.time() - t0))

    src = _safe_read(a.face)
    f_src = fa.get(src) if src is not None else []
    if not f_src:
        print(json.dumps({"ok": False, "status": "no_face_in_anchor"}, ensure_ascii=False))
        return 3
    src_face = max(f_src, key=lambda f: (f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1]))

    in_dir = pathlib.Path(a.frames)
    out_dir = pathlib.Path(a.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    frames = sorted(p for p in in_dir.iterdir() if p.suffix.lower() in (".png", ".jpg", ".jpeg"))
    if a.limit:
        frames = frames[:a.limit]
    print("待处理 %d 帧" % len(frames))

    ok = nf = 0
    cos_list = []
    t1 = time.time()
    for i, p in enumerate(frames, 1):
        dst = _safe_read(p)
        if dst is None:
            continue
        out, cos = swap_one(fa, swapper, src_face, dst, a.blend, a.feather)
        if cos is None:
            nf += 1
        else:
            ok += 1
            cos_list.append(cos)
        _safe_write(str(out_dir / p.name), out)
        if i % 50 == 0:
            el = time.time() - t1
            print("  %d/%d  %.1fs  (%.2fs/帧)" % (i, len(frames), el, el / i))
    el = time.time() - t1
    print("\n完成: 贴脸 %d / 无脸原样 %d / 总 %d  用时 %.1fs (%.2fs/帧)"
          % (ok, nf, len(frames), el, el / max(1, len(frames))))
    if cos_list:
        print("cos: 均值 %.4f / 最小 %.4f / 低于0.78 的 %d 帧"
              % (float(np.mean(cos_list)), float(np.min(cos_list)),
                 sum(1 for c in cos_list if c < 0.78)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
