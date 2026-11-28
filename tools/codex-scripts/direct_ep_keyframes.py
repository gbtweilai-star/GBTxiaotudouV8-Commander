# -*- coding: utf-8 -*-
"""按 storyboard 逐镜驱动 GBT天真出关键帧，并锁死角色脸。

链路（主人令：以职业导演能力 + 云端算力驱动天真）：
  storyboard.json 的 cut.frame（已含景别/光/构图）
    → 叠加角色外貌锁定（防漂移）
    → comfy_native op=direct（云端大模型当导演 → 云端算力出底图）
    → face_lock 贴锚脸（宿主执行，cos 过 0.60 才算成）
    → 存 state/ep_keyframes/

用法：
  python tools/codex-scripts/direct_ep_keyframes.py --ep 1 --limit 3
  python tools/codex-scripts/direct_ep_keyframes.py --ep 1           # 全量
"""
from __future__ import annotations

import argparse
import json
import pathlib
import subprocess
import sys
import time

ROOT = pathlib.Path(r"C:\Users\ADMIN\Desktop\GBTxiaotudouV8-Commander")
NOVEL = pathlib.Path(r"C:\Users\ADMIN\Desktop\九道神龙诀")
STORYBOARD = NOVEL / "九道神龙诀-storyboard.json"
FIVE = ROOT / "tools" / "codex-scripts" / "five-dim.py"
FACE_PY = pathlib.Path(r"C:\Users\ADMIN\Desktop\九道神龙诀\.venv_face\Scripts\python.exe")
FACE_SC = ROOT / "tools" / "codex-scripts" / "face_lock.py"
AKI_INPUT = pathlib.Path(r"C:\Users\ADMIN\Desktop\ComfyUI-aki\ComfyUI-aki-v3.2\ComfyUI\input")
OUTDIR = ROOT / "state" / "ep_keyframes"

PY = sys.executable

# 角色外貌锁定（防漂移；与「角色身份锁定规范.md」一致）
CHAR_LOCK = {
    "C01": {
        "name": "夜风",
        "anchor": "yefeng_malelead.png",
        "look": ("a young Chinese swordsman, SHORT cropped hair with shaved sides (NOT a topknot, NOT long hair), "
                 "wearing plain white ancient robe, youthful resolute face"),
    },
    "C02": {
        "name": "花千牛",
        "anchor": "huqianniu_ref_baiyi.png",
        "look": ("a young Chinese woman, cold elegant beauty, long black hair in a low bun with loose strands, "
                 "wearing white hanfu with embroidered collar"),
    },
    "C03": {
        "name": "云闲",
        "anchor": "yunxian_villain.png",
        "look": ("a middle-aged Chinese man with a thin beard, wearing black robe and tall crown with hairpin, "
                 "sharp sinister gaze"),
    },
}

# 竖屏短剧：agnes 支持的竖版尺寸（1024x1536 = 2:3，最接近 9:16 且几乎不放大）
PORTRAIT_SIZE = "1024x1536"

STYLE_TAIL = (
    # —— 电影级摄影规格（2026-11-28 升级：从"氛围词"改成真实布光/机身/镜头/调色参数）——
    "shot on ARRI Alexa 35 with anamorphic prime lens, "
    "cinematic three-point lighting: warm practical key light from camera-left, "
    "soft cool fill at 3:1 ratio so shadows still hold detail, "
    "strong back/rim light separating subject from background, "
    "atmospheric haze with visible volumetric light shafts, "
    "teal-and-orange film LUT, gentle halation on specular highlights, "
    "35mm film grain, true blacks with lifted shadows, "
    "8K photoreal detail, subsurface scattering on skin, natural skin pores, "
    "no text, no watermark, no logo, no modern objects"
)


def load_cuts(ep: int):
    sb = json.loads(STORYBOARD.read_text(encoding="utf-8"))
    for e in sb["episodes"]:
        if int(e.get("ep", 0)) == ep:
            cuts = []
            for seg in e["segments"]:
                for c in seg["cuts"]:
                    cuts.append(c)
            return cuts, sb.get("globalConstraints") or []
    return [], []


def build_prompt(cut: dict) -> tuple[str, str]:
    """返回 (prompt, 主角色code)"""
    chars = cut.get("characters") or []
    main = chars[0] if chars else "C01"
    lock = CHAR_LOCK.get(main) or CHAR_LOCK["C01"]
    parts = [
        f"{cut.get('size','medium')} shot",
        f"camera: {cut.get('camera','Static Shot')}",
        f"lens: {cut.get('lens','50mm')}",
        cut.get("frame", "").strip("。 "),
        f"subject: {lock['look']}",
        STYLE_TAIL,
    ]
    return "，".join(p for p in parts if p), main


def run_direct(intent: str, out_png: pathlib.Path) -> dict:
    payload = json.dumps({"op": "direct", "inputs": {"intent": intent, "out": str(out_png),
                                                     "size": PORTRAIT_SIZE}}, ensure_ascii=False)
    p = subprocess.run([PY, str(FIVE), "cap", "comfy_native", payload, "--full"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
    raw = (p.stdout or "")
    i = raw.find("{")
    if i < 0:
        return {"ok": False, "err": "no-json", "tail": raw[-300:]}
    try:
        d = json.loads(raw[i:])
    except Exception as e:
        return {"ok": False, "err": f"parse:{e}"}
    return (d.get("result") or {}).get("result") or {}


def run_face(base: pathlib.Path, anchor: str, out_png: pathlib.Path) -> dict:
    face = AKI_INPUT / anchor
    if not face.is_file():
        return {"ok": False, "err": f"锚脸缺: {face}"}
    p = subprocess.run([str(FACE_PY), str(FACE_SC), "--base", str(base), "--face", str(face),
                        "--out", str(out_png), "--json"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900)
    lines = [l for l in (p.stdout or "").splitlines() if l.strip().startswith("{")]
    if not lines:
        return {"ok": False, "err": "no-json", "tail": (p.stderr or "")[-200:]}
    try:
        return json.loads(lines[-1])
    except Exception as e:
        return {"ok": False, "err": f"parse:{e}"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ep", type=int, default=1)
    ap.add_argument("--limit", type=int, default=0, help="只跑前 N 个镜头；0=全量")
    ap.add_argument("--from", dest="start", type=int, default=0)
    ap.add_argument("--with-face", action="store_true",
                    help="在本进程内顺带贴脸（沙箱下会失败；正常应由宿主循环执行 face_lock.py）")
    a = ap.parse_args()

    cuts, constraints = load_cuts(a.ep)
    if not cuts:
        print(f"[ERR] 第 {a.ep} 集没有镜头")
        return 2
    print(f"第 {a.ep} 集共 {len(cuts)} 个镜头；globalConstraints {len(constraints)} 条")

    epdir = OUTDIR / f"ep{a.ep:02d}"
    epdir.mkdir(parents=True, exist_ok=True)
    rows = []
    sel = cuts[a.start: (a.start + a.limit) if a.limit else None]

    for idx, cut in enumerate(sel, start=a.start + 1):
        t0 = time.time()
        prompt, main = build_prompt(cut)
        base = epdir / f"cut{idx:02d}_base.png"
        final = epdir / f"cut{idx:02d}.png"
        lock = CHAR_LOCK.get(main) or CHAR_LOCK["C01"]

        print(f"\n[cut {idx}] {main}({lock['name']}) {cut.get('size')} {cut.get('camera')}")
        r1 = run_direct(prompt, base)
        if not r1.get("ok"):
            print("  出图失败:", str(r1)[:200])
            rows.append({"cut": idx, "ok": False, "stage": "image", "err": str(r1)[:200]})
            continue
        print("  底图 ok", r1.get("bytes"), "bytes")

        rec = {"cut": idx, "image_ok": True, "main": main, "size": cut.get("size"),
               "base": str(base), "final": str(final), "anchor": lock["anchor"],
               "prompt": prompt[:240], "sec": round(time.time() - t0, 1)}

        if a.with_face:
            r2 = run_face(base, lock["anchor"], final)
            rec["cos"] = r2.get("cos")
            rec["face_ok"] = bool(r2.get("ok"))
            print(f"  贴脸 ok={rec['face_ok']} cos={rec['cos']}")
            staged = r2.get("out")
            if staged and pathlib.Path(staged).is_file() and staged != str(final):
                try:
                    import shutil
                    shutil.copyfile(staged, final)
                except Exception:
                    pass
        else:
            rec["face_pending"] = True
            print("  （贴脸待宿主执行）")
        rows.append(rec)

    report = epdir / "report.json"
    report.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    ok_imgs = [r for r in rows if r.get("image_ok")]
    print(f"\n=== 底图完成 {len(ok_imgs)}/{len(rows)} ；报告 {report} ===")

    # 给宿主一份可直接循环的待贴脸清单
    pending = [r for r in rows if r.get("face_pending")]
    if pending:
        pl = epdir / "face_pending.json"
        pl.write_text(json.dumps(pending, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"待贴脸 {len(pending)} 个 -> {pl}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
