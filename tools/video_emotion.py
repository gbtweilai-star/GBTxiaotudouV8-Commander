"""视频表情/情绪分析：YuNet 找人脸 → FER+ 官方 ONNX 判 8 类情绪。

全部开源、零付费、纯 CPU：
  · 人脸检测：OpenCV YuNet（opencv_zoo 官方，0.22MB）
  · 表情分类：ONNX Model Zoo 官方 `emotion-ferplus-8.onnx`（33.42MB，8 类 FER+）

为什么换掉 deepface 那个 5.67MB 件（实测记录）：
  它对全黑/全白/随机输入都输出 one-hot（raw 全 0/1），对内容几乎无反应，
  且三种归一化都退化到均匀分布 conf=0.31 ⇒ 导出件本身是坏的，不是预处理问题。
  FER+ 输出真实连续 logits，极端输入各有不同响应，才是活的模型。

本机约束（实测）：无 CUDA、总内存 7.39GB ⇒ 只能走 ONNX 轻量件。

用法：
  python tools/video_emotion.py <视频> [帧数]
  python tools/video_emotion.py <视频> --report      # 只出挑错报告
"""
import pathlib
import subprocess
import sys
import tempfile

import cv2
import numpy as np
import onnxruntime as ort

ROOT = pathlib.Path(r"C:\Users\ADMIN\Desktop\GBTxiaotudouV8-Commander")
EMO_MODEL = ROOT / "state" / "models" / "emotion" / "emotion-ferplus-8.onnx"
DET_MODEL = ROOT / "state" / "models" / "emotion" / "face_detection_yunet_2023mar.onnx"

# FER+ 官方 8 类顺序（emotion-ferplus-8 文档口径）
LABELS = ["neutral", "happiness", "surprise", "sadness",
          "anger", "disgust", "fear", "contempt"]
CN = {"neutral": "中性", "happiness": "喜", "surprise": "惊", "sadness": "哀",
      "anger": "怒", "disgust": "厌", "fear": "惧", "contempt": "蔑"}


def duration(v):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "default=nw=1:nk=1", v], capture_output=True, text=True)
    return float((r.stdout or "0").strip() or 0)


def grab(v, ts, out):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "%.3f" % ts, "-i", v,
                    "-frames:v", "1", str(out)], capture_output=True, timeout=120)
    return out.is_file() and out.stat().st_size > 0


def emotion_from_crop(sess, crop):
    """把人脸裁片判成 8 类概率。FER+ 要 64x64 灰度、0-255 float。"""
    g = cv2.cvtColor(cv2.resize(crop, (64, 64)), cv2.COLOR_BGR2GRAY).astype(np.float32)
    x = g.reshape(1, 1, 64, 64)
    y = sess.run(None, {sess.get_inputs()[0].name: x})[0][0]
    e = np.exp(y - y.max())
    return e / e.sum()


def analyze(video, n=8, verbose=True):
    dur = duration(video)
    if dur <= 0:
        return {"ok": False, "why": "读不到时长"}
    sess = ort.InferenceSession(str(EMO_MODEL), providers=["CPUExecutionProvider"])
    det = cv2.FaceDetectorYN.create(str(DET_MODEL), "", (320, 320), 0.5, 0.3, 50)
    td = pathlib.Path(tempfile.mkdtemp(prefix="gbt_emo3_"))
    rows, missed = [], 0
    if verbose:
        print("片长 %.1fs，抽 %d 帧" % (dur, n))
        print("%-8s %-6s %-8s %-42s %s" % ("时间", "脸数", "主情绪", "八类概率", "置信"))
        print("-" * 96)
    for i in range(n):
        ts = round((i + 0.5) * dur / n, 2)
        f = td / ("f%02d.png" % i)
        if not grab(video, ts, f):
            continue
        img = cv2.imread(str(f))
        if img is None:
            continue
        h, w = img.shape[:2]
        det.setInputSize((w, h))
        _, faces = det.detect(img)
        if faces is None or len(faces) == 0:
            missed += 1
            if verbose:
                print("%-8s %-6s %-8s %-42s %s" % ("%.1fs" % ts, 0, "-", "-", "没检到脸"))
            continue
        best = max(faces, key=lambda f2: f2[-1])
        x1, y1, fw, fh = [int(t) for t in best[:4]]
        x1, y1 = max(0, x1), max(0, y1)
        crop = img[y1:y1 + fh, x1:x1 + fw]
        if crop.size == 0:
            missed += 1
            continue
        p = emotion_from_crop(sess, crop)
        top = int(p.argmax())
        rows.append({"ts": ts, "emotion": LABELS[top], "cn": CN[LABELS[top]],
                     "conf": round(float(p[top]), 3),
                     "det": round(float(best[-1]), 3),
                     "probs": {LABELS[k]: round(float(p[k]), 3) for k in range(8)}})
        if verbose:
            probs = " ".join("%s%.2f" % (LABELS[k][:4], p[k]) for k in range(8))
            print("%-8s %-6s %-8s %-42s %s" % ("%.1fs" % ts, len(faces), CN[LABELS[top]],
                                               probs, "conf=%.2f det=%.2f"
                                               % (p[top], best[-1])))
    out = {"ok": bool(rows), "duration_s": round(dur, 2), "sampled": n,
           "detected": len(rows), "missed": missed, "track": rows}
    if rows:
        out["arc"] = " → ".join("%s(%.1fs)" % (r["cn"], r["ts"]) for r in rows)
        out["avg_conf"] = round(sum(r["conf"] for r in rows) / len(rows), 3)
        out["dominant"] = max(set(r["cn"] for r in rows),
                              key=lambda c: sum(1 for r in rows if r["cn"] == c))
        if verbose:
            print("\n情绪轨迹：", out["arc"])
            print("平均置信：%.2f | 主导情绪：%s | 检出 %d/%d 帧"
                  % (out["avg_conf"], out["dominant"], len(rows), n))
        # 挑错：置信过低 / 表情全程无变化 / 漏检过多
        probs_list = []
        if out["avg_conf"] < 0.5:
            probs_list.append({"severity": "高",
                               "problem": "表情判定平均置信仅 %.2f，脸部信息不足（逆光/剪影/太小/侧脸）"
                                          % out["avg_conf"],
                               "fix": "补面部主光或拉近景；避免全程剪影脸"})
        emotions = set(r["cn"] for r in rows)
        if len(emotions) == 1 and len(rows) >= 4:
            probs_list.append({"severity": "中",
                               "problem": "全片只有一个表情（%s），情绪无变化，表演平淡"
                                          % list(emotions)[0],
                               "fix": "按剧情给情绪节拍：惊→惧→怒→哀 至少两次变化"})
        if missed >= max(2, n // 3):
            probs_list.append({"severity": "中",
                               "problem": "%d/%d 帧检不到人脸，表情无法评估" % (missed, n),
                               "fix": "检查构图（脸太小/背对镜头）；关键台词镜头给正脸近景"})
        out["problems"] = probs_list
    return out


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    video = args[0] if args else \
        r"C:\Users\ADMIN\Desktop\九道神龙诀\作品\九道神龙诀_EP1_清晰脸版.mp4"
    n = 8
    for a in args[1:]:
        if a.isdigit():
            n = int(a)
    r = analyze(video, n)
    if r.get("problems"):
        print("\n=== 挑错（这才是能指导修改的部分）===")
        for p in r["problems"]:
            print("  [%s] %s" % (p["severity"], p["problem"]))
            print("       → %s" % p["fix"])
    else:
        print("\n没发现明显表情/连贯问题（判据见 tools/video_emotion.py）")


if __name__ == "__main__":
    main()
