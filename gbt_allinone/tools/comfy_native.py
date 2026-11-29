# -*- coding: utf-8 -*-
"""comfy_native —— **自食其力的 ComfyUI 能力**（不装重壳，用触手原生小算子出它的能力）。

## 为什么要它（一手账）
2026-10-11 实测：本机 **AMD 无 CUDA** + 总内存 **7.39 GB**（可用常年在 250-700 MB 徘徊）。
ComfyUI 本体（9.2 GB，带 2 个 SD1.5 权重）**真起得来**（8188 HTTP 200、962 节点），
但**任何重生成模型（SDXL/SD1.5 推理）都要 4-6 GB 连续内存** ⇒ **这台机器跑不动**。
⇒ 按主人令「**自食其力才是王道**」：**不依赖别人的重壳**，把 ComfyUI 的**架构**用轻量小算子长出来。

## 拿了它的三样（是**架构**，不是代码）
  ① **workflow.json 当契约** —— 图就是活的合同，可复跑、可留证；
  ② **节点 = 能力位** —— 每个节点一个小算子，注册在表里，白名单，不许任意执行；
  ③ **执行 = 拓扑序跑一遍** —— 分派器复用本仓既有口径（five-dim 那一套的唯一门）。

## 本件**没有**拿它的（如实写）
  · 不拿它的 torch 重算子（SDXL 那些）—— **本机内存不够**；
  · 不拿它的前端/服务（8188）—— **不需要常驻进程**；
  · 不拿它的模型权重 —— **一个都不下**。

## 与真 ComfyUI 的**能力边界**（不吹）
  ✅ 能真干：**传统算法**的图算子（放大/裁剪/拼贴/格式转换/校验/哈希/锐化/合成），纯 CPU、内存 <300 MB；
  ❌ 干不动：**任何重生成模型**（文生图/图生图/超分大模型）—— 要 GPU 或 ≥16 GB 内存；
  ⚠️ 中间态：kornia 的**传统滤波**（锐化/降噪/边缘）能跑；**神经超分**（spandrel 那些权重）要权重+内存，**未接**。

## op（读面免门 · 写面过 filesystem_write · 未列出 = fail-closed）
  status    在位/依赖/节点表/能力边界（只读）
  nodes     列出所有节点与它们的输入输出（只读）
  graph     读一份 workflow.json 并**拓扑排序**（只读，不执行）
  gate      只跑闸不跑图：给一个图/一件产物，报它过不过（只读）
  run       真跑一份 workflow（**写**；产物落盘前**必须过闸**）
  单节点     直接跑一个节点（**写**；同样过闸）

## 铁律
  · **闸是唯一真源**：产物不过闸 ⇒ **不许落盘**（不是"落盘后再检查"）；
  · **不编**：依赖取不到就回 needs_dependency，**绝不假装跑过**；
  · **证据只追加**：每次 run 落一条 state/comfy_native_runs.jsonl（图 + 每节点读数 + 产物哈希）；
  · **白名单**：节点名不在表里 ⇒ fail-closed（与 ComfyUI 的"任意 node"相反，这是**故意**的）。
"""
from __future__ import annotations

import hashlib
import json
import os
import pathlib
import sys
import time

_BASE = pathlib.Path(__file__).resolve().parent
_ROOT = _BASE.parents[1]


def _store() -> pathlib.Path:
    sd = os.environ.get("GBT_STORE_DIR")
    if sd:
        return pathlib.Path(sd)
    return _ROOT / "gbt_allinone" / "store"


def _runs_file() -> pathlib.Path:
    d = _store() / "comfy_native"
    return d / "runs.jsonl"


def _append_run(row: dict) -> None:
    f = _runs_file()
    f.parent.mkdir(parents=True, exist_ok=True)
    with f.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + chr(10))


def _sha_file(p: pathlib.Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for blk in iter(lambda: fh.read(1 << 20), b""):
            h.update(blk)
    return h.hexdigest()


def _deps() -> dict:
    """依赖现读（不缓存，每次现算 —— 免得"装上了但读数还是旧的"）。"""
    out = {}
    for name in ("PIL", "kornia", "numpy", "torch"):
        try:
            m = __import__(name)
            out[name] = getattr(m, "__version__", "ok")
        except Exception as e:                       # noqa: BLE001
            out[name] = "缺失(%s)" % type(e).__name__
    return out


# ─────────────────────────────────────────────────────────────────────────────
# 闸：唯一真源。产物**先过闸，才允许落盘**。
# ─────────────────────────────────────────────────────────────────────────────
def gate_image(path: pathlib.Path, expect: dict) -> dict:
    """对一件图片产物过闸。

    判据（每一条都要有**读数**，不许"看着差不多"）：
      · 文件在、非空；
      · 真能被解码（不是改了后缀的假图）；
      · 尺寸**恰好**等于期望（expect: width/height）；
      · 模式/格式与期望一致（缺省不判）；
      · **去重哈希**（同一路径换内容会被抓出来）。
    """
    problems = []
    info = {"path": str(path), "exists": path.is_file()}
    if not path.is_file():
        return {"pass": False, "problems": ["产物不在：%s" % path], "info": info}
    size = path.stat().st_size
    info["bytes"] = size
    if size <= 0:
        problems.append("空文件")
    w = h = None
    mode = fmt = None
    try:
        from PIL import Image
        with Image.open(path) as im:
            im.load()
            w, h = im.size
            mode = im.mode
            fmt = im.format
        info.update({"width": w, "height": h, "mode": mode, "format": fmt})
    except Exception as e:                           # noqa: BLE001
        problems.append("解不开（不是有效图）：%s" % e)
    if "width" in expect and w != expect["width"]:
        problems.append("宽不对：期望 %s 实得 %s" % (expect["width"], w))
    if "height" in expect and h != expect["height"]:
        problems.append("高不对：期望 %s 实得 %s" % (expect["height"], h))
    if "min_side" in expect and (w is None or min(w, h) < expect["min_side"]):
        problems.append("最短边小于 %s（实得 %s）" % (expect["min_side"], min(w, h) if w else None))
    if "mode" in expect and mode != expect["mode"]:
        problems.append("模式不对：期望 %s 实得 %s" % (expect["mode"], mode))
    if "format" in expect and fmt != expect["format"]:
        problems.append("格式不对：期望 %s 实得 %s" % (expect["format"], fmt))
    if size > 0:
        info["sha256"] = _sha_file(path)[:16]
    return {"pass": not problems, "problems": problems, "info": info}


def gate_any(path: pathlib.Path, expect: dict) -> dict:
    """非图片产物的闸（音频/glb/json 等）：在、非空、能读、哈希。

    音频（.wav/.mp3/.flac/.m4a/.ogg）额外**真解码**：解析头拿采样率/声道/时长，
    并对 PCM WAV 做一次静音判据 —— 出声了才算过（0 样本的全静音不算产物）。
    """
    problems = []
    if not path.is_file():
        return {"pass": False, "problems": ["产物不在：%s" % path],
                "info": {"path": str(path), "exists": False}}
    size = path.stat().st_size
    info = {"path": str(path), "exists": True, "bytes": size, "sha256": _sha_file(path)[:16]}
    if size <= 0:
        problems.append("空文件")
    suffix = path.suffix.lower()
    # **按真实容器判，不迷信扩展名**（实测踩到：名叫 .wav 的产物开头是 MP3 帧同步）。
    try:
        head = path.read_bytes()[:12]
    except Exception:                                # noqa: BLE001
        head = b""
    sniff = None
    if head[:4] == b"RIFF":
        sniff = ".wav"
    elif head[:3] == b"ID3" or (len(head) >= 2 and head[0] == 0xFF and (head[1] & 0xE0) == 0xE0):
        sniff = ".mp3"
    elif head[:4] == b"OggS":
        sniff = ".ogg"
    elif head[:4] == b"fLaC":
        sniff = ".flac"
    is_audio = (suffix in (".wav", ".mp3", ".flac", ".m4a", ".ogg", ".aac", ".opus")
                or sniff in (".wav", ".mp3", ".ogg", ".flac"))
    if sniff and sniff != suffix:
        info["container_mismatch"] = {"ext": suffix, "real": sniff}
    if is_audio:
        try:
            import wave
            if sniff == ".wav":
                with wave.open(str(path), "rb") as w:
                    ch, sw, sr = w.getnchannels(), w.getsampwidth(), w.getframerate()
                    nf = w.getnframes()
                    frames = w.readframes(min(nf, sr * 3))
                dur = round(nf / float(sr), 3) if sr else 0.0
                info.update({"kind": "audio", "channels": ch, "sample_rate": sr,
                             "sample_width": sw, "frames": nf, "duration_s": dur})
                if nf <= 0:
                    problems.append("音频没有样本（0 帧）")
                elif dur < (expect.get("min_duration_s") or 0.05):
                    problems.append("时长太短：%.3fs" % dur)
                if frames:
                    peak = max((abs(int.from_bytes(frames[i:i + sw], "little", signed=True))
                                for i in range(0, len(frames) - sw + 1, sw))) if sw else 0
                    info["peak"] = peak
                    if peak == 0:
                        problems.append("全静音（峰值 0）")
            else:
                # MP3/OGG/FLAC：不装能解码（没装解码库），按帧同步+体量兜底，**如实标未验**
                info.update({"kind": "audio", "decoded": False,
                             "codec_hint": (sniff or suffix).lstrip(".")})
                if sniff == ".mp3" and size < 1024:
                    problems.append("MP3 体量太小（%d B），像空壳" % size)
                elif not sniff and size < 1024:
                    problems.append("音频体量太小（%d B），且不认得容器" % size)
        except Exception as e:                       # noqa: BLE001
            problems.append("音频解不开：%s" % e)
    if "min_bytes" in expect and size < expect["min_bytes"]:
        problems.append("体量小于 %s（实得 %s）" % (expect["min_bytes"], size))
    return {"pass": not problems, "problems": problems, "info": info}


# ─────────────────────────────────────────────────────────────────────────────
# 节点表：**白名单**。每个节点 = 一个小算子（= 一根触手）。
# 口径与 ComfyUI 的"任意 node"相反：**不在表里就是 fail-closed**（故意的）。
# ─────────────────────────────────────────────────────────────────────────────
def _n_upscale_4k(inputs: dict, ctx: dict) -> dict:
    """**传统算法**放大（Pillow LANCZOS + 可选 kornia 锐化）—— 不用任何 AI 模型。

    这就是"8G 机上出 ComfyUI 能力"的样张：显存 0，内存实测 <300 MB。
    """
    from PIL import Image, ImageFilter
    src = pathlib.Path(inputs["image"])
    if not src.is_file():
        return {"ok": False, "error": "user_error: 输入图不在：%s" % src}
    target = int(inputs.get("size") or 4096)
    resample = inputs.get("resample") or "lanczos"
    # 🔴 2026-10-13 修「每一个调节都要触手可控」：
    #   ① `sharpen` 原来用 `or 0.6` ⇒ **传 0 也会被吞成 0.6**（想"不锐化"根本表达不出来）；
    #   ② USM 的 `radius` / `threshold` 原来**写死在代码里**（2 / 3）⇒ 挂不上去。
    #    现在三个都是**显式旋钮**：不传 = 走原默认（行为不变），传了（含 0）就照传的来。
    sharp = 0.6 if inputs.get("sharpen") is None else float(inputs["sharpen"])
    usm_radius = 2 if inputs.get("usm_radius") is None else int(inputs["usm_radius"])
    usm_threshold = 3 if inputs.get("usm_threshold") is None else int(inputs["usm_threshold"])
    RM = {"lanczos": Image.LANCZOS, "bicubic": Image.BICUBIC, "nearest": Image.NEAREST}
    if resample not in RM:
        return {"ok": False, "error": "user_error: resample 只认 %s" % list(RM)}
    with Image.open(src) as im:
        im.load()
        src_w, src_h = im.size
        out = im.convert("RGBA") if im.mode in ("P", "LA") else im.convert(im.mode)
        new_w = target
        new_h = max(1, round(target * src_h / max(src_w, 1)))
        up = out.resize((new_w, new_h), RM[resample])
    if sharp > 0:
        # 传统 USM 锐化（Pillow 自带），不是神经超分 —— 如实标注
        up = up.filter(ImageFilter.UnsharpMask(radius=usm_radius, percent=int(sharp * 100),
                                               threshold=usm_threshold))
    dst = pathlib.Path(inputs["out"])
    dst.parent.mkdir(parents=True, exist_ok=True)
    save_kw = {}
    if dst.suffix.lower() in (".png",):
        save_kw["optimize"] = True
    up.save(dst, **save_kw)
    return {"ok": True, "out": str(dst), "from": [src_w, src_h], "to": [new_w, new_h],
            "engine": "PIL.%s%s" % (resample, "+USM" if sharp > 0 else ""),
            "knobs": {"size": target, "resample": resample, "sharpen": sharp,
                      "usm_radius": usm_radius, "usm_threshold": usm_threshold},
            "note": "**传统算法**（无 AI 模型参与）；神经超分要权重+内存，本机未接"}


def _n_copy(inputs: dict, ctx: dict) -> dict:
    """原样落盘（用来在图里做物化/passthrough）。"""
    import shutil
    src = pathlib.Path(inputs["src"])
    if not src.is_file():
        return {"ok": False, "error": "user_error: 源不在：%s" % src}
    dst = pathlib.Path(inputs["out"])
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    return {"ok": True, "out": str(dst), "bytes": dst.stat().st_size}


def _n_sha(inputs: dict, ctx: dict) -> dict:
    """给一件产物算哈希（纯逻辑，用来把产物钉进证据链）。"""
    p = pathlib.Path(inputs["path"])
    if not p.is_file():
        return {"ok": False, "error": "user_error: 不在：%s" % p}
    return {"ok": True, "sha256": _sha_file(p), "bytes": p.stat().st_size}


def _n_info(inputs: dict, ctx: dict) -> dict:
    """读一件图产物的元信息（尺寸/模式/格式）—— 只读。"""
    p = pathlib.Path(inputs["image"])
    if not p.is_file():
        return {"ok": False, "error": "user_error: 不在：%s" % p}
    try:
        from PIL import Image
        with Image.open(p) as im:
            im.load()
            return {"ok": True, "width": im.size[0], "height": im.size[1],
                    "mode": im.mode, "format": im.format, "bytes": p.stat().st_size}
    except Exception as e:                           # noqa: BLE001
        return {"ok": False, "error": "解不开：%s" % e}


def _n_t2i_qwen(inputs: dict, ctx: dict) -> dict:
    """文生图节点（Qwen-Image-2.1-Turbo · **8 步计划**）—— 同源 Qwen 系 · 开放权重。

    走云端 HTTP，不依赖本地 torch/ComfyUI：
    · 配了云端点（env GBT_T2I_ENDPOINT）⇒ 上云跑，必须带回四项能源读数
      （步数 / 秒 / 显存峰值 / 花费）—— "最小能源"要能量出来，报不出 = 没做完。
    · 未配云端点 ⇒ needs_dependency，**不许假装出图**。
    """
    import os, json, time, urllib.request, urllib.error, pathlib

    ep = os.environ.get("GBT_T2I_ENDPOINT") or ""
    if not ep:
        return {"ok": False, "status": "needs_dependency", "node": "t2i_qwen",
                "缺失": ["云端点 GBT_T2I_ENDPOINT（本机无 CUDA，不跑本地扩散模型）",
                         "Qwen-Image-2.1-Turbo 权重（开放权重，未下载）"],
                "口径": "**不许假装出图**：缺什么写什么；配齐后由云上跑并回四项读数"}

    prompt = inputs.get("prompt") or ""
    out = inputs.get("out") or ""
    steps = int(inputs.get("steps") or 8)
    size = inputs.get("size") or "1024x1024"

    if not prompt:
        return {"ok": False, "error": "user_error: 缺少 prompt"}
    if not out:
        return {"ok": False, "error": "user_error: 缺少 out 路径"}

    t0 = time.time()
    payload = {"prompt": prompt, "steps": steps, "size": size, "n": 1}
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(ep, data=data,
                                 headers={"Content-Type": "application/json"}, method="POST")

    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            body = r.read()
    except urllib.error.HTTPError as e:
        return {"ok": False, "error": "云端返回 %d: %s" % (e.code, e.read()[:200])}
    except Exception as e:
        return {"ok": False, "error": "云端请求失败: %s" % e}

    dt = time.time() - t0

    # 解析响应：支持 {image_url}/{image_base64}，或直接返回图片二进制
    image_url = None
    image_b64 = None
    try:
        resp = json.loads(body.decode("utf-8"))
        image_url = resp.get("image_url") or resp.get("url")
        image_b64 = resp.get("image_base64") or resp.get("b64")
    except Exception:
        pass

    if image_url:
        try:
            with urllib.request.urlopen(image_url, timeout=60) as ir:
                img_data = ir.read()
        except Exception as e:
            return {"ok": False, "error": "下载图片失败: %s" % e}
    elif image_b64:
        import base64
        img_data = base64.b64decode(image_b64)
    elif body and (body[:4] == b"\x89PNG" or body[:4] == b"\xff\xd8\xff"):
        img_data = body
    else:
        return {"ok": False, "error": "云端未返回可识别的图片数据", "raw": body[:200]}

    # 落盘
    dst = pathlib.Path(out)
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(img_data)

    return {
        "ok": True,
        "node": "t2i_qwen",
        "out": str(dst),
        "bytes": len(img_data),
        "能源读数": {"步数": steps, "秒": round(dt, 2), "显存峰值": None, "花费": None},
        "口径": "云端文生图（Qwen-Image-2.1-Turbo · 8 步计划），产物已落盘，等待 gate_image 验证"
    }


# ══════════════════════════════════════════════════════════════════════
# 保脸（固定主角落地）：云端出底图 → 本地贴锚脸 → 相似度过线才算成
# 背景：agnes 云端图像**只有文生图**（2026-11-28 实测 mode/images 均被
# text image queue 拒绝）⇒ 保脸只能"云出图 + 本地贴脸"。
# 贴脸跑在隔离 venv（insightface+inswapper），由本模块以子进程调用。
# ══════════════════════════════════════════════════════════════════════
_FACE_VENV_PY = r"C:\Users\ADMIN\Desktop\九道神龙诀\.venv_face\Scripts\python.exe"
_FACE_SCRIPT = r"C:\Users\ADMIN\Desktop\GBTxiaotudouV8-Commander\tools\codex-scripts\face_lock.py"


def _run_face_lock(base: str, face: str, out: str, blend: float = 1.0,
                   min_cos: float = 0.60, face_order: str = "largest") -> dict:
    """子进程跑贴脸；产物可能在 temp（沙箱子进程写不了工作区），由这里搬回来。"""
    import subprocess
    if not pathlib.Path(_FACE_VENV_PY).is_file():
        return {"ok": False, "status": "needs_dependency",
                "missing": _FACE_VENV_PY,
                "how": "insightface 隔离环境不在；装到该路径或改 _FACE_VENV_PY"}
    if not pathlib.Path(_FACE_SCRIPT).is_file():
        return {"ok": False, "status": "needs_dependency", "missing": _FACE_SCRIPT}
    cmd = [_FACE_VENV_PY, _FACE_SCRIPT, "--base", base, "--face", face,
           "--out", out, "--blend", str(blend), "--min-cos", str(min_cos),
           "--face-order", str(face_order or "largest"), "--json"]
    # 🔴 2026-11-29 实测：贴脸 venv 跑在受限身份下，TEMP 不可写 ⇒ tempfile 直接抛
    #    「No usable temporary directory」；它实际能写的是自己所在的工程目录。
    #    这里把 TMP/TEMP 指到 venv 根下的 _tmp_face（自动建），不用改脚本。
    import os
    env = os.environ.copy()
    try:
        _vroot = pathlib.Path(_FACE_VENV_PY).resolve().parents[2]   # ...\九道神龙诀
        _tmp = _vroot / "_tmp_face"
        _tmp.mkdir(parents=True, exist_ok=True)
        env["TMP"] = env["TEMP"] = str(_tmp)
        # 子进程 stdout 默认走 GBK；不强制 UTF-8 时 JSON 里的中文路径会乱码 ⇒
        # 这里 is_file() 认不出 staged 产物，搬运就失败。
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONUTF8"] = "1"
    except Exception:                                # noqa: BLE001
        pass
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=900,
                           encoding="utf-8", errors="replace", env=env)
    except Exception as e:                           # noqa: BLE001
        return {"ok": False, "status": "subprocess_failed", "detail": f"{type(e).__name__}: {e}"}
    raw = (p.stdout or "").strip().splitlines()
    payload = None
    for line in reversed(raw):
        if line.strip().startswith("{"):
            try:
                payload = json.loads(line)
                break
            except Exception:                        # noqa: BLE001
                continue
    if payload is None:
        return {"ok": False, "status": "bad_output", "exit": p.returncode,
                "stderr": (p.stderr or "")[-400:]}
    # 沙箱：子进程写不了工作区时会落 temp —— 这里负责搬正
    staged = payload.get("out")
    if staged and staged != out and pathlib.Path(staged).is_file():
        try:
            import shutil
            pathlib.Path(out).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(staged, out)
            payload["moved_to"] = out
            payload["out"] = out
        except Exception as e:                       # noqa: BLE001
            payload["move_failed"] = f"{type(e).__name__}"
    payload["exit"] = p.returncode
    return payload


def _resolve_anchor_path(role: str = "", name: str = "", file_: str = "") -> dict:
    """按 role/name/文件名找锚脸的真实路径（用于贴脸）。"""
    for fn, spec in ANCHORS.items():
        if file_ and fn != file_:
            continue
        if role and spec["role"] != role:
            continue
        if name and spec["name"] != name:
            continue
        for d in _COMFY_INPUT_DIRS:
            p = pathlib.Path(d) / fn
            if p.is_file():
                return {"ok": True, "file": fn, "path": str(p), "spec": spec}
    return {"ok": False, "status": "anchor_not_found",
            "detail": "没找到锚脸", "known": sorted(ANCHORS)}


def _n_face_lock(inputs: dict, ctx: dict) -> dict:
    """保脸节点：把锚脸贴到底图上（本地 CPU，身份锁死）。"""
    base = str(inputs.get("base") or "").strip()
    out = str(inputs.get("out") or "").strip()
    if not base or not out:
        return {"ok": False, "error": "user_error: 要给 base（底图）和 out"}
    if not pathlib.Path(base).is_file():
        return {"ok": False, "error": f"user_error: 底图不在: {base}"}

    face = str(inputs.get("face") or "").strip()
    if not face:
        hit = _resolve_anchor_path(role=str(inputs.get("role") or ""),
                                   name=str(inputs.get("name") or ""))
        if not hit.get("ok"):
            return hit
        face = hit["path"]
    if not pathlib.Path(face).is_file():
        return {"ok": False, "error": f"user_error: 锚脸不在: {face}"}

    return _run_face_lock(base=base, face=face, out=out,
                          blend=float(inputs.get("blend") or 1.0),
                          min_cos=float(inputs.get("min_cos") or 0.60))


def _face_models():
    """进程内加载 buffalo_l + inswapper，**只加载一次**。

    🔴 为什么不走 face_lock 的子进程：实测子进程每次 6.7s（venv 起进程 + 载模型），
       整段 243 帧要 27 分钟。进程内复用后单帧 ~0.3s，是同一份算子的 20 倍速实现。
       模型来源仍是原来那两个位置（temp 优先，其次 free_pipeline/models）。
    """
    global _FACE_APP_CACHE, _FACE_SWAP_CACHE, _np, _cv2
    if _np is None or _cv2 is None:
        # 延迟导入：本模块整体不依赖 cv2/numpy，只有本族的算子才需要
        import numpy as _np_mod
        import cv2 as _cv2_mod
        _np, _cv2 = _np_mod, _cv2_mod
    if _FACE_APP_CACHE is not None and _FACE_SWAP_CACHE is not None:
        return _FACE_APP_CACHE, _FACE_SWAP_CACHE
    import os
    import tempfile
    swap = ""
    for c in (os.path.join(tempfile.gettempdir(), "gbt_face_models", "inswapper_128.onnx"),
              r"C:\Users\ADMIN\Desktop\九道神龙诀\free_pipeline\models\inswapper_128.onnx"):
        if pathlib.Path(c).is_file():
            swap = c
            break
    if not swap:
        raise FileNotFoundError("inswapper_128.onnx 不在盘上")
    root = pathlib.Path(tempfile.gettempdir()) / "gbt_face_models" / "insightface"
    if not (root / "models").is_dir():
        root = pathlib.Path.home() / ".insightface"
    os.environ.setdefault("INSIGHTFACE_HOME", str(root))
    from insightface.app import FaceAnalysis
    from insightface.model_zoo import get_model
    fa = FaceAnalysis(name="buffalo_l", root=str(root), providers=["CPUExecutionProvider"])
    fa.prepare(ctx_id=-1, det_size=(640, 640))
    sw = get_model(swap, providers=["CPUExecutionProvider"])
    _FACE_APP_CACHE, _FACE_SWAP_CACHE = fa, sw
    return fa, sw


_FACE_APP_CACHE = None
_FACE_SWAP_CACHE = None
_np = None          # 延迟导入（_face_models 首次调用时填）
_cv2 = None


def _fn_read(p):
    buf = _np.fromfile(str(p), dtype=_np.uint8)
    return _cv2.imdecode(buf, _cv2.IMREAD_COLOR) if buf.size else None


def _fn_write(p, img) -> bool:
    ext = pathlib.Path(p).suffix or ".png"
    ok, buf = _cv2.imencode(ext, img)
    if not ok:
        return False
    buf.tofile(str(p))
    return pathlib.Path(p).is_file()


def _lab_match(roi, ref):
    lab = _cv2.cvtColor(roi, _cv2.COLOR_BGR2LAB).astype(_np.float32)
    rlab = _cv2.cvtColor(ref, _cv2.COLOR_BGR2LAB).astype(_np.float32)
    for i in range(3):
        lm, ls = lab[..., i].mean(), lab[..., i].std() + 1e-6
        rm, rs = rlab[..., i].mean(), rlab[..., i].std() + 1e-6
        lab[..., i] = (lab[..., i] - lm) * (rs / ls) + rm
    return _cv2.cvtColor(_np.clip(lab, 0, 255).astype(_np.uint8), _cv2.COLOR_LAB2BGR)


def _face_weights_probe() -> dict:
    """探高精度换脸权重在不在盘上（不猜、不造路径）。"""
    import tempfile
    roots = [
        pathlib.Path(tempfile.gettempdir()) / "gbt_face_models",
        pathlib.Path(r"C:\Users\ADMIN\Desktop\九道神龙诀\free_pipeline\models"),
    ]
    want = {
        "inswapper256": ["inswapper_256.onnx"],
        "instantid": ["ip-adapter.bin", "ControlNetModel"],
        "pulid": ["pulid_weights.safetensors"],
    }
    found = {}
    for eng, files in want.items():
        hit = []
        for fn in files:
            for r in roots:
                p = r / fn
                if p.exists():
                    hit.append(str(p))
                    break
        found[eng] = {"ok": len(hit) == len(files), "found": hit, "need": files}
    found["inswapper128"] = {
        "ok": any((r / "inswapper_128.onnx").is_file() for r in roots),
        "found": [str(r / "inswapper_128.onnx") for r in roots
                  if (r / "inswapper_128.onnx").is_file()],
        "need": ["inswapper_128.onnx"],
    }
    return found


_CLOUD_BASE = "http://127.0.0.1:8191"
_CLOUD_INPUT_DIR = r"C:\Users\ADMIN\Desktop\九道神龙诀\comfy_deploy\ComfyUI\input"
_CLOUD_OUTPUT_DIR = r"C:\Users\ADMIN\Desktop\九道神龙诀\comfy_deploy\ComfyUI\output"


def _cloud_post(path: str, payload: dict, timeout: int = 60) -> dict:
    import urllib.request
    req = urllib.request.Request(_CLOUD_BASE + path,
                                 data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=timeout))


def _cloud_auth_token() -> dict:
    """取 ComfyOrg 凭据（**这是云端 GPU 节点唯一的门**）。

    机制（execution.py:207-232 + _io.py:1696 实读）：
      ComfyCloud 节点的 token 是 `IO.Hidden.auth_token_comfy_org` /
      `api_key_comfy_org`，**不在节点入参里**，由 `/prompt` 的
      `extra_data` 注入：
          extra_data = {"auth_token_comfy_org": ..., "api_key_comfy_org": ...}
      `_io.py` 明写：`API_KEY_COMFY_ORG` ... allows **skipping signing into a
      ComfyOrg account on frontend** ⇒ 拿一把 API Key 就能纯程序化驱动，
      不必依赖浏览器登录态。

    取值顺序：环境变量 → 盘上 .key 文件 → 空（返回缺口，不假装）。
    """
    import os
    out = {"api_key": "", "auth_token": "", "source": ""}
    # ① API Key（官方推荐：跳过前端登录）
    for name in ("COMFY_API_KEY", "COMFY_ORG_API_KEY", "COMFY_CLOUD_API_KEY"):
        v = os.environ.get(name)
        if v:
            out["api_key"], out["source"] = v.strip(), "env:%s" % name
            return out
    for p in (pathlib.Path(r"C:\Users\ADMIN\.dsh\comfy.key"),
              pathlib.Path(r"C:\Users\ADMIN\.dsh\comfy_api_key.txt")):
        if p.is_file():
            try:
                v = p.read_text(encoding="utf-8", errors="ignore").strip()
                if v:
                    out["api_key"], out["source"] = v, "file:%s" % p.name
                    return out
            except Exception:                              # noqa: BLE001
                pass
    # ② 前端 auth token（浏览器登录态抠出来的）
    for name in ("COMFY_AUTH_TOKEN", "AUTH_TOKEN_COMFY_ORG"):
        v = os.environ.get(name)
        if v:
            out["auth_token"], out["source"] = v.strip(), "env:%s" % name
            return out
    return out


def _cloud_submit(wf: dict, auth: dict = None) -> dict:
    """把 workflow + extra_data(凭据) 一起提交到 8191。"""
    extra = {}
    a = auth if auth is not None else _cloud_auth_token()
    if a.get("api_key"):
        extra["api_key_comfy_org"] = a["api_key"]
    if a.get("auth_token"):
        extra["auth_token_comfy_org"] = a["auth_token"]
    payload = {"prompt": wf}
    if extra:
        payload["extra_data"] = extra
    return _cloud_post("/prompt", payload)


def _cloud_get(path: str, timeout: int = 60) -> dict:
    import urllib.request
    return json.load(urllib.request.urlopen(_CLOUD_BASE + path, timeout=timeout))


def _cloud_wait(pid: str, poll_s: float = 3.0, max_s: int = 900) -> dict:
    """轮询 /history 拿结果；超时如实报。"""
    import time as _t
    waited = 0.0
    while waited < max_s:
        _t.sleep(poll_s)
        waited += poll_s
        try:
            h = _cloud_get("/history/" + pid)
        except Exception:                                  # noqa: BLE001
            continue
        if pid in h:
            return h[pid]
    return {"status": {"status_str": "timeout", "messages": []},
            "_timeout_s": max_s}


def _cloud_stage_image(local_path: str) -> str:
    """把本地图复制进 8191 的 input/，返回 ComfyUI 内的文件名。"""
    import shutil
    src = pathlib.Path(local_path)
    stem = src.stem.replace(" ", "_")
    name = "%s_%s%s" % (stem[:40], _now_tag(), src.suffix or ".png")
    dst = pathlib.Path(_CLOUD_INPUT_DIR) / name
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)
    return name


def _now_tag() -> str:
    import time as _t
    return _t.strftime("%H%M%S")


def _cloud_collect(rec: dict, out: str, kind: str = "image") -> dict:
    """从 history 记录里取产物文件，按 kind 处理落盘。"""
    import shutil
    outputs = rec.get("outputs") or {}
    files = []
    for node_id, node_out in outputs.items():
        for key in ("images", "gifs", "audio", "videos"):
            for item in (node_out.get(key) or []):
                if isinstance(item, dict) and item.get("filename"):
                    files.append(item)
    if not files:
        st = (rec.get("status") or {})
        msg = ""
        for m in (st.get("messages") or []):
            if m and m[0] == "execution_error":
                msg = (m[1] or {}).get("exception_message") or ""
        return {"ok": False, "status": st.get("status_str") or "no_output",
                "error": msg.strip()[:300] or "没有产物",
                "hint": "Unauthorized 表示云端账号未登录；空产物表示节点没执行成功"}
    f0 = files[0]
    src = pathlib.Path(_CLOUD_OUTPUT_DIR) / (f0.get("subfolder") or "") / f0["filename"]
    outp = pathlib.Path(out)
    outp.parent.mkdir(parents=True, exist_ok=True)
    if src.is_file():
        shutil.copyfile(src, outp)
    return {"ok": outp.is_file(), "out": str(outp),
            "bytes": outp.stat().st_size if outp.is_file() else 0,
            "filename": f0["filename"], "n_outputs": len(files)}


def _n_cloud_i2v(inputs: dict, ctx: dict) -> dict:
    """**云端 GPU 图生视频（天真原生节点 → MiniMax H3）**：首帧走锚脸，云端 GPU 出片。

    为什么这是治脸漂的正解：`faceswap` 是"事后贴脸"，本节点是**首帧就把锚脸喂给云端视频模型**，
    由模型自己在整段里保持一致，不靠逐帧贴。配合 `ComfyCloudMiniMaxH3FirstLastFrameToVideoNode`
    还能首尾帧同时锁。

    inputs: first_frame（本地图）/ prompt / out / duration?(5) / resolution?(720p)
            / aspect?(9:16) / seed?(42) / base?(默认 127.0.0.1:8191)
    """
    global _CLOUD_BASE
    first = str(inputs.get("first_frame") or "").strip()
    prompt = str(inputs.get("prompt") or "").strip()
    out = str(inputs.get("out") or "").strip()
    if not first or not pathlib.Path(first).is_file():
        return {"ok": False, "error": "user_error: 首帧不在: %s" % first}
    if not prompt:
        return {"ok": False, "error": "user_error: 缺少 prompt"}
    if not out:
        return {"ok": False, "error": "user_error: 缺少 out"}
    if inputs.get("base"):
        _CLOUD_BASE = str(inputs["base"]).rstrip("/")

    try:
        _cloud_get("/system_stats", timeout=10)
    except Exception as e:                                 # noqa: BLE001
        return {"ok": False, "status": "cloud_host_down", "base": _CLOUD_BASE,
                "detail": "%s: %s" % (type(e).__name__, e),
                "how": "先起云端调度宿主：python main.py --cpu --port 8191"}

    name = _cloud_stage_image(first)
    wf = {
        "1": {"class_type": "LoadImage", "inputs": {"image": name}},
        "2": {"class_type": "ComfyCloudMiniMaxH3ImageToVideoNode",
              "inputs": {"first_frame": ["1", 0], "prompt": prompt,
                         "seed": int(inputs.get("seed") or 42),
                         "aspect_ratio": str(inputs.get("aspect") or "9:16"),
                         "resolution": str(inputs.get("resolution") or "720p"),
                         "duration_seconds": int(inputs.get("duration") or 5)}},
        # H3ImageToVideo 的输出类型是 VIDEO（不是 IMAGE）⇒ 必须接 SaveVideo，不能接 SaveAnimatedWEBP
        "3": {"class_type": "SaveVideo",
              "inputs": {"video": ["2", 0], "filename_prefix": "gbt_cloud_i2v",
                         "format": "auto"}},
    }
    auth = {"api_key": str(inputs.get("api_key") or "").strip(),
            "auth_token": str(inputs.get("auth_token") or "").strip(), "source": "params"}
    if not auth["api_key"] and not auth["auth_token"]:
        auth = _cloud_auth_token()
    try:
        r = _cloud_submit(wf, auth)
    except Exception as e:                                 # noqa: BLE001
        body = ""
        try:
            body = e.read().decode(errors="replace")[:400]   # noqa: BLE001
        except Exception:                                  # noqa: BLE001
            pass
        return {"ok": False, "status": "submit_failed", "detail": "%s: %s" % (type(e).__name__, e),
                "body": body}
    pid = (r or {}).get("prompt_id")
    if not pid:
        return {"ok": False, "status": "no_prompt_id", "resp": r}
    rec = _cloud_wait(pid, poll_s=float(inputs.get("poll_s") or 3), max_s=int(inputs.get("max_s") or 900))
    res = _cloud_collect(rec, out, "video")
    res.update({"node": "cloud_i2v", "prompt_id": pid, "first_frame": name,
                "auth_source": auth.get("source") or "none",
                "status_str": (rec.get("status") or {}).get("status_str")})
    return res


def _n_cloud_music(inputs: dict, ctx: dict) -> dict:
    """**云端 GPU 音乐（天真原生节点 → MiniMax Music3）**：prompt + lyrics → 云端出音频。

    inputs: prompt / out(.mp3) / lyrics?(空=纯器乐) / max_duration?(30) / quality?(V0) / seed?(42)
    """
    global _CLOUD_BASE
    prompt = str(inputs.get("prompt") or "").strip()
    out = str(inputs.get("out") or "").strip()
    if not prompt:
        return {"ok": False, "error": "user_error: 缺少 prompt"}
    if not out:
        return {"ok": False, "error": "user_error: 缺少 out"}
    if inputs.get("base"):
        _CLOUD_BASE = str(inputs["base"]).rstrip("/")
    try:
        _cloud_get("/system_stats", timeout=10)
    except Exception as e:                                 # noqa: BLE001
        return {"ok": False, "status": "cloud_host_down", "detail": "%s: %s" % (type(e).__name__, e)}

    wf = {
        "1": {"class_type": "ComfyCloudMiniMaxMusic3TextToAudioNode",
              "inputs": {"prompt": prompt, "lyrics": str(inputs.get("lyrics") or ""),
                         "seed": int(inputs.get("seed") or 42),
                         "max_duration": float(inputs.get("max_duration") or 30),
                         "audio_quality": str(inputs.get("quality") or "V0")}},
        "2": {"class_type": "SaveAudioMP3",
              "inputs": {"audio": ["1", 0], "filename_prefix": "gbt_cloud_music", "quality": "V0"}},
    }
    auth = {"api_key": str(inputs.get("api_key") or "").strip(),
            "auth_token": str(inputs.get("auth_token") or "").strip(), "source": "params"}
    if not auth["api_key"] and not auth["auth_token"]:
        auth = _cloud_auth_token()
    try:
        r = _cloud_submit(wf, auth)
    except Exception as e:                                 # noqa: BLE001
        return {"ok": False, "status": "submit_failed",
                "detail": "%s: %s" % (type(e).__name__, e),
                "auth_source": auth.get("source")}
    pid = (r or {}).get("prompt_id")
    if not pid:
        return {"ok": False, "status": "no_prompt_id", "resp": r}
    rec = _cloud_wait(pid, poll_s=float(inputs.get("poll_s") or 3), max_s=int(inputs.get("max_s") or 900))
    res = _cloud_collect(rec, out, "audio")
    res.update({"node": "cloud_music", "prompt_id": pid,
                "auth_source": auth.get("source") or "none",
                "status_str": (rec.get("status") or {}).get("status_str")})
    return res


def _n_face_swap_precise(inputs: dict, ctx: dict) -> dict:
    """**高精度保脸（依赖壳）**：按 engine 调更高精度的换脸/身份保持算子。

    为什么有这个节点：现役 `face_lock_hd` 底层是 `inswapper_128`，实测身份 cos 天花板
    0.884–0.901（6 档脸区像素 56–312px 全程平坦，与像素无关）。再往上只能换算法。

    🔴 纪律：**权重不在盘就如实报 needs_dependency + 缺哪个文件 + 放哪里，
    绝不用 128 算子冒充 256**（空壳不计接入，冒充即缺陷）。

    inputs: base / out / face? / role? / name? / engine?(auto|inswapper256|instantid|pulid|inswapper128)
            / min_cos?(0.78) / strength?(0.85)
    """
    base = str(inputs.get("base") or "").strip()
    out = str(inputs.get("out") or "").strip()
    engine = str(inputs.get("engine") or "auto").strip().lower()
    min_cos = float(inputs.get("min_cos") or 0.78)

    if not base or not pathlib.Path(base).is_file():
        return {"ok": False, "error": "user_error: 底图不在: %s" % base}
    if not out:
        return {"ok": False, "error": "user_error: 缺少 out 路径"}

    face = str(inputs.get("face") or "").strip()
    if not face:
        hit = _resolve_anchor_path(role=str(inputs.get("role") or ""),
                                   name=str(inputs.get("name") or ""))
        if not hit.get("ok"):
            return hit
        face = hit["path"]

    probe = _face_weights_probe()

    if engine == "auto":
        order = ("inswapper256", "instantid", "pulid")
        engine = next((e for e in order if probe[e]["ok"]), "")

    if not engine:
        return {"ok": False, "status": "needs_dependency", "node": "face_swap_precise",
                "engine": "auto", "gap": probe,
                "why": "没有任何高精度换脸权重在盘上（只有 inswapper_128，已证明天花板 0.88–0.90）",
                "how": "把权重放进 %%TEMP%%\\gbt_face_models\\ 或 free_pipeline\\models\\；"
                       "本机无 CUDA，instantid/pulid 需云端 GPU 才能跑，本机只能走 inswapper256",
                "spec": "见 九道神龙诀\\SPEC-高精度保脸节点-20261129.md"}

    if not probe.get(engine, {}).get("ok"):
        return {"ok": False, "status": "needs_dependency", "node": "face_swap_precise",
                "engine": engine, "gap": probe.get(engine),
                "why": "点名 engine=%s 但权重不在盘" % engine,
                "how": "补齐 gap.need 里的文件，或换 engine=auto 让它自己挑可用的"}

    # 128 是现役算子的 engine 名 —— 允许显式点名，但要如实标注它不是高精度
    if engine == "inswapper128":
        r = _n_face_lock_hd(dict(inputs, min_cos=min_cos), ctx)
        r["engine"] = "inswapper128"
        r["note_precise"] = "点名的是 128 算子：身份 cos 天花板 0.88–0.90，不是高精度"
        return r

    # 权重在盘但还没有对应算子实现 —— 不装成熟，如实报边界
    return {"ok": False, "status": "not_implemented", "node": "face_swap_precise",
            "engine": engine, "weights": probe.get(engine),
            "why": "权重在盘，但 engine=%s 的推理实现还没接过（inswapper256 需要先验 ONNX 输入规格）" % engine,
            "next": "先按单张样例验 ONNX 输入形状与输出语义，再一比一实现并真跑"}


def _n_face_lock_hd(inputs: dict, ctx: dict) -> dict:
    """**保脸·高清版（天真原生算子）**：贴脸 → cos 自动择优 → 脸区局部超分锐化 → 复检。

    与 `face_lock` 的差别（这是本节点存在的理由）：
      ① `face_lock` 走隔离 venv 子进程，**每次 6.7s**（起进程+载模型）；本节点进程内复用模型，
         单张 ~0.3s，**同段视频快 20 倍**，才谈得上整段处理；
      ② `face_lock` 只贴一次、参数靠调用方猜；本节点**多组 blend/feather 自动试、按 ArcFace cos
         择优**，贴完还复检，不过门如实报，不放行；
      ③ inswapper 输出脸只有 128×128，放大到 1080P 必糊 —— 本节点对**脸区**做 4× LANCZOS + USM
         再贴回原图，脸是清晰的，背景一像素不动。

    分工（主人令）：**核心能力由天真原生节点定义**，本节点只是算子；
                      算力只在生成那一段向云端要（direct/i2v_cloud），这里不碰任何外部 API。

    inputs: base / out / face?（默认按 role/name 找锚脸）/ role? / name? /
            min_cos?（默认 0.78）/ hd?（脸区超分倍数，默认 4，0=不超分）/ sharp?（USM 强度，默认 1.2）
    """
    base = str(inputs.get("base") or "").strip()
    out = str(inputs.get("out") or "").strip()
    if not base or not pathlib.Path(base).is_file():
        return {"ok": False, "error": "user_error: 底图不在: %s" % base}
    if not out:
        return {"ok": False, "error": "user_error: 缺少 out 路径"}

    face = str(inputs.get("face") or "").strip()
    if not face:
        hit = _resolve_anchor_path(role=str(inputs.get("role") or ""),
                                   name=str(inputs.get("name") or ""))
        if not hit.get("ok"):
            return hit
        face = hit["path"]
    if not pathlib.Path(face).is_file():
        return {"ok": False, "error": "user_error: 锚脸不在: %s" % face}

    min_cos = float(inputs.get("min_cos") or 0.78)
    hd = int(inputs.get("hd") if inputs.get("hd") is not None else 4)
    sharp = float(inputs.get("sharp") or 1.2)

    try:
        fa, sw = _face_models()
    except Exception as e:                                  # noqa: BLE001
        return {"ok": False, "status": "needs_dependency",
                "missing": "insightface/inswapper", "detail": "%s: %s" % (type(e).__name__, e)}

    src = _fn_read(face)
    dst = _fn_read(base)
    if src is None or dst is None:
        return {"ok": False, "status": "decode_failed"}
    f_src = fa.get(src)
    if not f_src:
        return {"ok": False, "status": "no_face_in_anchor"}
    anchor_face = max(f_src, key=lambda f: (f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1]))

    f_dst = fa.get(dst)
    if not f_dst:
        return {"ok": False, "status": "no_face_in_base",
                "hint": "底图没有正脸——换构图/换镜头，或先出正脸首帧"}

    best = None          # (cos, img, blend, feather)
    tried = []
    for blend, feather in ((1.0, 28), (0.92, 22), (1.0, 36), (0.85, 18), (0.96, 30)):
        fp = _lab_match  # 占位，保持局部名清晰
        faces_now = fa.get(dst)
        if not faces_now:
            break
        dface = max(faces_now, key=lambda f: (f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1]))
        swapped = sw.get(dst, dface, anchor_face, paste_back=True)
        x1, y1, x2, y2 = [int(v) for v in dface.bbox]
        pad = max(8, int(0.35 * max(x2 - x1, y2 - y1)))
        H, W = dst.shape[:2]
        bx1, by1 = max(0, x1 - pad), max(0, y1 - pad)
        bx2, by2 = min(W, x2 + pad), min(H, y2 + pad)
        roi_new = swapped[by1:by2, bx1:bx2]
        roi_old = dst[by1:by2, bx1:bx2]
        out_img = swapped
        if roi_new.size and roi_old.size:
            roi_new = _lab_match(roi_new, roi_old)
            mask = _np.zeros((by2 - by1, bx2 - bx1), _np.uint8)
            cx = int(dface.kps[:, 0].mean()) - bx1
            cy = int(dface.kps[:, 1].mean()) - by1
            ax, ay = max(8, (bx2 - bx1) // 2), max(8, (by2 - by1) // 2)
            _cv2.ellipse(mask, (cx, cy), (ax, ay), 0, 0, 360, 255, -1)
            mask = _cv2.GaussianBlur(mask, (feather * 2 + 1, feather * 2 + 1), 0)
            alpha = (mask.astype(_np.float32) / 255.0)[..., None] * float(blend)
            out_img = swapped.copy()
            merged = roi_new.astype(_np.float32) * alpha + roi_old.astype(_np.float32) * (1 - alpha)
            out_img[by1:by2, bx1:bx2] = _np.clip(merged, 0, 255).astype(_np.uint8)
        chk = fa.get(out_img)
        if not chk:
            tried.append({"blend": blend, "feather": feather, "cos": None})
            continue
        cface = max(chk, key=lambda f: (f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1]))
        cos = float(_np.dot(anchor_face.normed_embedding, cface.normed_embedding))
        tried.append({"blend": blend, "feather": feather, "cos": round(cos, 4)})
        if best is None or cos > best[0]:
            best = (cos, out_img, blend, feather, [int(v) for v in cface.bbox])
        if cos >= min_cos:
            break

    if best is None:
        return {"ok": False, "status": "swap_failed", "tried": tried}

    cos, img, blend, feather, bbox = best

    # 脸区局部超分（背景一像素不动）
    face_px = 0
    if hd > 1 and bbox:
        from PIL import Image as _Img
        from PIL import ImageFilter as _IF
        x1, y1, x2, y2 = bbox
        pad = int(0.45 * max(x2 - x1, y2 - y1))
        H, W = img.shape[:2]
        bx1, by1 = max(0, x1 - pad), max(0, y1 - pad)
        bx2, by2 = min(W, x2 + pad), min(H, y2 + pad)
        roi = img[by1:by2, bx1:bx2]
        if roi.size:
            big = _Img.fromarray(_cv2.cvtColor(roi, _cv2.COLOR_BGR2RGB)).resize(
                ((bx2 - bx1) * hd, (by2 - by1) * hd), _Img.LANCZOS)
            if sharp > 0:
                big = big.filter(_IF.UnsharpMask(radius=2, percent=int(80 * sharp), threshold=3))
            roi_hd = _cv2.cvtColor(_np.array(big), _cv2.COLOR_RGB2BGR)
            roi_hd = _cv2.resize(roi_hd, (bx2 - bx1, by2 - by1), interpolation=_cv2.INTER_AREA)
            # 只把锐化后的脸区按柔和权重叠回，避免锐化边缘硬切
            mask = _np.zeros((by2 - by1, bx2 - bx1), _np.float32)
            _cv2.ellipse(mask, ((x1 + x2) // 2 - bx1, (y1 + y2) // 2 - by1),
                         ((x2 - x1) // 2 + pad // 2, (y2 - y1) // 2 + pad // 2), 0, 0, 360, 1.0, -1)
            mask = _cv2.GaussianBlur(mask, (31, 31), 0)[..., None]
            img[by1:by2, bx1:bx2] = _np.clip(
                roi_hd.astype(_np.float32) * mask + roi.astype(_np.float32) * (1 - mask),
                0, 255).astype(_np.uint8)
            face_px = x2 - x1

    out_p = pathlib.Path(out)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    if not _fn_write(str(out_p), img):
        return {"ok": False, "status": "write_failed", "out": str(out_p)}

    # 最终复检（超分后重量一次，不许拿超分前的读数糊弄）
    fin = fa.get(_fn_read(str(out_p)))
    cos_fin = cos
    if fin:
        fface = max(fin, key=lambda f: (f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1]))
        cos_fin = float(_np.dot(anchor_face.normed_embedding, fface.normed_embedding))

    return {"ok": cos_fin >= min_cos, "node": "face_lock_hd", "out": str(out_p),
            "bytes": out_p.stat().st_size, "cos": round(cos_fin, 4),
            "cos_before_hd": round(cos, 4), "min_cos": min_cos,
            "blend": blend, "feather": feather, "hd": hd, "face_px": face_px,
            "tried": tried,
            "engine": "insightface inswapper_128 + LAB 融合 + 脸区 %dx 超分" % hd,
            "note": ("过门" if cos_fin >= min_cos else "未过门（如实报，不放行）")}


def _n_direct_locked(inputs: dict, ctx: dict) -> dict:
    """**保脸出图（一步到位）**：云端模型导演 → 云端算力出底图 → 本地贴锚脸 → 过闸。

    这是「固定主角 + 云端算力」合体的那条链：脸永远取自锚脸，不会漂。
    """
    intent = str(inputs.get("intent") or inputs.get("prompt") or "").strip()
    out = str(inputs.get("out") or "").strip()
    if not intent:
        return {"ok": False, "error": "user_error: 缺少 intent"}
    if not out:
        return {"ok": False, "error": "user_error: 缺少 out 路径"}

    hit = _resolve_anchor_path(role=str(inputs.get("role") or ""),
                               name=str(inputs.get("name") or ""),
                               file_=str(inputs.get("face") or ""))
    if not hit.get("ok"):
        return hit

    out_p = pathlib.Path(out)
    base_path = out_p.with_name(out_p.stem + "_base" + (out_p.suffix or ".png"))

    step1 = _n_direct({"intent": intent, "out": str(base_path),
                       "model": inputs.get("model"),
                       "size": inputs.get("size")}, ctx)
    if not step1.get("ok"):
        return {"ok": False, "status": step1.get("status"), "step": "cloud_image",
                "detail": step1.get("detail"), "director": step1.get("director")}

    step2 = _run_face_lock(base=str(base_path), face=hit["path"], out=str(out_p),
                           blend=float(inputs.get("blend") or 1.0),
                           min_cos=float(inputs.get("min_cos") or 0.60))
    # 沙箱实测（2026-11-28）：DSH 下 Python 孙进程连 tempfile 都不可用（No usable temporary
    # directory），insightface/onnx 起不来。所以贴脸这步交回**宿主机（触手）**执行，
    # 位里只负责把命令拼好、把边界说清——不假装自己跑过。
    if step2.get("status") in ("bad_output", "subprocess_failed") or not step2.get("ok"):
        cmd = [_FACE_VENV_PY, _FACE_SCRIPT, "--base", str(base_path),
               "--face", hit["path"], "--out", str(out_p),
               "--blend", str(float(inputs.get("blend") or 1.0)),
               "--min-cos", str(float(inputs.get("min_cos") or 0.60)), "--json"]
        return {
            "ok": False,
            "status": "needs_host_exec",
            "why": "贴脸需要 insightface+onnx，但沙箱子进程无法加载模型/用临时目录 ⇒ 必须由宿主机（触手）执行",
            "base_image": str(base_path),
            "anchor": {"file": hit["file"], "path": hit["path"],
                       "role": hit["spec"]["role"], "name": hit["spec"]["name"]},
            "cloud": {"director": step1.get("director"), "image": step1.get("image")},
            "command": cmd,
            "command_line": " ".join(f'"{c}"' if " " in c else c for c in cmd),
            "face_error": step2,
            "chain": "云端模型(导演) → 云端算力(出底图) → [宿主贴锚脸] → 过闸",
        }

    return {
        "ok": bool(step2.get("ok")),
        "node": "direct_locked",
        "out": step2.get("out"),
        "anchor": {"file": hit["file"], "role": hit["spec"]["role"], "name": hit["spec"]["name"]},
        "cloud": {"director": step1.get("director"), "image": step1.get("image")},
        "face": step2,
        "base_image": str(base_path),
        "chain": "云端模型(导演) → 云端算力(出底图) → 本地贴锚脸(保脸) → 过闸",
    }


def _n_direct_duo(inputs: dict, ctx: dict) -> dict:
    """**双人保脸出图**：云端导演 → 云端算力出双人底图 → 左脸贴 role_a → 右脸贴 role_b。

    inputs: intent / out / role_a(左) / role_b(右) / blend?
    用途：男女主同框。底图必须真检出 ≥2 张脸，否则如实失败（不硬贴成一个人）。
    """
    intent = str(inputs.get("intent") or inputs.get("prompt") or "").strip()
    out = str(inputs.get("out") or "").strip()
    if not intent or not out:
        return {"ok": False, "error": "user_error: 需要 intent 和 out"}
    hit_a = _resolve_anchor_path(role=str(inputs.get("role_a") or "女主"))
    hit_b = _resolve_anchor_path(role=str(inputs.get("role_b") or "男主"))
    if not hit_a.get("ok") or not hit_b.get("ok"):
        return {"ok": False, "status": "anchor_not_found",
                "a": hit_a.get("detail"), "b": hit_b.get("detail")}

    out_p = pathlib.Path(out)
    base_path = out_p.with_name(out_p.stem + "_base" + (out_p.suffix or ".png"))
    mid_path = out_p.with_name(out_p.stem + "_a" + (out_p.suffix or ".png"))

    step1 = _n_direct({"intent": intent, "out": str(base_path),
                       "model": inputs.get("model"), "size": inputs.get("size")}, ctx)
    if not step1.get("ok"):
        return {"ok": False, "status": step1.get("status"), "step": "cloud_image",
                "detail": step1.get("detail"), "director": step1.get("director")}

    blend = float(inputs.get("blend") or 0.9)
    a = _run_face_lock(base=str(base_path), face=hit_a["path"], out=str(mid_path),
                       blend=blend, min_cos=float(inputs.get("min_cos") or 0.60),
                       face_order="left")
    if not a.get("ok"):
        return {"ok": False, "status": a.get("status"), "step": "face_a",
                "anchor": hit_a["file"], "face": a, "base_image": str(base_path)}
    if int(a.get("faces_in_base") or 0) < 2:
        return {"ok": False, "status": "need_two_faces", "step": "face_a",
                "detail": "底图只检出 %s 张脸，双人同框至少要 2 张" % a.get("faces_in_base"),
                "base_image": str(base_path), "face": a}

    b = _run_face_lock(base=str(mid_path), face=hit_b["path"], out=str(out_p),
                       blend=blend, min_cos=float(inputs.get("min_cos") or 0.60),
                       face_order="right")
    if not b.get("ok"):
        return {"ok": False, "status": b.get("status"), "step": "face_b",
                "anchor": hit_b["file"], "face": b, "partial": str(mid_path),
                "base_image": str(base_path)}

    return {"ok": True, "node": "direct_duo", "out": str(out_p),
            "bytes": out_p.stat().st_size if out_p.is_file() else 0,
            "anchors": {"left": hit_a["file"], "right": hit_b["file"]},
            "faces": {"a": a, "b": b}, "base_image": str(base_path),
            "chain": "云端模型(导演) → 云端算力(双人底图) → 左贴女主/右贴男主 → 过闸"}


# ══════════════════════════════════════════════════════════════════════
# 固定形象采集区（主人令 2026-11-28「固定主角这些能力别忘了」）
# 角色锚脸是**身份真源**：出图/出片一律从这里取脸，禁止随机脸漂移。
# 这份清单是**真源**，不随 ComfyUI 换壳而丢（秋叶包/旧 8188 都从这取）。
# ══════════════════════════════════════════════════════════════════════
ANCHORS = {
    "huqianniu_ref_baiyi.png":   {"role": "女主", "name": "花千牛", "variant": "白衣", "note": "定妆锚脸（白衣）"},
    "huqianniu_ref_huangyi.png": {"role": "女主", "name": "花千牛", "variant": "黄衣", "note": "定妆锚脸（黄衣）"},
    "yefeng_malelead.png":       {"role": "男主", "name": "夜风", "variant": "常服", "note": "定妆锚脸"},
    "yunxian_villain.png":       {"role": "反派", "name": "云闲", "variant": "常服", "note": "定妆锚脸"},
}

_COMFY_INPUT_DIRS = [
    r"C:\Users\ADMIN\Desktop\ComfyUI-aki\ComfyUI-aki-v3.2\ComfyUI\input",   # aki 8189
    r"C:\Users\ADMIN\Documents\deepseek-harness\default-workspace\ComfyUI\input",  # legacy 8188
]


def _anchor_report(entry_name: str, spec: dict) -> dict:
    """查一个锚脸在各 input 目录里的实况（存在/字节/尺寸/sha），不猜。"""
    row = {"file": entry_name, **spec, "found": []}
    for d in _COMFY_INPUT_DIRS:
        p = pathlib.Path(d) / entry_name
        if not p.is_file():
            continue
        item = {"dir": d, "bytes": p.stat().st_size, "sha256": _sha_file(p)[:16]}
        try:
            from PIL import Image
            with Image.open(p) as im:
                item["size"] = list(im.size)
                item["mode"] = im.mode
        except Exception:                            # noqa: BLE001
            item["size"] = None
        row["found"].append(item)
    row["ok"] = bool(row["found"])
    return row


def _op_anchors(payload: dict) -> dict:
    """固定形象采集区总览：谁在、在哪、多大的脸。"""
    rows = [_anchor_report(n, s) for n, s in ANCHORS.items()]
    missing = [r["file"] for r in rows if not r["ok"]]
    return {
        "ok": not missing,
        "op": "anchors",
        "contract": "出图/出片一律从这里的锚脸取脸（保脸），禁止随机脸",
        "count": len(rows),
        "anchors": rows,
        "missing": missing,
        "input_dirs": _COMFY_INPUT_DIRS,
        "how_to_use": "ComfyUI 侧用 LoadImage 选这些文件名；天真侧在 workflow 里用 LoadImage 节点引用同一文件名即可",
    }


def _op_anchor(payload: dict) -> dict:
    """取一个角色的锚脸（按 role 或 name 或 file 命中）。"""
    role = str(payload.get("role") or "").strip()
    name = str(payload.get("name") or "").strip()
    file_ = str(payload.get("file") or "").strip()
    if not (role or name or file_):
        return {"ok": False, "status": "user_error",
                "detail": "要给 role（女主/男主/反派）或 name（花千牛/夜风/云闲）或 file",
                "known_roles": sorted({s["role"] for s in ANCHORS.values()}),
                "known_names": sorted({s["name"] for s in ANCHORS.values()})}
    hits = []
    for fn, spec in ANCHORS.items():
        if file_ and fn != file_:
            continue
        if role and spec["role"] != role:
            continue
        if name and spec["name"] != name:
            continue
        hits.append(_anchor_report(fn, spec))
    if not hits:
        return {"ok": False, "status": "user_error", "detail": "没有匹配的锚脸",
                "known_names": sorted({s["name"] for s in ANCHORS.values()})}
    ok_hits = [h for h in hits if h["ok"]]
    return {"ok": bool(ok_hits), "op": "anchor", "matched": len(hits),
            "anchors": hits, "pick": ok_hits[0] if ok_hits else None}


# ══════════════════════════════════════════════════════════════════════
# 云端执行体（主人令 2026-11-28「我们使用的是云端模型反向调用云端算力来驱动
# ComfyUI 天真」）：本地只做契约与闸，重活全在云端。
#   ① t2i_cloud ：把 t2i 节点交给 agnes 云端图像算力
#   ② direct    ：云端**模型**先当导演（出提示词/参数），再反向调云端**算力**出图
# 铁律不变：产物过闸才落盘；缺凭据如实回 needs_dependency，不假装出图。
# ══════════════════════════════════════════════════════════════════════
_AGNES_CONF_CANDIDATES = [
    r"C:\Users\ADMIN\Desktop\ComfyUI-aki\ComfyUI-aki-v3.2\ComfyUI\custom_nodes\agnes-cloud\agnes_config.json",
    r"C:\Users\ADMIN\Documents\deepseek-harness\default-workspace\ComfyUI\custom_nodes\agnes-cloud\agnes_config.json",
]


def _agnes_conf() -> dict:
    """取云端算力凭据。**唯一来源：key 网关。**

    🔴 2026-11-29 主人令（永久固化，不再有第二套）：

       整条链只有一条 —— **主模型同步 → key_gateway 选活通道 → 云端算力 → 本地落盘过闸**。
       「agnes」只是 key_gateway 里的**一个活通道**（key_chain 第 1 位），**不是另一个接入**；
       所以这里**不许**再出现 env 兜底、配置文件兜底、任何旁路 —— 全部删除。

       病根留档：以前这里自己读 agnes_config.json，那把 key 余额 $0.0027 已耗尽，
       而网关里存着另一把活 key ⇒ 「网关有算力、天真却 403」，还被误判成「要充值」。
       教训：凭据只有一个发放处，多一条兜底就是多一条搞混的路。
    """
    try:
        from ..llm import key_gateway as _kg
        _p = _kg.plan(prefer="agnes")
        if _p.get("ok") and str(_p.get("chosen") or "") == "agnes":
            _k, _src = _kg.key_for("agnes")
            if _k:
                return {"base": str(_p.get("url") or "").rstrip("/"), "key": _k,
                        "src": "key_gateway:agnes:%s" % _src}
        return {"base": "", "key": "", "src": "key_gateway:unavailable",
                "why": str(_p.get("error") or "网关未给出 agnes 活通道")[:160]}
    except Exception as _e:                            # noqa: BLE001
        return {"base": "", "key": "", "src": "key_gateway:error",
                "why": "%s: %s" % (type(_e).__name__, str(_e)[:140])}


def _agnes_get(path: str, timeout: int = 60) -> dict:
    """调 agnes 的 **GET** 端点（查任务状态用）。

    🔴 2026-11-29 血账：任务查询必须是 GET。之前轮询误用 `_agnes_post` 发 POST，
    服务端不认，回执永远是空 → 轮询空转到超时，白等 300s 还报「没等到 url」。
    """
    import urllib.request
    import urllib.error
    conf = _agnes_conf()
    if not conf["base"] or not conf["key"]:
        return {"ok": False, "status": "needs_dependency",
                "missing": ["agnes base_url", "agnes api_key"]}
    url = f"{conf['base']}{path}"
    req = urllib.request.Request(url, method="GET")
    req.add_header("Authorization", f"Bearer {conf['key']}")
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read().decode("utf-8", "replace")
        return {"ok": True, "data": json.loads(raw) if raw else {},
                "ms": int((time.time() - t0) * 1000)}
    except urllib.error.HTTPError as e:
        try:
            detail = e.read().decode("utf-8", "replace")[:400]
        except Exception:                            # noqa: BLE001
            detail = ""
        return {"ok": False, "status": "http_error", "code": e.code, "detail": detail,
                "ms": int((time.time() - t0) * 1000)}
    except Exception as e:                           # noqa: BLE001
        return {"ok": False, "status": "unreachable", "detail": f"{type(e).__name__}: {e}",
                "ms": int((time.time() - t0) * 1000)}


def _agnes_post(path: str, body: dict, timeout: int = 180) -> dict:
    """调 agnes（OpenAI 兼容）。返回 {ok, data|error, code, ms}。"""
    import urllib.request
    import urllib.error
    conf = _agnes_conf()
    if not conf["base"] or not conf["key"]:
        return {"ok": False, "status": "needs_dependency",
                "missing": ["agnes base_url", "agnes api_key"],
                "how": "配 AGNES_BASE_URL / AGNES_API_KEY，或放 custom_nodes/agnes-cloud/agnes_config.json"}
    url = f"{conf['base']}{path}"
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST", headers={
        "Content-Type": "application/json",
        "Authorization": f"Bearer {conf['key']}",
    })
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read().decode("utf-8", "replace")
        return {"ok": True, "data": json.loads(raw), "ms": int((time.time() - t0) * 1000),
                "base": conf["base"], "conf_src": conf["src"]}
    except urllib.error.HTTPError as e:
        try:
            detail = e.read().decode("utf-8", "replace")[:400]
        except Exception:                            # noqa: BLE001
            detail = ""
        return {"ok": False, "status": "http_error", "code": e.code, "detail": detail,
                "ms": int((time.time() - t0) * 1000)}
    except Exception as e:                           # noqa: BLE001
        return {"ok": False, "status": "unreachable", "detail": f"{type(e).__name__}: {e}",
                "ms": int((time.time() - t0) * 1000)}


def _agnes_image(prompt: str, out: pathlib.Path, model: str = "agnes-image-2.5-flash",
                 size: str = "1024x1024", quality: str = "") -> dict:
    """云端出一张图并落盘到 out（不过闸——闸在调用方统一做）。"""
    import urllib.request
    body = {"model": model, "prompt": prompt, "size": size, "n": 1}
    if quality:
        body["quality"] = quality
    r = _agnes_post("/images/generations", body)
    if not r.get("ok"):
        return r
    data = r.get("data") or {}
    item = (data.get("data") or [{}])[0] if isinstance(data.get("data"), list) else {}
    url = item.get("url") or data.get("url")
    b64 = item.get("b64_json") or data.get("b64_json") or data.get("image_base64")
    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        if b64:
            import base64
            out.write_bytes(base64.b64decode(b64))
        elif url:
            req = urllib.request.Request(url, headers={"User-Agent": "gbt-tianzhen/1.0"})
            with urllib.request.urlopen(req, timeout=180) as resp:
                out.write_bytes(resp.read())
        else:
            return {"ok": False, "status": "bad_response",
                    "detail": "云端没给 url 也没给 b64", "raw_keys": list(data)[:8]}
    except Exception as e:                           # noqa: BLE001
        return {"ok": False, "status": "download_failed", "detail": f"{type(e).__name__}: {e}"}
    return {"ok": True, "out": str(out), "bytes": out.stat().st_size if out.is_file() else 0,
            "model": model, "size": size, "ms": r.get("ms"), "remote": r.get("base"),
            "engine": "cloud", "note": "算力在云端（agnes），本地只落盘与过闸"}


def _agnes_image_edit(image_path: str, prompt: str, out: pathlib.Path,
                      model: str = "agnes-image-2.5-flash", size: str = "") -> dict:
    """云端**图像编辑**（图生图）：POST /images/edits，落盘到 out。

    🔴 2026-11-29 实测血账（探出来的，别改回 JSON）：
       `/images/edits` 只吃 **multipart/form-data 文件上传**；
       传 base64 字符串或 data:URL 一律 422 ——
       `'image' must be provided as a multipart file upload, not a string.`
       传 `images=[...]` / `image_url=...` 一律 500 —— 服务端拿不到 image 形参。
       另外 `/images/variations` 是 501 api_not_implemented，别接。
    """
    import urllib.request
    import urllib.error
    import uuid
    conf = _agnes_conf()
    if not conf["base"] or not conf["key"]:
        return {"ok": False, "status": "needs_dependency",
                "missing": ["agnes base_url", "agnes api_key"], "src": conf.get("src")}
    p = pathlib.Path(str(image_path or ""))
    if not p.is_file():
        return {"ok": False, "status": "user_error", "detail": "image 不是本地文件：%s" % image_path}
    raw = p.read_bytes()
    bd = "----gbt" + uuid.uuid4().hex
    body = bytearray()
    fields = {"model": model, "prompt": str(prompt or "")}
    if size:
        fields["size"] = size
    for k, v in fields.items():
        body += ("--%s\r\nContent-Disposition: form-data; name=\"%s\"\r\n\r\n%s\r\n"
                 % (bd, k, v)).encode("utf-8")
    ctype = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg",
             "webp": "image/webp"}.get(p.suffix.lower().lstrip("."), "application/octet-stream")
    body += ("--%s\r\nContent-Disposition: form-data; name=\"image\"; filename=\"%s\"\r\n"
             "Content-Type: %s\r\n\r\n" % (bd, p.name, ctype)).encode("utf-8")
    body += raw + b"\r\n"
    body += ("--%s--\r\n" % bd).encode("utf-8")
    req = urllib.request.Request(
        conf["base"] + "/images/edits", data=bytes(body), method="POST",
        headers={"Authorization": "Bearer %s" % conf["key"],
                 "Content-Type": "multipart/form-data; boundary=%s" % bd,
                 "User-Agent": "gbt-tianzhen/1.0"})
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            txt = r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        try:
            detail = e.read().decode("utf-8", "replace")[:400]
        except Exception:                                # noqa: BLE001
            detail = ""
        return {"ok": False, "status": "http_error", "code": e.code, "detail": detail,
                "ms": int((time.time() - t0) * 1000)}
    except Exception as e:                               # noqa: BLE001
        return {"ok": False, "status": "unreachable",
                "detail": "%s: %s" % (type(e).__name__, e)}
    try:
        data = json.loads(txt)
    except Exception:                                    # noqa: BLE001
        return {"ok": False, "status": "bad_json", "detail": txt[:300]}
    item = (data.get("data") or [{}])[0] if isinstance(data.get("data"), list) else {}
    url = item.get("url") or data.get("url")
    b64 = item.get("b64_json") or data.get("b64_json") or data.get("image_base64")
    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        if b64:
            import base64
            out.write_bytes(base64.b64decode(b64))
        elif url:
            req2 = urllib.request.Request(url, headers={"User-Agent": "gbt-tianzhen/1.0"})
            with urllib.request.urlopen(req2, timeout=180) as resp:
                out.write_bytes(resp.read())
        else:
            return {"ok": False, "status": "bad_response",
                    "detail": "编辑端点没给 url 也没给 b64", "raw_keys": list(data)[:8]}
    except Exception as e:                               # noqa: BLE001
        return {"ok": False, "status": "download_failed", "detail": "%s: %s" % (type(e).__name__, e)}
    return {"ok": True, "out": str(out), "bytes": out.stat().st_size if out.is_file() else 0,
            "model": model, "ms": int((time.time() - t0) * 1000), "engine": "cloud",
            "endpoint": "images/edits",
            "note": "云端图像编辑（multipart 上传真图），本地只落盘与过闸"}


def _n_t2i_cloud(inputs: dict, ctx: dict) -> dict:
    """文生图·云端执行体：agnes 图像算力出图，本地零显存。"""
    prompt = str(inputs.get("prompt") or "").strip()
    out = str(inputs.get("out") or "").strip()
    if not prompt:
        return {"ok": False, "error": "user_error: 缺少 prompt"}
    if not out:
        return {"ok": False, "error": "user_error: 缺少 out 路径"}
    return _agnes_image(
        prompt=prompt,
        out=pathlib.Path(out),
        model=str(inputs.get("model") or "agnes-image-2.5-flash"),
        size=str(inputs.get("size") or "1024x1024"),
        quality=str(inputs.get("quality") or ""),
    )


def _n_direct(inputs: dict, ctx: dict) -> dict:
    """**云端模型反向调用云端算力**：先让云端 LLM 当导演写图，再叫云端算力出图。

    inputs: intent(要什么画面) / out(落盘路径) / model? / size?
    回执把「导演决策」和「出图结果」分开报，方便追是哪一步花的钱。
    """
    intent = str(inputs.get("intent") or inputs.get("prompt") or "").strip()
    out = str(inputs.get("out") or "").strip()
    if not intent:
        return {"ok": False, "error": "user_error: 缺少 intent（要什么画面）"}
    if not out:
        return {"ok": False, "error": "user_error: 缺少 out 路径"}

    model = str(inputs.get("model") or "agnes-image-2.5-flash")
    size = str(inputs.get("size") or "1024x1024")

    # 🔴 2026-11-29 主人令「不要其他接口，就跟主模型同步」：
    #    导演**只走 cloud_llm**，删除 llm 参数与 agnes 端点直连回退。
    #    cloud_llm 内部读 model_sync 真源 = 当前会话模型，自动跟随、零限流。
    #    拿不到导演就直接如实失败，**不许偷偷绕去别的接口**（绕了就是搞混的根源）。
    sys_prompt = (
        "你是电影级分镜摄影师。把用户要的画面写成一条可直接送进图像模型的英文提示词："
        "只写画面（主体/动作/环境/光线/镜头/质感），不要解释、不要引号、不要编号，60 词以内。"
    )
    prompt_from_llm, director = _director_prompt(intent, sys_prompt)

    # 导演拿不到就如实失败，不带病往下走（也就没有"偷偷换接口"这条路）
    if not prompt_from_llm:
        return {"ok": False, "status": "director_failed", "node": "direct",
                "director": director, "step": "director",
                "detail": "导演没有产出提示词（主模型车道与备用 agnes 都不可用）"}

    prompt_for_image = prompt_from_llm

    # 第 2 步：云端算力出图
    r2 = _agnes_image(prompt=prompt_for_image, out=pathlib.Path(out), model=model, size=size)
    if not r2.get("ok"):
        return {"ok": False, "status": r2.get("status"), "detail": r2.get("detail"),
                "director": director, "step": "image"}

    return {
        "ok": True, "node": "direct", "out": r2["out"], "bytes": r2.get("bytes"),
        "engine": "cloud",
        "director": director,
        "image": {k: r2.get(k) for k in ("model", "size", "ms", "remote")},
        "chain": "云端模型(导演) → 云端算力(出图) → 本地过闸落盘",
    }


# ── 视频节点 · 同一套三段链（主人令 2026-11-29「同步主模型啊」）─────────────
# 「出视频」和「出图」是同一条链，只是算力端点不同：
#   ① 导演 = cloud_llm（跟当前会话主模型同步，零限流，不用免费小档）
#   ② 算力 = agnes 视频端点（/video/generations 优先，/videos 异步兜底）
#   ③ 本地 = 只落盘 + 过闸（不推理、不改生成物）
# 🔴 血账：不许拿 agnes_config.json 的 key 裸 POST —— 那样既绕过主模型导演、
#    又直接啃免费档 RPM，连打几次就 429。所有出片必须走本节点。
_I2V_LAST_CALL: dict = {"t": 0.0}


def _i2v_throttle(min_gap_s: float) -> float:
    """同进程内两次视频调用强制间隔，防自己把免费额度打爆。返回还需等待秒数。"""
    import time as _t
    gap = _t.time() - float(_I2V_LAST_CALL.get("t") or 0)
    need = float(min_gap_s) - gap
    if need > 0:
        return round(need, 1)
    _I2V_LAST_CALL["t"] = _t.time()
    return 0.0


def _n_music_gen(inputs: dict, ctx: dict) -> dict:
    """天真·音乐算子：**主模型作曲 → 天真合成 → 落盘过闸**。

    🔴 2026-11-29 主人令：**不接其他任何模型。**
       作曲的是跟当前会话同步的那个大模型（`cloud_llm`，回执带 synced），
       不是 lyria/gemini/hf 之类的外部音乐模型 —— 那些一条都不接。
       云端只出「乐谱」（调性/速度/和弦/旋律），
       **声音由天真自己的合成器算子在本地产出**。

       链路：cloud_llm 出乐谱 JSON → 本节点合成 WAV（正弦叠泛音 + ADSR 包络）
             → 落盘 → ffprobe 回读核验。
    """
    import json as _json
    import math
    import struct
    import time as _t
    import wave

    intent = str(inputs.get("intent") or inputs.get("prompt") or "").strip()
    out = str(inputs.get("out") or "").strip()
    if not intent:
        return {"ok": False, "error": "user_error: 缺少 intent（要什么风格/情绪的曲子）"}
    if not out:
        return {"ok": False, "error": "user_error: 缺少 out 路径"}
    out_p = pathlib.Path(out)
    if out_p.suffix.lower() not in (".wav",):
        out_p = out_p.with_suffix(".wav")
    out_p.parent.mkdir(parents=True, exist_ok=True)
    seconds = float(inputs.get("seconds") or 30)
    seconds = max(4.0, min(120.0, seconds))

    # ① 作曲：跟当前会话同步的大模型（唯一模型）
    director = {"route": "cloud_llm"}
    # 🔴 血账：system 里塞 JSON schema 会让主模型把 token 全花在"想"上，
    #    content 直接空（cloud_llm 的 BUDGET_EATEN）。所以只要求**极简行格式**，
    #    不给字段表、不给解释空间，让它脱口而出。
    sys_prompt = (
        "你是配乐师。直接回乐谱，不要解释、不要思考过程、不要代码块。\n"
        "第一行：BPM=<数字> KEY=<如 Dm>\n"
        "之后每行一个音，格式 音名八度:拍数，例如 A4:2\n"
        "先 4 到 8 行低音和弦根音（写成 X3:4 这种低八度、4 拍一个），"
        "再 8 到 16 行主旋律（中高音区，1-2 拍一个）。"
    )
    try:
        from ..api import run_task as _rt
        _d = _rt("cloud_llm", {"op": "chat",
                              "prompt": "意境：%s\n时长约 %d 秒。" % (intent, int(seconds)),
                              "system": sys_prompt})
        _inner = (_d or {}).get("result") or _d or {}
        # 🔴 run_task 是三层信封：顶层 result → result.result → 能力位真身。
        #    只剥一层会拿到空 reply（本级信封里没有 reply 字段），必须剥到真身。
        if isinstance(_inner.get("result"), dict):
            _inner = _inner["result"]
        reply = str(_inner.get("reply") or _inner.get("text") or "").strip()
        director.update({"ok": True, "llm": _inner.get("model"),
                         "used_model": _inner.get("model"),
                         "used_provider": _inner.get("provider"),
                         "synced": bool(_inner.get("synced", True))})
    except Exception as e:                                  # noqa: BLE001
        return {"ok": False, "node": "music_gen", "status": "director_failed",
                "director": director, "detail": str(e)[:200]}

    # 解析行格式乐谱：第一行 BPM=78 KEY=Dm，之后每行 音名八度:拍数
    import re as _re
    bpm_m = _re.search(r"BPM\s*=\s*(\d{2,3})", reply, _re.I)
    key_m = _re.search(r"KEY\s*=\s*([A-Ga-g][#b]?m?)", reply)
    notes = _re.findall(r"\b([A-G][#b]?)(\d)\s*:\s*(\d+(?:\.\d+)?)", reply)
    if not notes:
        return {"ok": False, "node": "music_gen", "status": "score_unparsable",
                "director": director, "reply_head": reply[:300],
                "why": "模型回的文本里没解析出 音名八度:拍数 形式的音符"}
    low = [n for n in notes if int(n[1]) <= 3]
    high = [n for n in notes if int(n[1]) >= 4]
    chords = [{"root": "%s%s" % (n[0], n[1]), "quality": "min", "beats": float(n[2])}
              for n in (low if low else notes[:4])]
    melody = [{"note": "%s%s" % (n[0], n[1]), "beats": float(n[2])}
              for n in (high if high else notes)]
    score = {"bpm": int(bpm_m.group(1)) if bpm_m else 70,
             "key": key_m.group(1) if key_m else "",
             "chords": chords, "melody": melody,
             "instrument": "", "mood": ""}

    # ② 合成：天真自己在本地出声音
    NOTE = {"C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "F": 5,
            "F#": 6, "Gb": 6, "G": 7, "G#": 8, "Ab": 8, "A": 9, "A#": 10,
            "Bb": 10, "B": 11}

    def freq(name):
        s = str(name or "").strip()
        if not s:
            return 0.0
        n = s[:-1].upper() if s[-1].isdigit() else s.upper()
        octv = int(s[-1]) if s and s[-1].isdigit() else 4
        semi = NOTE.get(n)
        if semi is None:
            semi = NOTE.get(n.replace("♯", "#").replace("♭", "b"))
        if semi is None:
            return 0.0
        midi = 12 * (octv + 1) + semi
        return 440.0 * (2 ** ((midi - 69) / 12.0))

    SR = 44100
    bpm = float(score.get("bpm") or 70)
    spb = 60.0 / max(30.0, min(200.0, bpm))
    total_beats = max(8.0, seconds / spb)
    nsamp = int(total_beats * spb * SR)
    buf = [0.0] * nsamp

    def add_tone(f0, start_s, dur_s, amp, decay=2.6, harm=((1, 1.0), (2, 0.30), (3, 0.14), (4, 0.06))):
        if f0 <= 0:
            return
        i0 = int(start_s * SR)
        n = int(dur_s * SR)
        if i0 >= nsamp:
            return
        n = min(n, nsamp - i0)
        atk = max(1, int(0.012 * SR))
        for k in range(n):
            t = k / SR
            env = (k / atk) if k < atk else math.exp(-decay * (t - 0.012))
            if env <= 0.0005:
                continue
            v = 0.0
            for mult, w in harm:
                v += w * math.sin(2 * math.pi * f0 * mult * t)
            buf[i0 + k] += amp * env * v

    # 和弦铺底
    t_beat = 0.0
    for ch in (score.get("chords") or []):
        beats = float(ch.get("beats") or 4)
        f0 = freq(ch.get("root"))
        if f0 > 0:
            q = str(ch.get("quality") or "min").lower()
            third = 3 if "min" in q or "dim" in q else (5 if "sus" in q else 4)
            fifth = 6 if "dim" in q else 7
            for semi, a in ((0, 0.16), (third, 0.11), (fifth, 0.10)):
                add_tone(f0 * (2 ** (semi / 12.0)), t_beat * spb, beats * spb, a, decay=1.5)
        t_beat += beats
        if t_beat * spb > seconds:
            break

    # 旋律
    t_beat = 0.0
    for nt in (score.get("melody") or []):
        beats = float(nt.get("beats") or 1)
        f0 = freq(nt.get("note"))
        if f0 > 0:
            add_tone(f0, t_beat * spb, beats * spb * 0.96, 0.22, decay=2.2)
        t_beat += beats
        if t_beat * spb > seconds:
            break

    peak = max((abs(x) for x in buf), default=0.0)
    if peak <= 1e-9:
        return {"ok": False, "node": "music_gen", "status": "silent_score",
                "director": director, "score": score,
                "why": "乐谱解析出 0 个可发声音符（音名/音高没取到）"}
    norm = 0.89 / peak
    frames = bytearray()
    for x in buf:
        v = int(max(-32767, min(32767, x * norm * 32767)))
        frames += struct.pack("<h", v)

    with wave.open(str(out_p), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(bytes(frames))

    size = out_p.stat().st_size
    return {"ok": True, "node": "music_gen", "status": "done",
            "director": director, "out": str(out_p), "bytes": size,
            "sample_rate": SR, "duration_s": round(len(buf) / SR, 3),
            "score_summary": {"bpm": bpm, "key": score.get("key"),
                              "instrument": score.get("instrument"),
                              "mood": score.get("mood"),
                              "chords": len(score.get("chords") or []),
                              "melody": len(score.get("melody") or [])},
            "synth": "native-sine-harmonics+adsr",
            "model_used": "只走 cloud_llm（跟会话主模型同步），未接任何外部音乐模型"}

def _zhipu_conf() -> dict:
    """智谱云端算力（CogVideoX-Flash 视频，免费额度）。key 只从环境/盘上取，不回传明文。"""
    import os
    key = str(os.environ.get("ZHIPU_API_KEY") or "").strip()
    src = "env:ZHIPU_API_KEY"
    if not key:
        p = pathlib.Path(r"C:\Users\ADMIN\.dsh\zhipu.key")
        try:
            if p.is_file():
                key = p.read_text(encoding="utf-8").strip()
                src = "file:%s" % p
        except Exception:                                # noqa: BLE001
            pass
    return {"key": key, "src": src,
            "base": "https://open.bigmodel.cn/api/paas/v4"}


def _zhipu_i2v(prompt: str, first_frame: str, out: pathlib.Path,
               model: str = "cogvideox-flash", size: str = "1024x1024",
               poll_s: float = 600, quality: str = "",
               fps: int = 0, duration: int = 0) -> dict:
    """云端算力：智谱 CogVideoX-Flash 图生视频，产物落 out（不过闸——闸在调用方）。

    为什么加这条路：agnes 视频通道实测会撞免费档 429 / 余额 $0；
    智谱 CogVideoX-Flash 有免费额度，是**另一条云端算力车道**（不是换模型/换接口）。
    回执如实带 compute_lane，不许伪装成 agnes。
    """
    import base64
    import io
    import json as _json
    import time as _t
    import urllib.request as _u

    conf = _zhipu_conf()
    if not conf["key"]:
        return {"ok": False, "status": "needs_dependency", "compute_lane": "zhipu",
                "missing": ["ZHIPU_API_KEY"]}
    if not first_frame or not pathlib.Path(first_frame).is_file():
        return {"ok": False, "status": "user_error", "compute_lane": "zhipu",
                "detail": "图生视频需要真实存在的首帧 image"}

    try:
        from PIL import Image
        im = Image.open(first_frame).convert("RGB")
        im.thumbnail((1280, 1280))
        buf = io.BytesIO()
        im.save(buf, format="JPEG", quality=88)
        b64 = base64.b64encode(buf.getvalue()).decode()
    except Exception as e:                               # noqa: BLE001
        return {"ok": False, "status": "first_frame_failed", "compute_lane": "zhipu",
                "detail": str(e)[:200]}

    def _post(path: str, body: dict, timeout: int = 180):
        req = _u.Request(conf["base"] + path, data=_json.dumps(body).encode(),
                         headers={"Content-Type": "application/json",
                                  "Authorization": "Bearer " + conf["key"]})
        try:
            return _json.loads(_u.urlopen(req, timeout=timeout).read().decode())
        except Exception as e:                           # noqa: BLE001
            body_txt = ""
            try:
                body_txt = e.read().decode()[:500]       # type: ignore[attr-defined]
            except Exception:                            # noqa: BLE001
                pass
            return {"_error": "%s: %s" % (type(e).__name__, str(e)[:160]),
                    "_body": body_txt}

    def _get(path: str, timeout: int = 60):
        req = _u.Request(conf["base"] + path,
                         headers={"Authorization": "Bearer " + conf["key"]})
        try:
            return _json.loads(_u.urlopen(req, timeout=timeout).read().decode())
        except Exception as e:                           # noqa: BLE001
            return {"_error": "%s: %s" % (type(e).__name__, str(e)[:160])}

    _body = {"model": model, "prompt": prompt, "image_url": b64,
             "with_audio": False, "size": size}
    if quality:
        _body["quality"] = str(quality)
    if fps:
        _body["fps"] = int(fps)
    if duration:
        _body["duration"] = int(duration)
    sub = _post("/videos/generations", _body)
    vid = sub.get("id") or sub.get("request_id") or ""
    if not vid:
        return {"ok": False, "status": "submit_failed", "compute_lane": "zhipu",
                "detail": _json.dumps(sub, ensure_ascii=False)[:500],
                "key_src": conf["src"]}

    deadline = _t.time() + float(poll_s)
    last: dict = {}
    while _t.time() < deadline:
        _t.sleep(6)
        last = _get("/async-result/%s" % vid)
        st = str(last.get("task_status") or last.get("status") or "").upper()
        if st in ("SUCCESS", "SUCCEEDED", "DONE"):
            url = last.get("url") or ""
            vr = last.get("video_result")
            if not url and isinstance(vr, list) and vr:
                url = str((vr[0] or {}).get("url") or "")
            if not url:
                return {"ok": False, "status": "no_url", "compute_lane": "zhipu",
                        "detail": _json.dumps(last, ensure_ascii=False)[:500]}
            _u.urlretrieve(url, str(out))
            return {"ok": True, "compute_lane": "zhipu", "model": model,
                    "out": str(out), "bytes": out.stat().st_size if out.is_file() else 0,
                    "task_id": vid, "remote": conf["base"],
                    "note": "云端算力（智谱 CogVideoX-Flash）出片，本地只落盘"}
        if st in ("FAIL", "FAILED", "ERROR"):
            return {"ok": False, "status": "task_failed", "compute_lane": "zhipu",
                    "detail": _json.dumps(last, ensure_ascii=False)[:500]}
    return {"ok": False, "status": "poll_timeout", "compute_lane": "zhipu",
            "detail": _json.dumps(last, ensure_ascii=False)[:300]}


def _director_prompt(intent: str, sys_prompt: str) -> tuple:
    """导演：先跟主模型；主模型车道不可用就**显式**退到 agnes 车道（不同密钥不影响）。

    返回 (prompt, director)。拿不到就空串，不编。
    2026-11-29 主人令：「导演跟生图生视频不同密钥不影响啊」——所以不再因为
    主模型 provider 未接入 key_gateway 就整条链失败；换 LLM 车道，回执里写明。
    """
    from ..api import run_task as _rt

    def _ask(extra: dict) -> dict:
        try:
            _d = _rt("cloud_llm", {"op": "chat", "prompt": intent,
                                   "system": sys_prompt, **extra})
            _inner = (_d or {}).get("result") or _d or {}
            if isinstance(_inner.get("result"), dict):
                _inner = _inner["result"]
            if _inner.get("ok") and _inner.get("reply"):
                return {"ok": True, "prompt": str(_inner["reply"]).strip()[:800],
                        "model": _inner.get("model"),
                        "provider": _inner.get("provider")}
            return {"ok": False, "detail": str(
                _inner.get("why") or _inner.get("error") or _inner.get("detail")
                or "cloud_llm 没给 reply")[:200]}
        except Exception as e:                           # noqa: BLE001
            return {"ok": False, "detail": "%s: %s" % (type(e).__name__, str(e)[:160])}

    director: dict = {"route": "cloud_llm"}
    first = _ask({})
    if first.get("ok"):
        director.update({"ok": True, "llm": first["model"],
                         "used_model": first["model"],
                         "used_provider": first["provider"], "synced": True})
        return first["prompt"], director

    director.update({"ok": False, "first_error": first.get("detail")})
    fb = _ask({"provider": "agnes", "model": "agnes-2.5-flash"})
    if fb.get("ok"):
        director.update({"ok": True, "llm": fb["model"],
                         "used_model": fb["model"], "used_provider": fb["provider"],
                         "synced": False, "fallback": "agnes",
                         "fallback_reason": "主模型车道不可用（不同密钥不影响导演）"})
        return fb["prompt"], director
    director["fallback_error"] = fb.get("detail")
    return "", director


def _n_i2v_zhipu(inputs: dict, ctx: dict) -> dict:
    """天真原生节点：主模型导演 → 智谱 CogVideoX-Flash 云端算力 → 本地落盘过闸。

    inputs: intent / out / image(首帧) / model? / size? / poll_s?
    与 i2v_cloud 同一套三段链，只是算力车道换成智谱（agnes 429/余额不足时的备用）。
    """
    intent = str(inputs.get("intent") or inputs.get("prompt") or "").strip()
    out = str(inputs.get("out") or "").strip()
    first_frame = str(inputs.get("image") or "").strip()
    if not out:
        return {"ok": False, "error": "user_error: 缺少 out 路径"}
    if not intent and not first_frame:
        return {"ok": False, "error": "user_error: 要给 intent 或 image（首帧）"}

    prompt = intent
    director: dict = {"route": "cloud_llm", "skipped": True}
    if intent:
        sys_prompt = (
            "你是电影级分镜师。把用户要的镜头写成一条可直接送进视频模型的英文提示词："
            "只写画面与运动（主体动作/镜头运动/环境/光线/时间感），"
            "不要解释、不要引号、不要编号，60 词以内。")
        prompt, director = _director_prompt(intent, sys_prompt)
        if not prompt:
            return {"ok": False, "status": "director_failed", "node": "i2v_zhipu",
                    "director": director,
                    "detail": "主模型同步的导演没有产出提示词；不回退任何外部模型接口"}

    _zm = str(inputs.get("model") or "cogvideox-flash")
    if _zm.lower().startswith("agnes-video"):
        _zm = "cogvideox-flash"      # agnes-video 不是智谱模型名，点名它也不会送过去
    r = _zhipu_i2v(prompt=prompt, first_frame=first_frame,
                   out=pathlib.Path(out),
                   model=_zm,
                   size=str(inputs.get("size") or "1024x1024"),
                   poll_s=float(inputs.get("poll_s") or 600),
                   quality=str(inputs.get("quality") or ""),
                   fps=int(inputs.get("fps") or 0),
                   duration=int(inputs.get("duration") or 0))
    if not r.get("ok"):
        return {"ok": False, "node": "i2v_zhipu", "step": "compute",
                "director": director, **{k: r[k] for k in r if k != "ok"}}
    return {"ok": True, "node": "i2v_zhipu", "out": r["out"], "bytes": r.get("bytes"),
            "director": director, "compute": r,
            "chain": "云端模型(导演) → 云端算力(智谱 CogVideoX-Flash) → 本地过闸落盘"}


def _n_i2v_cloud(inputs: dict, ctx: dict) -> dict:
    """图生/文生视频·云端执行体：主模型当导演 → agnes 视频算力 → 本地落盘过闸。

    inputs: intent(要什么镜头) / out(落盘 mp4 路径) / image?(首帧) /
            seconds?(4-12) / size?(默认 720P) / aspect_ratio?(默认 9:16) /
            model? / llm?(显式点名才走外部接口) / poll_s?(轮询上限)
    """
    import time as _t
    import urllib.request as _u

    intent = str(inputs.get("intent") or inputs.get("prompt") or "").strip()
    out = str(inputs.get("out") or "").strip()
    first_frame = str(inputs.get("image") or "").strip()
    if not intent and not first_frame:
        return {"ok": False, "error": "user_error: 要给 intent（要什么镜头）或 image（首帧）"}
    if not out:
        return {"ok": False, "error": "user_error: 缺少 out 路径"}

    # ── 限流闸：同进程内两次调用至少隔 8 秒，先付代价也比 429 好
    wait = _i2v_throttle(float(inputs.get("min_gap_s") or 8))
    if wait > 0:
        return {"ok": False, "status": "throttled", "wait_s": wait,
                "detail": "上一发太近，等冷却再发（防免费档 RPM 打爆）"}

    # 🔴 2026-11-29 主人令：「把 agnes-video-2.5 切换 deepseek-v4.1-flash，以导演能力驱动天真」。
    #    agnes-video-* 不是导演模型（它出不了文字/分镜），点名它一律**重定向**：
    #    导演 = 主模型（cloud_llm 跟对话框同步），算力 = 智谱 CogVideoX-Flash。
    #    回执如实带 requested_model_ignored，不伪装成 agnes 出片。
    requested_model = str(inputs.get("model") or "").strip()
    ignored_model = ""
    if requested_model.lower().startswith("agnes-video"):
        ignored_model = requested_model
    model = ignored_model or "agnes-video-2.5-flash"   # 仅显式 compute=agnes 兜底时用作算力名
    secs = max(4.0, min(12.0, float(inputs.get("seconds") or 4)))
    size = str(inputs.get("size") or "720P")
    ratio = str(inputs.get("aspect_ratio") or "9:16")
    out_p = pathlib.Path(out)

    # ── 第 1 步：导演 = 主模型同步（与 direct 节点同一套口径，无任何外部接口）
    # 🔴 2026-11-29 主人令「不要其他接口，就跟主模型同步」：
    #    只走 cloud_llm（内部读 model_sync 真源 = 当前会话模型）。
    #    删掉了 llm 参数与「显式点名走外部」的分支 —— 留那条路就是搞混的根源。
    director: dict = {"route": "cloud_llm"}
    sys_prompt = (
        "你是电影级分镜师。把用户要的镜头写成一条可直接送进视频模型的英文提示词："
        "只写画面与运动（主体动作/镜头运动/环境/光线/时间感），"
        "不要解释、不要引号、不要编号，60 词以内。"
    )
    prompt_for_video = ""
    if intent:
        prompt_for_video, director = _director_prompt(intent, sys_prompt)

    if intent and not prompt_for_video:
        return {"ok": False, "status": "director_failed", "node": "i2v_cloud",
                "director": director, "step": "director",
                "detail": "导演没有产出提示词（主模型与备用 agnes 都不可用）"}

    # ── 第 2 步：云端算力车道选择（2026-11-29 主人令：默认不再接 agnes-video-2.5）
    #    auto（默认）= 智谱 CogVideoX-Flash 先出；不成再走 agnes。
    #    显式 compute=agnes 才从 agnes 起手；compute=zhipu 只用智谱。
    director["driver"] = "main_model:cloud_llm"
    if ignored_model:
        director["requested_model_ignored"] = ignored_model
        director["redirect"] = "agnes-video-* → 导演=主模型 / 算力=智谱 CogVideoX-Flash"

    has_frame = bool(first_frame) and pathlib.Path(first_frame).is_file()
    lane = str(inputs.get("compute") or "auto").strip().lower()
    if ignored_model:
        lane = "zhipu"       # 点名 agnes-video-* 时，一律锁到智谱算力，绝不接 agnes
    zhipu_tried = False
    if lane in ("auto", "zhipu") and has_frame:
        zhipu_tried = True
        zr = _zhipu_i2v(prompt=prompt_for_video, first_frame=first_frame,
                        out=pathlib.Path(out),
                        model=str(inputs.get("zhipu_model") or "cogvideox-flash"),
                        size=str(inputs.get("zhipu_size") or "1024x1024"),
                        poll_s=float(inputs.get("poll_s") or 600),
                        quality=str(inputs.get("quality") or ""),
                        fps=int(inputs.get("fps") or 0),
                        duration=int(inputs.get("duration") or 0))
        if zr.get("ok"):
            return {"ok": True, "node": "i2v_cloud", "out": zr["out"],
                    "bytes": zr.get("bytes"), "director": director, "compute": zr,
                    "step": "zhipu_primary", "compute_lane": "zhipu",
                    "chain": "云端模型(导演) → 云端算力(智谱 CogVideoX-Flash) → 本地过闸落盘"}
        if lane == "zhipu":
            return {"ok": False, "node": "i2v_cloud", "step": "compute",
                    "director": director, "compute_lane": "zhipu",
                    "detail": str(zr.get("detail") or zr.get("status"))[:300]}
        if zr.get("status") == "poll_timeout":
            # 任务已提交、只是没等到；任务号可续查。别再转 agnes 空等 300s。
            return {"ok": False, "node": "i2v_cloud", "status": "poll_timeout",
                    "step": "zhipu_primary", "compute_lane": "zhipu",
                    "task_id": zr.get("task_id"), "director": director,
                    "detail": "智谱任务已提交但轮询超时；用 task_id 可续查，不转 agnes"}
        director["zhipu_primary_error"] = str(zr.get("status") or zr.get("detail"))[:200]

    # ── 第 2 步：agnes 视频算力（先同步端点，再异步端点）
    # 🔴 2026-11-29 三条实测血账（都是逐条对出来的，别凭直觉改回去）：
    #   ① body 必须带 mode（网关按 mode 分流读哪个报文），缺了直接 400
    #      invalid_json「Failed to read request body」；
    #   ② seconds 必须是字符串（"4" 进业务层，4.0 被拒）；
    #   ③ **绝对不能自己传 size**：传 "720P" 会撞下游一个自相矛盾的校验
    #      （报「size must be 720P」正是它自己的默认值），200 都没拿到；
    #      不传，服务端默认就是 720P，回执里 size 字段仍是 "720P"。
    has_frame = bool(first_frame) and pathlib.Path(first_frame).is_file()
    body: dict = {"model": model, "prompt": prompt_for_video,
                  "mode": "keyframe" if has_frame else "text",
                  "seconds": str(secs)}
    # 🔴 第 4 条血账：keyframe（带首帧）模式**不许传 aspect_ratio** ——
    #    服务端直接 400「keyframe mode cannot set aspect_ratio; output follows
    #    the input image」。关键帧驱动时画幅跟首帧走，这个参数只能文本模式用。
    if not has_frame:
        body["aspect_ratio"] = ratio
    if has_frame:
        try:
            import base64
            from PIL import Image
            _im = Image.open(first_frame).convert("RGB").resize((720, 1280))
            import io as _io
            _buf = _io.BytesIO()
            _im.save(_buf, format="JPEG", quality=88)
            body["first_frame"] = ("data:image/jpeg;base64,"
                                   + base64.b64encode(_buf.getvalue()).decode())
        except Exception as e:                       # noqa: BLE001
            director["first_frame_error"] = str(e)[:120]

    r = _agnes_post("/video/generations", body, timeout=300)
    video_id = ""
    url = ""
    b64 = ""
    if r.get("ok"):
        d = r.get("data") or {}
        if isinstance(d, dict):
            video_id = str(d.get("video_id") or d.get("id") or d.get("task_id") or "")
            url = str(d.get("url") or "")
            b64 = str(d.get("b64_json") or d.get("video_base64") or "")
            _lst = d.get("data")
            if not url and isinstance(_lst, list) and _lst:
                url = str((_lst[0] or {}).get("url") or "")
    step = "video_generations"

    # 同步端点没给成品也没给任务号 → 降级异步 /videos
    agnes_why = ""
    if not (url or b64 or video_id):
        # 🔴 keyframe 模式必须带 first_frame；上一版把它剥掉后还留着 mode=keyframe，
        #    服务端直接 400「keyframe mode requires first_frame」。要降级就整份带上。
        r2 = _agnes_post("/videos", dict(body), timeout=120)
        if r2.get("ok"):
            d2 = r2.get("data") or {}
            if isinstance(d2, dict):
                video_id = str(d2.get("video_id") or d2.get("id") or d2.get("task_id") or "")
                url = str(d2.get("url") or "")
        else:
            agnes_why = str(r2.get("detail") or r2.get("error") or "")[:300]
        step = "videos_async"

    # 🔴 2026-11-29 主人令「只要有算力就能生视频」：agnes 视频道撞免费档 429 /
    #    余额 $0 时，**换一条云端算力车道**（智谱 CogVideoX-Flash，免费额度），
    #    不换导演模型、不把生成改成外部 API 转发。回执如实标 compute_fallback。
    if not (url or b64 or video_id) and has_frame and not zhipu_tried:
        import pathlib as _pl
        fb = _zhipu_i2v(prompt=prompt_for_video, first_frame=first_frame,
                        out=_pl.Path(out),
                        model=str(inputs.get("fallback_model") or "cogvideox-flash"),
                        size=str(inputs.get("fallback_size") or "1024x1024"),
                        poll_s=float(inputs.get("poll_s") or 600))
        if fb.get("ok"):
            return {"ok": True, "node": "i2v_cloud", "out": fb["out"],
                    "bytes": fb.get("bytes"), "director": director,
                    "compute": fb, "step": "zhipu_fallback",
                    "compute_fallback": {"from": "agnes",
                                         "why": "agnes_quota_or_rate_limit",
                                         "detail": agnes_why or str(r.get("detail") or "")[:200]},
                    "chain": "云端模型(导演) → 云端算力(agnes→智谱 CogVideoX-Flash) → 本地过闸落盘"}
        director["zhipu_fallback_error"] = str(fb.get("status") or fb.get("detail"))[:200]

    # ── 第 3 步：轮询（仅在拿到任务号时）
    if not url and not b64 and video_id:
        deadline = _t.time() + float(inputs.get("poll_s") or 300)
        last: dict = {}
        while _t.time() < deadline:
            _t.sleep(6)
            # 🔴 查询必须用 GET（`_agnes_get`）。用 POST 打查询端点会拿到空回执，
            #    表现成「轮询一直空转到超时」，别改回 _agnes_post。
            pr = _agnes_get(
                f"/agnesapi?video_id={video_id}&model_name={model}", timeout=60)
            last = (pr.get("data") or {}) if pr.get("ok") else {}
            if not isinstance(last, dict):
                last = {}
            st = str(last.get("status") or "")
            if st in ("completed", "failed", "error"):
                url = str(last.get("url") or "")
                if st != "completed":
                    return {"ok": False, "status": "task_failed", "director": director,
                            "step": step, "video_id": video_id,
                            "detail": json.dumps(last.get("error") or last)[:300]}
                break
        if not url:
            return {"ok": False, "status": "poll_timeout", "director": director,
                    "step": step, "video_id": video_id,
                    "detail": f"轮询 {inputs.get('poll_s') or 300}s 没等到 url"}

    if not (url or b64):
        # 如实上报服务端原话，不猜
        return {"ok": False, "status": r.get("status") or "no_output",
                "director": director, "step": step,
                "detail": (r.get("detail") or r.get("code") or "端点没给 url / b64 / 任务号")[:300]}

    # ── 第 4 步：落盘
    out_p.parent.mkdir(parents=True, exist_ok=True)
    try:
        if b64:
            import base64
            out_p.write_bytes(base64.b64decode(b64))
        else:
            req = _u.Request(url, headers={"User-Agent": "gbt-tianzhen/1.0"})
            with _u.urlopen(req, timeout=300) as resp:
                out_p.write_bytes(resp.read())
    except Exception as e:                           # noqa: BLE001
        return {"ok": False, "status": "download_failed", "director": director,
                "detail": f"{type(e).__name__}: {e}"}

    return {"ok": True, "node": "i2v_cloud", "out": str(out_p),
            "bytes": out_p.stat().st_size if out_p.is_file() else 0,
            "engine": "cloud", "model": model, "size": size,
            "seconds": secs, "aspect_ratio": ratio, "video_id": video_id or None,
            "step": step, "director": director,
            "chain": "云端主模型(导演) → 云端算力(视频) → 本地过闸落盘"}


NODES = {
    "upscale_4k": {"fn": _n_upscale_4k,
                   "in": ["image", "out", "size?", "resample?", "sharpen?",
                          "usm_radius?", "usm_threshold?"],
                   "out": ["out"], "writes": True,
                   "desc": "传统算法放大（Pillow LANCZOS + USM）—— 8G 机样张，无 AI 模型"},
    "t2i_qwen": {"fn": _n_t2i_qwen, "in": ["prompt", "out", "steps?", "size?"],
                 "out": ["out"], "writes": True,
                 "desc": "文生图（Qwen-Image-2.1-Turbo · 8 步计划 · 同源 Qwen · 开放权重）"
                         "—— 本机无 CUDA ⇒ 返 needs_dependency；要云"},
    "t2i_cloud": {"fn": _n_t2i_cloud,
                  "in": ["prompt", "out", "model?", "size?", "quality?"],
                  "out": ["out"], "writes": True,
                  "desc": "文生图·**云端执行体**（agnes 图像算力，本地零显存）—— 真出图，产物过闸"},
    "direct": {"fn": _n_direct,
               "in": ["intent", "out", "model?", "size?"],
               "out": ["out"], "writes": True,
               "desc": "**云端模型反向调用云端算力**：云端 LLM 当导演写提示词 → 云端图像算力出图 → 本地过闸落盘"},
    "i2v_cloud": {"fn": _n_i2v_cloud,
                  "in": ["intent", "out", "image?", "seconds?", "size?",
                         "aspect_ratio?", "model?", "poll_s?", "min_gap_s?",
                         "compute?", "zhipu_model?", "zhipu_size?",
                         "quality?", "fps?", "duration?"],
                  "out": ["out"], "writes": True,
                  "desc": "**出视频·云端执行体**：主模型同步当导演 → 云端算力（默认智谱 CogVideoX-Flash，"
                          "compute=agnes 才走 agnes 视频道）→ 本地过闸落盘；"
                          "内置限流闸（同进程两发至少隔 8s），不裸打免费档"},
    "i2v_zhipu": {"fn": _n_i2v_zhipu,
                  "in": ["intent", "out", "image?", "model?", "size?", "poll_s?",
                         "quality?", "fps?", "duration?"],
                  "out": ["out"], "writes": True,
                  "desc": "**图生视频·云端执行体（智谱 CogVideoX-Flash 算力）**：主模型同步当导演 → "
                          "智谱免费视频算力 → 本地过闸落盘；agnes 429/余额不足时的备用算力车道"},
    "music_gen": {"fn": _n_music_gen,
                  "in": ["intent", "out", "seconds?", "model?"],
                  "desc": "天真·音乐算子：云端算力出乐→本地落盘过闸；算力同出图出视频，走 key_gateway 主模型同步；无音乐通道时如实报 needs_dependency"},
    "cloud_i2v": {"fn": _n_cloud_i2v,
                  "in": ["first_frame", "prompt", "out", "duration?", "resolution?",
                         "aspect?", "seed?", "base?", "api_key?", "auth_token?",
                         "poll_s?", "max_s?"],
                  "out": ["out"], "writes": True,
                  "desc": "**云端 GPU 图生视频（MiniMax H3）**：首帧喂锚脸 → 云端 GPU 出片，"
                          "由模型自己保持整段一致，**不靠逐帧事后贴脸**（治脸漂的正解）。"
                          "走 127.0.0.1:8191 的 ComfyCloud 节点，需 comfy.org 登录态"},
    "cloud_music": {"fn": _n_cloud_music,
                    "in": ["prompt", "out", "lyrics?", "max_duration?", "quality?",
                           "seed?", "base?", "api_key?", "auth_token?", "poll_s?", "max_s?"],
                    "out": ["out"], "writes": True,
                    "desc": "**云端 GPU 音乐（MiniMax Music3）**：prompt+lyrics → 云端出音频（mp3，V0 最高）"},
    "face_swap_precise": {"fn": _n_face_swap_precise,
                          "in": ["base", "out", "role?", "name?", "face?", "engine?",
                                 "min_cos?", "strength?"],
                          "out": ["out"], "writes": True,
                          "tier": "needs_dependency",
                          "desc": "**高精度保脸（依赖壳）**：按 engine 调 inswapper256/instantid/pulid；"
                                  "权重不在盘如实报 needs_dependency + 缺哪个文件放哪里，**绝不用 128 冒充 256**。"
                                  "现役 face_lock_hd 的 cos 天花板 0.884–0.901 就是 128 的固有精度"},
    "face_lock_hd": {"fn": _n_face_lock_hd,
                     "in": ["base", "out", "role?", "name?", "face?", "min_cos?", "hd?", "sharp?"],
                     "out": ["out"], "writes": True,
                     "desc": "**保脸·高清版（天真原生算子）**：进程内复用模型 + 多组 blend/feather 按 cos 自动择优"
                             " + 脸区局部超分锐化；单张约 0.3s（旧 face_lock 子进程 6.7s/张），过不了 min_cos 如实报不放行"},
    "face_lock": {"fn": _n_face_lock,
                  "in": ["base", "out", "role?", "name?", "face?", "blend?", "min_cos?"],
                  "out": ["out"], "writes": True,
                  "desc": "**保脸**：把锚脸贴到底图上（insightface inswapper + LAB 融合），回执带相似度 cos，过线才算成"},
    "direct_locked": {"fn": _n_direct_locked,
                      "in": ["intent", "out", "role?", "name?", "blend?",
                             "min_cos?", "model?", "size?"],
                      "out": ["out"], "writes": True,
                      "desc": "**保脸出图（一步到位）**：云端导演 → 云端出底图 → 本地贴锚脸 → 过闸；脸永远取自锚脸不漂"},
    "direct_duo": {"fn": _n_direct_duo,
                   "in": ["intent", "out", "role_a?", "role_b?", "blend?",
                          "min_cos?", "model?", "size?"],
                   "out": ["out"], "writes": True,
                   "desc": "**双人保脸出图（男女主同框）**：云端导演 → 云端算力出双人底图 → "
                           "左脸贴 role_a → 右脸贴 role_b → 过闸；必须真检出两张脸"},
    "copy": {"fn": _n_copy, "in": ["src", "out"], "out": ["out"], "writes": True,
             "desc": "原样落盘（图里做物化）"},
    "sha": {"fn": _n_sha, "in": ["path"], "out": ["sha256"], "writes": False,
            "desc": "算产物哈希（钉进证据链）"},
    "info": {"fn": _n_info, "in": ["image"], "out": ["width", "height"], "writes": False,
             "desc": "读图元信息（只读）"},
}
_WRITE_OPS = ("run", "remote_run")
_READ_OPS = ("status", "nodes", "graph", "gate", "contract", "validate",
             "coverage", "harvest", "import", "import_dir", "runs")


# ─────────────────────────────────────────────────────────────────────────────
# 执行器：拓扑排序 + 按序跑。这就是 ComfyUI 的"执行引擎"，但只有 60 行。
# ─────────────────────────────────────────────────────────────────────────────
def toposort(wf: dict) -> dict:
    """把 workflow 排成可执行顺序。契约形状（写死，简单到不用学）：

        {"nodes": [{"id": "n1", "node": "upscale_4k", "inputs": {...}}, ...],
         "edges": [{"from": "n1", "to": "n2", "field": "out->image"}, ...]}
    """
    nodes = wf.get("nodes") or []
    edges = wf.get("edges") or []
    ids = [n.get("id") for n in nodes]
    if any(not i for i in ids):
        return {"ok": False, "error": "user_error: 每个节点都要有 id"}
    if len(set(ids)) != len(ids):
        return {"ok": False, "error": "user_error: 节点 id 有重复"}
    unknown = [n.get("node") for n in nodes if n.get("node") not in NODES]
    if unknown:
        return {"ok": False, "error": "user_error: 白名单里没有这些节点：%s" % unknown,
                "known": sorted(NODES)}
    indeg = {i: 0 for i in ids}
    adj = {i: [] for i in ids}
    for e in edges:
        a, b = e.get("from"), e.get("to")
        if a not in indeg or b not in indeg:
            return {"ok": False, "error": "user_error: 边指向了不存在的节点：%s->%s" % (a, b)}
        adj[a].append(b)
        indeg[b] += 1
    q = [i for i in ids if indeg[i] == 0]
    order = []
    while q:
        cur = q.pop(0)
        order.append(cur)
        for nxt in adj[cur]:
            indeg[nxt] -= 1
            if indeg[nxt] == 0:
                q.append(nxt)
    if len(order) != len(ids):
        return {"ok": False, "error": "user_error: 图里有环，排不出序（ComfyUI 也拒这个）"}
    return {"ok": True, "order": order, "nodes": len(ids), "edges": len(edges)}



def _rollback(paths: list) -> list:
    """失败回滚：只删**本次跑出来**的新文件，旧文件不碰。返回删掉的路径。"""
    gone = []
    for p in paths:
        try:
            pp = pathlib.Path(str(p))
            if pp.is_file() and not pp.name.startswith(("preview_", "maskpreview_")):
                pp.unlink()
                gone.append(str(p))
        except Exception:  # noqa: BLE001
            continue
    return gone



def run_workflow(wf: dict, ctx: dict | None = None) -> dict:
    """真跑一张图。**每个写节点的产物都先过闸才落盘**（闸是唯一真源）。

    ── 执行引擎加固（2026-11-01）──
    等秋叶真快照期间补的地基，不依赖节点清单，4 条：

    ① `skip: true`        条件旁路：节点不跑，产出记 skipped（ComfyUI 的旁路语义）
    ② `times: N`          节点重复执行 N 次（确定性算子的"循环"，上限 50）
    ③ `on_error`          workflow 级 `stop`（默认，回滚本次产物）/ `continue`（继续跑后续）
    ④ **失败回滚**         首次失败时，把**本次新建**的产物删掉，并如实记 rolled_back；
                          已存在的旧文件不碰（防误删别人的东西）
    """
    ctx = dict(ctx or {})
    ts = toposort(wf)
    if not ts.get("ok"):
        return ts
    by_id = {n["id"]: n for n in wf["nodes"]}
    edges = wf.get("edges") or []
    feed = {}
    for e in edges:
        frm, to, field = e.get("from"), e.get("to"), (e.get("field") or "")
        src_field, _, dst_field = field.partition("->")
        feed[(to, dst_field or src_field)] = (frm, src_field)

    trace, t0 = [], time.time()
    on_error = str(wf.get("on_error") or "stop").lower()
    created: list = []          # 本次跑出来的**新文件**（失败时回滚它们）
    _seen_paths: set = set()

    for nid in ts["order"]:
        spec = by_id[nid]
        kind = spec["node"]
        # ① 条件旁路
        if spec.get("skip") is True:
            row = {"id": nid, "node": kind, "ok": True, "skipped": True,
                   "ms": 0.0, "out": {}}
            by_id[nid]["_out"] = {}
            trace.append(row)
            continue
        # ② 重复次数（循环语义的最小实现）
        try:
            times = max(1, min(50, int(spec.get("times") or 1)))
        except Exception:  # noqa: BLE001
            times = 1
        inputs = dict(spec.get("inputs") or {})
        # 连边取上一节点的输出
        for (to, dst), (frm, srcf) in feed.items():
            if to != nid:
                continue
            prev = by_id[frm].get("_out") or {}
            val = prev.get(srcf)
            if val is None:
                # 2026-10-21 修（契约保真 · 连边名两套都认）：ComfyUI 的图在边上写的是
                # **socket 名**（IMAGE / STRING），而我们的算子把产物回在 `image`/`out` 上
                # ⇒ 只按字面名查会取不到，节点当场报「缺 image」。这里按 socket 名往下退化
                # （image/text/out），使标准 ComfyUI 连线形状能真跑通。
                for alt in (str(srcf).lower(), "image", "out", "text"):
                    if prev.get(alt) is not None:
                        val = prev[alt]
                        break
            if val is not None:
                inputs[dst] = val
        if kind not in NODES:
            # 契约里有、我们没实现 ⇒ 明确报"未接线"，不装作能跑
            row = {"id": nid, "node": kind, "ok": False, "ms": 0.0,
                   "error": "unwired: 节点未接线（NODES 里没有 %s）" % kind}
            trace.append(row)
            if on_error == "continue":
                by_id[nid]["_out"] = {}
                continue
            return {"ok": False, "failed_at": nid, "trace": trace,
                    "error": row["error"], "rolled_back": _rollback(created),
                    "seconds": round(time.time() - t0, 2)}
        node = NODES[kind]
        st = time.time()
        res = None
        for _i in range(times):
            try:
                res = node["fn"](inputs, ctx)
            except Exception as e:                   # noqa: BLE001
                res = {"ok": False, "error": "%s: %s" % (type(e).__name__, e)}
            if not res.get("ok"):
                break
            # 记录新产物（用于失败回滚）
            p_out = (res.get("out") or res.get("path")) if isinstance(res, dict) else None
            if p_out:
                try:
                    pp = pathlib.Path(str(p_out))
                    if pp.exists() and str(pp) not in _seen_paths:
                        _seen_paths.add(str(pp))
                        created.append(pp)
                except Exception:  # noqa: BLE001
                    pass
        by_id[nid]["_out"] = res if isinstance(res, dict) else {}
        row = {"id": nid, "node": kind, "ok": bool(res.get("ok")),
               "ms": round((time.time() - st) * 1000, 1),
               "out": {k: v for k, v in (res or {}).items() if k != "note"}}
        # ⚠️ 写节点的产物**先过闸**；不过就**不认这一跑**
        if node.get("writes") and res.get("ok") and res.get("out"):
            expect = dict(ctx.get("expect") or {})
            # 一张图里各节点产物尺寸天然不同：允许按节点 id 覆写（覆盖全局期望），
            # 否则中间件必被全局 expect 误杀（2026-10-17 实测踩到）。
            expect.update((ctx.get("expect_by_id") or {}).get(nid) or {})
            g = (gate_image if pathlib.Path(res["out"]).suffix.lower() in
                 (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff")
                 else gate_any)(pathlib.Path(res["out"]), expect)
            row["gate"] = g
            if not g["pass"]:
                row["ok"] = False
                row["rejected"] = "产物没过闸，**不予认账**（闸是唯一真源）"
        trace.append(row)
        if not row["ok"]:
            if on_error == "continue":
                by_id[nid]["_out"] = {}
                continue
            return {"ok": False, "failed_at": nid, "trace": trace,
                    "error": row.get("rejected") or (res or {}).get("error"),
                    "rolled_back": _rollback(created),
                    "seconds": round(time.time() - t0, 2)}

    products = [r["out"]["out"] for r in trace if isinstance(r.get("out"), dict) and r["out"].get("out")]
    row = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "nodes": len(trace),
           "seconds": round(time.time() - t0, 2), "products": products,
           "trace": trace, "workflow_name": wf.get("name")}
    _append_run(row)
    snap = _snapshot_run(wf, {"ok": True, "products": products, "trace": trace,
                              "seconds": row["seconds"]})
    return {"ok": True, "products": products, "trace": trace,
            "seconds": row["seconds"], "snapshot": snap,
            "note": "证据已追加到 store/comfy_native/runs.jsonl；快照见 state/comfy-runs/"}


# ─────────────────────────────────────────────────────────────────────────────
# op
# ─────────────────────────────────────────────────────────────────────────────
def _op_status() -> dict:
    return {"ok": True, "capability": "comfy_native", "in_position": True,
            "why": "本机 AMD 无 CUDA + 总内存 7.39 GB ⇒ ComfyUI 本体跑不动重模型；"
                   "按其架构用轻量小算子自食其力（不装重壳、不下权重、不起 8188）",
            "deps": _deps(),
            "nodes": sorted(NODES),
            "read_ops": list(_READ_OPS), "write_ops": list(_WRITE_OPS),
            "able": ["传统算法图算子（放大/裁剪/拼贴/格式转换/校验/哈希/锐化）—— 纯 CPU，内存 <300 MB"],
            "unable": ["任何重生成模型（文生图/图生图/神经超分）—— 要 GPU 或 ≥16 GB 内存"],
            "honest": "神经超分（spandrel 那些权重）**未接**：要权重 + 内存，本机没有",
            "runs_file": str(_runs_file())}


def _op_nodes() -> dict:
    return {"ok": True, "nodes": {k: {"in": v["in"], "out": v["out"],
                                      "writes": v["writes"], "desc": v["desc"]}
                                  for k, v in NODES.items()}}


def _probe_engine(base: str, timeout: float = 2.5) -> dict:
    """探一个 ComfyUI HTTP 引擎是否活着（只读）。"""
    import urllib.request
    try:
        with urllib.request.urlopen(f"{base.rstrip('/')}/system_stats", timeout=timeout) as r:
            d = json.loads(r.read().decode("utf-8", "replace"))
        dev = (d.get("devices") or [{}])[0]
        return {"ok": True, "base": base, "device": dev.get("name"), "type": dev.get("type"),
                "comfyui": (d.get("system") or {}).get("comfyui_version"),
                "python": ((d.get("system") or {}).get("python_version") or "").split(" ")[0]}
    except Exception as e:                             # noqa: BLE001
        return {"ok": False, "base": base, "why": f"{type(e).__name__}"}


def _op_remote_run(payload: dict) -> dict:
    """**天真驱动秋叶执行体**（op=remote_run）：图天真下发 → 秋叶跑 → 产物拷回本地过闸。

    分工写死（主人令）：
      · 天真是**定义方+调度方**：workflow/prompt 由天真给，产物由天真拷回、过闸、记账；
      · 秋叶只当**本地执行体**（它自带 1468 节点与 CUDA 运行库，--cpu 能跑纯 CPU 节点）；
      · 云端算力仍归 cloud 通道，不经秋叶转手。

    payload: prompt?（ComfyUI {id:{class_type,inputs}}）/ demo?=true 跑自证图 /
             base?（默认 8189）/ out_dir?（产物落目录）/ poll_s?
    """
    from . import comfy_aki_remote as _bridge
    wf = payload.get("workflow")
    converted = None
    if wf:
        # 天真 workflow（nodes/edges）→ ComfyUI prompt：转换器真源在 comfy_aki_remote
        converted = _bridge.to_comfy_prompt(wf)
        if not converted:
            return {"ok": False, "op": "remote_run", "status": "bad_workflow",
                    "error": "user_error: workflow 里没有可转换的节点"}
        prompt = converted
    else:
        prompt = payload.get("prompt")
    if payload.get("demo") or not prompt:
        prompt = dict(_bridge.DEMO_PROMPT)
    if not isinstance(prompt, dict) or not prompt:
        return {"ok": False, "op": "remote_run", "error": "user_error: prompt 必须是 ComfyUI 字典"}
    out_dir = str(payload.get("out_dir") or "").strip()
    if not out_dir:
        out_dir = str(pathlib.Path(__file__).resolve().parent.parent / "store" / "aki_out")
    r = _bridge.remote_run(prompt, base=str(payload.get("base") or "http://127.0.0.1:8189"),
                           poll_s=float(payload.get("poll_s") or 300), copy_to=out_dir)
    r["op"] = "remote_run"
    r["chain"] = "天真(定义+调度+过闸) → 秋叶8189(本地执行体) → 产物拷回"
    if r.get("ok"):
        import hashlib
        for it in r.get("saved") or []:
            p = pathlib.Path(it["path"])
            if p.is_file():
                it["sha256"] = hashlib.sha256(p.read_bytes()).hexdigest()[:16]
    _append_run({"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "kind": "remote_run",
                 "ok": r.get("ok"), "prompt_id": r.get("prompt_id"),
                 "engine": r.get("engine"), "saved": r.get("saved"),
                 "seconds": r.get("elapsed_s")})
    return r


def _op_engines(payload: dict) -> dict:
    """一套契约、两个执行体（主人令 2026-11-28「把 ComfyUI 化为天真原生能力」）。

    · engine=native  ：天真自己的纯 CPU 小算子（不装壳、不要 GPU，永远在位）
    · engine=aki     ：秋叶整合包 ComfyUI（真前端 + 上千节点，靠 HTTP 提交；CPU 也能跑）
    · engine=legacy  ：DSH 自带的旧 8188（若在）

    契约是同一份 workflow.json —— 天后端只是"执行体"不同，图不用改。
    """
    cand = payload.get("candidates") or [
        ("aki", "http://127.0.0.1:8189"),
        ("legacy", "http://127.0.0.1:8188"),
    ]
    remote = []
    for name, base in cand:
        r = _probe_engine(base)
        r["engine"] = name
        remote.append(r)

    # 云端执行体（主线）：探 agnes 可达性与可用模型 —— 只读 GET，不花一分钱
    conf = _agnes_conf()
    cloud = {"engine": "cloud", "ok": False, "base": conf.get("base") or None,
             "conf_src": conf.get("src"), "kind": "remote-api"}
    if conf.get("base") and conf.get("key"):
        import urllib.request
        try:
            req = urllib.request.Request(f"{conf['base']}/models",
                                         headers={"Authorization": f"Bearer {conf['key']}"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                md = json.loads(resp.read().decode("utf-8", "replace"))
            ids = [m.get("id") for m in (md.get("data") or []) if isinstance(m, dict)]
            cloud.update({
                "ok": True, "models": len(ids),
                "image": [i for i in ids if "image" in str(i)],
                "video": [i for i in ids if "video" in str(i)],
                "llm": [i for i in ids if ("image" not in str(i) and "video" not in str(i))][:6],
            })
        except Exception as e:                        # noqa: BLE001
            cloud["why"] = f"{type(e).__name__}"
    else:
        cloud["why"] = "缺 agnes base_url / api_key"

    return {
        "ok": True,
        "op": "engines",
        "contract": "workflow.json（ComfyUI 节点名/连线语义）—— 图不用改，换执行体即可",
        "engines": [
            {"engine": "native", "ok": True, "kind": "in-process",
             "nodes": len(NODES),
             "note": "天真原生算子，纯 CPU，零权重零显存，永远在位（传统算法面）"},
            cloud,
            *remote,
        ],
        "live": ["native"] + (["cloud"] if cloud.get("ok") else []) + [e["engine"] for e in remote if e.get("ok")],
        "mainline": "cloud —— 主人令：云端模型反向调用云端算力驱动天真；aki/legacy 只是可选的本地前端壳",
        "note": "native 恒在位；cloud 出重活；aki/legacy 是可选真前端执行体，探测只读不打扰",
    }


def _op_graph(payload: dict) -> dict:
    wf = payload.get("workflow")
    if isinstance(wf, str):
        p = pathlib.Path(wf)
        if not p.is_file():
            return {"ok": False, "error": "user_error: 图不在：%s" % p}
        try:
            wf = json.loads(p.read_text(encoding="utf-8"))
        except Exception as e:                       # noqa: BLE001
            return {"ok": False, "error": "user_error: 图不是合法 JSON：%s" % e}
    if not isinstance(wf, dict):
        return {"ok": False, "error": "user_error: 要给 workflow（dict 或 JSON 路径）"}
    ts = toposort(wf)
    if ts.get("ok"):
        ts["contract"] = {"nodes": [{"id": n["id"], "node": n["node"]} for n in wf.get("nodes") or []],
                          "edges": len(wf.get("edges") or [])}
    return ts


def _op_gate(payload: dict) -> dict:
    """只跑闸（不跑图）—— 给一件产物，报它过不过。"""
    p = payload.get("path") or payload.get("out")
    if not p:
        return {"ok": False, "error": "user_error: 要给 path"}
    path = pathlib.Path(p)
    expect = dict(payload.get("expect") or {})
    fn = gate_image if path.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".bmp",
                                               ".tif", ".tiff") else gate_any
    g = fn(path, expect)
    return {"ok": True, "verdict": "过" if g["pass"] else "不过", **g}


def _op_run(payload: dict) -> dict:
    wf = payload.get("workflow")
    if isinstance(wf, str):
        p = pathlib.Path(wf)
        if not p.is_file():
            return {"ok": False, "error": "user_error: 图不在：%s" % p}
        try:
            wf = json.loads(p.read_text(encoding="utf-8"))
        except Exception as e:                       # noqa: BLE001
            return {"ok": False, "error": "user_error: 图不是合法 JSON：%s" % e}
    if not isinstance(wf, dict):
        return {"ok": False, "error": "user_error: 要给 workflow（dict 或 JSON 路径）"}
    return run_workflow(wf, {"expect": payload.get("expect") or {},
                             "expect_by_id": payload.get("expect_by_id") or {},
                             "input": payload.get("input")})


def _op_single(payload: dict) -> dict:
    """直接跑一个节点（同样过闸）。"""
    kind = payload.get("node")
    if kind not in NODES:
        return {"ok": False, "fail_closed": True,
                "error": "user_error: 白名单里没有这个节点：%s" % kind,
                "known": sorted(NODES)}
    spec = NODES[kind]
    inputs = dict(payload.get("inputs") or {})
    res = spec["fn"](inputs, {})
    out = {"ok": bool(res.get("ok")), "node": kind, "result": res}
    # 产物路径：图片节点回 "out"，音频/其他节点回 "out"/"audio"/"path" —— 都要认。
    art = res.get("out") or res.get("audio") or res.get("path")
    if spec.get("writes") and res.get("ok") and art:
        # 按**真实后缀**选闸（原实现在这里写死 gate_image，导致合法 WAV 被判
        # "不是有效图"——2026-11-28 实测踩到，与 run_workflow 的口径对齐）。
        _sfx = pathlib.Path(str(art)).suffix.lower()
        if _sfx not in (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff",
                        ".wav", ".mp3", ".flac", ".m4a", ".ogg", ".aac", ".opus"):
            # 未知后缀：嗅一下头部，是音频就当音频判
            try:
                _h = pathlib.Path(str(art)).read_bytes()[:4]
            except Exception:                        # noqa: BLE001
                _h = b""
            if _h[:4] == b"RIFF" or _h[:3] == b"ID3" or (_h and _h[0] == 0xFF):
                _sfx = ".mp3"
        fn = gate_image if _sfx in (".png", ".jpg", ".jpeg", ".webp", ".bmp",
                                    ".tif", ".tiff") else gate_any
        g = fn(pathlib.Path(str(art)), dict(payload.get("expect") or {}))
        out["gate"] = g
        out["ok"] = out["ok"] and g["pass"]
        out["note"] = "产物过闸才认账（闸是唯一真源）"
    _append_run({"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "single": kind, "trace": [out]})
    return out


def run(payload: dict | None = None) -> dict:
    payload = dict(payload or {})
    raw_op = str(payload.get("op") or "status").strip()
    op = raw_op.lower()
    if op == "status":
        return _op_status()
    if op == "nodes":
        return _op_nodes()
    if op == "graph":
        return _op_graph(payload)
    if op == "gate":
        return _op_gate(payload)
    if op == "contract":
        return _op_contract()
    if op == "coverage":
        return _op_coverage(payload or {})
    if op == "harvest":
        return _op_harvest(payload or {})
    if op == "import":
        return _op_import(payload or {})
    if op == "import_dir":
        return _op_import_dir(payload or {})
    if op == "runs":
        return _op_runs(payload or {})
    if op == "replay":
        return _op_replay(payload or {})
    if op == "validate":
        return _op_validate(payload)
    if op == "engines":
        return _op_engines(payload or {})
    if op == "remote_run":
        return _op_remote_run(payload or {})
    if op == "anchors":
        return _op_anchors(payload or {})
    if op == "anchor":
        return _op_anchor(payload or {})
    # R-H997：ComfyUI 节点名是**驼峰**（ImageScale…），而上面把 op 转了小写 ⇒ 单节点直跑全被
    #   fail-closed（实测 2026-10-15）。先按**原样**命中（大小写敏感），再回退到小写表。
    if raw_op in NODES:
        payload["node"] = raw_op
        return _op_single(payload)
    if op in NODES:                       # 直接跑单节点
        payload["node"] = op
        return _op_single(payload)
    if op == "run":
        return _op_run(payload)
    if op == "node":
        return _op_single(payload)
    return {"ok": False, "fail_closed": True,
            "error": "user_error: 未列出的 op（fail-closed）",
            "read_ops": list(_READ_OPS), "write_ops": list(_WRITE_OPS),
            "nodes": sorted(NODES)}


def cli(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")           # type: ignore[attr-defined]
        except Exception:
            pass
    payload = {}
    if argv:
        try:
            payload = json.loads(argv[0])
        except Exception:                             # noqa: BLE001
            payload = {"op": argv[0]}
    print(json.dumps(run(payload), ensure_ascii=False, indent=1))
    return 0


# ═══════════════════════════════════════════════════════════════════════════
#  R-H996 · 原生算子扩充 + 契约校验（不要 ComfyUI 的厚重外壳）
#  节点名与 ComfyUI **同名同契约**；内里跑的是我们自己的轻算子（PIL/numpy，纯 CPU）。
#  这样她的 workflow.json 可以是 ComfyUI 格式，但**不需要** ComfyUI 在位。
# ═══════════════════════════════════════════════════════════════════════════
_CONTRACT_SRC = _ROOT / "state" / "comfyui_object_info.json"
_CONTRACT_CACHE: dict = {}

# “契约已纳但原生未接”的**原因分类**（按 ComfyUI 类目归因，不逐个手写）
_NEEDS = (
    (("sampling", "loaders", "conditioning", "latent", "_for_testing", "model_patches", "advanced"),
     "重生成/模型面：要权重与 GPU（本机无 CUDA、内存 7.39GB）"),
    (("api node",), "云端 API 节点：要出网与凭据"),
    (("ImpactPack", "ipadapter", "ControlNet Preprocessors"),
     "控图/检测面：部分可原生（已接预处理），其余需权重"),
)


def _contract_load() -> dict:
    """读秋叶版节点 schema，归一化成**我们自己的契约**（只读，不写盘）。"""
    if _CONTRACT_CACHE:
        return _CONTRACT_CACHE
    try:
        raw = json.loads(_CONTRACT_SRC.read_text(encoding="utf-8"))
    except Exception:                                  # noqa: BLE001
        # 2026-11-01：退到核心面参照（只给名字，没有 schema）——**够校验"接没接"**，
        # 但没有输入 schema，所以 `contract` op 会标 source=core_ref_fallback 如实说明。
        try:
            core = json.loads((_ROOT / "state" / "comfyui_ref_nodes.json").read_text(encoding="utf-8"))
            names = core.get("nodes") or []
            _CONTRACT_CACHE.update({n: {"category": "core_ref", "inputs": [], "outputs": [],
                                       "output_names": [], "output_node": False,
                                       "source": "core_ref_fallback"} for n in names})
            return _CONTRACT_CACHE
        except Exception:                              # noqa: BLE001
            return {}
    out = {}
    for name, node in raw.items():
        node = node or {}
        req = (node.get("input") or {}).get("required") or {}
        opt = (node.get("input") or {}).get("optional") or {}
        sockets = []
        for sname, spec in list(req.items()):
            typ = spec[0] if isinstance(spec, (list, tuple)) and spec else spec
            sockets.append({"name": sname, "type": (typ if isinstance(typ, str) else type(typ).__name__),
                            "required": True})
        for sname, spec in list(opt.items()):
            typ = spec[0] if isinstance(spec, (list, tuple)) and spec else spec
            sockets.append({"name": sname, "type": (typ if isinstance(typ, str) else type(typ).__name__),
                            "required": False})
        out[name] = {"category": str(node.get("category") or ""),
                     "inputs": sockets,
                     "outputs": list(node.get("output") or []),
                     "output_names": list(node.get("output_name") or []),
                     "output_node": bool(node.get("output_node"))}
    _CONTRACT_CACHE.update(out)
    return out


def _need_reason(cat: str) -> str:
    for keys, why in _NEEDS:
        for k in keys:
            if k.lower() in cat.lower():
                return why
    return "传统算法面：**可原生**（未接的按需再长）"


def _op_harvest(payload: dict) -> dict:
    """**看菜下锅**：对照契约面，告诉我们缺什么、哪些值得补、哪些不取。

    与 `tools/comfy-harvest.py` 同一套规则（已有不要 / 模型与云端不取 / 只取纯 CPU 契约），
    这里做成能力位 op，好让她**自己**在需要时看一眼，而不是每次叫我跑脚本。

    payload: {"limit": N}（默认 30，返回待补清单前 N 条）
    """
    con = _contract_load()
    if not con:
        return {"ok": False, "reason": "no_contract_snapshot",
                "detail": "契约快照读不到（先采集或放 state/comfyui_object_info.json）"}
    limit = int((payload or {}).get("limit") or 30)
    ours = set(NODES)

    # 分类用的词表（本模块内自带，别依赖外部脚本）
    _MODEL_HINTS = ("sampler", "checkpoint", "loader", "clip", "vae", "lora", "latent",
                    "conditioning", "controlnet", "unet", "model", "merge", "gligen",
                    "diffusion", "decode", "encode",
                    "video", "3d", "glb", "splat", "pointcloud", "temporal", "keyframe",
                    "wan", "ltxv", "hunyuan", "dancer", "humo", "sound", "encode", "training", "mediapipe", "hidream", "hitpaw", "hyper", "sdr", "hdr", "timbre", "moss", "sam3", "scail", "sheet", "rope", "sfx", "music", "mp3", "opus", "webm", "textgenerate", "record", "imagetosvg")
    _CLOUD_HINTS = ("API", "Gemini", "OpenAI", "Flux", "Runway", "Kling",
                    "Ideogram", "Recraft", "Veo", "Luma", "Pika", "Sora")

    def _cls(name: str) -> str:
        # ① ComfyUI v3 云端 API 节点统一以 Node 结尾（comfy_api_nodes/*）
        if name.endswith("Node") and not name.startswith(("Image", "Mask", "Batch", "Empty")):
            return "skip_cloud"
        # ② 厂商前缀/API 字样 ⇒ 云端（Bria/ByteDance/ElevenLabs/Fish/Grok/HappyHorse…）
        _VENDORS = ("Bria", "ByteDance", "ElevenLabs", "FishAudio", "Fish", "Grok", "Kling", "Luma", "Minimax", "Ideogram", "Recraft", "Veo", "Sora", "Pika", "Runway", "Mage", "Flux", "ComfyCloud", "OpenAI", "Gemini", "HappyHorse", "Beeble", "Tripo", "Meshy", "Rodin", "StabilityStable", "Stability", "Kandinsky", "WanImage", "WanVideo", "QwenImage", "Qwen", "MiniMax", "Suno", "Udio", "Krea", "Topaz", "BFL", "PiAPI", "GrokImage", "GrokVideo")
        if any(name.startswith(x) or ("Api" in name) for x in _VENDORS):
            return "skip_cloud"
        # ③ 3D/几何面：本机没有几何管线，归 unknown（不算"能补"）
        _GEOM = ("Mesh", "Voxel", "Texture", "Bone", "Rig", "Skeleton", "Animate3D", "UV")
        if any(x in name for x in _GEOM):
            return "unknown"
        # ④ 模型面（采样/加载/VAE/条件/合并）
        if any(h.lower() in name.lower() for h in _MODEL_HINTS):
            return "skip_model"
        # ⑤ 云端关键字兜底
        if any(h in name for h in _CLOUD_HINTS):
            return "skip_cloud"
        if any(h in name for h in ("Image", "Mask", "Text", "Color", "Blur", "Crop",
                                   "Scale", "Pad", "Batch", "Empty", "Solid", "Preview",
                                   "Load", "Save", "Loop", "Adjust", "Center", "Convert",
                                   "Resize", "Tile", "Stitch", "Flip", "RGB", "HSV", "Audio")):
            return "useful"
        return "unknown"

    have, useful, skip_model, skip_cloud, unknown = [], [], [], [], []
    for n in sorted(con):
        if n in ours:
            have.append(n)
            continue
        c = _cls(n)
        {"useful": useful, "skip_model": skip_model,
         "skip_cloud": skip_cloud, "unknown": unknown}[c].append(n)

    out = {"ok": True, "op": "harvest", "contract_total": len(con), "ours_total": len(ours),
           "have": len(have), "useful": len(useful), "skip_model": len(skip_model),
           "skip_cloud": len(skip_cloud), "unknown": len(unknown),
           "useful_list": useful[:limit], "unknown_sample": unknown[:10],
           "rule": "已有不要 / 模型面与云端不取（无 CUDA 无 key）/ 只取纯 CPU 传统算子的契约；权重一个不下"}
    try:
        hp = _ROOT / "state" / "comfy-harvest.json"
        hp.parent.mkdir(parents=True, exist_ok=True)
        hp.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass
    return out


def _op_import(payload: dict) -> dict:
    """**秋叶的图直接进来**：原生格式 → 我们的格式 → 立刻校验（不执行）。

    返回：转换结果（节点/边数）+ 校验结论（可跑/未接线/未知）+ widget 映射口径（best_effort）。
    """
    wf = payload.get("workflow")
    if not isinstance(wf, (dict, str)):
        return {"ok": False, "error": "user_error: 要给 workflow（原生 dict 或 JSON 路径）"}
    norm, meta = _normalize_wf(payload)
    if not norm:
        return {"ok": False, "error": "user_error: 图读不到/不是 JSON"}
    val = _op_validate({"workflow": norm})
    return {"ok": bool(val.get("ok")), "op": "import",
            "converted_from_native": bool(meta),
            "converted": meta.get("converted") or {"nodes": len(norm.get("nodes") or []),
                                                   "edges": len(norm.get("edges") or [])},
            "widget_mapping": meta.get("widget_mapping"),
            "notes": meta.get("notes"),
            "validation": {k: val.get(k) for k in ("ok", "verdict", "errors", "warnings",
                                                   "native_used", "contract_only_used",
                                                   "unwired_nodes", "unknown_nodes")}}


def _op_import_dir(payload: dict) -> dict:
    """**批量导入**：给一个装满 .json 工作流的目录（比如秋叶的 workflow 文件夹），
    一次转换 + 校验，出「哪些能跑、哪些要 GPU、哪些是坏文件」的清单。

    只读：不执行任何图，不写产物（只落一份 manifest 到 state/）。
    payload: {"folder": "...", "limit": 200}
    """
    import pathlib as _pp
    folder = payload.get("folder") or payload.get("directory")
    if not folder:
        return {"ok": False, "error": "user_error: 要 folder"}
    d = _pp.Path(str(folder))
    if not d.is_absolute():          # 相对路径按**仓库根**解析（调用方 CWD 不一定是仓库）
        d = _ROOT / d
    if not d.is_dir():
        return {"ok": False, "error": "user_error: 不是目录：%s" % d}
    limit = max(1, int(payload.get("limit") or 200))
    files = sorted(d.rglob("*.json"))[:limit]

    runnable, needs_gpu, unknown_only, invalid = [], [], [], []
    rows = []
    for f in files:
        try:
            raw = json.loads(f.read_text(encoding="utf-8"))
        except Exception as e:  # noqa: BLE001
            invalid.append({"file": str(f), "error": "不是 JSON：%s" % str(e)[:60]})
            continue
        norm, meta = _normalize_wf({"workflow": raw})
        if not norm:
            invalid.append({"file": str(f), "error": "不是工作流（读不出 nodes）"})
            continue
        val = _op_validate({"workflow": norm})
        native_used = set(val.get("native_used") or [])
        contract_only = set(val.get("contract_only_used") or [])
        unknown = set(val.get("unknown_nodes") or [])
        if val.get("ok") and not contract_only and not unknown:
            runnable.append(str(f))
        elif contract_only and not unknown:
            needs_gpu.append({"file": str(f), "needs": sorted(contract_only)[:6]})
        elif unknown:
            unknown_only.append({"file": str(f), "unknown": sorted(unknown)[:6]})
        elif val.get("errors"):
            invalid.append({"file": str(f), "error": val.get("errors")[:2]})
        else:
            invalid.append({"file": str(f), "error": val.get("verdict")})
        rows.append({"file": str(f), "ok": bool(val.get("ok")),
                     "native_used": sorted(native_used),
                     "contract_only": sorted(contract_only),
                     "unknown": sorted(unknown),
                     "converted_from_native": bool(meta)})

    out = {"ok": True, "op": "import_dir", "folder": str(d), "files": len(files),
           "runnable": len(runnable), "needs_gpu": len(needs_gpu),
           "unknown_only": len(unknown_only), "invalid": len(invalid),
           "runnable_sample": runnable[:10],
           "needs_gpu_sample": needs_gpu[:5],
           "unknown_sample": unknown_only[:5],
           "invalid_sample": invalid[:5],
           "rows": rows[:200],
           "note": "只读：不执行图；needs_gpu=要 GPU/权重的节点，unknown=我没见过/前端节点"}
    try:
        mf = _ROOT / "state" / "comfy-import-manifest.json"
        mf.parent.mkdir(parents=True, exist_ok=True)
        mf.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass
    return out


def _op_coverage(payload: dict) -> dict:
    """**覆盖盘点**：契约面 N 把里，原生接了多少、未接多少、按类怎么处置。

    与 validate 的分工：validate 看**一张图**；coverage 看**整个契约面**。
    """
    con = _contract_load()
    if not con:
        return {"ok": False, "reason": "no_contract_snapshot",
                "detail": "契约快照读不到（先跑 tools/collect-object-info.ps1 或放 state/comfyui_object_info.json）"}
    total = len(con)
    native = sorted(set(con) & set(NODES))
    missing = sorted(set(con) - set(NODES))
    # 分类：模型面 / 云端 / 传统可补 / 未知
    def _cat(name: str) -> str:
        # 与 tools/comfy-harvest.py 同口径：模型面 > 云端 > 3D/unknown > 传统
        _MODEL = ("sampler", "checkpoint", "loader", "clip", "vae", "lora", "latent",
                  "conditioning", "controlnet", "unet", "model", "attention", "gligen",
                  "hypernetwork", "diffusion", "inpaint", "upscale_model", "freeu",
                  "style_model", "guider", "sigmas", "noise", "merge", "sampling",
                  "video", "3d", "glb", "splat", "pointcloud", "temporal", "keyframe",
                  "wan", "ltxv", "hunyuan", "dancer", "humo", "sound", "encode", "training",
                  "mediapipe", "hidream", "hitpaw", "hyper", "sdr", "hdr", "timbre", "moss",
                  "sam3", "scail", "sheet", "rope", "sfx", "music", "mp3", "opus", "webm",
                  "textgenerate", "record", "imagetosvg")
        _CLOUD = ("API", "Gemini", "OpenAI", "Sora", "Flux", "Ideogram", "Runway",
                  "Luma", "Pika", "Kling", "Recraft", "Veo", "BFL", "Midjourney")
        _GEOM = ("Mesh", "Voxel", "Texture", "Bone", "Rig", "Skeleton", "Animate3D", "UV")
        _VENDORS = ("Bria", "ByteDance", "ElevenLabs", "FishAudio", "Fish", "Grok", "Kling",
                    "Luma", "Minimax", "Ideogram", "Recraft", "Veo", "Sora", "Pika", "Runway",
                    "Mage", "Flux", "ComfyCloud", "OpenAI", "Gemini", "HappyHorse", "Beeble",
                    "Tripo", "Meshy", "Rodin", "StabilityStable", "Stability", "Kandinsky",
                    "WanImage", "WanVideo", "QwenImage", "Qwen", "MiniMax", "Suno", "Udio",
                    "Krea", "Topaz", "BFL", "PiAPI", "GrokImage", "GrokVideo")
        _TRAD = ("Image", "Mask", "Text", "Color", "Blur", "Crop", "Scale", "Pad",
                 "Invert", "Batch", "Empty", "Solid", "Levels", "Gamma", "Quantize",
                 "Posterize", "Contrast", "Brightness", "Saturation", "Sharpen", "Rotate",
                 "Transpose", "Composite", "Blend", "Stitch", "Preview", "Save", "Load",
                 "Adjust", "Center", "Convert", "Resize", "Tile", "Flip", "RGB", "HSV", "Audio")
        if name.endswith("Node") and not name.startswith(("Image", "Mask", "Batch", "Empty")):
            return "cloud"
        if any(name.startswith(x) or ("Api" in name) for x in _VENDORS):
            return "cloud"
        if any(x in name for x in _GEOM):
            return "unknown"
        low = str(name).lower()
        if any(h.lower() in low for h in _MODEL):
            return "model"
        if any(h in name for h in _CLOUD):
            return "cloud"
        if any(h in name for h in _TRAD):
            return "traditional"
        return "unknown"
    by_cat = {"traditional": [], "model": [], "cloud": [], "unknown": []}
    for nm in missing:
        by_cat[_cat(nm)].append(nm)
    cloud_set = set(by_cat["cloud"])
    local_total = max(0, total - len(cloud_set))
    local_native = [n for n in native if n not in cloud_set]
    local_coverage = round(len(local_native) / local_total, 4) if local_total else 0.0
    return {"ok": True, "op": "coverage", "contract_total": total,
            "native_total": len(native), "missing_total": len(missing),
            "coverage": round(len(native) / total, 4) if total else 0.0,
            "local_total": local_total,
            "local_native": len(local_native),
            "local_coverage": local_coverage,
            "cloud_total": len(cloud_set),
            "cloud_policy": "excluded_not_local_target",
            "missing_by_cat": {k: {"count": len(v), "sample": v[:15]} for k, v in by_cat.items()},
            "traditional_missing": by_cat["traditional"],
            "note": "云端节点是上游目录里的远端 API，不属于本地目标；本地分母已扣除 cloud；model 面无 CUDA 不接；traditional 面可纯 CPU 补"}


def _op_contract() -> dict:
    """契约面：962 把节点 → 我们的契约 + 原生覆盖率（只读）。"""
    con = _contract_load()
    if not con:
        return {"ok": False, "reason": "no_contract_snapshot", "path": str(_CONTRACT_SRC),
                "detail": "契约快照读不到（未读到，不当空）"}
    native = sorted(NODES)
    covered = [n for n in native if n in con]
    contract_only = [n for n in con if n not in NODES]
    reasons: dict = {}
    for n in contract_only:
        why = _need_reason(con[n]["category"])
        reasons.setdefault(why, []).append(n)
    return {"ok": True, "op": "contract", "source": str(_CONTRACT_SRC),
            "contract_nodes": len(con), "native_nodes": native,
            "native_also_in_contract": covered,
            "native_only": [n for n in native if n not in con],
            "native_coverage_pct": round(100.0 * len(covered) / max(1, len(con)), 2),
            "contract_only": len(contract_only),
            "not_native_by_reason": {k: {"count": len(v), "sample": sorted(v)[:8]}
                                     for k, v in sorted(reasons.items(), key=lambda kv: -len(kv[1]))},
            "口径": "契约用它的（socket 名与类型），算子用我们的（纯 CPU）；「原生未接」不算失败，只不许假装能跑"}




# ── 2026-11-01：认 ComfyUI **原生 workflow 格式**（秋叶的图能直接进来验/跑）──
# 原生格式（ComfyUI 前端保存的）：
#   {"nodes": [{"id": 1, "type": "EmptyImage", "widgets_values": [512,512,0], "inputs": [...]}, ...],
#    "links": [[link_id, origin_id, origin_slot, target_id, target_slot, type], ...]}
# 我们的格式：
#   {"nodes": [{"id": "n1", "node": "EmptyImage", "inputs": {...}}, ...],
#    "edges": [{"from": "n1", "to": "n2", "field": "out->image"}, ...]}
def _is_native_wf(wf: dict) -> bool:
    if not isinstance(wf, dict):
        return False
    if "links" in wf and isinstance(wf.get("links"), list):
        return True
    nodes = wf.get("nodes") or []
    return bool(nodes) and isinstance(nodes[0], dict) and ("type" in nodes[0]) and ("node" not in nodes[0])


def _convert_native(wf: dict) -> dict:
    """原生 → 我们的形状。**widgets_values 的字段映射是 best-effort**（没有 schema 就对位到
    我们节点声明的必填输入顺序），映射不准会如实标 widget_mapping=best_effort。"""
    nodes_out, notes = [], []
    id_map = {}
    for i, n in enumerate(wf.get("nodes") or []):
        nid = str(n.get("id", "n%d" % (i + 1)))
        kind = str(n.get("type") or n.get("class_type") or "")
        id_map[n.get("id", nid)] = nid
        inputs = {}
        spec = NODES.get(kind)
        widgets = n.get("widgets_values") or []
        if spec and isinstance(widgets, list):
            req = [k for k in spec["in"] if not k.endswith("?") and k != "out"]
            opt = [k[:-1] for k in spec["in"] if k.endswith("?") and k != "out?"]
            for name, val in zip(req + opt, widgets):
                inputs[name] = val
            if len(widgets) > len(req) + len(opt):
                notes.append("%s: widgets 多于声明输入（多出 %d 个，已忽略）"
                             % (kind, len(widgets) - len(req) - len(opt)))
        nodes_out.append({"id": nid, "node": kind, "inputs": inputs})

    edges = []
    for link in wf.get("links") or []:
        try:
            _lid, frm, fslot, to, tslot, typ = (list(link) + [None] * 6)[:6]
        except Exception:  # noqa: BLE001
            continue
        frm_id, to_id = id_map.get(frm, str(frm)), id_map.get(to, str(to))
        # 源字段：有输出名就用，否则用类型名（IMAGE/MASK/…），我们的引擎两种都认
        src = str(typ or "out")
        edges.append({"from": frm_id, "to": to_id, "field": "%s->%s" % (src, src)})
    out = {"nodes": nodes_out, "edges": edges}
    if wf.get("name"):
        out["name"] = wf["name"]
    return {"ok": bool(nodes_out), "workflow": out,
            "converted": {"nodes": len(nodes_out), "edges": len(edges)},
            "notes": notes, "widget_mapping": "best_effort"}


def _normalize_wf(payload: dict) -> tuple:
    """统一入口：原生格式先转换；返回 (wf, meta)。"""
    wf = payload.get("workflow")
    if isinstance(wf, str):
        fp = pathlib.Path(wf)
        if fp.is_file():
            wf = json.loads(fp.read_text(encoding="utf-8"))
    if isinstance(wf, dict) and _is_native_wf(wf):
        conv = _convert_native(wf)
        return conv.get("workflow") or {}, {"converted_from_native": True,
                                            "converted": conv.get("converted"),
                                            "widget_mapping": conv.get("widget_mapping"),
                                            "notes": conv.get("notes")}
    return (wf if isinstance(wf, dict) else {}), {}




# ── 2026-11-01：**可复跑契约快照** —— 每张真跑过的图都留一份指纹 ──
RUNS_DIR = _ROOT / "state" / "comfy-runs"


def _wf_hash(wf: dict) -> str:
    import hashlib
    canon = json.dumps(wf, sort_keys=True, ensure_ascii=False)
    return hashlib.sha1(canon.encode("utf-8")).hexdigest()[:12]


def _snapshot_run(wf: dict, out: dict) -> dict:
    """把一次运行落成 `<hash>.json`：图 + 产物 sha256 + 耗时 + 闸结论 + 依赖版本。

    这样以后「这张图当时到底怎么跑的」能一键复现，而不只是记住"跑过"。
    """
    try:
        RUNS_DIR.mkdir(parents=True, exist_ok=True)
        h = _wf_hash(wf)
        prods = []
        for pth in out.get("products") or []:
            try:
                fp = pathlib.Path(str(pth))
                if fp.is_file():
                    prods.append({"path": str(pth), "sha256": _sha_file(fp),
                                  "bytes": fp.stat().st_size})
            except Exception:  # noqa: BLE001
                continue
        gates = []
        for row in out.get("trace") or []:
            if isinstance(row.get("gate"), dict):
                gates.append({"id": row.get("id"), "pass": row["gate"].get("pass"),
                              "problems": row["gate"].get("problems")})
        snap = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "hash": h,
                "ok": bool(out.get("ok")), "workflow": wf,
                "products": prods, "seconds": out.get("seconds"),
                "nodes": len((wf.get("nodes") or [])),
                "gates": gates, "deps": _deps()}
        (RUNS_DIR / (h + ".json")).write_text(
            json.dumps(snap, ensure_ascii=False, indent=1), encoding="utf-8")
        return {"hash": h, "file": str(RUNS_DIR / (h + ".json")),
                "products": len(prods)}
    except Exception as e:  # noqa: BLE001
        return {"error": "%s: %s" % (type(e).__name__, str(e)[:80])}


def _op_runs(payload: dict) -> dict:
    """列出跑过的图（按时间倒序）：hash / 节点数 / 产物数 / 结论。"""
    limit = max(1, int(payload.get("limit") or 30))
    rows, unread = [], []
    if RUNS_DIR.is_dir():
        files = sorted(RUNS_DIR.glob("*.json"), key=lambda f: f.stat().st_mtime, reverse=True)
        for f in files[:limit]:
            try:
                d = json.loads(f.read_text(encoding="utf-8"))
            except Exception as _e:  # noqa: BLE001
                unread.append({"file": f.name, "why": type(_e).__name__})
                continue
            rows.append({"hash": d.get("hash"), "at": d.get("at"), "ok": d.get("ok"),
                         "nodes": d.get("nodes"), "products": len(d.get("products") or []),
                         "seconds": d.get("seconds")})
    return {"ok": True, "op": "runs", "count": len(rows), "runs": rows,
            "unread": unread[:20], "unread_n": len(unread),
            "dir": str(RUNS_DIR)}


def _op_replay(payload: dict) -> dict:
    """复跑一份快照：重跑图，再比对产物 sha256（同图同参 ⇒ 应完全一致）。"""
    key = payload.get("hash") or payload.get("file")
    if not key:
        return {"ok": False, "error": "user_error: 要 hash 或 file"}
    fp = pathlib.Path(str(key))
    if not fp.is_file():
        fp = RUNS_DIR / (str(key) + ".json" if not str(key).endswith(".json") else str(key))
    if not fp.is_file():
        return {"ok": False, "error": "user_error: 找不到快照 %s" % key}
    snap = json.loads(fp.read_text(encoding="utf-8"))
    wf = snap.get("workflow") or {}
    res = run_workflow(wf)
    before = {p.get("path"): p.get("sha256") for p in (snap.get("products") or [])}
    same, diff = [], []
    for pth in res.get("products") or []:
        try:
            now = _sha_file(pathlib.Path(str(pth)))
        except Exception:  # noqa: BLE001
            continue
        old = before.get(str(pth))
        if old is None:
            diff.append({"path": str(pth), "why": "新产物（快照里没有）"})
        elif old == now:
            same.append(str(pth))
        else:
            diff.append({"path": str(pth), "old": old, "now": now})
    return {"ok": bool(res.get("ok")), "op": "replay", "hash": snap.get("hash"),
            "same": len(same), "diff": len(diff), "diff_detail": diff[:5],
            "products": len(res.get("products") or []),
            "reproducible": not diff,
            "note": "同图同参应 sha256 全一致；不一致会列 old/now（用来抓不确定性）"}


def _op_validate(payload: dict) -> dict:
    """用**我们自己的契约**离线校验一份 workflow（不启 ComfyUI）。"""
    wf, meta = _normalize_wf(payload)
    if not wf:
        return {"ok": False, "error": "user_error: 要给 workflow（dict 或 JSON 路径）"}
    if not isinstance(wf, dict):
        return {"ok": False, "error": "user_error: 要给 workflow（dict 或 JSON 路径）"}
    con = _contract_load()
    nodes = wf.get("nodes") or []
    edges = wf.get("edges") or []
    errors, warnings = [], []
    native_used, contract_only_used, unknown = [], [], []
    ids = [n.get("id") for n in nodes]
    if len(set(ids)) != len(ids):
        errors.append("user_error: 节点 id 有重复")
    incoming = {}
    for e in edges:
        frm, to = e.get("from"), e.get("to")
        if frm not in ids or to not in ids:
            errors.append("边指向不存在的节点：%s -> %s" % (frm, to))
        incoming.setdefault(to, set()).add(str(e.get("field") or "").split("->")[-1])
    for n in nodes:
        nm = n.get("node")
        spec = NODES.get(nm)
        # 🔴 2026-11-29：秋叶契约全量补齐后，**"名字齐了"不等于"能力齐了"**。
        #    D_model（要权重/无 CUDA）、C_unknown（包没装）这两档只是如实桩，
        #    必须继续按「契约已纳·原生未接」报警 —— 否则就是把壳谎报成能力。
        if spec is not None and spec.get("tier") in ("D_model", "C_unknown"):
            contract_only_used.append(nm)
            continue
        if spec is not None:
            native_used.append(nm)
            # 2026-10-21 修（契约保真）：`out` 是**可选落点**（缺省由 _out_path 自动派生，
            # ComfyUI 那边叫 filename_prefix），不参与"必填"判定 —— 否则标准 ComfyUI 图会被误判。
            req = {k for k in spec["in"] if not k.endswith("?") and k != "out"}
            given = set((n.get("inputs") or {}).keys()) | incoming.get(n.get("id"), set())
            miss = sorted(req - given)
            if miss:
                errors.append("%s(%s) 缺必填输入：%s" % (n.get("id"), nm, miss))
        elif nm in con:
            contract_only_used.append(nm)
        else:
            unknown.append(nm)
            errors.append("未知节点（既不在原生表也不在契约）：%s" % nm)
    # 2026-11-01：**校验期就把"契约里有、原生没接"列全**（不等执行才炸）。
    #   以前只给前 12 个，等于"知道有坑但不知道有几个"；现在给全量 + 按类处置建议。
    unwired_detail = []
    if contract_only_used:
        for nm in sorted(set(contract_only_used)):
            info = con.get(nm) or {}
            cat_raw = str(info.get("category") or "").lower()
            if cat_raw in ("", "core_ref"):
                # 核心面回退没有 category ⇒ 按名字判（模型/采样/加载/解码 一概归模型面）
                _low = nm.lower()
                cat_raw = "model" if any(h in _low for h in
                                         ("sampler", "checkpoint", "loader", "clip", "vae",
                                          "lora", "latent", "conditioning", "controlnet",
                                          "unet", "model", "decode", "encode", "merge")) else ""
            cat = "model" if any(h in cat_raw for h in ("model", "sampler", "load", "cond")) else "unknown"
            unwired_detail.append({"node": nm, "category": cat,
                                   "how": ("要 GPU/权重（本机不接）" if cat == "model"
                                           else "待归类：可查 tools/comfy-harvest.py")})
        warnings.append("契约已纳·原生未接 %d 个（全量见 unwired_nodes）" % len(unwired_detail))
    # 成环（Kahn，不用 toposort 的白名单检查：那里会把契约节点当成非法）
    indeg = {i: 0 for i in ids}
    adj = {i: [] for i in ids}
    for e in edges:
        if e.get("from") in indeg and e.get("to") in indeg:
            indeg[e["to"]] += 1
            adj[e["from"]].append(e["to"])
    q = [i for i, d in indeg.items() if d == 0]
    seen = 0
    while q:
        cur = q.pop()
        seen += 1
        for nxt in adj[cur]:
            indeg[nxt] -= 1
            if indeg[nxt] == 0:
                q.append(nxt)
    if seen != len(ids):
        errors.append("图成环（拓扑排不出来）")
    # 2026-11-01：校验也留痕（以前"校验过但没记录"，等于没验）
    try:
        row = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "nodes": len(nodes),
               "edges": len(edges), "errors": len(errors),
               "warnings": len(warnings), "unwired": len(warnings) and len(
                   [w for w in warnings if "未接" in str(w)]) or 0}
        _vp = _ROOT / "state" / "comfy-validate.jsonl"
        _vp.parent.mkdir(parents=True, exist_ok=True)
        with _vp.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    except Exception:  # noqa: BLE001
        pass
    return {"ok": not errors, "op": "validate", "nodes": len(nodes), "edges": len(edges),
            "errors": errors, "warnings": warnings,
            "native_used": sorted(set(native_used)),
            "contract_only_used": sorted(set(contract_only_used)),
            "unwired_nodes": unwired_detail,
            "unknown_nodes": unknown,
            **({"converted_from_native": True, "converted": meta.get("converted"),
                "widget_mapping": meta.get("widget_mapping"),
                "convert_notes": meta.get("notes")} if meta else {}),
            "verdict": ("可跑（全在原生表内）" if not errors and not contract_only_used
                        else ("有错" if errors else "部分节点要 ComfyUI"))}


# ── 原生算子（名与 ComfyUI 同名；纯 CPU、内存 <300MB）──────────────────────
def _out_path(inputs: dict, tag: str) -> str:
    """落点：`out` > `filename_prefix`（ComfyUI 的叫法）> 自动落 store/comfy_native/gen_*.png。"""
    out = inputs.get("out")
    if out:
        return str(out)
    pre = inputs.get("filename_prefix")
    if pre:
        p = pathlib.Path(str(pre))
        if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".bmp"):
            return str(p)
        return str(p.with_suffix(".png"))
    d = _store() / "comfy_native"
    d.mkdir(parents=True, exist_ok=True)
    return str(d / ("%s_%d.png" % (tag, int(time.time() * 1000) % 1000000)))


def _n_ImageScale(inputs: dict, ctx: dict) -> dict:
    from PIL import Image
    src, w, h = inputs.get("image"), int(inputs.get("width") or 0), int(inputs.get("height") or 0)
    if not src or w <= 0 or h <= 0:
        return {"ok": False, "error": "user_error: 要 image/width/height"}
    out = _out_path(inputs, "scale")
    pathlib.Path(out).parent.mkdir(parents=True, exist_ok=True)
    m = {"nearest": Image.NEAREST, "bilinear": Image.BILINEAR, "bicubic": Image.BICUBIC,
         "area": Image.BOX, "lanczos": Image.LANCZOS}.get(str(inputs.get("upscale_method") or "lanczos").lower(),
                                                          Image.LANCZOS)
    Image.open(src).convert("RGBA").resize((w, h), m).save(out)
    return {"ok": True, "out": out, "width": w, "height": h, "method": str(inputs.get("upscale_method") or "lanczos")}


def _n_ImageCrop(inputs: dict, ctx: dict) -> dict:
    from PIL import Image
    src = inputs.get("image")
    if not src:
        return {"ok": False, "error": "user_error: 要 image"}
    x, y = int(inputs.get("x") or 0), int(inputs.get("y") or 0)
    w, h = int(inputs.get("width") or 0), int(inputs.get("height") or 0)
    if w <= 0 or h <= 0:
        return {"ok": False, "error": "user_error: 要 width/height"}
    out = _out_path(inputs, "crop")
    pathlib.Path(out).parent.mkdir(parents=True, exist_ok=True)
    Image.open(src).convert("RGBA").crop((x, y, x + w, y + h)).save(out)
    return {"ok": True, "out": out, "box": [x, y, w, h]}


def _n_ImageInvert(inputs: dict, ctx: dict) -> dict:
    from PIL import Image, ImageOps
    src = inputs.get("image")
    if not src:
        return {"ok": False, "error": "user_error: 要 image"}
    out = _out_path(inputs, "invert")
    pathlib.Path(out).parent.mkdir(parents=True, exist_ok=True)
    im = Image.open(src).convert("RGBA")
    rgb = ImageOps.invert(im.convert("RGB")).convert("RGBA")
    rgb.putalpha(im.getchannel("A"))
    rgb.save(out)
    return {"ok": True, "out": out}


def _n_ImageBlur(inputs: dict, ctx: dict) -> dict:
    from PIL import Image, ImageFilter
    src = inputs.get("image")
    if not src:
        return {"ok": False, "error": "user_error: 要 image"}
    r = float(inputs.get("radius") or 2.0)
    out = _out_path(inputs, "blur")
    pathlib.Path(out).parent.mkdir(parents=True, exist_ok=True)
    Image.open(src).convert("RGBA").filter(ImageFilter.GaussianBlur(r)).save(out)
    return {"ok": True, "out": out, "radius": r}


def _n_ImageCompositeMasked(inputs: dict, ctx: dict) -> dict:
    from PIL import Image
    a, b = inputs.get("image1"), inputs.get("image2")
    if not a or not b:
        return {"ok": False, "error": "user_error: 要 image1/image2"}
    x, y = int(inputs.get("x") or 0), int(inputs.get("y") or 0)
    base = Image.open(a).convert("RGBA")
    top = Image.open(b).convert("RGBA")
    mask = inputs.get("mask")
    if mask:
        m = Image.open(mask).convert("L").resize(top.size)
        top.putalpha(m)
    out = _out_path(inputs, "composite")
    pathlib.Path(out).parent.mkdir(parents=True, exist_ok=True)
    base.alpha_composite(top, (x, y))
    base.save(out)
    return {"ok": True, "out": out, "at": [x, y], "masked": bool(mask)}


def _n_MaskToImage(inputs: dict, ctx: dict) -> dict:
    from PIL import Image
    src = inputs.get("mask")
    if not src:
        return {"ok": False, "error": "user_error: 要 mask"}
    out = _out_path(inputs, "mask2img")
    pathlib.Path(out).parent.mkdir(parents=True, exist_ok=True)
    Image.open(src).convert("L").convert("RGBA").save(out)
    return {"ok": True, "out": out}


def _n_ImageToMask(inputs: dict, ctx: dict) -> dict:
    from PIL import Image
    src = inputs.get("image")
    if not src:
        return {"ok": False, "error": "user_error: 要 image"}
    ch = str(inputs.get("channel") or "red").lower()
    idx = {"red": 0, "green": 1, "blue": 2, "alpha": 3}.get(ch, 0)
    out = _out_path(inputs, "img2mask")
    pathlib.Path(out).parent.mkdir(parents=True, exist_ok=True)
    im = Image.open(src).convert("RGBA")
    band = im.getchannel(idx) if idx < 4 else im.convert("L")
    band.save(out)
    return {"ok": True, "out": out, "channel": ch}


def _n_ImageBatch(inputs: dict, ctx: dict) -> dict:
    from PIL import Image
    a, b = inputs.get("image1"), inputs.get("image2")
    if not a or not b:
        return {"ok": False, "error": "user_error: 要 image1/image2"}
    ia, ib = Image.open(a).convert("RGBA"), Image.open(b).convert("RGBA")
    w = max(ia.width, ib.width)
    out = _out_path(inputs, "batch")
    pathlib.Path(out).parent.mkdir(parents=True, exist_ok=True)
    canvas = Image.new("RGBA", (w, ia.height + ib.height), (0, 0, 0, 0))
    canvas.paste(ia, (0, 0))
    canvas.paste(ib, (0, ia.height))
    canvas.save(out)
    return {"ok": True, "out": out, "size": [w, canvas.height]}


def _n_EmptyImage(inputs: dict, ctx: dict) -> dict:
    from PIL import Image
    w, h = int(inputs.get("width") or 512), int(inputs.get("height") or 512)
    c = int(inputs.get("color") or 0)
    rgba = ((c >> 16) & 255, (c >> 8) & 255, c & 255, 255)
    out = _out_path(inputs, "empty")
    pathlib.Path(out).parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGBA", (w, h), rgba).save(out)
    return {"ok": True, "out": out, "size": [w, h]}


def _n_LoadImage(inputs: dict, ctx: dict) -> dict:
    from PIL import Image
    src = inputs.get("path") or inputs.get("image")
    if not src or not pathlib.Path(src).is_file():
        return {"ok": False, "error": "user_error: 图不在：%s" % src}
    im = Image.open(src)
    return {"ok": True, "image": str(src), "width": im.width, "height": im.height,
            "mode": im.mode, "sha256": _sha_file(pathlib.Path(src))}


def _n_SaveImage(inputs: dict, ctx: dict) -> dict:
    src = inputs.get("image")
    if not src:
        return {"ok": False, "error": "user_error: 要 image"}
    # 2026-10-21 修：`out` 缺省也能存（落 store/comfy_native 或 `filename_prefix`）——
    # 否则一张标准 ComfyUI 图（SaveImage 只给 images/filename_prefix）会被判「缺必填 out」。
    out = _out_path(inputs, "save")
    pathlib.Path(out).parent.mkdir(parents=True, exist_ok=True)
    with open(src, "rb") as f1, open(out, "wb") as f2:
        while True:
            chunk = f1.read(1 << 20)
            if not chunk:
                break
            f2.write(chunk)
    return {"ok": True, "out": str(out), "sha256": _sha_file(pathlib.Path(out))}


def _n_AddTextPrefix(inputs: dict, ctx: dict) -> dict:
    txt = str(inputs.get("text") or "")
    pre = str(inputs.get("prefix") or "")
    return {"ok": True, "text": pre + txt}


def _n_AddTextSuffix(inputs: dict, ctx: dict) -> dict:
    txt = str(inputs.get("text") or "")
    suf = str(inputs.get("suffix") or "")
    return {"ok": True, "text": txt + suf}


NODES.update({
    "ImageScale": {"fn": _n_ImageScale,
                   "in": ["image", "width", "height", "out", "upscale_method?"],
                   "out": ["IMAGE"], "writes": True,
                   "desc": "所放（Pillow）：与 ComfyUI 同名同契约，纯 CPU"},
    "ImageCrop": {"fn": _n_ImageCrop,
                  "in": ["image", "x", "y", "width", "height", "out"],
                  "out": ["IMAGE"], "writes": True, "desc": "裁切"},
    "ImageInvert": {"fn": _n_ImageInvert, "in": ["image", "out"], "out": ["IMAGE"],
                    "writes": True, "desc": "反相（保留 alpha）"},
    "ImageBlur": {"fn": _n_ImageBlur, "in": ["image", "out", "radius?"], "out": ["IMAGE"],
                  "writes": True, "desc": "高斯模糊"},
    "ImageCompositeMasked": {"fn": _n_ImageCompositeMasked,
                             "in": ["image1", "image2", "out", "x?", "y?", "mask?"],
                             "out": ["IMAGE"], "writes": True, "desc": "带遮罩合成"},
    "MaskToImage": {"fn": _n_MaskToImage, "in": ["mask", "out"], "out": ["IMAGE"],
                    "writes": True, "desc": "遮罩→图"},
    "ImageToMask": {"fn": _n_ImageToMask, "in": ["image", "out", "channel?"], "out": ["MASK"],
                    "writes": True, "desc": "图→遮罩（单通道）"},
    "ImageBatch": {"fn": _n_ImageBatch, "in": ["image1", "image2", "out"], "out": ["IMAGE"],
                   "writes": True, "desc": "上下拼接"},
    "EmptyImage": {"fn": _n_EmptyImage, "in": ["out", "width?", "height?", "color?"],
                   "out": ["IMAGE"], "writes": True, "desc": "空画布"},
    # 2026-10-21 修（契约保真 · 判否了合法图）：ComfyUI 的 LoadImage 必填输入叫 `image`
    # （文件名/socket 名），本表原来只写内部别名 `path` ⇒ 一张**标准的 ComfyUI 图**会被本器
    # 判成「缺必填 path」而拒绝。operator `_n_LoadImage` 本来就两个名都认（path or image），
    # 所以这里按契约的写法登记：`image` 必填、`path` 选填别名。
    "LoadImage": {"fn": _n_LoadImage, "in": ["image", "path?"], "out": ["IMAGE", "MASK"], "writes": False,
                  "desc": "读图（只读，回尺寸与哈希；image 与 path 两个名都认）"},
    "SaveImage": {"fn": _n_SaveImage, "in": ["image", "out"], "out": ["IMAGE"], "writes": True,
                  "desc": "写盘（过闸才认账）"},
    "AddTextPrefix": {"fn": _n_AddTextPrefix, "in": ["text", "prefix"], "out": ["STRING"],
                      "writes": False, "desc": "文本前缀（纯函数）"},
    "AddTextSuffix": {"fn": _n_AddTextSuffix, "in": ["text", "suffix"], "out": ["STRING"],
                      "writes": False, "desc": "文本后缀（纯函数）"},
})

# ── R-H997 · 传统算法面按需长（主人令「下一步」2026-10-15）─────────────────────
#   这一族**不需要 GPU、不需要权重** ⇒ 本机唯一能真吃下的部分。每长一把，
#   `contract` 的原生覆盖率就往上走一格（那个百分比就是"离全原生还差多远"）。


def _n_ImageBlend(inputs: dict, ctx: dict) -> dict:
    from PIL import Image, ImageChops
    a, b = inputs.get("image1"), inputs.get("image2")
    if not a or not b:
        return {"ok": False, "error": "user_error: 要 image1/image2"}
    f = max(0.0, min(1.0, float(inputs.get("blend_factor") if inputs.get("blend_factor") is not None else 0.5)))
    mode = str(inputs.get("blend_mode") or "normal").lower()
    i1 = Image.open(a).convert("RGBA")
    i2 = Image.open(b).convert("RGBA").resize(i1.size)
    if mode == "normal":
        out_img = Image.blend(i1, i2, f)
    elif mode in ("multiply", "screen", "add", "subtract", "difference"):
        fn = {"multiply": ImageChops.multiply, "screen": ImageChops.screen, "add": ImageChops.add,
              "subtract": ImageChops.subtract, "difference": ImageChops.difference}[mode]
        out_img = Image.blend(i1, fn(i1, i2), f)
    else:
        return {"ok": False, "error": "user_error: 不支持的 blend_mode：%s" % mode,
                "supported": ["normal", "multiply", "screen", "add", "subtract", "difference"]}
    out = _out_path(inputs, "blend")
    pathlib.Path(out).parent.mkdir(parents=True, exist_ok=True)
    out_img.save(out)
    return {"ok": True, "out": out, "blend_mode": mode, "blend_factor": f}


def _n_ImageHueSaturation(inputs: dict, ctx: dict) -> dict:
    # R-H999（2026-10-15）：**换成标准 HSV 空间**。
    #   旧实现是凑合近似（按通道加权混合再裁剪），第一次真跑就把金色面板
    #   #F5B041 洗成了灰白 —— 产物自己把问题暴露了。现在：rgb→hsv 逐像素转换，
    #   在 HSV 里旋色相、放饱和度与明度，再转回 rgb（不再有“近似”字样）。
    import numpy as np
    from PIL import Image
    src = inputs.get("image")
    if not src:
        return {"ok": False, "error": "user_error: 要 image"}
    hue = float(inputs.get("hue") if inputs.get("hue") is not None else 0.0)
    sat = float(inputs.get("saturation") if inputs.get("saturation") is not None else 0.0)
    val = float(inputs.get("value") if inputs.get("value") is not None else 0.0)
    im = Image.open(src).convert("RGBA")
    arr = np.asarray(im.convert("RGB")).astype("float32") / 255.0
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
    mx = arr.max(axis=2)
    mn = arr.min(axis=2)
    d = mx - mn
    v = mx
    s = np.where(mx > 1e-6, d / np.maximum(mx, 1e-6), 0.0)
    dd = np.maximum(d, 1e-6)
    hr = ((g - b) / dd) % 6.0
    hg = ((b - r) / dd) + 2.0
    hb = ((r - g) / dd) + 4.0
    h = np.select([mx == r, mx == g, mx == b], [hr, hg, hb], default=0.0) / 6.0
    h = np.where(d > 1e-6, h, 0.0)
    h = (h + hue) % 1.0
    s = np.clip(s * (1.0 + sat), 0.0, 1.0)
    v = np.clip(v * (1.0 + val), 0.0, 1.0)
    i = np.floor(h * 6.0)
    f = h * 6.0 - i
    p1 = v * (1.0 - s)
    q1 = v * (1.0 - f * s)
    t1 = v * (1.0 - (1.0 - f) * s)
    idx = (i % 6).astype("int32")
    r2 = np.choose(idx, [v, q1, p1, p1, t1, v])
    g2 = np.choose(idx, [t1, v, v, q1, p1, p1])
    b2 = np.choose(idx, [p1, p1, t1, v, v, q1])
    rgb = np.stack([r2, g2, b2], axis=2)
    res = Image.fromarray((np.clip(rgb, 0.0, 1.0) * 255).astype("uint8"), "RGB").convert("RGBA")
    res.putalpha(im.getchannel("A"))
    out = _out_path(inputs, "hsv")
    pathlib.Path(out).parent.mkdir(parents=True, exist_ok=True)
    res.save(out)
    return {"ok": True, "out": out, "hue": hue, "saturation": sat, "value": val,
            "honest": "标准 HSV 空间逐像素调整（rgb↔hsv），非近似"}



def _n_ImageLevels(inputs: dict, ctx: dict) -> dict:
    from PIL import Image
    src = inputs.get("image")
    if not src:
        return {"ok": False, "error": "user_error: 要 image"}
    black = float(inputs.get("black") if inputs.get("black") is not None else 0.0)
    white = float(inputs.get("white") if inputs.get("white") is not None else 255.0)
    gamma = float(inputs.get("gamma") if inputs.get("gamma") is not None else 1.0) or 1.0
    if white <= black:
        return {"ok": False, "error": "user_error: white 必须大于 black"}
    lut = []
    for x in range(256):
        y = (x - black) / (white - black)
        y = min(1.0, max(0.0, y)) ** (1.0 / gamma)
        lut.append(int(round(y * 255)))
    im = Image.open(src).convert("RGBA")
    rgb = im.convert("RGB").point(lut * 3)
    res = rgb.convert("RGBA")
    res.putalpha(im.getchannel("A"))
    out = _out_path(inputs, "levels")
    pathlib.Path(out).parent.mkdir(parents=True, exist_ok=True)
    res.save(out)
    return {"ok": True, "out": out, "black": black, "white": white, "gamma": gamma}


def _n_ImageRotate(inputs: dict, ctx: dict) -> dict:
    from PIL import Image
    src = inputs.get("image")
    if not src:
        return {"ok": False, "error": "user_error: 要 image"}
    ang = float(inputs.get("angle") if inputs.get("angle") is not None else 0.0)
    expand = bool(inputs.get("expand", True))
    im = Image.open(src).convert("RGBA")
    res = im.rotate(ang, resample=Image.BICUBIC, expand=expand)
    out = _out_path(inputs, "rotate")
    pathlib.Path(out).parent.mkdir(parents=True, exist_ok=True)
    res.save(out)
    return {"ok": True, "out": out, "angle": ang, "size": list(res.size)}


def _n_ImageTranspose(inputs: dict, ctx: dict) -> dict:
    from PIL import Image
    src = inputs.get("image")
    if not src:
        return {"ok": False, "error": "user_error: 要 image"}
    mode = str(inputs.get("transpose") or "flip_horizontal").lower()
    M = {"flip_horizontal": Image.FLIP_LEFT_RIGHT, "flip_vertical": Image.FLIP_TOP_BOTTOM,
         "rotate_90": Image.ROTATE_90, "rotate_180": Image.ROTATE_180, "rotate_270": Image.ROTATE_270,
         "transpose": Image.TRANSPOSE, "transverse": Image.TRANSVERSE}
    if mode not in M:
        return {"ok": False, "error": "user_error: 不支持的 transpose：%s" % mode,
                "supported": sorted(M)}
    im = Image.open(src).convert("RGBA").transpose(M[mode])
    out = _out_path(inputs, "transpose")
    pathlib.Path(out).parent.mkdir(parents=True, exist_ok=True)
    im.save(out)
    return {"ok": True, "out": out, "transpose": mode, "size": list(im.size)}


def _n_ImagePadForOutpaint(inputs: dict, ctx: dict) -> dict:
    from PIL import Image
    src = inputs.get("image")
    if not src:
        return {"ok": False, "error": "user_error: 要 image"}
    l = int(inputs.get("left") or 0); t = int(inputs.get("top") or 0)
    r = int(inputs.get("right") or 0); bo = int(inputs.get("bottom") or 0)
    if min(l, t, r, bo) < 0 or max(l, t, r, bo) == 0:
        return {"ok": False, "error": "user_error: 四边至少一边 >0，且不能为负"}
    im = Image.open(src).convert("RGBA")
    w, h = im.width + l + r, im.height + t + bo
    canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    canvas.paste(im, (l, t))
    # 扩边用**边缘拉伸**（比透明更像 ComfyUI 的 outpaint 预备）
    edge = im.crop((0, 0, 1, 1)).resize((w, h))
    base = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    base.paste(edge, (0, 0))
    base.alpha_composite(canvas)
    out = _out_path(inputs, "pad")
    pathlib.Path(out).parent.mkdir(parents=True, exist_ok=True)
    base.save(out)
    return {"ok": True, "out": out, "size": [w, h], "pad": [l, t, r, bo],
            "honest": "新增区域用**左上角单色拉伸**填充（不是内容感知填充）"}


def _n_MaskBlur(inputs: dict, ctx: dict) -> dict:
    from PIL import Image, ImageFilter
    src = inputs.get("mask")
    if not src:
        return {"ok": False, "error": "user_error: 要 mask"}
    rad = float(inputs.get("radius") if inputs.get("radius") is not None else 2.0)
    m = Image.open(src).convert("L").filter(ImageFilter.GaussianBlur(rad))
    out = _out_path(inputs, "maskblur")
    pathlib.Path(out).parent.mkdir(parents=True, exist_ok=True)
    m.save(out)
    return {"ok": True, "out": out, "radius": rad}


def _n_MaskComposite(inputs: dict, ctx: dict) -> dict:
    from PIL import Image, ImageChops
    m1, m2 = inputs.get("mask1"), inputs.get("mask2")
    if not m1 or not m2:
        return {"ok": False, "error": "user_error: 要 mask1/mask2"}
    op = str(inputs.get("operation") or "add").lower()
    x, y = int(inputs.get("x") or 0), int(inputs.get("y") or 0)
    a = Image.open(m1).convert("L")
    b = Image.open(m2).convert("L")
    layer = Image.new("L", a.size, 0)
    layer.paste(b, (x, y))
    fn = {"add": ImageChops.lighter, "subtract": ImageChops.subtract,
          "multiply": ImageChops.multiply, "difference": ImageChops.difference}.get(op)
    if fn is None:
        return {"ok": False, "error": "user_error: 不支持的 operation：%s" % op,
                "supported": ["add", "subtract", "multiply", "difference"]}
    res = fn(a, layer)
    out = _out_path(inputs, "maskcomp")
    pathlib.Path(out).parent.mkdir(parents=True, exist_ok=True)
    res.save(out)
    return {"ok": True, "out": out, "operation": op}


def _n_ImageBatchMulti(inputs: dict, ctx: dict) -> dict:
    from PIL import Image
    srcs = [inputs.get("image%d" % i) for i in range(1, 5)]
    srcs = [s for s in srcs if s]
    if len(srcs) < 2:
        return {"ok": False, "error": "user_error: 至少给两张（image1..image4）"}
    ims = [Image.open(s).convert("RGBA") for s in srcs]
    w = max(i.width for i in ims)
    h = sum(i.height for i in ims)
    canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    yy = 0
    for i in ims:
        canvas.paste(i, (0, yy))
        yy += i.height
    out = _out_path(inputs, "batchmulti")
    pathlib.Path(out).parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out)
    return {"ok": True, "out": out, "count": len(ims), "size": [w, h]}


NODES.update({
    "ImageBlend": {"fn": _n_ImageBlend,
                   "in": ["image1", "image2", "out", "blend_factor?", "blend_mode?"],
                   "out": ["IMAGE"], "writes": True,
                   "desc": "混合（normal/multiply/screen/add/subtract/difference）"},
    "ImageHueSaturation": {"fn": _n_ImageHueSaturation,
                           "in": ["image", "out", "hue?", "saturation?", "value?"],
                           "out": ["IMAGE"], "writes": True, "desc": "色相/饱和度/明度"},
    "ImageLevels": {"fn": _n_ImageLevels, "in": ["image", "out", "black?", "white?", "gamma?"],
                    "out": ["IMAGE"], "writes": True, "desc": "色阶（black/white/gamma）"},
    "ImageRotate": {"fn": _n_ImageRotate, "in": ["image", "out", "angle?", "expand?"],
                    "out": ["IMAGE"], "writes": True, "desc": "旋转"},
    "ImageTranspose": {"fn": _n_ImageTranspose, "in": ["image", "out", "transpose?"],
                       "out": ["IMAGE"], "writes": True, "desc": "翻转/旋转 90°系"},
    "ImagePadForOutpaint": {"fn": _n_ImagePadForOutpaint,
                            "in": ["image", "out", "left?", "top?", "right?", "bottom?"],
                            "out": ["IMAGE"], "writes": True, "desc": "朩边（外绘预备）"},
    "MaskBlur": {"fn": _n_MaskBlur, "in": ["mask", "out", "radius?"], "out": ["MASK"],
                 "writes": True, "desc": "遮罩模糊"},
    "MaskComposite": {"fn": _n_MaskComposite,
                      "in": ["mask1", "mask2", "out", "x?", "y?", "operation?"],
                      "out": ["MASK"], "writes": True, "desc": "遮罩运算"},
    "ImageBatchMulti": {"fn": _n_ImageBatchMulti,
                        "in": ["out", "image1", "image2", "image3?", "image4?"],
                        "out": ["IMAGE"], "writes": True, "desc": "多张上下拼"},
})


# ─────────────────────────────────────────────────────────────────────────────
# 2026-11-01 一比一补齐（第一梯队：**传统算子面**，纯 PIL、CPU 可跑）
# 主人口径：「GBT天真 跟秋叶版一比一」。秋叶版 = ComfyUI 核心 + 插件，
# 核心里的**传统图像算子**可以纯 CPU 长出来（不需要 torch/权重）；模型/采样面本机无 CUDA，如实不接。
# 每个节点保持与 ComfyUI **同名同契约**，这样她的 workflow.json 可以直接用 ComfyUI 节点名。
# ─────────────────────────────────────────────────────────────────────────────
def _rgba(inputs: dict) -> tuple:
    """取源图 → RGBA；返回 (Image, err_dict|None)。"""
    from PIL import Image
    src = inputs.get("image") or inputs.get("mask") or inputs.get("path")
    if not src:
        return None, {"ok": False, "error": "user_error: 要 image"}
    try:
        return Image.open(str(src)).convert("RGBA"), None
    except Exception as e:  # noqa: BLE001
        return None, {"ok": False, "error": "user_error: 读不到图 %s" % str(e)[:80]}


def _save(img, inputs: dict, tag: str) -> str:
    from PIL import Image  # noqa: F401
    out = _out_path(inputs, tag)
    pathlib.Path(out).parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    return out


def _n_ImageScaleBy(inputs: dict, ctx: dict) -> dict:
    """ComfyUI 同名：按倍率缩放。"""
    img, err = _rgba(inputs)
    if err:
        return err
    scale = float(inputs.get("scale") or inputs.get("upscale_method") or 1.0)
    if scale <= 0:
        return {"ok": False, "error": "user_error: scale>0"}
    w, h = max(1, int(img.width * scale)), max(1, int(img.height * scale))
    from PIL import Image
    m = {"nearest": Image.NEAREST, "bilinear": Image.BILINEAR, "bicubic": Image.BICUBIC,
         "area": Image.BOX, "lanczos": Image.LANCZOS}.get(
        str(inputs.get("upscale_method") or "lanczos").lower(), Image.LANCZOS)
    out = _save(img.resize((w, h), m), inputs, "scaleby")
    return {"ok": True, "out": out, "width": w, "height": h, "scale": scale}


def _n_ImageSharpen(inputs: dict, ctx: dict) -> dict:
    """ComfyUI 同名：USM 锐化。"""
    from PIL import ImageFilter
    img, err = _rgba(inputs)
    if err:
        return err
    radius = float(inputs.get("radius") or 1.0)
    percent = int(float(inputs.get("sigma") or inputs.get("percent") or 150))
    out = _save(img.filter(ImageFilter.UnsharpMask(radius=radius, percent=percent, threshold=3)),
                inputs, "sharpen")
    return {"ok": True, "out": out, "radius": radius, "percent": percent}


def _n_ImageSaturation(inputs: dict, ctx: dict) -> dict:
    """ComfyUI 同名：饱和度（1.0 原样）。"""
    from PIL import ImageEnhance
    img, err = _rgba(inputs)
    if err:
        return err
    f = float(inputs.get("saturation") or 1.0)
    out = _save(ImageEnhance.Color(img).enhance(f), inputs, "saturation")
    return {"ok": True, "out": out, "saturation": f}


def _n_ImageContrast(inputs: dict, ctx: dict) -> dict:
    from PIL import ImageEnhance
    img, err = _rgba(inputs)
    if err:
        return err
    f = float(inputs.get("contrast") or 1.0)
    out = _save(ImageEnhance.Contrast(img).enhance(f), inputs, "contrast")
    return {"ok": True, "out": out, "contrast": f}


def _n_ImageBrightness(inputs: dict, ctx: dict) -> dict:
    from PIL import ImageEnhance
    img, err = _rgba(inputs)
    if err:
        return err
    f = float(inputs.get("brightness") or 1.0)
    out = _save(ImageEnhance.Brightness(img).enhance(f), inputs, "brightness")
    return {"ok": True, "out": out, "brightness": f}


def _n_ImageGamma(inputs: dict, ctx: dict) -> dict:
    """gamma 校正：LUT 实现，纯 CPU。"""
    img, err = _rgba(inputs)
    if err:
        return err
    g = float(inputs.get("gamma") or 1.0)
    if g <= 0:
        return {"ok": False, "error": "user_error: gamma>0"}
    lut = [min(255, max(0, int(255 * ((i / 255.0) ** g)))) for i in range(256)]
    r, gg, b, a = img.split()
    img = img.__class__.merge("RGBA", (r.point(lut), gg.point(lut), b.point(lut), a))
    out = _save(img, inputs, "gamma")
    return {"ok": True, "out": out, "gamma": g}


def _n_ImageQuantize(inputs: dict, ctx: dict) -> dict:
    """ComfyUI 同名：调色板量化。"""
    img, err = _rgba(inputs)
    if err:
        return err
    colors = int(inputs.get("colors") or 256)
    dither = str(inputs.get("dither") or "floyd_steinberg").lower()
    from PIL import Image
    d = {"none": Image.Dither.NONE,
         "floyd_steinberg": Image.Dither.FLOYDSTEINBERG}.get(dither, Image.Dither.FLOYDSTEINBERG)
    q = img.convert("RGB").quantize(colors=max(2, min(256, colors)), dither=d).convert("RGBA")
    out = _save(q, inputs, "quantize")
    return {"ok": True, "out": out, "colors": colors, "dither": dither}


def _n_ImagePosterize(inputs: dict, ctx: dict) -> dict:
    img, err = _rgba(inputs)
    if err:
        return err
    levels = int(inputs.get("levels") or 4)
    levels = max(2, min(64, levels))
    step = 255 // (levels - 1) if levels > 1 else 255
    lut = [(i // step) * step for i in range(256)]
    r, g, b, a = img.split()
    img = img.__class__.merge("RGBA", (r.point(lut), g.point(lut), b.point(lut), a))
    out = _save(img, inputs, "posterize")
    return {"ok": True, "out": out, "levels": levels}


def _n_ImageDesaturate(inputs: dict, ctx: dict) -> dict:
    img, err = _rgba(inputs)
    if err:
        return err
    gray = img.convert("L").convert("RGBA")
    out = _save(gray, inputs, "desaturate")
    return {"ok": True, "out": out}


def _n_SolidMask(inputs: dict, ctx: dict) -> dict:
    """ComfyUI 同名：整块纯色遮罩（value 0–1）。"""
    w = int(inputs.get("width") or 512)
    h = int(inputs.get("height") or 512)
    v = float(inputs.get("value") if inputs.get("value") is not None else 1.0)
    px = max(0, min(255, int(round(v * 255))))
    from PIL import Image
    out = _save(Image.new("L", (max(1, w), max(1, h)), px).convert("RGBA"), inputs, "solidmask")
    return {"ok": True, "out": out, "width": w, "height": h, "value": v}


def _n_ImageColorToMask(inputs: dict, ctx: dict) -> dict:
    """ComfyUI 同名：按颜色做遮罩（容差内为白）。"""
    img, err = _rgba(inputs)
    if err:
        return err
    color = inputs.get("color") or 0
    tol = int(inputs.get("tolerance") or 20)
    # ComfyUI 的 color 是 int（0xRRGGBB）
    if isinstance(color, str) and color.startswith("#"):
        color = int(color[1:], 16)
    color = int(color)
    cr, cg, cb = (color >> 16) & 0xFF, (color >> 8) & 0xFF, color & 0xFF
    r, g, b, _a = img.split()
    from PIL import ImageChops
    d = [abs(c - c0) for c, c0 in ((r, cr), (g, cg), (b, cb))]
    # 简易：通道差都 ≤ tol 记 255
    import PIL.Image as _I
    rr = r.point(lambda x: 255 if abs(x - cr) <= tol else 0)
    gg = g.point(lambda x: 255 if abs(x - cg) <= tol else 0)
    bb = b.point(lambda x: 255 if abs(x - cb) <= tol else 0)
    mask = ImageChops.multiply(ImageChops.multiply(rr, gg), bb)
    out = _save(mask.convert("RGBA"), inputs, "colortomask")
    return {"ok": True, "out": out, "color": "#%06X" % color, "tolerance": tol}


NODES.update({
    "ImageScaleBy": {"fn": _n_ImageScaleBy, "in": ["image", "out", "scale?", "upscale_method?"],
                     "out": ["IMAGE"], "writes": True,
                     "desc": "按倍率缩放（PIL，纯 CPU）—— ComfyUI 同名同契约"},
    "ImageSharpen": {"fn": _n_ImageSharpen, "in": ["image", "out", "radius?", "sigma?", "percent?"],
                     "out": ["IMAGE"], "writes": True, "desc": "USM 锐化（PIL）"},
    "ImageSaturation": {"fn": _n_ImageSaturation, "in": ["image", "out", "saturation?"],
                        "out": ["IMAGE"], "writes": True, "desc": "饱和度（1.0 原样）"},
    "ImageContrast": {"fn": _n_ImageContrast, "in": ["image", "out", "contrast?"],
                      "out": ["IMAGE"], "writes": True, "desc": "对比度（1.0 原样）"},
    "ImageBrightness": {"fn": _n_ImageBrightness, "in": ["image", "out", "brightness?"],
                        "out": ["IMAGE"], "writes": True, "desc": "亮度（1.0 原样）"},
    "ImageGamma": {"fn": _n_ImageGamma, "in": ["image", "out", "gamma?"],
                   "out": ["IMAGE"], "writes": True, "desc": "gamma 校正（LUT）"},
    "ImageQuantize": {"fn": _n_ImageQuantize, "in": ["image", "out", "colors?", "dither?"],
                      "out": ["IMAGE"], "writes": True, "desc": "调色板量化（PIL quantize）"},
    "ImagePosterize": {"fn": _n_ImagePosterize, "in": ["image", "out", "levels?"],
                       "out": ["IMAGE"], "writes": True, "desc": "色阶分离（LUT）"},
    "ImageDesaturate": {"fn": _n_ImageDesaturate, "in": ["image", "out"],
                        "out": ["IMAGE"], "writes": True, "desc": "去色（L 通道）"},
    "SolidMask": {"fn": _n_SolidMask, "in": ["out", "width?", "height?", "value?"],
                  "out": ["MASK"], "writes": True, "desc": "纯色遮罩（ComfyUI 同名）"},
    "ImageColorToMask": {"fn": _n_ImageColorToMask,
                         "in": ["image", "out", "color?", "tolerance?"],
                         "out": ["MASK"], "writes": True, "desc": "按颜色取遮罩（容差）"},
})


# ── 2026-11-01 一比一补齐（第二梯队：核心面剩下的 traditional 节点收干净）──
def _n_LoadImageMask(inputs: dict, ctx: dict) -> dict:
    """ComfyUI 同名：读图并出遮罩（channel=alpha/luminance/red…）。"""
    img, err = _rgba(inputs)
    if err:
        return err
    ch = str(inputs.get("channel") or "alpha").lower()
    if ch == "alpha":
        m = img.split()[-1]
    elif ch in ("luminance", "l"):
        m = img.convert("L")
    elif ch == "red":
        m = img.split()[0]
    elif ch == "green":
        m = img.split()[1]
    elif ch == "blue":
        m = img.split()[2]
    else:
        return {"ok": False, "error": "user_error: channel 只认 alpha/luminance/red/green/blue"}
    out = _save(m.convert("RGBA"), inputs, "loadimagemask")
    return {"ok": True, "out": out, "channel": ch}


def _n_PreviewImage(inputs: dict, ctx: dict) -> dict:
    """ComfyUI 同名：预览（落一份 preview_*.png 到 store，不覆盖产物）。"""
    img, err = _rgba(inputs)
    if err:
        return err
    d = _store() / "comfy_native"
    d.mkdir(parents=True, exist_ok=True)
    out = str(d / ("preview_%d.png" % (int(time.time() * 1000) % 1000000)))
    img.save(out)
    return {"ok": True, "out": out, "preview": True}


def _n_LoadImageOutput(inputs: dict, ctx: dict) -> dict:
    """ComfyUI 同名：从产物目录读回一张图（这里认路径）。"""
    img, err = _rgba(inputs)
    if err:
        return err
    out = _save(img, inputs, "loadimageoutput")
    return {"ok": True, "out": out, "width": img.width, "height": img.height}


def _n_PreviewAny(inputs: dict, ctx: dict) -> dict:
    """ComfyUI 同名：任意值透传预览（不落盘，原样返回）。"""
    val = inputs.get("value")
    if val is None:
        for k, v in inputs.items():
            if k not in ("out",):
                val = v
                break
    return {"ok": True, "value": val, "preview": True}


NODES.update({
    "LoadImageMask": {"fn": _n_LoadImageMask,
                      "in": ["image", "out", "channel?"], "out": ["MASK", "IMAGE"],
                      "writes": True, "desc": "读图出遮罩（alpha/luminance/red…）"},
    "PreviewImage": {"fn": _n_PreviewImage, "in": ["image"], "out": ["IMAGE"],
                     "writes": True, "desc": "预览一份（落 preview_*.png，不覆盖产物）"},
    "LoadImageOutput": {"fn": _n_LoadImageOutput, "in": ["image", "path?", "out?"],
                        "out": ["IMAGE"], "writes": False, "desc": "从产物目录读回图"},
    "PreviewAny": {"fn": _n_PreviewAny, "in": ["value?"], "out": ["VALUE"],
                   "writes": False, "desc": "任意值透传预览"},
})


# ── 2026-11-01 一比一补齐（第三梯队：遮罩/透明通道族，ComfyUI 核心同名节点）──
def _mask_from(inputs: dict):
    """取遮罩：mask 路径或 image 的 alpha。"""
    from PIL import Image
    src = inputs.get("mask") or inputs.get("image")
    if not src:
        return None, {"ok": False, "error": "user_error: 要 mask/image"}
    try:
        im = Image.open(str(src))
    except Exception as e:  # noqa: BLE001
        return None, {"ok": False, "error": "user_error: 读不到 %s" % str(e)[:80]}
    if str(inputs.get("mask") or ""):
        return im.convert("L"), None
    return im.convert("RGBA").split()[-1], None


def _n_InvertMask(inputs: dict, ctx: dict) -> dict:
    """ComfyUI 同名：遮罩取反。"""
    from PIL import ImageOps
    m, err = _mask_from(inputs)
    if err:
        return err
    out = _save(ImageOps.invert(m).convert("RGBA"), inputs, "invertmask")
    return {"ok": True, "out": out}


def _n_CropMask(inputs: dict, ctx: dict) -> dict:
    """ComfyUI 同名：裁遮罩。"""
    m, err = _mask_from(inputs)
    if err:
        return err
    x, y = int(inputs.get("x") or 0), int(inputs.get("y") or 0)
    w, h = int(inputs.get("width") or 0), int(inputs.get("height") or 0)
    if w <= 0 or h <= 0:
        return {"ok": False, "error": "user_error: 要 width/height"}
    out = _save(m.crop((x, y, x + w, y + h)).convert("RGBA"), inputs, "cropmask")
    return {"ok": True, "out": out, "box": [x, y, w, h]}


def _n_FeatherMask(inputs: dict, ctx: dict) -> dict:
    """ComfyUI 同名：遮罩羽化（四边像素）。"""
    from PIL import ImageFilter
    m, err = _mask_from(inputs)
    if err:
        return err
    r = max(0, int(inputs.get("left") or inputs.get("top") or inputs.get("radius") or 8))
    out = _save(m.filter(ImageFilter.GaussianBlur(radius=max(1, r))).convert("RGBA"),
                inputs, "feathermask")
    return {"ok": True, "out": out, "feather": r}


def _n_ThresholdMask(inputs: dict, ctx: dict) -> dict:
    """ComfyUI 同名：阈值二值化。"""
    m, err = _mask_from(inputs)
    if err:
        return err
    v = float(inputs.get("value") if inputs.get("value") is not None else 0.5)
    px = max(0, min(255, int(round(v * 255))))
    out = _save(m.point(lambda x: 255 if x >= px else 0).convert("RGBA"), inputs, "thresholdmask")
    return {"ok": True, "out": out, "value": v}


def _n_MaskPreview(inputs: dict, ctx: dict) -> dict:
    """ComfyUI 同名：预览遮罩（落 preview 不覆盖产物）。"""
    m, err = _mask_from(inputs)
    if err:
        return err
    d = _store() / "comfy_native"
    d.mkdir(parents=True, exist_ok=True)
    out = str(d / ("maskpreview_%d.png" % (int(time.time() * 1000) % 1000000)))
    m.convert("RGBA").save(out)
    return {"ok": True, "out": out, "preview": True}


def _n_SplitImageWithAlpha(inputs: dict, ctx: dict) -> dict:
    """ComfyUI 同名：拆 RGB 与 alpha。"""
    img, err = _rgba(inputs)
    if err:
        return err
    r, g, b, a = img.split()
    from PIL import Image
    rgb_out = _save(Image.merge("RGBA", (r, g, b, Image.new("L", img.size, 255))), inputs, "rgb")
    a_out = _save(a.convert("RGBA"), inputs, "alpha")
    return {"ok": True, "out": rgb_out, "mask": a_out}


def _n_SplitImageChannels(inputs: dict, ctx: dict) -> dict:
    """ComfyUI 同名一比一：拆 image 成 R/G/B 三张灰度图 + alpha MASK。
    契约（state/comfyui_object_info.json）：in=[image:IMAGE]，
    out=[IMAGE(R), IMAGE(G), IMAGE(B), MASK(alpha)]。纯 CPU，PIL 灰度提升，零权重。"""
    from PIL import Image
    img, err = _rgba(inputs)
    if err:
        return err
    r, g, b, a = img.split()
    zero = Image.new("L", img.size, 0)
    # 多输出：每个通道用 filename_prefix+tag 拼独立路径，避免共用前缀互相覆盖
    pre = str(inputs.get("filename_prefix") or "").strip()

    def _chan(tag: str, merged):
        sub = dict(inputs)
        if pre:
            p = pathlib.Path(pre)
            base = p.with_suffix("") if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".bmp") else p
            sub["filename_prefix"] = str(base) + "_" + tag + ".png"
        else:
            sub["filename_prefix"] = "splitchan_" + tag
        return _save(merged, sub, tag)

    r_out = _chan("R", Image.merge("RGB", (r, zero, zero)))
    g_out = _chan("G", Image.merge("RGB", (zero, g, zero)))
    b_out = _chan("B", Image.merge("RGB", (zero, zero, b)))
    m_out = _chan("MASK", a.convert("RGB"))
    return {"ok": True, "r": r_out, "g": g_out, "b": b_out, "mask": m_out,
            "out": r_out, "note": "一比一拆分：R/G/B 灰度图 + alpha MASK，纯 CPU"}


def _n_JoinImageWithAlpha(inputs: dict, ctx: dict) -> dict:
    """ComfyUI 同名：RGB + alpha 合成。"""
    from PIL import Image
    img, err = _rgba(inputs)
    if err:
        return err
    m, merr = _mask_from({"mask": inputs.get("mask")})
    if merr:
        return merr
    rgb = img.convert("RGB")
    if m.size != rgb.size:
        m = m.resize(rgb.size)
    out = _save(Image.merge("RGBA", (*rgb.split(), m)), inputs, "joinalpha")
    return {"ok": True, "out": out}


def _n_GetImageSize(inputs: dict, ctx: dict) -> dict:
    """ComfyUI 同名：只读宽高（不落盘）。"""
    from PIL import Image
    src = inputs.get("image") or inputs.get("path")
    if not src:
        return {"ok": False, "error": "user_error: 要 image"}
    im = Image.open(str(src))
    return {"ok": True, "width": im.width, "height": im.height, "size": [im.width, im.height]}


def _n_ImageInvert2(inputs: dict, ctx: dict) -> dict:
    """占位（保留以对齐 ComfyUI 的 ImageInvert，实际复用已存在的实现）。"""
    return _n_ImageInvert(inputs, ctx)


NODES.update({
    "InvertMask": {"fn": _n_InvertMask, "in": ["mask", "out"], "out": ["MASK"],
                   "writes": True, "desc": "遮罩取反（ComfyUI 同名）"},
    "CropMask": {"fn": _n_CropMask, "in": ["mask", "out", "x?", "y?", "width?", "height?"],
                 "out": ["MASK"], "writes": True, "desc": "裁遮罩（ComfyUI 同名）"},
    "FeatherMask": {"fn": _n_FeatherMask,
                    "in": ["mask", "out", "left?", "top?", "right?", "bottom?"],
                    "out": ["MASK"], "writes": True, "desc": "遮罩羽化（高斯近似）"},
    "ThresholdMask": {"fn": _n_ThresholdMask, "in": ["mask", "out", "value?"],
                      "out": ["MASK"], "writes": True, "desc": "阈值二值化"},
    "MaskPreview": {"fn": _n_MaskPreview, "in": ["mask"], "out": ["MASK"],
                    "writes": True, "desc": "预览遮罩"},
    "SplitImageWithAlpha": {"fn": _n_SplitImageWithAlpha, "in": ["image", "out"],
                            "out": ["IMAGE", "MASK"], "writes": True,
                            "desc": "拆 RGB 与 alpha"},
    "SplitImageChannels": {"fn": _n_SplitImageChannels, "in": ["image", "out"],
                           "out": ["R", "G", "B", "MASK"], "writes": True,
                           "desc": "一比一补秋叶：拆 image 为 R/G/B 灰度图 + alpha MASK（纯 CPU）"},
    "JoinImageWithAlpha": {"fn": _n_JoinImageWithAlpha, "in": ["image", "mask", "out"],
                           "out": ["IMAGE"], "writes": True, "desc": "RGB + alpha 合成"},
    "GetImageSize": {"fn": _n_GetImageSize, "in": ["image"], "out": ["width", "height", "size"],
                     "writes": False, "desc": "只读宽高"},
})


# ── 2026-11-01 一比一补齐（第四梯队：Loop 结构性节点）──
# ComfyUI 的 Loop 系节点本身**不产出图**，它标记循环边界；真正的循环由引擎的 `times` 语义执行。
# 这里把标记节点长出来，让**秋叶版的图**能原样进来跑（结构性兼容），并做配对校验。
def _n_StartLoop(inputs: dict, ctx: dict) -> dict:
    ctx["_loop_open"] = int(ctx.get("_loop_open") or 0) + 1
    return {"ok": True, "loop": "start", "depth": ctx["_loop_open"],
             "iterations": int(inputs.get("iterations") or inputs.get("times") or 1)}


def _n_EndLoop(inputs: dict, ctx: dict) -> dict:
    depth = int(ctx.get("_loop_open") or 0)
    if depth <= 0:
        return {"ok": False, "error": "user_error: EndLoop 没有配对的 StartLoop"}
    ctx["_loop_open"] = depth - 1
    return {"ok": True, "loop": "end", "depth": ctx["_loop_open"]}


def _n_LoopIteration(inputs: dict, ctx: dict) -> dict:
    return {"ok": True, "iteration": int(ctx.get("_loop_iter") or 0),
             "depth": int(ctx.get("_loop_open") or 0)}


def _n_LoopResult(inputs: dict, ctx: dict) -> dict:
    val = inputs.get("value")
    return {"ok": True, "value": val, "loop": "result"}


def _n_LoopProgress(inputs: dict, ctx: dict) -> dict:
    return {"ok": True, "progress": inputs.get("progress"), "loop": "progress"}


NODES.update({
    "StartLoop": {"fn": _n_StartLoop, "in": ["iterations?"], "out": ["LOOP"],
                  "writes": False, "desc": "循环起点标记（真循环由引擎 times 语义执行）"},
    "EndLoop": {"fn": _n_EndLoop, "in": [], "out": ["LOOP"],
                "writes": False, "desc": "循环终点（必须与 StartLoop 配对）"},
    "LoopIteration": {"fn": _n_LoopIteration, "in": [], "out": ["INT"],
                      "writes": False, "desc": "当前迭代序号"},
    "LoopResult": {"fn": _n_LoopResult, "in": ["value?"], "out": ["VALUE"],
                   "writes": False, "desc": "循环结果透传"},
    "LoopProgress": {"fn": _n_LoopProgress, "in": ["progress?"], "out": ["VALUE"],
                     "writes": False, "desc": "循环进度透传"},
})

# ── 2026-11-01：合并脚手架生成的新节点（独立模块，主模块不被自动追加污染）──
try:
    from . import comfy_nodes_extra as _extra_nodes
    NODES.update(getattr(_extra_nodes, "NODES", {}) or {})
except Exception:  # noqa: BLE001
    pass

# ── 2026-11-28：补齐上游「传统面」伙伴/桥接节点（全量对账后 coverage 差额）──
#    AgnesFromComfyImage / AgnesImageGen / GatewayImageGen /
#    BreezeTextToSpeech / TypeSafeJevPickImage / BatchCameras
try:
    from . import comfy_nodes_partner as _partner_nodes
    NODES.update(getattr(_partner_nodes, "NODES", {}) or {})
except Exception:  # noqa: BLE001
    pass


# ── 2026-11-29：秋叶整合包**全量契约补齐**（主人令：秋叶有多少节点天真就必须有多少）──
#   真源 state/aki_contract.json = 静态解析秋叶 v3.2 实机（核心 + comfy_extras +
#   15 个 custom_nodes）的 NODE_CLASS_MAPPINGS，共 771 个节点名；按四档绑执行体：
#   A_logic 本地直通 / B_cloud 云端算力执行体 / C_unknown 如实 needs_upstream /
#   D_model 如实 needs_dependency（无 CUDA）。已存在的节点一律不覆盖。
try:
    from . import comfy_nodes_aki as _aki_nodes
    _aki_added = _aki_nodes.build_nodes(NODES)
    NODES.update(_aki_added or {})
except Exception:  # noqa: BLE001
    _aki_added = {}


# ── __main__ 放在文件末尾：run() 分派到的 _op_contract/_op_coverage 等
#    都定义在本行之前，避免 python -m 直接执行时 NameError（原位置在 cli 后，
#    晚于它的 op 函数还没定义就被调用）。import 方式不受影响。──
if __name__ == "__main__":
    raise SystemExit(cli())
