# -*- coding: utf-8 -*-
"""按 storyboard 逐镜批量提交 agnes t2v，生成该集的真动态底片。

为什么必须带排队：agnes 视频队列经常 503 video_queue_full，低频重试才不炸队列。
每镜提交后记 task_id；全部提交完（或中途断）可再跑 --download 只做拉片。

用法：
  python tools/codex-scripts/batch_t2v.py --ep 1                 # 逐镜提交（队列满就等）
  python tools/codex-scripts/batch_t2v.py --ep 1 --download       # 只拉已提交的
  python tools/codex-scripts/batch_t2v.py --ep 1 --limit 3        # 先做 3 镜
"""
from __future__ import annotations

import argparse
import json
import pathlib
import time
import urllib.error
import urllib.request

ROOT = pathlib.Path(r"C:\Users\ADMIN\Desktop\GBTxiaotudouV8-Commander")
NOVEL = pathlib.Path(r"C:\Users\ADMIN\Desktop\九道神龙诀")
STORYBOARD = NOVEL / "九道神龙诀-storyboard.json"
CFG = pathlib.Path(
    r"C:\Users\ADMIN\Desktop\ComfyUI-aki\ComfyUI-aki-v3.2\ComfyUI\custom_nodes\agnes-cloud\agnes_config.json"
)

# 角色外貌锁定（禁项写死，防发型漂）
LOCK = {
    "C01": "a young Chinese swordsman, SHORT cropped hair with shaved sides, "
           "absolutely NOT a topknot, NOT long hair, wearing plain white ancient robe",
    "C02": "a young Chinese woman, long black hair in a low bun, white hanfu with embroidered collar",
    "C03": "a middle-aged Chinese man with thin beard, black robe, tall crown with hairpin",
}

MOTION = (
    "cinematic motion: natural breathing and weight shift, robe and hair moving with wind, "
    "slow deliberate choreography, subtle handheld camera drift, 24fps film motion, "
    "no morphing limbs, no extra fingers, feet on ground, consistent costume"
)

LIGHT = (
    "shot on ARRI Alexa 35, anamorphic prime lens, three-point lighting "
    "(warm practical key from camera-left, cool 3:1 fill, strong rim/backlight), "
    "atmospheric haze with volumetric shafts, teal-and-orange grade, gentle halation, "
    "35mm grain, 8k photoreal, no text, no watermark, no modern objects"
)


def conf():
    d = json.loads(CFG.read_text(encoding="utf-8"))
    return d["base_url"].rstrip("/"), d["api_key"]


def load_cuts(ep: int):
    sb = json.loads(STORYBOARD.read_text(encoding="utf-8"))
    for e in sb["episodes"]:
        if int(e.get("ep", 0)) == ep:
            out = []
            for seg in e["segments"]:
                for c in seg["cuts"]:
                    out.append(c)
            return out
    return []


def build_prompt(cut: dict) -> str:
    chars = cut.get("characters") or ["C01"]
    lock = LOCK.get(chars[0], LOCK["C01"])
    frame = (cut.get("frame") or "").strip("。 ")
    size = cut.get("size") or "medium"
    camera = cut.get("camera") or "Static Shot"
    lens = cut.get("lens") or "50mm"
    return (
        f"{size} shot, camera: {camera}, lens: {lens}. "
        f"{frame}. "
        f"Subject: {lock}. "
        f"{MOTION}. {LIGHT}."
    )


def post(path: str, body: dict, timeout=90):
    base, key = conf()
    req = urllib.request.Request(
        base + path,
        data=json.dumps(body, ensure_ascii=False).encode(),
        method="POST",
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return {"ok": True, "data": json.loads(r.read().decode())}
    except urllib.error.HTTPError as e:
        try:
            t = e.read().decode()[:300]
        except Exception:
            t = ""
        return {"ok": False, "code": e.code, "detail": t}
    except Exception as e:
        return {"ok": False, "err": f"{type(e).__name__}: {e}"}


def get(path: str, timeout=60):
    base, key = conf()
    req = urllib.request.Request(base + path, headers={"Authorization": f"Bearer {key}"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return {"ok": True, "data": json.loads(r.read().decode())}
    except urllib.error.HTTPError as e:
        return {"ok": False, "code": e.code}
    except Exception as e:
        return {"ok": False, "err": str(e)}


def find_url(o):
    if isinstance(o, str):
        return o if o.startswith("http") and ".mp4" in o else None
    if isinstance(o, dict):
        for k in ("url", "video_url", "output_url", "download_url"):
            v = o.get(k)
            if isinstance(v, str) and v.startswith("http"):
                return v
        for v in o.values():
            u = find_url(v)
            if u:
                return u
    if isinstance(o, list):
        for v in o:
            u = find_url(v)
            if u:
                return u
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ep", type=int, default=1)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--download", action="store_true")
    ap.add_argument("--max-wait-rounds", type=int, default=90, help="单镜排队最多等多少轮")
    ap.add_argument("--wait-sec", type=int, default=60)
    a = ap.parse_args()

    cuts = load_cuts(a.ep)
    if not cuts:
        print("[ERR] 没有分镜")
        return 2
    outdir = ROOT / "state" / "t2v" / f"ep{a.ep:02d}"
    outdir.mkdir(parents=True, exist_ok=True)
    ledger = outdir / "tasks.json"
    tasks = json.loads(ledger.read_text(encoding="utf-8")) if ledger.is_file() else {}
    print(f"第{a.ep}集 {len(cuts)} 镜；已有记录 {len(tasks)} 条")

    sel = cuts[: a.limit] if a.limit else cuts

    if not a.download:
        for i, cut in enumerate(sel, start=1):
            key = f"cut{i:02d}"
            if tasks.get(key, {}).get("task_id"):
                print(f"[{key}] 已有 task，跳过")
                continue
            prompt = build_prompt(cut)
            got = None
            for r in range(1, a.max_wait_rounds + 1):
                resp = post("/videos", {"model": "agnes-video-2.5-flash",
                                        "prompt": prompt, "mode": "text", "size": "720P"})
                if resp.get("ok"):
                    d = resp["data"]
                    got = {"task_id": d.get("task_id") or d.get("id"),
                           "status": d.get("status"), "prompt": prompt[:300],
                           "at": time.strftime("%Y-%m-%dT%H:%M:%S")}
                    print(f"[{key}] 提交成功 task={got['task_id']} status={got['status']}", flush=True)
                    break
                code = resp.get("code")
                detail = str(resp.get("detail") or resp.get("err"))[:120]
                print(f"[{key}] 第{r}轮未成功 code={code} {detail}", flush=True)
                if code == 403:
                    print(f"[{key}] 403（额度/权限），停手", flush=True)
                    tasks[key] = {"error": "403", "detail": detail}
                    ledger.write_text(json.dumps(tasks, ensure_ascii=False, indent=2), encoding="utf-8")
                    return 3
                time.sleep(a.wait_sec)
            tasks[key] = got or {"error": "queue_timeout"}
            ledger.write_text(json.dumps(tasks, ensure_ascii=False, indent=2), encoding="utf-8")
            time.sleep(3)

    # 拉片
    print("=== 拉片 ===", flush=True)
    okc = 0
    for key, rec in list(tasks.items()):
        if not rec.get("task_id"):
            continue
        dest = outdir / f"{key}.mp4"
        if dest.is_file() and dest.stat().st_size > 10000:
            okc += 1
            continue
        r = get(f"/videos/{rec['task_id']}")
        if not r.get("ok"):
            print(f"[{key}] 查询失败 {r.get('code')}", flush=True)
            continue
        d = r["data"]
        st = str(d.get("status") or "").lower() if isinstance(d, dict) else ""
        url = find_url(d)
        if url and st in ("completed", "succeeded", "success", "done"):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "gbt/1.0"})
                with urllib.request.urlopen(req, timeout=600) as resp:
                    data = resp.read()
                dest.write_bytes(data)
                okc += 1
                print(f"[{key}] 下载 {len(data)} bytes", flush=True)
            except Exception as e:
                print(f"[{key}] 下载失败 {e}", flush=True)
        else:
            print(f"[{key}] status={st or '?'} 还没好", flush=True)

    print(f"=== 已有成片 {okc} 条 -> {outdir} ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
