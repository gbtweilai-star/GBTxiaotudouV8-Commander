# -*- coding: utf-8 -*-
"""face_lock —— 把锚脸贴到云端底图上，锁住角色身份（防脸漂）

用法（必须用 .venv_face 的 python 跑）：
  .venv_face\Scripts\python.exe tools\codex-scripts\face_lock.py \
      --base <底图> --face <锚脸> --out <产物> [--blend 0.85] [--feather 15] [--json]

为什么要它：agnes 云端图像通道**只有文生图**，没有参考图输入（2026-11-28 实测：
mode/images 均被 text image queue 拒绝）。所以「云端出底图 + 本地贴锚脸」是唯一能保脸的路子。

产物回执带：人脸相似度 cos、是否检出脸、融合参数——过不了线就如实报失败，不假装保住了。
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import sys

import cv2
import numpy as np


def _safe_read(path: str):
    """读图：走 numpy 再 imdecode，绕开 OpenCV 的文件层（Windows 上曾遇 permission denied）。"""
    data = np.fromfile(str(path), dtype=np.uint8)
    if data.size == 0:
        return None
    return cv2.imdecode(data, cv2.IMREAD_COLOR)


def _safe_write(path: str, img) -> bool:
    """写图：imencode + tofile（不经过 cv2 的 imwrite 文件层）。"""
    ext = pathlib.Path(path).suffix or ".png"
    ok, buf = cv2.imencode(ext, img)
    if not ok:
        return False
    buf.tofile(str(path))
    return pathlib.Path(path).is_file()


def _find_models() -> tuple[str, str]:
    """找 inswapper 与 insightface 模型根。

    沙箱实测（2026-11-28）：本 venv 子进程读 Desktop 下的 .onnx 会 OSError Errno 22，
    但读 %TEMP% 正常 ⇒ 优先用 temp 下的副本（tools/sync_face_model.ps1 负责同步）。
    """
    import tempfile
    cands = [
        os.path.join(tempfile.gettempdir(), "gbt_face_models", "inswapper_128.onnx"),
        r"C:\Users\ADMIN\Desktop\九道神龙诀\free_pipeline\models\inswapper_128.onnx",
    ]
    swap = next((c for c in cands if pathlib.Path(c).is_file()), "")
    # buffalo_l 也在 temp 优先（同一沙箱限制）
    root = pathlib.Path(tempfile.gettempdir()) / "gbt_face_models" / "insightface"
    if not (root / "models").is_dir():
        root = pathlib.Path.home() / ".insightface"
    return swap, str(root)


def _cos(a: np.ndarray, b: np.ndarray) -> float:
    a = a.astype(np.float64).ravel()
    b = b.astype(np.float64).ravel()
    na, nb = np.linalg.norm(a), np.linalg.norm(b)
    if na == 0 or nb == 0:
        return 0.0
    return float(np.dot(a, b) / (na * nb))


def _lab_match(roi: np.ndarray, ref: np.ndarray) -> np.ndarray:
    """把 roi 的 LAB 均值/标准差对齐到 ref，消除肤色接缝。"""
    lab = cv2.cvtColor(roi, cv2.COLOR_BGR2LAB).astype(np.float32)
    rlab = cv2.cvtColor(ref, cv2.COLOR_BGR2LAB).astype(np.float32)
    for i in range(3):
        lm, ls = lab[..., i].mean(), lab[..., i].std() + 1e-6
        rm, rs = rlab[..., i].mean(), rlab[..., i].std() + 1e-6
        lab[..., i] = (lab[..., i] - lm) * (rs / ls) + rm
    lab = np.clip(lab, 0, 255).astype(np.uint8)
    return cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True, help="底图（云端出的图）")
    ap.add_argument("--face", required=True, help="锚脸（角色定妆图）")
    ap.add_argument("--out", required=True)
    ap.add_argument("--blend", type=float, default=0.85, help="贴脸后与原图的融合强度 0-1")
    ap.add_argument("--feather", type=int, default=15, help="边缘羽化半径")
    ap.add_argument("--min-cos", type=float, default=0.60, help="相似度放行线")
    ap.add_argument("--face-order", default="largest",
                    choices=["largest", "left", "right"], help="底图多张脸时选哪张")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    swap_path, model_root = _find_models()
    if not swap_path:
        print(json.dumps({"ok": False, "status": "needs_dependency",
                          "missing": "inswapper_128.onnx"}, ensure_ascii=False))
        return 2

    base_p, face_p, out_p = pathlib.Path(a.base), pathlib.Path(a.face), pathlib.Path(a.out)
    for p in (base_p, face_p):
        if not p.is_file():
            print(json.dumps({"ok": False, "status": "user_error",
                              "detail": f"文件不在: {p}"}, ensure_ascii=False))
            return 2

    os.environ.setdefault("INSIGHTFACE_HOME", model_root)
    from insightface.app import FaceAnalysis
    from insightface.model_zoo import get_model

    fa = FaceAnalysis(name="buffalo_l", root=model_root, providers=["CPUExecutionProvider"])
    fa.prepare(ctx_id=-1, det_size=(640, 640))
    swapper = get_model(swap_path, providers=["CPUExecutionProvider"])

    src = _safe_read(face_p)
    dst = _safe_read(base_p)
    if src is None or dst is None:
        print(json.dumps({"ok": False, "status": "decode_failed"}, ensure_ascii=False))
        return 2

    f_src = fa.get(src)
    f_dst = fa.get(dst)
    if not f_src:
        print(json.dumps({"ok": False, "status": "no_face_in_anchor"}, ensure_ascii=False))
        return 3
    if not f_dst:
        print(json.dumps({"ok": False, "status": "no_face_in_base",
                          "hint": "底图没有正脸——换构图或换镜头再试"}, ensure_ascii=False))
        return 3

    src_face = max(f_src, key=lambda f: (f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1]))
    _ordered = sorted(f_dst, key=lambda f: (f.bbox[0] + f.bbox[2]) / 2.0)
    if a.face_order == "left":
        dst_face = _ordered[0]
    elif a.face_order == "right":
        dst_face = _ordered[-1]
    else:
        dst_face = max(f_dst, key=lambda f: (f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1]))

    swapped = swapper.get(dst, dst_face, src_face, paste_back=True)

    # 面部区域做 LAB 肤色匹配 + 羽化融合，去掉接缝
    x1, y1, x2, y2 = [int(v) for v in dst_face.bbox]
    pad = max(8, int(0.35 * max(x2 - x1, y2 - y1)))
    H, W = dst.shape[:2]
    bx1, by1 = max(0, x1 - pad), max(0, y1 - pad)
    bx2, by2 = min(W, x2 + pad), min(H, y2 + pad)
    roi_new = swapped[by1:by2, bx1:bx2]
    roi_old = dst[by1:by2, bx1:bx2]
    if roi_new.size and roi_old.size:
        roi_new = _lab_match(roi_new, roi_old)
        mask = np.zeros((by2 - by1, bx2 - bx1), np.uint8)
        cx, cy = int(dst_face.kps[:, 0].mean()) - bx1, int(dst_face.kps[:, 1].mean()) - by1
        ax = max(8, (bx2 - bx1) // 2)
        ay = max(8, (by2 - by1) // 2)
        cv2.ellipse(mask, (cx, cy), (ax, ay), 0, 0, 360, 255, -1)
        if a.feather > 0:
            k = a.feather * 2 + 1
            mask = cv2.GaussianBlur(mask, (k, k), 0)
        m3 = (mask.astype(np.float32) / 255.0)[..., None] * float(a.blend)
        # 只替换面部区域
        out = dst.copy()
        blended = roi_old.astype(np.float32) * (1 - m3) + roi_new.astype(np.float32) * m3
        out[by1:by2, bx1:bx2] = np.clip(blended, 0, 255).astype(np.uint8)
    else:
        out = swapped

    out_p.parent.mkdir(parents=True, exist_ok=True)
    # 沙箱实测：这个 venv 子进程能写 temp，写 Desktop/workspace 会被拒 ⇒ 先落 temp 再尝试搬运
    import shutil
    import tempfile
    import time as _time

    staging = pathlib.Path(tempfile.gettempdir()) / f"face_lock_{int(_time.time())}.png"
    if not _safe_write(staging, out):
        print(json.dumps({"ok": False, "status": "write_failed",
                          "tried": [str(out_p), str(staging)]}, ensure_ascii=False))
        return 2
    final = staging
    try:
        shutil.copyfile(staging, out_p)
        final = out_p
    except Exception:                                # noqa: BLE001
        pass                                     # 搬不过去就用 staging，回执里如实标

    # 验证：贴完再检一次脸，算与原锚脸的相似度
    f_out = fa.get(out)  # noqa: 用内存图，不读盘
    cos = 0.0
    if f_out:
        # 双人图不能取「最大脸」——那可能是另一个人（实测把男主脸拿去比女主锚脸，cos=0.05）。
        # 按与本次被换脸的中心最近来认人。
        _tx = (dst_face.bbox[0] + dst_face.bbox[2]) / 2.0
        _ty = (dst_face.bbox[1] + dst_face.bbox[3]) / 2.0
        ref = min(f_out, key=lambda f: ((f.bbox[0] + f.bbox[2]) / 2.0 - _tx) ** 2
                  + ((f.bbox[1] + f.bbox[3]) / 2.0 - _ty) ** 2)
        cos = _cos(ref.normed_embedding, src_face.normed_embedding)

    ok = bool(final.is_file()) and cos >= a.min_cos
    res = {
        "ok": ok, "out": str(final), "requested_out": str(out_p),
        "staged": str(final) != str(out_p),
        "bytes": final.stat().st_size if final.is_file() else 0,
        "cos": round(cos, 4), "min_cos": a.min_cos,
        "faces_in_base": len(f_dst), "faces_in_anchor": len(f_src),
        "blend": a.blend, "feather": a.feather, "face_order": a.face_order,
        "engine": "insightface inswapper_128 + LAB 融合",
        "note": "相似度过线才算保脸成功" if ok else "相似度未过线，不算保住",
    }
    print(json.dumps(res, ensure_ascii=False))
    return 0 if ok else 4


if __name__ == "__main__":
    sys.exit(main())


