# -*- coding: utf-8 -*-
"""face_emotion —— 视频/图片的**表情与情绪**分析（全开源、纯 CPU、零付费）。

2026-11-28 主人令补齐：「要能知道自己做出来的视频哪里问题、哪里做得不好才懂得调整修饰」。
原生视觉矩阵里原本**没有任何表情/情绪能力**（读=ocr/定位，懂=图文，找=detect/segment/pose/track，
造=t2i/img_edit，全都不认情绪）。

两个开源件（都实测过，非只看文档）：
  · 人脸检测：OpenCV **YuNet**（opencv_zoo 官方，0.22MB）—— 侧脸/逆光比 Haar 稳得多
  · 表情分类：ONNX Model Zoo 官方 **emotion-ferplus-8.onnx**（33.42MB，FER+ 8 类）
    实测：全黑/全白/随机输入得到不同连续 logits（活着）；
    对比 deepface 那个 5.67MB 件——对任意输入都吐 one-hot、三种归一化都退化到 conf=0.31，
    是坏导出件，已弃用（记在这里防以后又捡回来）。

能力边界（如实）：
  · 只判**静态表情类别 + 置信**，不判"演戏好不好"；演技评价要叠剧情上下文，那是导演层的活。
  · 逆光/剪影/脸太小/背对镜头会检不到脸（EP1 实测 8 帧漏 3 帧），漏检率会如实报出来。
  · 本机无 CUDA，纯 CPU：8 帧约 3-6 秒。
"""
import pathlib
import subprocess
import tempfile

import cv2
import numpy as np

# 本文件在 gbt_allinone/ 下 ⇒ 仓库根是 parents[1]（parents[2] 会算到 Desktop，实测踩到）
ROOT = pathlib.Path(__file__).resolve().parents[1]
MODEL_DIR = ROOT / "state" / "models" / "emotion"
EMO_MODEL = MODEL_DIR / "emotion-ferplus-8.onnx"
DET_MODEL = MODEL_DIR / "face_detection_yunet_2023mar.onnx"

# FER+ 官方 8 类顺序
LABELS = ["neutral", "happiness", "surprise", "sadness",
          "anger", "disgust", "fear", "contempt"]
CN = {"neutral": "中性", "happiness": "喜", "surprise": "惊", "sadness": "哀",
      "anger": "怒", "disgust": "厌", "fear": "惧", "contempt": "蔑"}

_SESS = None


def _models_ok() -> dict:
    return {"emos": EMO_MODEL.is_file(), "det": DET_MODEL.is_file(),
            "emo_mb": round(EMO_MODEL.stat().st_size / 1024 / 1024, 2) if EMO_MODEL.is_file() else 0,
            "det_kb": round(DET_MODEL.stat().st_size / 1024, 1) if DET_MODEL.is_file() else 0}


def _sess():
    global _SESS
    if _SESS is None:
        import onnxruntime as ort
        _SESS = ort.InferenceSession(str(EMO_MODEL), providers=["CPUExecutionProvider"])
    return _SESS


def _duration(v: str) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "default=nw=1:nk=1", v], capture_output=True, text=True)
    try:
        return float((r.stdout or "0").strip() or 0)
    except ValueError:
        return 0.0


def _grab(v: str, ts: float, out: pathlib.Path) -> bool:
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "%.3f" % ts, "-i", v,
                    "-frames:v", "1", str(out)], capture_output=True, timeout=120)
    return out.is_file() and out.stat().st_size > 0


def _probs(crop) -> np.ndarray:
    g = cv2.cvtColor(cv2.resize(crop, (64, 64)), cv2.COLOR_BGR2GRAY).astype(np.float32)
    y = _sess().run(None, {_sess().get_inputs()[0].name: g.reshape(1, 1, 64, 64)})[0][0]
    e = np.exp(y - y.max())
    return e / e.sum()


def status() -> dict:
    m = _models_ok()
    return {"ok": m["emos"] and m["det"], "cap": "face_emotion",
            "models": m, "labels": LABELS,
            "ops": ["status", "image", "video"],
            "engine": "OpenCV YuNet + ONNX FER+（开源，纯 CPU）",
            "why": "原生视觉原本没有表情/情绪能力；此为开源补齐件",
            "missing": [] if (m["emos"] and m["det"]) else
                       ["state/models/emotion/emotion-ferplus-8.onnx",
                        "state/models/emotion/face_detection_yunet_2023mar.onnx"]}


def image(path: str) -> dict:
    """一张图 → 每张脸的情绪。"""
    p = pathlib.Path(str(path)).expanduser()
    if not p.is_file():
        return {"ok": False, "status": "not_found", "path": str(p)}
    m = _models_ok()
    if not (m["emos"] and m["det"]):
        return {"ok": False, "status": "needs_dependency", "missing": status()["missing"]}
    img = cv2.imread(str(p))
    if img is None:
        return {"ok": False, "status": "decode_failed", "path": str(p)}
    h, w = img.shape[:2]
    det = cv2.FaceDetectorYN.create(str(DET_MODEL), "", (w, h), 0.5, 0.3, 50)
    det.setInputSize((w, h))
    _, faces = det.detect(img)
    out = []
    if faces is not None:
        for f in faces:
            x1, y1, fw, fh = [int(t) for t in f[:4]]
            x1, y1 = max(0, x1), max(0, y1)
            crop = img[y1:y1 + fh, x1:x1 + fw]
            if crop.size == 0:
                continue
            pr = _probs(crop)
            top = int(pr.argmax())
            out.append({"emotion": LABELS[top], "cn": CN[LABELS[top]],
                        "conf": round(float(pr[top]), 3), "det": round(float(f[-1]), 3),
                        "box": [x1, y1, fw, fh],
                        "probs": {LABELS[k]: round(float(pr[k]), 3) for k in range(8)}})
    return {"ok": bool(out), "op": "image", "path": str(p), "faces": len(out), "results": out}


def video(path: str, frames: int = 8) -> dict:
    """一段视频 → 全片均匀抽帧的情绪轨迹 + 挑错清单。"""
    p = pathlib.Path(str(path)).expanduser()
    if not p.is_file():
        return {"ok": False, "status": "not_found", "path": str(p)}
    m = _models_ok()
    if not (m["emos"] and m["det"]):
        return {"ok": False, "status": "needs_dependency", "missing": status()["missing"]}
    dur = _duration(str(p))
    if dur <= 0:
        return {"ok": False, "status": "decode_failed", "why": "读不到时长"}
    n = max(2, int(frames))
    det = cv2.FaceDetectorYN.create(str(DET_MODEL), "", (320, 320), 0.5, 0.3, 50)
    td = pathlib.Path(tempfile.mkdtemp(prefix="gbt_fe_"))
    rows, missed = [], 0
    for i in range(n):
        ts = round((i + 0.5) * dur / n, 2)      # 全片均匀（不是只抽片头）
        f = td / ("f%02d.png" % i)
        if not _grab(str(p), ts, f):
            continue
        img = cv2.imread(str(f))
        if img is None:
            continue
        h, w = img.shape[:2]
        det.setInputSize((w, h))
        _, faces = det.detect(img)
        if faces is None or len(faces) == 0:
            missed += 1
            continue
        best = max(faces, key=lambda x: x[-1])
        x1, y1, fw, fh = [int(t) for t in best[:4]]
        x1, y1 = max(0, x1), max(0, y1)
        crop = img[y1:y1 + fh, x1:x1 + fw]
        if crop.size == 0:
            missed += 1
            continue
        pr = _probs(crop)
        top = int(pr.argmax())
        rows.append({"ts": ts, "emotion": LABELS[top], "cn": CN[LABELS[top]],
                     "conf": round(float(pr[top]), 3), "det": round(float(best[-1]), 3),
                     "probs": {LABELS[k]: round(float(pr[k]), 3) for k in range(8)}})

    res = {"ok": bool(rows), "op": "video", "path": str(p),
           "duration_s": round(dur, 2), "sampled": n,
           "detected": len(rows), "missed": missed, "track": rows,
           "sampling": "uniform_by_duration",
           "coverage": "全片均匀（%.1fs 内取 %d 帧）" % (dur, n)}
    if not rows:
        res["status"] = "no_face"
        res["why"] = "全片没检出人脸（构图/逆光/背对镜头），表情无法评估"
        return res

    res["arc"] = " → ".join("%s(%.1fs)" % (r["cn"], r["ts"]) for r in rows)
    res["avg_conf"] = round(sum(r["conf"] for r in rows) / len(rows), 3)
    res["dominant"] = max(set(r["cn"] for r in rows),
                          key=lambda c: sum(1 for r in rows if r["cn"] == c))
    # 挑错：这才是"知道自己哪里做得不好"的部分
    probs = []
    if res["avg_conf"] < 0.5:
        probs.append({"severity": "高",
                      "problem": "表情判定平均置信仅 %.2f（脸部信息不足：逆光/剪影/脸太小/侧脸）"
                                 % res["avg_conf"],
                      "fix": "补面部主光或拉近景，避免关键台词镜头全程剪影"})
    if len(set(r["cn"] for r in rows)) == 1 and len(rows) >= 4:
        probs.append({"severity": "中",
                      "problem": "全片只有一个表情（%s），情绪无起伏，表演平淡" % res["dominant"],
                      "fix": "按剧情给情绪节拍：惊→惧→怒→哀，至少两次变化"})
    if missed >= max(2, n // 3):
        probs.append({"severity": "中",
                      "problem": "%d/%d 帧检不到人脸，表情无法评估" % (missed, n),
                      "fix": "检查构图（脸太小/背对镜头）；关键台词镜头给正脸近景"})
    res["problems"] = probs
    return res


def run(op: str = "status", **kw) -> dict:
    op = (op or "status").strip().lower()
    if op == "status":
        return status()
    if op in ("image", "img", "photo"):
        return image(kw.get("path") or kw.get("image") or "")
    if op in ("video", "vid", "film"):
        return video(kw.get("path") or kw.get("video") or "",
                     int(kw.get("frames") or kw.get("max_frames") or 8))
    return {"ok": False, "status": "user_error",
            "why": "未知 op：%s" % op, "ops": ["status", "image", "video"]}


__all__ = ["run", "status", "image", "video", "LABELS", "CN"]
