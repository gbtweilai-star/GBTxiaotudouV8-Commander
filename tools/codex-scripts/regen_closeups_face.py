# -*- coding: utf-8 -*-
"""重出近景/特写镜头：正脸+主光打亮（眉毛五官清晰）→ 贴锚脸 → 过闸。

主人令 2026-11-28：主角脸和眉毛要清晰可见。
夜景逆光剪影脸在阴影里糊成一团，超分救不了暗部，必须从出图源头重出。

只处理近景镜头 cut08/09/20/23/27/28；每个用新打光 prompt 重出底图，
再贴 yefeng 锚脸，cos>=0.60 过闸。输出 cutNN_face.png。
"""
from __future__ import annotations

import json
import pathlib
import subprocess
import time

ROOT = pathlib.Path(r"C:\Users\ADMIN\Desktop\GBTxiaotudouV8-Commander")
KF = ROOT / "state" / "ep_keyframes" / "ep01"
FACE = pathlib.Path(r"C:\Users\ADMIN\Desktop\ComfyUI-aki\ComfyUI-aki-v3.2\ComfyUI\input\yefeng_malelead.png")
PY = r"C:\Python312\python.exe"
FACE_LOCK = ROOT / "tools" / "codex-scripts" / "face_lock.py"
CLOSE_CUTS = [8, 9, 20, 23, 27, 28]

LIGHT_PROMPT = (
    "close-up portrait of a young Chinese swordsman, SHORT cropped hair with shaved sides, "
    "NOT a topknot, NOT long hair, FACING CAMERA DIRECTLY, "
    "soft warm key light illuminating the face from the front, EVEN LIGHTING ON FACE, "
    "eyebrows clearly visible and distinct, eyes sharp with catchlight, defined nose bridge, "
    "clear lips, no shadow covering face, no backlight, no silhouette, "
    "white ancient robe, 85mm lens, shallow depth of field, photorealistic"
)


def run(a, **kw):
    return subprocess.run(a, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", **kw)


def main() -> int:
    rows = []
    for n in CLOSE_CUTS:
        base = KF / f"cut{n:02d}_facebase.png"
        final = KF / f"cut{n:02d}_face.png"
        t0 = time.time()
        payload = json.dumps({"op": "direct", "inputs": {
            "intent": LIGHT_PROMPT, "out": str(base), "size": "1024x1536"}}, ensure_ascii=False)
        r = run([PY, str(ROOT / "tools" / "codex-scripts" / "five-dim.py"),
                 "cap", "comfy_native", payload, "--full"])
        i = r.stdout.find("{")
        info = json.loads(r.stdout[i:]) if i >= 0 else {}
        gen = (info.get("result") or {}).get("result") or {}
        ok_img = bool(gen.get("ok")) and base.is_file()
        print(f"[cut{n:02d}] 出图 ok={ok_img} {gen.get('bytes')} bytes", flush=True)
        if not ok_img:
            rows.append({"cut": n, "ok": False, "stage": "image"}); continue

        # 贴锚脸（主 python insightface 已可用）
        rf = run([PY, str(FACE_LOCK), "--base", str(base), "--face", str(FACE),
                  "--out", str(final), "--json"])
        jl = [x for x in rf.stdout.splitlines() if x.strip().startswith("{")]
        if not jl:
            print(f"[cut{n:02d}] 贴脸无回执", flush=True)
            rows.append({"cut": n, "ok": False, "stage": "face"}); continue
        j = json.loads(jl[-1])
        cos = j.get("cos")
        ok = bool(j.get("ok")) and isinstance(cos, (int, float)) and cos >= 0.60
        staged = j.get("out")
        if staged and pathlib.Path(staged).is_file() and staged != str(final):
            try:
                import shutil
                shutil.copyfile(staged, final)
            except Exception:
                pass
        print(f"[cut{n:02d}] 贴脸 ok={ok} cos={cos} ({time.time()-t0:.0f}s)", flush=True)
        rows.append({"cut": n, "ok": ok, "cos": cos, "final": str(final)})

    report = KF / "face_clear_report.json"
    report.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    good = [r for r in rows if r.get("ok")]
    print(f"=== 完成 {len(good)}/{len(rows)} -> {report} ===", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
