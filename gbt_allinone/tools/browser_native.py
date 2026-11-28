# -*- coding: utf-8 -*-
"""browser_native —— **Nanobrowser 原生能力位**

## 这是什么
把 Nanobrowser（Apache-2.0 开源浏览器代理）的控制层，收成 GBT 自己的**原生能力位**：
不再靠"开个网站手点"，而是走万能插唯一门 `op=capability kind=browser_native` 直接调用。

链路上它接管的是**已运行的本机 Nanobrowser 网页控制台**（默认 127.0.0.1:8788）：
  · 控制层是 Nanobrowser 原版 browser-control（snapshot / find / click / type / navigate），
    宿主已由 chrome.debugger 换成 Node + puppeteer-core 直连 CDP —— 能力等价、不依赖浏览器扩展；
  · 浏览器侧是真实 Chrome（CDP 端口默认 9223）。

## op（读面免门 · 动作面看下面的 scope）
  只读：status / tabs / snapshot / find / read / screenshot / rawshot
  动作：open / select / click / type / press / navigate / scroll / hover / drag / eval
  其他：doctor（自检控制台与 Chrome 是否都在）

## 铁律
  · 不编：控制台不在线就如实回 needs_dependency + 怎么起，不假装跑过；
  · 动作面回执带真实结果（title/url/ref 列表），不只看 ok；
  · eval / drag 是"我们的手"，仅在明确要求时用，回执标注 used_eval / used_drag。
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request

DEFAULT_BASE = "http://127.0.0.1:8788/api"
TIMEOUT = 60

# 只读 op（不需要额外作用域）
READ_OPS = {"status", "tabs", "snapshot", "find", "read", "screenshot", "rawshot", "doctor"}
# 动作 op（改浏览器状态）
ACT_OPS = {"open", "select", "click", "type", "press", "navigate", "scroll", "hover", "drag", "eval"}

# 走 /api/call 的浏览器工具
TOOL_OPS = {"snapshot", "find", "read", "click", "type", "press", "navigate", "scroll", "hover"}


def _post(base: str, path: str, body: dict, timeout: int = TIMEOUT) -> dict:
    data = json.dumps(body or {}).encode("utf-8")
    req = urllib.request.Request(
        f"{base.rstrip('/')}/{path.lstrip('/')}",
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read().decode("utf-8", "replace")
        return json.loads(raw) if raw.strip().startswith("{") else {"ok": True, "raw": raw}
    except urllib.error.HTTPError as e:
        try:
            body_txt = e.read().decode("utf-8", "replace")
        except Exception:
            body_txt = ""
        return {"ok": False, "status": "http_error", "code": e.code, "detail": body_txt[:500]}
    except Exception as e:
        return {"ok": False, "status": "unreachable", "detail": f"{type(e).__name__}: {e}"}


def _console_gap(base: str, detail: str) -> dict:
    return {
        "ok": False,
        "status": "needs_dependency",
        "missing": "nanobrowser_console",
        "detail": detail,
        "how_to_start": (
            "启动 Nanobrowser 网页控制台：\n"
            '  node "C:\\Users\\ADMIN\\Desktop\\GBTxiaotudouV8-Commander\\external\\nanobrowser-src\\server.mjs"\n'
            "（它需要 Chrome 开着 remote-debugging，默认 9223）"
        ),
        "base": base,
    }


def _op_status(base: str) -> dict:
    r = _post(base, "status", {})
    if r.get("ok"):
        return {"ok": True, "op": "status", "console": "online", "base": base,
                "chrome": r.get("version"), "tabs": r.get("tabs")}
    return _console_gap(base, str(r.get("detail") or r))


def _op_doctor(base: str) -> dict:
    st = _op_status(base)
    if not st.get("ok"):
        return st
    tools = _post(base, "tools", {})
    names = [t.get("name") for t in (tools.get("tools") or [])] if tools.get("ok") else []
    return {
        "ok": True, "op": "doctor",
        "console": "online", "base": base, "chrome": st.get("chrome"),
        "tab_count": len(st.get("tabs") or []),
        "tools": names,
        "capabilities": {
            "observe": [t for t in names if t in ("snapshot", "find", "read", "screenshot")],
            "act": [t for t in names if t in ("click", "type", "press", "navigate", "scroll", "hover")],
            "canvas_drag": "via op=drag（控制层无 drag 工具，用原生 puppeteer 补）",
            "page_script": "via op=eval",
        },
    }


def run(payload: dict | None = None) -> dict:
    p = dict(payload or {})
    op = str(p.pop("op", "status")).strip().lower()
    base = str(p.pop("base", DEFAULT_BASE))

    if op == "status":
        return _op_status(base)
    if op == "doctor":
        return _op_doctor(base)
    if op == "tabs":
        return {"ok": True, "op": "tabs", **_post(base, "tabs", {})}
    if op == "open":
        url = str(p.get("url") or "")
        if not url:
            return {"ok": False, "status": "user_error", "detail": "open 需要 url"}
        return {"ok": True, "op": "open", **_post(base, "open", {"url": url}, timeout=120)}
    if op == "select":
        tid = p.get("tabId")
        if tid is None:
            return {"ok": False, "status": "user_error", "detail": "select 需要 tabId"}
        return {"ok": True, "op": "select", **_post(base, "select", {"tabId": int(tid)})}
    if op == "rawshot":
        r = _post(base, "rawshot", {}, timeout=120)
        return {"ok": bool(r.get("ok")), "op": "rawshot", "url": r.get("url"),
                "bytes": len(r.get("base64") or ""), "base64": r.get("base64")}
    if op == "eval":
        code = str(p.get("code") or "")
        if not code:
            return {"ok": False, "status": "user_error", "detail": "eval 需要 code"}
        r = _post(base, "eval", {"code": code}, timeout=120)
        return {"ok": bool(r.get("ok")), "op": "eval", "used_eval": True, "result": r.get("result")}
    if op == "drag":
        need = ("x1", "y1", "x2", "y2")
        if any(p.get(k) is None for k in need):
            return {"ok": False, "status": "user_error", "detail": "drag 需要 x1,y1,x2,y2"}
        body = {k: p.get(k) for k in need}
        if p.get("steps") is not None:
            body["steps"] = int(p["steps"])
        r = _post(base, "drag", body, timeout=120)
        return {"ok": bool(r.get("ok")), "op": "drag", "used_drag": True, "body": body}

    if op in TOOL_OPS:
        args = p.get("args") or {k: v for k, v in p.items() if k not in ("op", "args", "base")}
        r = _post(base, "call", {"tool": op, "args": args}, timeout=180)
        out = {"ok": bool(r.get("ok")), "op": op, "tool": op}
        if not r.get("ok"):
            out["error"] = r.get("error")
            out["text"] = r.get("text")
        else:
            if r.get("page"):
                out["page"] = {"url": r["page"].get("url"), "title": r["page"].get("title"),
                               "rev": r["page"].get("rev")}
                if r["page"].get("snapshot") is not None:
                    out["snapshot"] = r["page"]["snapshot"]
            if r.get("data") is not None:
                out["data"] = r["data"]
            if r.get("text") is not None:
                out["text"] = r["text"]
        return out

    return {
        "ok": False, "status": "user_error",
        "detail": f"不认的 op: {op}",
        "known": sorted(READ_OPS | ACT_OPS),
    }
