"""Nanobrowser 运行透视 —— 看她运行时到底在干什么。

用法：
    python watch-nanobrowser.py                 # 单次快照
    python watch-nanobrowser.py --follow        # 持续跟踪（默认 2 秒一轮）
    python watch-nanobrowser.py --follow --interval 1 --tail 30
    python watch-nanobrowser.py --json          # 只出 JSON

看什么（每一轮都抓）：
  1. 侧栏对话区最新文字 —— 她说了什么、做了什么决策
  2. 标签页变化 —— 她新开了哪些页、当前在哪一页
  3. 浏览器事件 —— 导航/下载/弹窗
  4. 扩展内部状态 —— 任务是否在跑、用了哪个模型

为什么这么做：
  Nanobrowser 的动作全在扩展的 service worker 里跑，页面 DOM 只看得到结果。
  所以这里三条腿并行：扩展侧栏 DOM（决策与产出）+ CDP targets（页面动作）+
  扩展 storage（状态机）。只看其中一条会误判成"没在干活"。

退出码：0 正常；1 CDP 不通；2 扩展未加载。
"""
from __future__ import annotations

import argparse
import json
import socket
import base64
import os
import struct
import sys
import time
from datetime import datetime
# 编码守门（encoding-guard-check）：本脚本会印中文，中文 Windows cp936 会炸 ⇒ 入口强制 UTF-8。
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

CDP_PORT = 9333
EXT_ID = "lpoalhnombjcgldmoolflhmkgelaefdj"


class WS:
    """极简 CDP websocket 客户端（不依赖第三方包）。"""

    def __init__(self, url: str, timeout: float = 20.0):
        rest = url.split("://", 1)[1]
        hostport, path = rest.split("/", 1)
        host, port = hostport.split(":")
        self.s = socket.create_connection((host, int(port)), timeout=timeout)
        key = base64.b64encode(os.urandom(16)).decode()
        self.s.sendall(
            (
                f"GET /{path} HTTP/1.1\r\nHost: {hostport}\r\n"
                f"Upgrade: websocket\r\nConnection: Upgrade\r\n"
                f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n"
            ).encode()
        )
        buf = b""
        while b"\r\n\r\n" not in buf:
            chunk = self.s.recv(4096)
            if not chunk:
                raise ConnectionError("websocket 握手被断开")
            buf += chunk

    def send(self, obj: dict) -> None:
        data = json.dumps(obj).encode()
        mask = os.urandom(4)
        header = bytes([0x81])
        n = len(data)
        if n < 126:
            header += bytes([0x80 | n])
        elif n < 65536:
            header += bytes([0x80 | 126]) + struct.pack(">H", n)
        else:
            header += bytes([0x80 | 127]) + struct.pack(">Q", n)
        self.s.sendall(header + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

    def recv(self) -> dict | None:
        head = self.s.recv(2)
        if not head:
            return None
        n = head[1] & 0x7F
        if n == 126:
            n = struct.unpack(">H", self.s.recv(2))[0]
        elif n == 127:
            n = struct.unpack(">Q", self.s.recv(8))[0]
        buf = b""
        while len(buf) < n:
            chunk = self.s.recv(n - len(buf))
            if not chunk:
                break
            buf += chunk
        try:
            return json.loads(buf.decode())
        except Exception:
            return None

    def close(self) -> None:
        try:
            self.s.close()
        except Exception:
            pass


def list_targets(port: int) -> list[dict]:
    import urllib.request

    with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list", timeout=8) as r:
        return json.loads(r.read().decode())


def pick_sidepanel(targets: list[dict]) -> dict | None:
    return next((t for t in targets if "sidepanel.html" in t.get("url", "")), None)


def evaluate(ws: WS, expr: str, await_promise: bool = False) -> object:
    ws.send({
        "id": 1,
        "method": "Runtime.evaluate",
        "params": {"expression": expr, "returnByValue": True, "awaitPromise": await_promise},
    })
    for _ in range(120):
        msg = ws.recv()
        if msg and msg.get("id") == 1:
            return msg.get("result", {}).get("result", {}).get("value")
    return None


SIDEBAR_JS = """
(() => {
  const txt = (document.body.innerText || '').trim();
  const lines = txt.split('\\n').map(s => s.trim()).filter(Boolean);
  // 找"正在工作/已工作/失败/完成"这类状态词
  const statusRx = /(已工作|正在|工作中|失败|完成|停止|就绪|重试|错误)/;
  const status = lines.filter(l => statusRx.test(l)).slice(-8);
  const modelBtn = [...document.querySelectorAll('button')]
    .map(b => (b.textContent || '').trim())
    .find(t => /agnes|gpt|claude|gemini|llama|qwen/i.test(t));
  const modeBtn = [...document.querySelectorAll('button')]
    .map(b => (b.getAttribute('aria-label') || ''))
    .find(a => a.startsWith('模式'));
  return JSON.stringify({
    lineCount: lines.length,
    tail: lines.slice(-14),
    status,
    model: modelBtn || null,
    mode: modeBtn || null,
    busy: /已工作|正在|工作中/.test(txt)
  });
})()
"""

STORAGE_JS = """
(async () => {
  const local = await new Promise(r => chrome.storage.local.get(null, r));
  const providers = local['nb.providers'] || [];
  const settings = local['nb.settings'] || {};
  return JSON.stringify({
    providers: providers.map(p => ({ id: p.id, kind: p.kind, baseUrl: p.baseUrl, models: (p.models || []).length })),
    hasKey: Object.keys(local['nb.keys'] || {}),
    defaultModel: settings.defaultModel || null,
    onboarded: settings.onboarded ?? null,
    keys: Object.keys(local)
  });
})()
"""


def snapshot(port: int) -> dict:
    out: dict = {"at": datetime.now().strftime("%H:%M:%S")}
    try:
        targets = list_targets(port)
    except Exception as e:
        out["error"] = f"CDP 不通: {e}"
        return out

    pages = [t for t in targets if t.get("type") == "page"]
    out["pages"] = [{"title": (t.get("title") or "")[:60], "url": (t.get("url") or "")[:110]} for t in pages]
    out["page_count"] = len(pages)

    side = pick_sidepanel(targets)
    if not side:
        out["error"] = "未找到 Nanobrowser 侧栏页（扩展可能未加载）"
        return out

    ws = WS(side["webSocketDebuggerUrl"])
    try:
        raw = evaluate(ws, SIDEBAR_JS)
        if raw:
            out["sidebar"] = json.loads(raw)
        sraw = evaluate(ws, STORAGE_JS, await_promise=True)
        if sraw:
            out["storage"] = json.loads(sraw)
    except Exception as e:
        out["error"] = f"读侧栏失败: {e}"
    finally:
        ws.close()
    return out


def render(snap: dict, tail_n: int) -> str:
    if snap.get("error"):
        return f"[{snap['at']}] ❌ {snap['error']}"

    lines = [f"[{snap['at']}] 页面 {snap.get('page_count', 0)} 个"]
    sb = snap.get("sidebar") or {}
    if sb.get("busy"):
        lines.append("  🔵 状态: 正在工作")
    elif sb.get("status"):
        lines.append(f"  ⚪ 状态: {' / '.join(sb['status'][-2:])[:60]}")
    if sb.get("model"):
        lines.append(f"  模型: {sb['model']}")
    if sb.get("mode"):
        lines.append(f"  模式: {sb['mode']}")

    st = snap.get("storage") or {}
    if st.get("defaultModel"):
        dm = st["defaultModel"]
        lines.append(f"  默认模型: {dm.get('modelName')} @ {dm.get('providerId')}")

    tail = (sb.get("tail") or [])[-tail_n:]
    if tail:
        lines.append("  --- 侧栏最新 ---")
        for t in tail:
            lines.append(f"    {t[:100]}")

    pages = snap.get("pages") or []
    interesting = [p for p in pages if "sidepanel" not in p["url"] and "options" not in p["url"]]
    if interesting:
        lines.append("  --- 浏览器页面 ---")
        for p in interesting[:6]:
            lines.append(f"    {p['title'][:40]:40} {p['url'][:60]}")
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="看 Nanobrowser 运行时都在干什么")
    ap.add_argument("--port", type=int, default=CDP_PORT)
    ap.add_argument("--follow", action="store_true", help="持续跟踪")
    ap.add_argument("--interval", type=float, default=2.0, help="跟踪间隔秒")
    ap.add_argument("--rounds", type=int, default=0, help="跟踪轮数（0=无限）")
    ap.add_argument("--tail", type=int, default=10, help="侧栏显示最后几条")
    ap.add_argument("--json", action="store_true", help="只输出 JSON")
    args = ap.parse_args(argv)

    if not args.follow:
        snap = snapshot(args.port)
        print(json.dumps(snap, ensure_ascii=False, indent=2) if args.json else render(snap, args.tail))
        return 0 if not snap.get("error") else 1

    round_no = 0
    last_sig = None
    while True:
        round_no += 1
        snap = snapshot(args.port)
        sig = json.dumps({k: snap.get(k) for k in ("sidebar", "page_count")}, sort_keys=True, ensure_ascii=False)
        changed = sig != last_sig
        last_sig = sig

        if args.json:
            print(json.dumps(snap, ensure_ascii=False))
        else:
            mark = "●" if changed else "·"
            print(f"{mark} " + render(snap, args.tail).replace("\n", "\n  "))
            if snap.get("error") and "CDP 不通" in str(snap.get("error")):
                return 1

        if args.rounds and round_no >= args.rounds:
            break
        time.sleep(args.interval)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
