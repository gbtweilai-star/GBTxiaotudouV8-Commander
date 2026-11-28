# -*- coding: utf-8 -*-
"""agnes 视频队列低频探活：通了立刻提交一个镜头并记录，不通就按节奏再试。
不轰炸队列（每 4 分钟一次），成功即写结果文件并退出。
"""
import json
import pathlib
import time
import urllib.error
import urllib.request

CFG = r"C:\Users\ADMIN\Desktop\ComfyUI-aki\ComfyUI-aki-v3.2\ComfyUI\custom_nodes\agnes-cloud\agnes_config.json"
OUT = pathlib.Path(r"C:\Users\ADMIN\Desktop\GBTxiaotudouV8-Commander\state\comfy_native\video_probe.json")
INTERVAL = 240          # 4 分钟一次
MAX_ROUNDS = 40         # 最多约 2.7 小时

PROMPT = (
    "cinematic medium shot: a young Chinese swordsman in white ancient robe, hair in high topknot, "
    "draws his long sword on a temple rooftop at night. Moonlight rim-light, robe and hair moving in wind, "
    "slow deliberate motion, shallow depth of field, 85mm lens, film grain, 24fps cinematic"
)


def conf():
    d = json.loads(open(CFG, encoding="utf-8").read())
    return d["base_url"].rstrip("/"), d["api_key"]


def try_submit(model):
    base, key = conf()
    body = json.dumps({"model": model, "prompt": PROMPT, "mode": "text", "size": "720P"}).encode()
    req = urllib.request.Request(
        base + "/videos", data=body, method="POST",
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return {"ok": True, "data": json.loads(r.read().decode())}
    except urllib.error.HTTPError as e:
        txt = ""
        try:
            txt = e.read().decode()[:300]
        except Exception:
            pass
        return {"ok": False, "code": e.code, "detail": txt}
    except Exception as e:
        return {"ok": False, "err": f"{type(e).__name__}: {e}"}


def main():
    for i in range(1, MAX_ROUNDS + 1):
        rec = {"round": i, "at": time.strftime("%Y-%m-%dT%H:%M:%S")}
        got = False
        for model in ("agnes-video-2.5-flash", "agnes-video-2.5"):
            r = try_submit(model)
            rec[model] = r
            if r.get("ok"):
                rec["winner"] = model
                got = True
                break
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[round {i}] ok={got} {json.dumps(rec, ensure_ascii=False)[:200]}", flush=True)
        if got:
            print("SUCCESS", flush=True)
            return 0
        if i < MAX_ROUNDS:
            time.sleep(INTERVAL)
    print("GAVE_UP", flush=True)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
