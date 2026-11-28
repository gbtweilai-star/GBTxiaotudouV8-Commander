"""17-key 轮询池：抢 agnes 视频队列"""
import json, urllib.request, time, os, sys
# 编码守门（encoding-guard-check）：本脚本会印中文，中文 Windows cp936 会炸 ⇒ 入口强制 UTF-8。
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

BASE_DIR = r"C:\Users\ADMIN\Documents\deepseek-harness\default-workspace"
cfg = json.load(open(os.path.join(BASE_DIR, r"ComfyUI\custom_nodes\agnes-cloud\agnes_config.json"), encoding="utf-8"))
BASE, KEY = cfg["base_url"].rstrip("/"), cfg["api_key"]
shot = json.load(open(os.path.join(BASE_DIR, "_shot.json"), encoding="utf-8"))
keys = json.load(open(os.path.join(BASE_DIR, "_rich_keys.json"), encoding="utf-8"))

IMG = "https://res.qianlu.net/res/userdata/ud/release/2498113908/qianlu_api/1795727422196561.png"
AUDIO = "https://files.catbox.moe/23lt5i.mp3"
prompt = shot["prompt"] + ", she speaks softly to the camera with natural lip movement synced to the dialogue, subtle jaw motion, micro expressions while speaking, blinking naturally, lip-sync accurate"

payload = {"model":"agnes-video-2.5-flash","mode":"reference","prompt":prompt,
           "size":"720P","images":[IMG],"audios":[AUDIO]}

def post(path, p, key):
    req = urllib.request.Request(BASE+path, data=json.dumps(p).encode(),
        headers={"Authorization":"Bearer "+key,"Content-Type":"application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        try: return e.code, json.loads(e.read().decode())
        except: return e.code, {}

task_id = None
hit_key = None
import random
for rnd in range(1, 151):
    picks = random.sample(keys, min(3, len(keys)))
    for k in picks:
        code, d = post("/videos", payload, k)
        cs = d.get("code","")
        if code == 200 and not cs:
            task_id = d.get("id") or d.get("task_id")
            hit_key = k
            print(f"🎯 r{rnd} 命中 key={k[:12]} task={task_id}", flush=True)
            break
        if cs == "video_queue_full":
            print(f"  r{rnd} key={k[:12]} 队列满", flush=True)
        elif cs == "insufficient_user_quota":
            print(f"  r{rnd} key={k[:12]} 额度不足", flush=True)
        else:
            print(f"  r{rnd} key={k[:12]} {cs}", flush=True)
        time.sleep(1.5)
    if task_id: break
    time.sleep(25 + random.uniform(0,10))

if not task_id:
    print("150轮未命中"); raise SystemExit(3)

# 轮询
for i in range(1, 361):
    time.sleep(12)
    req = urllib.request.Request(BASE+f"/videos/{task_id}", headers={"Authorization":"Bearer "+hit_key})
    with urllib.request.urlopen(req, timeout=60) as r:
        d = json.loads(r.read().decode())
    st = d.get("status")
    if st == "succeeded":
        urls = d.get("url") or d.get("video_url") or d.get("output") or []
        if isinstance(urls,str): urls=[urls]
        dest = os.path.join(BASE_DIR, r"ComfyUI\output\agnes", f"guzhuang_final_{int(time.time())}.mp4")
        with urllib.request.urlopen(urls[0], timeout=900) as r, open(dest,"wb") as f:
            while True:
                c = r.read(1<<16)
                if not c: break
                f.write(c)
        print(f"🎬 成片: {dest} ({os.path.getsize(dest)} bytes)")
        raise SystemExit(0)
    if st in ("failed","error","cancelled"):
        print(f"❌ {st}: {json.dumps(d)[:300]}"); raise SystemExit(4)
    if i % 6 == 0: print(f"  [{i}] {st}", flush=True)
print("超时"); raise SystemExit(5)
