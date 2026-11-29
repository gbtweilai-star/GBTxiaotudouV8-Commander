# -*- coding: utf-8 -*-
"""天真 → 秋叶 8189 远程执行体（补上「看见但驱动不了」这个缺口）。

分工：秋叶只当**本地执行体**（它自带 1468 节点与 CUDA 库，--cpu 也能跑纯 CPU 节点）；
     天真是定义方与调度方，图由天真下发、产物由天真过闸落盘。
提交走 ComfyUI 标准：POST /prompt → prompt_id → 轮询 /history/{id} → 取输出文件名 → 拷回本地。
"""
from __future__ import annotations

import json
import pathlib
import shutil
import time
import urllib.error
import urllib.request


def _post_json(url: str, body: dict, timeout: int = 60) -> dict:
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST",
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read().decode("utf-8", "replace")
    return json.loads(raw or "{}")


def _get_json(url: str, timeout: int = 30) -> dict:
    req = urllib.request.Request(url, method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read().decode("utf-8", "replace")
    return json.loads(raw or "{}")


def _get_bytes(url: str, timeout: int = 120) -> bytes:
    req = urllib.request.Request(url, method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def remote_run(prompt: dict, out: str = "", base: str = "http://127.0.0.1:8189",
               poll_s: float = 300.0, copy_to: str = "") -> dict:
    """把一份 ComfyUI prompt（{id: {class_type, inputs}}）提交到秋叶执行，产物拷回本地。

    返回 {ok, prompt_id, outputs, saved[], engine='aki', base}。
    """
    base = base.rstrip("/")
    try:
        sub = _post_json(base + "/prompt", {"prompt": prompt, "client_id": "gbt-tianzhen"})
    except Exception as e:                                  # noqa: BLE001
        return {"ok": False, "status": "submit_failed", "base": base,
                "detail": "%s: %s" % (type(e).__name__, str(e)[:200])}
    pid = str(sub.get("prompt_id") or "")
    if not pid:
        return {"ok": False, "status": "no_prompt_id", "base": base,
                "detail": json.dumps(sub, ensure_ascii=False)[:300],
                "node_errors": sub.get("node_errors")}

    t0 = time.time()
    hist = {}
    while time.time() - t0 < poll_s:
        time.sleep(1.0)
        try:
            h = _get_json(base + "/history/" + pid)
        except Exception:                                   # noqa: BLE001
            continue
        if pid in h:
            hist = h[pid]
            break
    if not hist:
        return {"ok": False, "status": "poll_timeout", "prompt_id": pid, "base": base,
                "waited_s": round(time.time() - t0, 1)}

    st = (hist.get("status") or {})
    outputs = hist.get("outputs") or {}
    saved, failed = [], []
    dest_dir = pathlib.Path(copy_to) if copy_to else None
    if dest_dir:
        dest_dir.mkdir(parents=True, exist_ok=True)
    for node_id, blob in outputs.items():
        for key in ("images", "gifs", "videos", "audio", "files"):
            for item in (blob.get(key) or []):
                fn = item.get("filename") or ""
                sub_dir = item.get("subfolder") or ""
                typ = item.get("type") or "output"
                if not fn:
                    continue
                q = "/view?filename=%s&subfolder=%s&type=%s" % (
                    urllib.parse.quote(fn), urllib.parse.quote(sub_dir), typ)
                try:
                    raw = _get_bytes(base + q)
                except Exception as e:                      # noqa: BLE001
                    failed.append({"file": fn, "why": str(e)[:120]})
                    continue
                target = (dest_dir / fn) if dest_dir else None
                if target is not None:
                    target.write_bytes(raw)
                    saved.append({"file": fn, "path": str(target), "bytes": len(raw)})
                else:
                    saved.append({"file": fn, "bytes": len(raw)})
    ok = bool(saved) and not st.get("status_str") == "error"
    return {"ok": ok, "status": st.get("status_str") or ("done" if saved else "no_output"),
            "prompt_id": pid, "engine": "aki", "base": base,
            "elapsed_s": round(time.time() - t0, 1),
            "outputs_nodes": list(outputs),
            "saved": saved, "failed": failed,
            "note": "秋叶当本地执行体：图天真下发、产物天真拷回过闸"}


# ── 天真 workflow → ComfyUI prompt 转换器 ───────────────────────────────────
_CONTRACT_CACHE: dict = {}


def _contract() -> dict:
    if _CONTRACT_CACHE:
        return _CONTRACT_CACHE
    p = pathlib.Path(__file__).resolve().parent.parent / "state" / "comfyui_object_info.json"
    if p.is_file():
        try:
            _CONTRACT_CACHE.update(json.loads(p.read_text(encoding="utf-8")))
        except Exception:                                   # noqa: BLE001
            pass
    return _CONTRACT_CACHE


def _slot_of(node_cls: str, field: str, fallback: int = 0) -> int:
    """算「源节点第几个输出」：查契约里该节点的 output 列表；查不到按 0。"""
    info = _contract().get(node_cls) or {}
    outs = [str(x).upper() for x in (info.get("output") or [])]
    f = str(field or "").upper()
    if f in outs:
        return outs.index(f)
    # 天真自己的输出名多为 out/result/IMAGE，统一按 0 槽
    return fallback


def to_comfy_prompt(workflow: dict) -> dict:
    """把天真 workflow 翻成秋叶能吃的 ComfyUI prompt。

    天真格式：{"nodes":[{"id","node","inputs":{…}}], "edges":[{"from","to","field":"out->image"}]}
    ComfyUI：  {"<id>": {"class_type": 节点名, "inputs": {名: 值 | [源id, 槽号]}}}

    规则（写死，不猜）：
      ① 每条 edge 的 field 形如 "src_field->dst_field"，dst_field 就是目标节点 inputs 里的键名；
      ② 值改成 [源节点id, 槽号]，槽号由 _slot_of 按契约 output 列表算；
      ③ 节点自己的 inputs 原样保留（字符串/数字/布尔），不覆盖被连线驱动的键。
    """
    nodes = workflow.get("nodes") or []
    edges = workflow.get("edges") or []
    if not nodes:
        return {}
    prompt: dict = {}
    cls_of: dict = {}
    for n in nodes:
        nid = str(n.get("id") or "")
        cls = str(n.get("node") or "")
        if not nid or not cls:
            continue
        cls_of[nid] = cls
        prompt[nid] = {"class_type": cls, "inputs": dict(n.get("inputs") or {})}
    for e in edges:
        frm, to = str(e.get("from") or ""), str(e.get("to") or "")
        field = str(e.get("field") or "")
        src_field, _, dst_field = field.partition("->")
        dst = dst_field or src_field
        if frm in prompt and to in prompt:
            prompt[to]["inputs"][dst] = [frm, _slot_of(cls_of.get(frm, ""), src_field)]
    return prompt


# ── 最小自证图：EmptyImage → ImageInvert → SaveImage（不碰权重，纯 CPU）──
DEMO_PROMPT = {
    "1": {"class_type": "EmptyImage",
          "inputs": {"width": 64, "height": 64, "batch_size": 1, "color": 0}},
    "2": {"class_type": "ImageInvert", "inputs": {"image": ["1", 0]}},
    "3": {"class_type": "SaveImage",
          "inputs": {"images": ["2", 0], "filename_prefix": "gbt_bridge"}},
}
