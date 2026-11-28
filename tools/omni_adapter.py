# -*- coding: utf-8 -*-
"""真正的万能插座 —— 不再有固定的六类，给什么都行（2026-10-30 主人令）

为什么要有这个文件：原来的 omni_plug 只认 process/file/api/web/app/ai 六类，
**给不出第七种**。那不是万能插座，是六个固定格子。

现在的口径：
  ① 你给一个 target（任意字符串），我先**判断它是什么**（classify，纯分析、无副作用）
  ② 判断出 kind 后，**动态生成**对应的适配器（adapt，按 kind 现场拼一个 callable）
  ③ 适配器执行，返回统一形状 {ok, kind, via, evidence, ...}

关键：kind 不是枚举出来的封闭集合，而是"能从 target 里读出来的事实"。
遇到不认识的东西，classify 返回 unknown，adapt 仍会尝试**通用探法**（先当路径、再当主机、再当命令行），
而不是直接说"不支持"。这就是"万能"与"六类"的区别。

policy 那边也 import 这里的 classify（纯字符串分析、不联网），
所以「门」和「执行」看到的是同一个判断 —— 不会出现门按 A 类判、执行按 B 类干。
"""
from __future__ import annotations

import os
import pathlib
import re
import shutil
import socket
import subprocess
import sys

SCHEME_RE = re.compile(r"^([a-z][a-z0-9+.\-]*):", re.I)
HOSTPORT_RE = re.compile(r"^(\[[0-9a-f:]+\]|[A-Za-z0-9_.\-]+):(\d{1,5})$")
# 2026-11-02（capability_router）：图片文件 = 「看图」这一类插座的目标。
# 判类仍是**纯看扩展名**（不打开文件、不读字节），执行才交给本机视觉。
IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tif", ".tiff", ".ico")


def _is_executable(p: pathlib.Path) -> bool:
    """iSH 上几乎每个文件都是 X_OK，所以**不能**只看权限位 —— 要看真内容。
    可执行真身三种：ELF(\x7fELF) · shebang(#!) · **Windows PE/COFF(MZ)**。

    2026-11-03 补 PE（修双错）：原实现只认 ELF 与 shebang ⇒ 盘上真存在的
    `C:\\...\\tool.exe` 被判成 `path`；而 policy 的 socket 表是
    `"path": "file"` / `"bin": "process"` ⇒ **起进程却走文件门**，
    等于绕开 `process_execute`。补上 MZ 后它归 `bin` ⇒ 回到 process 门。
    后缀兜底给 .bat/.cmd 这类纯文本脚本（它们没有 MZ 头）。
    方向 fail-closed：宁可多判成 bin（要票），不把真程序误放成文件。
    """
    try:
        with open(p, "rb") as fh:
            head = fh.read(4)
        if head[:4] == b"\x7fELF" or head[:2] == b"#!":
            return True
        if head[:2] == b"MZ":                    # Windows PE/COFF（DOS 头）
            return True
    except Exception:                                            # noqa: BLE001
        pass
    return p.suffix.lower() in (".exe", ".com", ".bat", ".cmd", ".msi")


# 🔴 2026-11-26：图片/视频文件后缀 —— 判成 image/video 类，万能插才生成 view op
#   （原来所有文件都判 path，图片/视频只当普通文件读字节，永远不会被"看"）。
_VISUAL_IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp")
_VISUAL_VIDEO_SUFFIXES = (".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v")


def _visual_kind(p: pathlib.Path) -> str | None:
    suf = p.suffix.lower()
    if suf in _VISUAL_IMAGE_SUFFIXES:
        return "image"
    if suf in _VISUAL_VIDEO_SUFFIXES:
        return "video"
    return None


def classify(target: str) -> dict:
    """判断 target 是什么。**纯分析、不联网、不落盘** —— policy 也要调用它。"""
    t = (target or "").strip()
    if not t:
        return {"kind": "unknown", "why": "target 为空"}

    # 🔴 2026-11-02 修（capability_router 实测抓出）：Windows 盘符路径 `C:\...` 会被
    #   SCHEME_RE 当成 scheme "C:" ⇒ 一路走到「App/系统 scheme」，看图/读文件全错类。
    #   盘符路径必须在 scheme 判定**之前**判掉。也顺手接住「盘上真存在的相对路径」
    #   （如 `icons/avatar.png`）——它们也不该被下一条「裸域名 ⇒ https」抢走。
    if re.match(r"^[A-Za-z]:[\\/]", t):
        p = pathlib.Path(t)
        _vk = _visual_kind(p)
        if _vk:
            return {"kind": _vk, "path": str(p),
                    "why": "%s 路径（盘符，%s）⇒ 万能插原生视觉可 view" % (
                        _vk, "存在" if p.exists() else "尚未存在")}
        if p.is_dir():
            return {"kind": "dir", "path": str(p), "why": "目录（盘符路径）"}
        if p.exists():
            if p.is_file() and _is_executable(p):
                return {"kind": "bin", "path": str(p), "why": "可执行文件（盘符路径）"}
            return {"kind": "path", "path": str(p), "why": "文件（盘符路径）"}
        return {"kind": "path", "path": str(p), "why": "路径（不存在）"}
    # 🔴 2026-11-05 修（实测铁证，不是推测）：
    #   实测 `AGENTS.md` 盘上**存在**，却因为没有 `/` 一路掉到下面「裸域名 ⇒ https」，
    #   被判成 `https://AGENTS.md`；`tools/impact_check.py`（不含 `/` 前缀判定但**不存在**）
    #   同样掉下去，也被判 `https://tools/...`。两者都会在 policy.py:653 落进
    #   `_sock == "api"` ⇒ 挂 `external_llm` + `data_export`，
    #   回执写「把当前任务数据发送到外部大模型服务」—— **读本地文件被当成外发**。
    #   原来只写了 `if p.exists(): return ...`，**不存在就没有 return**，直接穿到下面。
    #   现在两条都收口：① 盘上存在就算 path（有没有斜杠都算）；
    #                  ② 带路径分隔符的一律 path，不存在就如实说"不存在"，不再往下掉。
    # ⚠️ `"://" not in t` 是必须的：原代码靠「exists() 假就不 return」放过 URL，
    #   我加上 `return 路径(不存在)` 之后会把 `http://127.0.0.1:8791` 也吃进来
    #   （它含 `/`）。带 `://` 的一律交给下面的 SCHEME_RE 判，不在这一步截。
    if ("://" not in t) and ("/" in t or "\\" in t or pathlib.Path(t).exists()):
        p = pathlib.Path(t)
        # 🔴 图片/视频后缀优先于「存在性」判定：万能插是「没固定插座，给个连接点就自动识别」，
        #   路径还不存在也该认得出类型（invoke 时会如实报文件不存在，不冒充成功）。
        _vk = _visual_kind(p)
        if _vk:
            return {"kind": _vk, "path": str(p),
                    "why": "%s 路径（%s）⇒ 万能插原生视觉可 view" % (
                        _vk, "存在" if p.exists() else "尚未存在")}
        if p.is_dir():
            return {"kind": "dir", "path": str(p), "why": "目录（相对路径）"}
        if p.exists():
            if p.is_file() and _is_executable(p):
                return {"kind": "bin", "path": str(p), "why": "可执行文件（相对路径）"}
            return {"kind": "path", "path": str(p), "why": "文件（相对路径）"}
        return {"kind": "path", "path": str(p), "why": "路径（不存在）"}

    # 🔴 2026-11-26：图片/视频**裸文件名**（a.png / clip.mp4）排在「裸域名⇒https」之前判。
    #   否则不带路径分隔符的图片名会掉进下面的裸域名兜底，被当成 https://a.png，
    #   万能插因此认不出 image/video、生成不了 view 接口（自检实测抓出）。
    #   只有「整串就是一个图片/视频后缀名」才吃，http:// 等带 scheme 的不受影响。
    if "://" not in t and re.fullmatch(r"[^\s/\\]+\.(png|jpe?g|webp|gif|bmp|mp4|mov|avi|mkv|webm|m4v)", t, re.I):
        _vk = _visual_kind(pathlib.Path(t))
        if _vk:
            return {"kind": _vk, "path": t,
                    "why": "%s 裸文件名 ⇒ 万能插原生视觉可 view" % _vk}

    # 🔴 2026-11-26：浏览器 CDP 接管点 —— 必须**排在 scheme 分支之前**判，
    #   否则 http:// 会被下面 SCHEME_RE 一律吞成普通 http（实测过，这是真顺序坑）。
    #   只认 CDP 专用端口段，避免把普通本地 web 服务误判成浏览器。
    if re.match(r"^https?://(127\.0\.0\.1|localhost):\d+(/.*)?$", t):
        port_m = re.search(r":(\d+)", t)
        if port_m and str(port_m.group(1)) in ("9222", "9223", "9224", "9444"):
            return {"kind": "browser", "endpoint": t.rstrip("/")[:200],
                    "why": "浏览器 CDP 调试端点（%s）⇒ 可接管标签页/点击/输入/脚本" % port_m.group(1)}
        return {"kind": "http", "scheme": "http", "url": t, "why": "本地 http 端点"}

    m = SCHEME_RE.match(t)
    if m:
        sc = m.group(1).lower()
        if sc in ("http", "https"):
            return {"kind": "http", "scheme": sc, "why": "URL（%s）" % sc}
        if sc == "wss" or sc == "ws":
            return {"kind": "ws", "scheme": sc, "why": "WebSocket（%s）" % sc}
        if sc == "file":
            return {"kind": "path", "path": t[7:], "why": "file:// 路径"}
        if sc in ("ssh", "git", "git+ssh"):
            return {"kind": "remote", "scheme": sc, "why": "%s 远程" % sc}
        if sc == "mcp" or t.startswith("mcp+"):
            return {"kind": "mcp", "scheme": sc, "why": "MCP 端点"}
        if sc == "unix":
            return {"kind": "unix", "path": t[5:], "why": "Unix socket"}
        # 其余的 scheme 一律当「App / 系统接口」（ios: lmpocket: maps: tel: …）
        return {"kind": "scheme", "scheme": sc, "why": "App/系统 scheme（%s）" % sc}

    # 🔴 2026-11-26：浏览器 CDP 接管点 —— http://127.0.0.1:9222 这类是「可接管的浏览器」，
    #   不是普通 http（普通 http 只能 get，浏览器能开标签页/点击/输入/执行脚本/读 DOM）。
    #   只认 CDP 专用端口段，避免把普通本地 web 服务误判成浏览器。
    if re.match(r"^https?://(127\.0\.0\.1|localhost):\d+(/.*)?$", t):
        port_m = re.search(r":(\d+)", t)
        if port_m and str(port_m.group(1)) in ("9222", "9223", "9224", "9444"):
            return {"kind": "browser", "endpoint": t.rstrip("/")[:200],
                    "why": "浏览器 CDP 调试端点（%s）⇒ 可接管标签页/点击/输入/脚本" % port_m.group(1)}
        return {"kind": "http", "scheme": "http", "url": t, "why": "本地 http 端点"}

    if HOSTPORT_RE.match(t):
        # 127.0.0.1:9222 这种裸 host:port 也认成浏览器 CDP
        _pm = re.search(r":(\d+)$", t)
        if _pm and str(_pm.group(1)) in ("9222", "9223", "9224", "9444"):
            return {"kind": "browser", "endpoint": "http://" + t,
                    "why": "浏览器 CDP 调试端点（裸 host:port）"}
        return {"kind": "tcp", "hostport": t, "why": "host:port"}

    if t.startswith("/") or t.startswith("./") or t.startswith("../") or t.startswith("~"):
        p = pathlib.Path(os.path.expanduser(t))
        if p.is_dir():
            return {"kind": "dir", "path": str(p), "why": "目录"}
        if p.exists():
            if p.is_file() and _is_executable(p):
                return {"kind": "bin", "path": str(p), "why": "可执行文件"}
            return {"kind": "path", "path": str(p), "why": "文件"}
        return {"kind": "path", "path": str(p), "why": "路径（不存在）"}

    # 不带斜杠、也不像主机端口：可能是命令名、包名、或裸域名
    if shutil.which(t):
        return {"kind": "bin", "path": shutil.which(t), "why": "命令（%s）" % shutil.which(t)}
    if "." in t and " " not in t:
        return {"kind": "http", "scheme": "https", "url": "https://" + t, "why": "裸域名 ⇒ 按 https 处理"}
    if " " in t:
        return {"kind": "cmd", "cmd": t, "why": "命令行"}
    if re.fullmatch(r"[A-Za-z][A-Za-z0-9_.\-]{1,40}", t):
        # 单个裸词：先按「App / 系统 scheme」试（settings / lmpocket / maps / tel …）
        return {"kind": "scheme", "scheme": t.lower(), "why": "裸词 ⇒ 先按 App/系统 scheme 试"}
    return {"kind": "unknown", "why": "认不出（既不是路径、命令、URL，也不是 scheme）"}


def _run(cmd, timeout=30):
    try:
        p = subprocess.run(cmd, shell=isinstance(cmd, str), capture_output=True,
                           text=True, timeout=timeout)
        return {"rc": p.returncode, "out": (p.stdout or "")[:800], "err": (p.stderr or "")[:400]}
    except subprocess.TimeoutExpired:
        return {"rc": -1, "out": "", "err": "timeout"}
    except Exception as e:                                        # noqa: BLE001
        return {"rc": -1, "out": "", "err": "%s: %s" % (type(e).__name__, str(e)[:120])}


def _http_get(url, timeout=15):
    import urllib.error
    import urllib.request
    try:
        r = urllib.request.urlopen(url, timeout=timeout)
        body = r.read(400)
        return {"ok": True, "http": r.status, "head": body.decode("utf-8", "replace")[:200]}
    except urllib.error.HTTPError as e:
        return {"ok": True, "http": e.code, "head": "(HTTPError)"}   # 对端有应答，算可达
    except Exception as e:                                        # noqa: BLE001
        return {"ok": False, "err": "%s: %s" % (type(e).__name__, str(e)[:100])}


def _tcp_probe(hostport, timeout=3):
    h, _, p = hostport.rpartition(":")
    h = h.strip("[]")
    try:
        s = socket.create_connection((h, int(p)), timeout=timeout)
        s.close()
        return {"ok": True, "detail": "TCP 通 %s" % hostport}
    except Exception as e:                                        # noqa: BLE001
        return {"ok": False, "detail": "%s" % type(e).__name__}


def _vision_view(path: str) -> dict:
    """看图：把图片交给本机视觉能力位（`vision` op=analyze，PIL 像素级）。

    2026-11-02（capability_router）：「看图」是四类里的第三/四类之一，这里只做
    **判类之后的执行腿** —— 缺视觉依赖（Pillow/numpy）就如实报缺，不伪造识图结果。
    """
    try:
        from gbt_allinone import vision_cap as _vc
        r = _vc.analyze(image=path)
        if r.get("ok"):
            size = r.get("size") or [0, 0]
            return {"ok": True, "kind": "image", "via": "omni:vision",
                    "evidence": "看图 %s · %sx%s · 亮度=%s · 对比度=%s"
                                % (path, size[0], size[1], r.get("brightness"),
                                   r.get("contrast")),
                    "result": r}
        return {"ok": False, "kind": "image", "via": "omni:vision",
                "evidence": "看图没成：%s" % str(r.get("error") or r.get("status") or "?")[:160],
                "result": r}
    except Exception as exc:                                        # noqa: BLE001
        return {"ok": False, "kind": "image", "via": "omni:vision",
                "evidence": "看图需要本机视觉依赖（Pillow/numpy）：%s: %s"
                            % (type(exc).__name__, str(exc)[:120])}


def execute(target: str, verb: str = "", args: dict | None = None) -> dict:
    """万能入口：判断 → 生成适配器 → 执行。verb 不传就按 kind 选默认动作。"""
    args = args or {}
    info = classify(target)
    kind = info["kind"]
    verb = (verb or "").lower()

    # 2026-11-02（capability_router）：看图 —— 图片文件 + view/see/analyze 类动词。
    # 没给动词时**不**自动把图片当看图（读类默认仍是读字节），免得改掉旧行为。
    # F6 修法（独立验收抓出）：图片不存在时不能掉进下面的 path 分支去「当命令跑」，
    #   要如实报「图片不存在」（失败语义仍如实，但不再是 FileNotFoundError 冒充执行回执）。
    if kind == "path" and verb in ("view", "see", "look", "analyze", "看图", "识图"):
        p = info["path"]
        if str(p).lower().endswith(IMAGE_EXTS):
            if os.path.isfile(p):
                return _vision_view(p)
            return {"ok": False, "kind": "image", "via": "omni:vision",
                    "evidence": "图片不存在或不是文件：%s（看图不做执行兜底）" % p}

    if kind == "browser":
        # 🔴 2026-11-26 主人令：万能插接管浏览器 = **人类级操作**，不是只读读数。
        #   动词 → native_browser 真动作（CDP）。会改页面状态的动词由下游 policy 挂
        #   browser_control 门；本层不绕门，只做「认得出 + 生成接口 + 转交执行」。
        _verb_map = {
            "open": "navigate", "click": "click_element", "type": "type_text",
            "scroll": "execute_script", "key": "execute_script", "drag": "execute_script",
            "wait": "wait_for", "script": "execute_script",
        }
        act = _verb_map.get(verb or "open", "status")
        payload = dict(args or {})
        if verb == "scroll":
            dx = payload.pop("dx", 0); dy = payload.pop("dy", 500)
            payload.setdefault("script", "window.scrollBy(%s,%s)" % (dx, dy))
        elif verb == "key":
            keys = payload.pop("keys", "Enter")
            payload.setdefault("script",
                "document.activeElement.dispatchEvent(new KeyboardEvent('keydown',{key:'%s',bubbles:true}))"
                % keys)
        # 🔴 2026-11-26 实测抓出：native_browser.execute_script 的形参是 `js`，不是 `script`。
        #   外层统一收 `script`，转交前改键；否则底层报 unexpected keyword argument 'script'，
        #   而万能插层还错报 ok=True（拿布尔掩盖底层失败）。一并修掉两处。
        if act == "execute_script" and "script" in payload:
            payload["js"] = payload.pop("script")
        try:
            from gbt_allinone import native_browser as _nb
            r = _nb.run(act, **payload)
        except Exception as exc:                                  # noqa: BLE001
            return {"ok": False, "kind": "browser", "via": "omni:browser",
                    "evidence": "浏览器执行腿不可用（%s）: %s"
                                % (type(exc).__name__, str(exc)[:120])}
        return {"ok": bool(r.get("ok")), "kind": "browser", "via": "omni:browser",
                "verb": verb or "open", "action": act,
                "evidence": "CDP %s → %s" % (act, str(r.get("status") or r.get("error") or "ok")[:120]),
                "result": r}

    if kind == "http":
        url = info.get("url") or target
        r = _http_get(url)
        return {"ok": bool(r.get("ok")), "kind": "http", "via": "omni:http",
                "evidence": "GET %s → http=%s %s" % (url, r.get("http"), r.get("err") or ""),
                "result": r}

    if kind == "tcp":
        r = _tcp_probe(info["hostport"])
        return {"ok": r["ok"], "kind": "tcp", "via": "omni:tcp", "evidence": r["detail"], "result": r}

    if kind in ("path", "dir", "bin"):
        p = info["path"]
        if verb == "" and info["kind"] == "bin":
            verb = "exec"                     # 可执行文件默认是「跑」，不是「读」
        if verb in ("read", "cat", ""):
            if os.path.isdir(p):
                return {"ok": True, "kind": "dir", "via": "omni:fs",
                        "evidence": "目录 %s（%d 项）" % (p, len(os.listdir(p)))}
            if not os.path.isfile(p):
                return {"ok": False, "kind": "path", "via": "omni:fs", "evidence": "不存在：%s" % p}
            try:
                data = pathlib.Path(p).read_bytes()[:600]
                return {"ok": True, "kind": "path", "via": "omni:fs",
                        "evidence": "读 %s · %d 字节（截断显示）" % (p, os.path.getsize(p)),
                        "head": data.decode("utf-8", "replace")[:200]}
            except Exception as e:                                # noqa: BLE001
                return {"ok": False, "kind": "path", "via": "omni:fs", "evidence": str(e)[:100]}
        if verb in ("stat", "info"):
            st = os.stat(p)
            return {"ok": True, "kind": kind, "via": "omni:fs",
                    "evidence": "%s · %d 字节 · mode=%o" % (p, st.st_size, st.st_mode)}
        r = _run([p] + [str(x) for x in (args.get("argv") or [])])
        return {"ok": r["rc"] == 0, "kind": "bin" if info["kind"] == "bin" else kind,
                "via": "omni:exec", "evidence": "rc=%s %s" % (r["rc"], r["err"][:60]), "result": r}

    if kind == "scheme":
        # iOS / 系统 scheme：交给 apple-open（真派发），并回报 opened
        r = _run(["apple-open", target], timeout=20)
        return {"ok": r["rc"] == 0, "kind": "scheme", "via": "omni:ios-scheme",
                "evidence": "scheme=%s rc=%s" % (info.get("scheme"), r["rc"]),
                "result": {"out": r["out"][:200]}}

    if kind == "unix":
        try:
            s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            s.settimeout(3)
            s.connect(info["path"])
            s.close()
            return {"ok": True, "kind": "unix", "via": "omni:unix", "evidence": "已连通"}
        except Exception as e:                                    # noqa: BLE001
            return {"ok": False, "kind": "unix", "via": "omni:unix", "evidence": str(e)[:100]}

    if kind == "cmd":
        r = _run(info["cmd"])
        return {"ok": r["rc"] == 0, "kind": "cmd", "via": "omni:shell",
                "evidence": "rc=%s %s" % (r["rc"], r["err"][:60]), "result": r}

    if kind in ("mcp", "ws", "remote"):
        # 这三类需要各自协议栈；现在如实说"认得，但还没接执行器"，不假装成功
        return {"ok": False, "kind": kind, "via": "omni:%s" % kind,
                "evidence": "认得出是 %s（%s），但执行器还没接 —— 不冒充成功"
                            % (kind, info.get("why"))}

    # 认不出：仍给一次通用尝试（当命令跑），但标明是猜的
    r = _run(target)
    return {"ok": r["rc"] == 0, "kind": "unknown", "via": "omni:fallback",
            "evidence": "认不出，按命令试跑 rc=%s %s" % (r["rc"], r["err"][:60]), "result": r}


def main(argv):
    import json
    if len(argv) < 2:
        print(json.dumps({"usage": "omni_guard.py [--strict]",
                          "checks": ["omni_enforce: 所有执行走万能插",
                                     "llm_enforce: 所有 LLM 走 weights.py"],
                          "exit_codes": [0, 1]},
                         ensure_ascii=False, indent=1))
        return 2
    if "--strict" not in argv:
        # 默认宽松：只报告不 raise
        omni_v = enforce(strict=False)
        llm_v = enforce_llm(strict=False)
        total = len(omni_v) + len(llm_v)
        if total:
            print("\n  合计 %d 处违犯，请改完再 commit" % total)
        sys.exit(total)
    # strict 模式：两条一起跑，任意一条失败都 raise
    omni_v = enforce(strict=True)
    llm_v = enforce_llm(strict=True)
    print("  ✅ 执行纪律 + LLM 纪律 全部通过")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
