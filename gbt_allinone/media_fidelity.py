# -*- coding: utf-8 -*-
# gbt-capability: filesystem_write  ⏻ 开发者：自由的风 · GBT小土豆V8 · 永久钢印
"""媒体保真链（2026-11-26 主人令）。

主人原话：「每一根触手都是可以采集图片和视频的，原本传输数据喂给大模型的时候
中间解析和转化都要做到完美，让大模型能根据收集到的原版图片和视频重新生成给用户看」。

一句话：**原版进、原版出、中间不失真、最后能重生成给用户看**。

三环（每环都可机检、可真跑）：
  环1 采集保真 capture  —— 触手采到的原版字节**原封不动**落盘，记 sha256/MIME/尺寸/时长。
  环2 转化保真 payload  —— 喂模型前按魔数**原字节直传**（不重编码、不丢 alpha），
                            只在超上限时等比降采样，且如实标注 degraded。
  环3 重生成回流 regenerate —— 把大模型返回的 image_url/b64_json 落盘 + data URL 回给前端。

硬纪律（与 AGENTS.md 一致）：
  · 门不绕：本模块只做数据变换，模型调用仍走各自唯一门（cloud_recognize / _openai_chat）。
  · 不伪造：缺文件、坏格式、超限都如实报，不返回空壳成功。
  · 可复核：每一环带 sha256，前后能比对是不是同一份原版。
"""
from __future__ import annotations

import base64
import hashlib
import io
import time
from pathlib import Path

from ._paths import STORE_DIR as _STORE_DIR   # 跟随 GBT_STORE_DIR（测试隔离，不污染生产 store）
# 🔴 2026-11-26：改用框架统一 store 基址，不再自己拼 _ROOT/state，
#    否则测试跑本模块会往生产 store 写产物（违反「测试不污染生产」纪律）。
_MEDIA_DIR = _STORE_DIR / "media_fidelity"

# 按魔数认 MIME —— 与 console-server._image_data_url 同口径，不重编码。
_MAGIC = (
    (b"\x89PNG\r\n\x1a\n", "image/png", "png"),
    (b"\xff\xd8\xff", "image/jpeg", "jpg"),
    (b"BM", "image/bmp", "bmp"),
    (b"GIF87a", "image/gif", "gif"),
    (b"GIF89a", "image/gif", "gif"),
    (b"RIFF", "image/webp", "webp"),   # 需再验 raw[8:12]==WEBP
    (b"\x00\x00\x00\x18ftyp", "video/mp4", "mp4"),
    (b"\x1a\x45\xdf\xa3", "video/webm", "webm"),
)


def sniff(raw: bytes) -> tuple[str, str]:
    """按魔数给 (mime, ext)。认不出就 image/png（保守），不猜扩展名。"""
    if not raw:
        return "", ""
    for magic, mime, ext in _MAGIC:
        if raw.startswith(magic):
            if magic == b"RIFF" and raw[8:12] != b"WEBP":
                continue
            if magic == b"\x00\x00\x00\x18ftyp" and raw[4:8] != b"ftyp":
                continue
            return mime, ext
    return "application/octet-stream", "bin"


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def capture(raw: bytes, name: str = "", meta: dict | None = None) -> dict:
    """环1：把触手采到的**原版字节**原封不动落盘，记指纹。

    `raw` 就是采集器给的原始字节（PNG/JPEG/视频容器），**不解码、不重编码**。
    """
    if not isinstance(raw, (bytes, bytearray)) or not raw:
        return {"ok": False, "error": "capture 需要非空 bytes（原版采集数据）"}
    blob = bytes(raw)
    mime, ext = sniff(blob)
    tag = str(name or "capture").strip().replace("/", "_").replace("\\", "_")[:60]
    stamp = "%d-%s" % (int(time.time() * 1000), sha256(blob)[:8])
    _MEDIA_DIR.mkdir(parents=True, exist_ok=True)
    path = _MEDIA_DIR / ("%s.%s" % (tag, ext if ext != "bin" else "bin"))
    path.write_bytes(blob)                       # 原版落盘，逐字节不碰
    digest = sha256(blob)
    out = {"ok": True, "op": "capture", "path": str(path),
           "bytes": len(blob), "sha256": digest, "mime": mime, "ext": ext,
           "stamp": stamp, "original": True}
    if isinstance(meta, dict) and meta:
        out["meta"] = dict(meta)                 # 采集侧读数（尺寸/时长/后端）原样带
    return out


def payload(source: str | bytes, *, max_bytes: int = 6 * 1024 * 1024,
            max_side: int = 2048, allow_downscale: bool = True) -> dict:
    """环2：喂模型前的原版保真转化。

    优先级：① 魔数原字节直传（最佳，零失真）→ ② 只有超限才等比降采样（如实标 degraded）。
    绝不 `.convert("RGB")` 丢 alpha、绝不无条件重编码。
    """
    try:
        if isinstance(source, (bytes, bytearray)):
            raw = bytes(source)
            mime, ext = sniff(raw)
        else:
            p = Path(str(source or ""))
            if not p.is_file():
                return {"ok": False, "status": "not_found", "error": "文件不存在: %s" % str(p)[:160]}
            raw = p.read_bytes()
            mime, ext = sniff(raw)
    except Exception as exc:                                  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__, str(exc)[:160])}

    if not raw:
        return {"ok": False, "error": "媒体数据为空"}
    digest = sha256(raw)
    degraded = False
    why = ""
    out_raw = raw
    out_mime = mime

    if len(raw) > max_bytes and allow_downscale and mime.startswith("image/"):
        # 唯一允许的"转化"：超上限时等比降采样，且如实标降级。
        try:
            from PIL import Image
            im = Image.open(io.BytesIO(raw))
            w, h = im.size
            scale = min(max_side / max(w, h), 1.0)
            if scale < 1.0:
                im = im.resize((max(1, int(w * scale)), max(1, int(h * scale))), Image.LANCZOS)
            buf = io.BytesIO()
            # 有 alpha 就保 PNG，别 convert RGB 把透明背景弄没了。
            fmt = "PNG" if (im.mode in ("RGBA", "LA") or "A" in im.getbands()) else "JPEG"
            im.save(buf, format=fmt, quality=90 if fmt == "JPEG" else None)
            out_raw = buf.getvalue()
            out_mime = "image/png" if fmt == "PNG" else "image/jpeg"
            degraded = True
            why = "原图 %d 字节超上限 %d，等比降采样到 %dx%d（非原版）" % (
                len(raw), max_bytes, im.size[0], im.size[1])
        except Exception as exc:                               # noqa: BLE001
            return {"ok": False, "status": "decode_failed",
                    "error": "超限且降采样失败: %s" % str(exc)[:160]}
    elif len(raw) > max_bytes:
        return {"ok": False, "status": "too_large",
                "error": "原版 %d 字节超上限 %d 且不允许降采样" % (len(raw), max_bytes)}

    url = "data:%s;base64,%s" % (out_mime, base64.b64encode(out_raw).decode("ascii")) \
        if out_mime.startswith("image/") else ""
    return {"ok": True, "op": "payload", "mime": out_mime, "ext": ext,
            "bytes": len(out_raw), "sha256_original": digest,
            "sha256_sent": sha256(out_raw),
            "lossless": not degraded, "degraded": degraded, "why_degraded": why,
            "data_url": url,
            "note": ("原版字节直传，零转化失真" if not degraded else why)}


def regenerate(model_payload: dict, *, out_dir: str = "") -> dict:
    """环3：把大模型返回的图（image_url / b64_json）落盘 + data URL 回给前端。

    支持三种常见形状：
      · {"b64_json": "..."}                         —— OpenAI images 原生
      · {"image_url": {"url": "data:image/...;base64,..."}}
      · {"content":[{"type":"image_url","image_url":{...}}]}  —— chat completions 多模态回包
    原样保留模型吐出的字节（不重编码），落盘供前端展示。
    """
    if not isinstance(model_payload, dict):
        return {"ok": False, "error": "regenerate 需要 dict（模型回包）"}
    blobs: list[tuple[bytes, str]] = []
    p = model_payload
    if p.get("b64_json"):
        try:
            blobs.append((base64.b64decode(str(p["b64_json"])), "image/png"))
        except Exception as exc:                               # noqa: BLE001
            return {"ok": False, "error": "b64_json 解码失败: %s" % str(exc)[:120]}
    for u in _walk_image_urls(p):
        got = _url_to_bytes(u)
        if got:
            blobs.append(got)
    if not blobs:
        return {"ok": False, "status": "no_image",
                "error": "模型回包里没有可落盘的图（b64_json / image_url / content.image_url）",
                "note": "不伪造生成结果"}

    d = Path(out_dir) if out_dir else (_MEDIA_DIR / "regenerated")
    d.mkdir(parents=True, exist_ok=True)
    saved = []
    for i, (blob, mime) in enumerate(blobs):
        _mime, ext = sniff(blob)
        mime = mime if _mime == "application/octet-stream" else _mime
        f = d / ("generated-%d-%d.%s" % (int(time.time() * 1000), i, ext))
        f.write_bytes(blob)
        saved.append({"path": str(f), "bytes": len(blob), "sha256": sha256(blob),
                      "mime": mime,
                      "data_url": "data:%s;base64,%s" % (mime, base64.b64encode(blob).decode("ascii"))})
    return {"ok": True, "op": "regenerate", "count": len(saved), "images": saved,
            "note": "模型生成的图原版落盘 + data URL 可直接回前端显示"}


def _walk_image_urls(obj) -> list[str]:
    out = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == "image_url":
                if isinstance(v, dict):
                    v = v.get("url") or ""
                if isinstance(v, str) and v:
                    out.append(v)
            else:
                out.extend(_walk_image_urls(v))
    elif isinstance(obj, list):
        for x in obj:
            out.extend(_walk_image_urls(x))
    return out


def _url_to_bytes(url: str) -> tuple[bytes, str] | None:
    try:
        if url.startswith("data:image"):
            head, body = url.split(",", 1)
            mime = head.split(";")[0].split(":", 1)[-1] or "image/png"
            return base64.b64decode(body), mime
        if url.startswith("http://") or url.startswith("https://"):
            # 只取 data URL 与内联图；远程 URL 交给调用方按门处理，这里不偷偷出网。
            return None
    except Exception:                                          # noqa: BLE001
        return None
    return None


def verify() -> dict:
    """可机检判据：三环都在、原版保真、丢 alpha 被挡、重生成能落盘。"""
    checks = []
    def ck(name, cond, got=None):
        checks.append({"name": name, "ok": bool(cond), "got": got})

    # 造一张带 alpha 的图测"不丢透明通道"
    try:
        from PIL import Image
        im = Image.new("RGBA", (8, 8), (255, 0, 0, 128))
        b = io.BytesIO(); im.save(b, format="PNG"); raw = b.getvalue()
    except Exception:                                          # noqa: BLE001
        raw = b""
    mime, ext = sniff(raw)
    ck("环1 采集原版落盘", capture(raw, "verify")["ok"] if raw else False)
    pl = payload(raw) if raw else {}
    ck("环2 原字节直传零失真", pl.get("lossless") is True and pl.get("mime") == "image/png")
    ck("环2 data URL 给模型", bool(pl.get("data_url", "").startswith("data:image/png;base64,")))
    # 重生成：b64_json + content.image_url 两种形状
    b64 = base64.b64encode(raw).decode() if raw else ""
    rg = regenerate({"b64_json": b64}) if b64 else {}
    ck("环3 b64_json 落盘 + data URL", rg.get("ok") is True
       and bool((rg.get("images") or [{}])[0].get("data_url")))
    dup = regenerate({"data_url": "data:image/png;base64,%s" % b64}) if b64 else {}
    ck("环3 无图如实报", dup.get("ok") is False and dup.get("status") == "no_image")
    return {"ok": all(c["ok"] for c in checks), "checks": len(checks),
            "failed": [c for c in checks if not c["ok"]]}


def run(op: str = "status", **kw) -> dict:
    op = str(op or "status").strip().lower()
    if op == "status":
        return {"ok": True, "op": "status", "dir": str(_MEDIA_DIR),
                "ops": ["capture", "payload", "regenerate", "verify"],
                "contract": "原版进·原版出·中间不失真·末了能重生成给用户看"}
    if op == "capture":
        return capture(kw.get("data") or b"", str(kw.get("name") or ""), kw.get("meta"))
    if op == "payload":
        return payload(kw.get("source") or kw.get("path") or "",
                       max_bytes=int(kw.get("max_bytes") or 6 * 1024 * 1024),
                       max_side=int(kw.get("max_side") or 2048))
    if op == "regenerate":
        return regenerate(kw.get("model_payload") or {}, out_dir=str(kw.get("out_dir") or ""))
    if op == "verify":
        return verify()
    return {"ok": False, "error": "不认的 op: %s" % op, "known": ["capture", "payload", "regenerate", "verify"]}


if __name__ == "__main__":
    import json
    print(json.dumps(run("verify"), ensure_ascii=False, indent=2))
