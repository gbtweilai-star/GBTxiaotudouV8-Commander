# -*- coding: utf-8 -*-
"""探测 agnes 图像接口是否支持「参考图 / 保脸」输入。
只做能力探测：先用极小图 + 明确参数，看是 400 参数不认、还是真能出图。
"""
import base64
import io
import json
import sys
import urllib.error
import urllib.request

CONF = r"C:\Users\ADMIN\Desktop\ComfyUI-aki\ComfyUI-aki-v3.2\ComfyUI\custom_nodes\agnes-cloud\agnes_config.json"
ANCHOR = r"C:\Users\ADMIN\Desktop\ComfyUI-aki\ComfyUI-aki-v3.2\ComfyUI\input\huqianniu_ref_baiyi.png"


def conf():
    d = json.loads(open(CONF, encoding="utf-8").read())
    return d["base_url"].rstrip("/"), d["api_key"]


def post(path, body, timeout=120):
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
        return {"ok": False, "code": e.code, "detail": e.read().decode()[:400]}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "err": f"{type(e).__name__}: {e}"}


def small_b64(path, max_side=320):
    from PIL import Image
    with Image.open(path) as im:
        im = im.convert("RGB")
        w, h = im.size
        s = max_side / max(w, h)
        if s < 1:
            im = im.resize((max(1, int(w * s)), max(1, int(h * s))), Image.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, format="PNG")
        b = base64.b64encode(buf.getvalue()).decode()
    return f"data:image/png;base64,{b}", im.size, len(b) // 1024


def main():
    print("=== 1) 基座：纯文生图（对照，不花钱最少）===")
    r = post("/images/generations", {
        "model": "agnes-image-2.5-flash", "prompt": "a plain gray square, minimal",
        "size": "512x512", "n": 1,
    })
    print("   ok=", r.get("ok"), "code=", r.get("code"), "keys=",
          list((r.get("data") or {}).keys())[:6] if r.get("ok") else r.get("detail"))

    print("=== 2) 探测：带参考图（mode=reference + images[dataURI]）===")
    uri, size, kb = small_b64(ANCHOR)
    print(f"   参考图缩到 {size}，base64 {kb} KB")
    r2 = post("/images/generations", {
        "model": "agnes-image-2.5-flash",
        "prompt": "the same woman in a white hanfu, standing on a temple roof at night, cinematic",
        "size": "512x512", "n": 1,
        "mode": "reference", "images": [uri],
    })
    print("   ok=", r2.get("ok"), "code=", r2.get("code"))
    if r2.get("ok"):
        d = r2["data"]
        item = (d.get("data") or [{}])[0] if isinstance(d.get("data"), list) else {}
        print("   → 接口接受参考图！url?", bool(item.get("url")), "b64?", bool(item.get("b64_json")))
    else:
        print("   detail=", (r2.get("detail") or r2.get("err") or "")[:300])

    print("=== 3) 探测：只带 images（不带 mode）===")
    r3 = post("/images/generations", {
        "model": "agnes-image-2.5-flash", "prompt": "same woman, temple roof",
        "size": "512x512", "n": 1, "images": [uri],
    })
    print("   ok=", r3.get("ok"), "code=", r3.get("code"),
          "detail=", (r3.get("detail") or r3.get("err") or "")[:200] if not r3.get("ok") else "")

    print("=== 4) 探测：image 单数字段 ===")
    r4 = post("/images/generations", {
        "model": "agnes-image-2.5-flash", "prompt": "same woman, temple roof",
        "size": "512x512", "n": 1, "image": uri,
    })
    print("   ok=", r4.get("ok"), "code=", r4.get("code"),
          "detail=", (r4.get("detail") or r4.get("err") or "")[:200] if not r4.get("ok") else "")


if __name__ == "__main__":
    main()
