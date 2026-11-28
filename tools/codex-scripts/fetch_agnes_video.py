# -*- coding: utf-8 -*-
"""轮询 agnes 视频任务并下载成片。

用法：python tools/codex-scripts/fetch_agnes_video.py --task task_xxx --out path.mp4
"""
from __future__ import annotations

import argparse
import json
import pathlib
import time
import urllib.error
import urllib.request

CFG = r"C:\Users\ADMIN\Desktop\ComfyUI-aki\ComfyUI-aki-v3.2\ComfyUI\custom_nodes\agnes-cloud\agnes_config.json"


def conf():
    d = json.loads(open(CFG, encoding="utf-8").read())
    return d["base_url"].rstrip("/"), d["api_key"]


def get(path: str, timeout=60):
    base, key = conf()
    req = urllib.request.Request(base + path, headers={"Authorization": f"Bearer {key}"})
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


def find_url(obj) -> str | None:
    """在响应里找视频地址。"""
    if isinstance(obj, str):
        return obj if obj.startswith("http") and (".mp4" in obj or "video" in obj) else None
    if isinstance(obj, dict):
        for k in ("url", "video_url", "output_url", "result_url", "download_url", "file_url"):
            v = obj.get(k)
            if isinstance(v, str) and v.startswith("http"):
                return v
        for v in obj.values():
            u = find_url(v)
            if u:
                return u
    if isinstance(obj, list):
        for v in obj:
            u = find_url(v)
            if u:
                return u
    return None


def status_of(obj) -> str:
    if isinstance(obj, dict):
        for k in ("status", "state", "task_status"):
            v = obj.get(k)
            if isinstance(v, str):
                return v.lower()
        for v in obj.values():
            s = status_of(v)
            if s:
                return s
    return ""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--rounds", type=int, default=60)
    ap.add_argument("--interval", type=int, default=10)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    done_states = {"completed", "succeeded", "success", "done", "finished"}
    bad_states = {"failed", "error", "cancelled", "canceled"}

    last = None
    for i in range(1, a.rounds + 1):
        r = get(f"/videos/{a.task}")
        if not r.get("ok"):
            # 换一个端点再试
            r2 = get(f"/tasks/{a.task}")
            r = r2 if r2.get("ok") else r
        if not r.get("ok"):
            print(f"[{i}] 查询失败: {r.get('code') or r.get('err')} {str(r.get('detail'))[:120]}", flush=True)
            time.sleep(a.interval)
            continue
        d = r["data"]
        last = d
        st = status_of(d)
        url = find_url(d)
        progress = None
        if isinstance(d, dict):
            progress = d.get("progress") or (d.get("data") or {}).get("progress") if isinstance(d.get("data"), dict) else None
        print(f"[{i}] status={st or '?'} progress={progress} url={'yes' if url else 'no'}", flush=True)
        if st in bad_states:
            print(json.dumps({"ok": False, "status": st, "raw": d}, ensure_ascii=False)[:800])
            return 3
        if url and (st in done_states or not st):
            out = pathlib.Path(a.out)
            out.parent.mkdir(parents=True, exist_ok=True)
            req = urllib.request.Request(url, headers={"User-Agent": "gbt-tianzhen/1.0"})
            with urllib.request.urlopen(req, timeout=600) as resp:
                data = resp.read()
            out.write_bytes(data)
            res = {"ok": True, "out": str(out), "bytes": len(data), "status": st, "url": url}
            print(json.dumps(res, ensure_ascii=False))
            return 0
        if st in done_states and not url:
            print(json.dumps({"ok": False, "status": st, "why": "完成但没找到视频地址", "raw": d},
                             ensure_ascii=False)[:900])
            return 4
        time.sleep(a.interval)

    print(json.dumps({"ok": False, "status": "timeout", "last": last}, ensure_ascii=False)[:800])
    return 5


if __name__ == "__main__":
    raise SystemExit(main())
