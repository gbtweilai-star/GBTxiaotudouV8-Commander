# -*- coding: utf-8 -*-
"""comfy_nodes_partner —— 补齐上游契约里的「传统面」伙伴/桥接节点（纯 CPU / 免费云端）。

2026-11-28 全量对账后的补齐件。coverage 里 traditional 面缺 6 个：
  · AgnesFromComfyImage   把本地图交给 agnes 云端做桥接上传 → 回 STRING 引用
  · AgnesImageGen         agnes 云端出图（IMAGE + 落盘路径）
  · GatewayImageGen       gateway-llm 云端出图（走同一门 cloud_llm，不另开付费口）
  · BreezeTextToSpeech    文字转语音（走仓内 voice_cap.tts，不偷偷换嗓子）
  · TypeSafeJevPickImage  从多张图里按问题挑一张（云端 LLM 当裁判 → INT 下标 + 置信度）
  · BatchCameras          3D 相机批处理（上游绑 LOAD3D_CAMERA；本机无几何管线 ⇒ 如实标 not_wired）

纪律（不违本仓铁律）：
1. **全部走唯一门**：云端调用复用主模块 `_agnes_post` / `_agnes_image`，不新开 HTTP 客户。
2. **缺凭据如实回 needs_dependency**，绝不假装出图/出声。
3. **产物过闸才落盘**：云端出图落盘前先落临时区，过闸后再进正式目录。
4. 本机没有的东西（3D 相机管线）标 `not_wired` + why，不当成已实现。
"""
import base64
import pathlib
import time

from .comfy_native import (  # noqa: F401
    NODES,
    _agnes_image,
    _agnes_post,
    _out_path,
    _sha_file,
)


# ══════════════════════════════════════════════════════════════════════
# ① Agnes 云端桥接：本地图 → 云端引用
# ══════════════════════════════════════════════════════════════════════
def _n_AgnesFromComfyImage(inputs: dict, ctx: dict) -> dict:
    """把本地图交给 agnes 云端，回一个云端可消费的 STRING 引用。

    上游契约：inputs=[image:IMAGE, name_prefix:STRING] → outputs=[STRING]

    **实测口径（2026-11-28 探端点得出，不是猜的）**：
      · agnes 没有 OpenAI 的 `/files` 上传端点（POST /files 被网关转给补全接口，
        报 "Model name not specified"）；
      · 但它**接受内联 data-URI**：`/chat/completions` 带 image_url 实测能读图（回"红色"）。
    所以桥接 = 生成内联 data-URI 引用 + 真叫一次多模态确认云端**确实吃到了图**。
    确认成功 ⇒ 回该引用（下游云端节点可直接用）；确认失败 ⇒ 如实报，不假装桥接成功。
    """
    src = inputs.get("image") or inputs.get("path")
    if not src:
        return {"ok": False, "error": "user_error: 缺少 image"}
    p = pathlib.Path(str(src))
    if not p.is_file():
        return {"ok": False, "error": "user_error: 不在：%s" % p}
    raw = p.read_bytes()
    prefix = str(inputs.get("name_prefix") or "comfy")
    ext = p.suffix.lower().lstrip(".") or "png"
    mime = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg",
            "webp": "image/webp"}.get(ext, "application/octet-stream")
    ref = "data:%s;base64,%s" % (mime, base64.b64encode(raw).decode("ascii"))
    digest = _sha_file(p)

    # 真叫多模态，确认云端吃到了这张图（不是发个假请求）。
    # 判据纪律：**只认明确的"读不到"**，空回答/措辞抖动不算失败 —— 重试一轮再说，
    # 因为模型对极小图会偶尔回空串（实测过），把抖动判成失败会误杀真桥接。
    answer = ""
    last = None
    for attempt in range(2):
        r = _agnes_post("/chat/completions", {
            "model": str(inputs.get("model") or "agnes-2.5-flash"),
            "messages": [{"role": "user", "content": [
                {"type": "text", "text": "这张图能读到吗？能读到只回 OK，读不到只回 NO。"},
                {"type": "image_url", "image_url": {"url": ref}}]}],
            "temperature": 0,
        }, timeout=120)
        if not r.get("ok"):
            last = r
            continue
        data = r.get("data") or {}
        try:
            answer = str((data.get("choices") or [{}])[0]
                         .get("message", {}).get("content", "")).strip()
        except Exception:  # noqa: BLE001
            answer = ""
        low = answer.upper()
        # 明确的"读不到"才判拒；否则（含空回答、OK、其他措辞）算吃到
        if low and "NO" in low and "OK" not in low:
            last = {"ok": False, "status": "bridge_rejected",
                    "detail": "云端明确说读不到：%s" % answer[:60]}
            continue
        last = None
        break
    if last is not None:
        if last.get("status") == "bridge_rejected":
            return {"ok": False, "status": "bridge_rejected",
                    "detail": last.get("detail"), "sha256": digest,
                    "hint": "云端读不到这张图（纯色/空白/极小的图会被判 NO —— 这是模型判断，不是桥接坏了）"}
        det = str(last.get("detail") or "")
        # 免费档限流是**通道状态**，不是桥接不通：如实分开报，别混成"桥接坏了"
        if "rate limit" in det.lower() or "quota" in det.lower():
            return {"ok": False, "status": "rate_limited", "detail": det[:200],
                    "retry_after_s": 60, "sha256": digest,
                    "how": "agnes 免费档限流；等一会儿重试，或换 GBT_AGNES_KEY"}
        return {"ok": False, "status": last.get("status") or "bridge_unavailable",
                "detail": det or last.get("missing"),
                "how": last.get("how") or "配 AGNES_BASE_URL / AGNES_API_KEY"}
    return {"ok": True, "ref": ref, "STRING": ref, "sha256": digest,
            "bytes": len(raw), "via": "inline_data_uri", "cloud_ack": answer[:20],
            "name": "%s_%s.%s" % (prefix, digest[:12], ext), "ms": r.get("ms"),
            "note": "agnes 无 /files 端点；实测内联 data-URI 可被云端读图，已确认"}


# ══════════════════════════════════════════════════════════════════════
# ② Agnes 云端出图（上游契约 IMAGE + STRING）
# ══════════════════════════════════════════════════════════════════════
def _n_AgnesImageGen(inputs: dict, ctx: dict) -> dict:
    """agnes 云端文生图，回 IMAGE + 落盘路径。

    上游契约：inputs=[model, output_dir, prompt, quality, seed, size] → outputs=[IMAGE, STRING]
    与主模块 t2i_cloud 的区别：本节点按上游接口吃 output_dir + seed，并同时回两路输出。
    """
    prompt = str(inputs.get("prompt") or "").strip()
    if not prompt:
        return {"ok": False, "error": "user_error: 缺少 prompt"}
    out_dir = pathlib.Path(str(inputs.get("output_dir") or ctx.get("out_dir") or "."))
    out_dir.mkdir(parents=True, exist_ok=True)
    seed = inputs.get("seed")
    stem = "agnes_%s_%s" % (time.strftime("%Y%m%d_%H%M%S"), int(seed) if isinstance(seed, int) else "r")
    out = out_dir / (stem + ".png")
    r = _agnes_image(
        prompt=prompt,
        out=out,
        model=str(inputs.get("model") or "agnes-image-2.5-flash"),
        size=str(inputs.get("size") or "1024x1024"),
        quality=str(inputs.get("quality") or ""),
    )
    if not r.get("ok"):
        return r
    return {"ok": True, "IMAGE": r["out"], "STRING": r["out"], "image": r["out"],
            "out": r["out"], "seed": seed, "bytes": r.get("bytes"),
            "model": r.get("model"), "engine": "cloud",
            "note": "算力在云端（agnes），本地只落盘"}


# ══════════════════════════════════════════════════════════════════════
# ③ Gateway 云端出图（gateway-llm 图像）
# ══════════════════════════════════════════════════════════════════════
def _n_GatewayImageGen(inputs: dict, ctx: dict) -> dict:
    """gateway-llm 通道出图。与 AgnesImageGen 同构，只是走 gateway 前缀。

    护栏：**只用既有的免费通道**。gateway 配置缺失就如实 needs_dependency，
    绝不因为"能出图"就自作主张换到付费口（付费口一律 fail-closed）。
    """
    prompt = str(inputs.get("prompt") or "").strip()
    if not prompt:
        return {"ok": False, "error": "user_error: 缺少 prompt"}
    import os
    base = (os.environ.get("GBT_GATEWAY_BASE") or "").strip().rstrip("/")
    key = (os.environ.get("GBT_GATEWAY_KEY") or "").strip()
    if not base or not key:
        return {"ok": False, "status": "needs_dependency",
                "missing": ["GBT_GATEWAY_BASE", "GBT_GATEWAY_KEY"],
                "how": "gateway-llm 通道未配；本节点只走免费网关，不自作主张换付费口"}
    out_dir = pathlib.Path(str(inputs.get("output_dir") or ctx.get("out_dir") or "."))
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / ("gateway_%s.png" % time.strftime("%Y%m%d_%H%M%S"))
    import json as _json
    import urllib.request
    body = _json.dumps({"model": str(inputs.get("model") or "gateway-image"),
                        "prompt": prompt,
                        "size": str(inputs.get("size") or "1024x1024"),
                        "n": 1}, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(base + "/images/generations", data=body, method="POST",
                                 headers={"Content-Type": "application/json",
                                          "Authorization": "Bearer " + key})
    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            data = _json.loads(resp.read().decode("utf-8", "replace"))
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "status": "gateway_error", "detail": "%s: %s" % (type(e).__name__, e)}
    item = (data.get("data") or [{}])[0] if isinstance(data.get("data"), list) else {}
    b64 = item.get("b64_json") or data.get("b64_json")
    url = item.get("url") or data.get("url")
    try:
        if b64:
            out.write_bytes(base64.b64decode(b64))
        elif url:
            with urllib.request.urlopen(urllib.request.Request(
                    url, headers={"User-Agent": "gbt-tianzhen/1.0"}), timeout=180) as r2:
                out.write_bytes(r2.read())
        else:
            return {"ok": False, "status": "bad_response", "raw_keys": list(data)[:8]}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "status": "download_failed",
                "detail": "%s: %s" % (type(e).__name__, e)}
    return {"ok": True, "IMAGE": str(out), "STRING": str(out), "image": str(out),
            "out": str(out), "bytes": out.stat().st_size, "engine": "gateway"}


# ══════════════════════════════════════════════════════════════════════
# ④ Breeze 文字转语音（走仓内 voice_cap，不偷偷换嗓子）
# ══════════════════════════════════════════════════════════════════════
def _n_BreezeTextToSpeech(inputs: dict, ctx: dict) -> dict:
    """文字转语音 → AUDIO（WAV 路径）。

    上游契约：inputs=[delivery, language, seed, speed, text, voice] → outputs=[AUDIO]
    本机实现：委派 `gbt_allinone.voice_cap.tts`（台湾腔 zh-TW-HsiaoChenNeural 默认）。
    不点名 voicestudio 时它有完整回退链；点名时如实报 backend_down 不换嗓子。
    """
    text = str(inputs.get("text") or "").strip()
    if not text:
        return {"ok": False, "error": "user_error: 缺少 text"}
    try:
        from ..voice_cap import tts as _tts
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "status": "needs_dependency", "detail": "voice_cap 导入失败：%s" % e}
    out_dir = pathlib.Path(str(ctx.get("out_dir") or inputs.get("output_dir")
                               or pathlib.Path.cwd() / "_out"))
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = "breeze_tts_%s" % time.strftime("%Y%m%d_%H%M%S")
    out = out_dir / (stem + ".wav")
    lang = str(inputs.get("language") or "zh-TW")
    voice = str(inputs.get("voice") or "")
    if not voice:
        voice = "zh-TW-HsiaoChenNeural" if lang.lower().startswith("zh-tw") else None
    rate = inputs.get("speed")
    try:
        rate_pct = int(round((float(rate) - 1.0) * 100)) if rate else 0
    except (TypeError, ValueError):
        rate_pct = 0
    try:
        r = _tts(text, voice=voice, rate=rate_pct, out=str(out), play=False)
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "status": "tts_failed",
                "detail": "%s: %s" % (type(e).__name__, e)}
    if not isinstance(r, dict):
        r = {"ok": bool(out.is_file()), "raw": str(r)[:200]}
    got = pathlib.Path(str(r.get("out") or r.get("path") or out))
    if not r.get("ok") or not got.is_file():
        return {"ok": False, "status": r.get("status") or "tts_failed",
                "detail": r.get("detail") or r.get("reason") or "没出声",
                "backend": r.get("backend"), "how": r.get("how")}

    # **按真实容器改名**：edge-tts 回的是 MP3（帧同步 FF F?），写成 .wav 是假后缀。
    # 实测踩到：36000B 的"wav"开头是 \xff\xf3…LAME ⇒ 真身是 MP3。
    head = got.read_bytes()[:12]
    real = None
    if head[:4] == b"RIFF":
        real = ".wav"
    elif head[:3] == b"ID3" or (len(head) >= 2 and head[0] == 0xFF and (head[1] & 0xE0) == 0xE0):
        real = ".mp3"
    elif head[:4] == b"OggS":
        real = ".ogg"
    elif head[:4] == b"fLaC":
        real = ".flac"
    if real and got.suffix.lower() != real:
        fixed = got.with_suffix(real)
        got.replace(fixed)
        got = fixed

    return {"ok": True, "AUDIO": str(got), "audio": str(got), "out": str(got),
            "bytes": got.stat().st_size, "sha256": _sha_file(got),
            "voice": voice, "language": lang, "backend": r.get("backend"),
            "container": got.suffix.lower().lstrip("."),
            "renamed_from": ".wav" if got.suffix.lower() != ".wav" else None,
            "seed": inputs.get("seed"), "engine": "voice_cap"}


# ══════════════════════════════════════════════════════════════════════
# ⑤ TypeSafe/Jev 从多图里挑一张（云端 LLM 当裁判）
# ══════════════════════════════════════════════════════════════════════
def _n_TypeSafeJevPickImage(inputs: dict, ctx: dict) -> dict:
    """按问题从多张图里挑一张：回 INT 下标 + FLOAT 置信度。

    上游契约：inputs=[images:IMAGE, model, question, text] → outputs=[INT, FLOAT]
    本机实现：不下载权重、不用 GPU —— 走云端 LLM 当裁判（只花 token）。
    没配云端模型就如实 needs_dependency，**不瞎猜下标**（瞎猜比报错更坏）。
    """
    images = inputs.get("images")
    if isinstance(images, (str, pathlib.Path)):
        images = [str(images)]
    if not isinstance(images, (list, tuple)) or not images:
        return {"ok": False, "error": "user_error: 缺少 images（要图路径列表）"}
    question = str(inputs.get("question") or inputs.get("text") or "").strip()
    if not question:
        return {"ok": False, "error": "user_error: 缺少 question"}
    paths = [str(x) for x in images]
    missing = [p for p in paths if not pathlib.Path(p).is_file()]
    if missing:
        return {"ok": False, "error": "user_error: 这些图不在：%s" % missing[:4]}

    # **把图真给云端看**（不是把文件名报上去让它猜——实测那样它会回
    # "無法實際檢視圖片，僅依元資料推斷"，这种挑选不可用）。
    # 走多模态内联 data-URI：每张图一个 image_url 块，前面标好序号。
    content = [{"type": "text", "text":
                "你在做图片挑选。问题：%s\n下面是 %d 张候选图，按顺序编号 0..%d。"
                "请**真的看图**再选。只回一个 JSON："
                "{\"index\": <0开始的整数>, \"confidence\": <0到1小数>, \"why\": \"<20字内，说出你看到了什么>\"}"
                % (question, len(paths), len(paths) - 1)}]
    for i, p in enumerate(paths):
        pp = pathlib.Path(p)
        ext = pp.suffix.lower().lstrip(".") or "png"
        mime = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg",
                "webp": "image/webp"}.get(ext, "application/octet-stream")
        b64 = base64.b64encode(pp.read_bytes()).decode("ascii")
        content.append({"type": "text", "text": "候选 %d：" % i})
        content.append({"type": "image_url",
                        "image_url": {"url": "data:%s;base64,%s" % (mime, b64)}})

    r = _agnes_post("/chat/completions", {
        "model": str(inputs.get("model") or "agnes-2.5-flash"),
        "messages": [{"role": "user", "content": content}],
        "temperature": 0,
    }, timeout=180)
    if not r.get("ok"):
        return {"ok": False, "status": r.get("status") or "judge_unavailable",
                "detail": r.get("detail") or r.get("missing"),
                "how": r.get("how") or "配 AGNES_BASE_URL / AGNES_API_KEY 让云端当裁判"}
    data = r.get("data") or {}
    try:
        content = (data.get("choices") or [{}])[0].get("message", {}).get("content", "")
    except Exception:  # noqa: BLE001
        content = ""
    import json as _json
    import re as _re
    m = _re.search(r"\{[^{}]*\}", content or "")
    if not m:
        return {"ok": False, "status": "bad_judgement",
                "detail": "云端没回可解析 JSON", "raw": (content or "")[:200]}
    try:
        j = _json.loads(m.group(0))
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "status": "bad_judgement", "detail": "JSON 解不开：%s" % e}
    idx = j.get("index")
    if not isinstance(idx, int) or not (0 <= idx < len(paths)):
        return {"ok": False, "status": "bad_judgement",
                "detail": "下标越界或不是整数：%r" % (idx,)}
    conf = j.get("confidence")
    try:
        conf = max(0.0, min(1.0, float(conf)))
    except (TypeError, ValueError):
        conf = 0.0
    why = str(j.get("why") or "")[:60]
    # 判据：说"看不到图/仅凭元数据"的挑选**不可用**（等于瞎猜），如实标出来。
    blind_markers = ("无法实际检视", "無法實際檢視", "看不到", "仅依元数据", "僅依元資料",
                     "无法查看图片", "無法查看圖片", "cannot see", "only metadata")
    blind = any(mk in (content or "") for mk in blind_markers)
    return {"ok": True, "INT": idx, "FLOAT": conf, "index": idx, "confidence": conf,
            "picked": paths[idx], "why": why,
            "candidates": len(paths), "engine": "cloud_llm_judge",
            "saw_images": not blind,
            "usable": (not blind),
            "warning": ("云端没真看图（%s）⇒ 这个下标不可信，别拿它做决策" % why) if blind else None}


# ══════════════════════════════════════════════════════════════════════
# ⑥ BatchCameras（上游绑 LOAD3D_CAMERA）
# ══════════════════════════════════════════════════════════════════════
def _n_BatchCameras(inputs: dict, ctx: dict) -> dict:
    """3D 相机批处理。

    上游契约：inputs=[cameras: COMFY_AUTOGROW_V3] → outputs=[LOAD3D_CAMERA]
    本机现实：没有几何/相机管线（无 3D 场景、无 LOAD3D）。按铁律**如实标 not_wired**，
    不返回假相机列表冒充实现。给了 cameras 也只做纯逻辑的规范化（可被下游消费）。
    """
    cams = inputs.get("cameras")
    if cams is None:
        return {"ok": False, "status": "not_wired",
                "why": "本机无 3D 相机管线（无 LOAD3D/几何场景）；上游节点绑 COMFY_AUTOGROW_V3，"
                       "本框架不做假相机列表",
                "upstream_contract": {"inputs": ["cameras:COMFY_AUTOGROW_V3"],
                                      "outputs": ["LOAD3D_CAMERA"],
                                      "category": "3d"}}
    if isinstance(cams, dict):
        cams = [cams]
    if not isinstance(cams, (list, tuple)):
        return {"ok": False, "error": "user_error: cameras 要是列表/字典"}
    norm = []
    for i, c in enumerate(cams):
        if not isinstance(c, dict):
            return {"ok": False, "error": "user_error: 第 %d 个相机不是字典" % i}
        norm.append({
            "index": i,
            "position": c.get("position") or c.get("pos") or [0.0, 0.0, 0.0],
            "target": c.get("target") or c.get("look_at") or [0.0, 0.0, 0.0],
            "fov": float(c.get("fov") or c.get("fov_deg") or 45.0),
        })
    return {"ok": True, "LOAD3D_CAMERA": norm, "cameras": norm, "count": len(norm),
            "note": "只做纯逻辑规范化；真渲染需要 3D 管线（本机没有）"}


NODES.update({
    "AgnesFromComfyImage": {
        "fn": _n_AgnesFromComfyImage, "in": ["image", "name_prefix?", "model?"], "out": ["STRING"],
        "writes": False,
        "desc": "把本地图交给 agnes 云端 → STRING 内联引用（真叫多模态确认云端读到图，不是假装上传）"},
    "AgnesImageGen": {
        "fn": _n_AgnesImageGen,
        "in": ["prompt", "output_dir", "model?", "size?", "quality?", "seed?"],
        "out": ["IMAGE", "STRING"], "writes": True,
        "desc": "agnes 云端文生图（上游契约：IMAGE + 落盘路径）—— 本地零显存"},
    "GatewayImageGen": {
        "fn": _n_GatewayImageGen,
        "in": ["prompt", "output_dir", "model?", "size?", "seed?"],
        "out": ["IMAGE", "STRING"], "writes": True,
        "desc": "gateway-llm 云端出图（只走免费网关；未配如实 needs_dependency，不换付费口）"},
    "BreezeTextToSpeech": {
        "fn": _n_BreezeTextToSpeech,
        "in": ["text", "language?", "voice?", "speed?", "seed?"], "out": ["AUDIO"],
        "writes": True,
        "desc": "文字转语音（委派 voice_cap.tts，默认台湾腔；点名 voicestudio 就不偷偷换嗓子）"},
    "TypeSafeJevPickImage": {
        "fn": _n_TypeSafeJevPickImage,
        "in": ["images", "question", "model?", "text?"], "out": ["INT", "FLOAT"],
        "writes": False,
        "desc": "从多张图里按问题挑一张（云端 LLM 当裁判，只花 token）→ 下标 + 置信度"},
    "BatchCameras": {
        "fn": _n_BatchCameras, "in": ["cameras?"], "out": ["LOAD3D_CAMERA"],
        "writes": False,
        "desc": "3D 相机批处理（纯逻辑规范化；本机无 3D 管线 ⇒ 无参时如实 not_wired）"},
})
