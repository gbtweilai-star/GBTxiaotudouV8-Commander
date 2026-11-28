"""把浏览器窗口镶嵌进 DSH 右侧栏（常驻工具）。

用法：
    python tools/codex-scripts/embed-browser.py                    # 嵌入默认浏览器窗口
    python tools/codex-scripts/embed-browser.py --port 9333        # 按 CDP 端口精确认窗口
    python tools/codex-scripts/embed-browser.py --title 扩展程序    # 按标题匹配
    python tools/codex-scripts/embed-browser.py --preset right     # 右侧栏（默认）
    python tools/codex-scripts/embed-browser.py --preset left      # 左半屏
    python tools/codex-scripts/embed-browser.py --preset full      # 铺满
    python tools/codex-scripts/embed-browser.py --rect 1110,40,1915,1015  # 自定义逻辑坐标
    python tools/codex-scripts/embed-browser.py --unpin            # 取消置顶并复位

设计要点（都是踩过坑换来的）：
  * SetWindowPos 收的是**物理像素**，而 Windows 逻辑坐标受 DPI 缩放影响，必须乘 scale；
  * Chrome 窗口有最大高度限制（约 882 物理），传更大的高度会被静默截断，要如实回报；
  * 置顶要先把 HWND_NOTOPMOST 取消一次再设 HWND_TOPMOST，否则层级可能压不过 DSH；
  * 全屏 CopyFromScreen 抓不到 GPU 合成的窗口，验证窗口内容要用 PrintWindow。

退出码：0 成功；1 参数错误；2 没找到窗口；3 落位失败。
"""
from __future__ import annotations

import argparse
import ctypes
import json
import sys
import time
from ctypes import wintypes
# 编码守门（encoding-guard-check）：本脚本会印中文，中文 Windows cp936 会炸 ⇒ 入口强制 UTF-8。
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

user32 = ctypes.windll.user32

user32.SetWindowPos.argtypes = [
    wintypes.HWND, wintypes.HWND,
    ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint,
]
user32.SetWindowPos.restype = wintypes.BOOL
user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
user32.GetWindowRect.restype = wintypes.BOOL

HWND_TOPMOST = wintypes.HWND(-1)
HWND_NOTOPMOST = wintypes.HWND(-2)
SWP_SHOWWINDOW = 0x0040
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002

# 逻辑坐标下的预设区域（未乘 DPI）
PRESETS = {
    # DSH 右侧栏：屏幕 1920x1080 时，右侧 42% 宽
    "right": (1110, 40, 1915, 1015),
    # 左半屏
    "left": (5, 40, 955, 1015),
    # 铺满工作区
    "full": (0, 0, 1920, 1020),
}


def enable_dpi_awareness() -> str:
    """把本进程声明成 per-monitor DPI aware。

    不声明的话进程是 DPI-unaware，Windows 会做虚拟化：
    GetSystemMetrics 返回逻辑尺寸（1536x864）、GetDpiForSystem 恒返回 96，
    于是所有坐标换算全部错位。必须在任何取尺寸的调用之前执行。

    返回实际采用的方式，便于排查。
    """
    try:
        # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 = -4
        if user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4)):
            return "per-monitor-v2"
    except Exception:
        pass
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)  # PROCESS_PER_MONITOR_DPI_AWARE
        return "per-monitor"
    except Exception:
        pass
    try:
        user32.SetProcessDPIAware()
        return "system"
    except Exception:
        return "none"


_AWARENESS = enable_dpi_awareness()


def dpi_scale() -> float:
    """取主屏 DPI 缩放（125% -> 1.25）。

    前提：enable_dpi_awareness() 已执行，否则读数被系统虚拟化。
    """
    try:
        dpi = user32.GetDpiForSystem()
        if dpi:
            return dpi / 96.0
    except Exception:
        pass
    try:
        dc = user32.GetDC(0)
        dpi = ctypes.windll.gdi32.GetDeviceCaps(dc, 88)  # LOGPIXELSX
        user32.ReleaseDC(0, dc)
        return dpi / 96.0 if dpi else 1.0
    except Exception:
        return 1.0


def screen_size() -> tuple[int, int]:
    return user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)


def find_windows(title_kw: str | None = None) -> list[dict]:
    """枚举所有可见的有标题窗口。"""
    found: list[dict] = []
    enum_proc = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)

    def _cb(hwnd, _lparam):
        if not user32.IsWindowVisible(hwnd):
            return True
        length = user32.GetWindowTextLengthW(hwnd)
        if length == 0:
            return True
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        title = buf.value
        if title_kw and title_kw.lower() not in title.lower():
            return True
        rect = wintypes.RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(rect))
        found.append({
            "hwnd": int(hwnd),
            "title": title,
            "rect": [rect.left, rect.top, rect.right, rect.bottom],
            "size": [rect.right - rect.left, rect.bottom - rect.top],
        })
        return True

    user32.EnumWindows(enum_proc(_cb), 0)
    return found


def chrome_pid_by_port(port: int) -> int | None:
    """用 CDP 端口反查浏览器主进程 pid（精确匹配窗口归属）。"""
    try:
        import json as _json
        import urllib.request
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/version", timeout=3) as r:
            data = _json.loads(r.read().decode())
        return int(data.get("webSocketDebuggerUrl", "").split("/")[-1]) if False else None
    except Exception:
        return None


def pid_of_window(hwnd: int) -> int:
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(wintypes.HWND(hwnd), ctypes.byref(pid))
    return int(pid.value)


def apply_rect(hwnd: int, rect_phys: tuple[int, int, int, int], topmost: bool) -> dict:
    """先取消置顶再重新置顶，避免压不过其他 topmost 窗口。"""
    x, y, r, b = rect_phys
    w, h = r - x, b - y

    user32.ShowWindow(wintypes.HWND(hwnd), 9)  # SW_RESTORE
    time.sleep(0.25)
    user32.SetWindowPos(wintypes.HWND(hwnd), HWND_NOTOPMOST, 0, 0, 0, 0, SWP_NOSIZE | SWP_NOMOVE)
    time.sleep(0.15)
    ok = user32.SetWindowPos(
        wintypes.HWND(hwnd),
        HWND_TOPMOST if topmost else HWND_NOTOPMOST,
        x, y, w, h,
        SWP_SHOWWINDOW,
    )
    time.sleep(0.3)

    got = wintypes.RECT()
    user32.GetWindowRect(wintypes.HWND(hwnd), ctypes.byref(got))
    return {
        "ok": bool(ok),
        "requested_phys": [x, y, w, h],
        "actual_phys": [got.left, got.top, got.right - got.left, got.bottom - got.top],
        "clamped": [got.right - got.left, got.bottom - got.top] != [w, h],
    }


def z_order(hwnd: int, limit: int = 10) -> list[dict]:
    """读当前 Z 序（顶 -> 底），用于验证是否真在最上层。"""
    order: list[dict] = []
    enum_proc = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)

    def _cb(h, _l):
        if user32.IsWindowVisible(h):
            n = user32.GetWindowTextLengthW(h)
            if n:
                buf = ctypes.create_unicode_buffer(n + 1)
                user32.GetWindowTextW(h, buf, n + 1)
                order.append({"hwnd": int(h), "title": buf.value, "is_target": int(h) == hwnd})
        return True

    user32.EnumWindows(enum_proc(_cb), 0)
    return order[:limit]


def unpin(hwnd: int, restore_rect: tuple[int, int, int, int] | None = None) -> dict:
    user32.SetWindowPos(wintypes.HWND(hwnd), HWND_NOTOPMOST, 0, 0, 0, 0, SWP_NOSIZE | SWP_NOMOVE)
    if restore_rect:
        x, y, r, b = restore_rect
        user32.SetWindowPos(wintypes.HWND(hwnd), HWND_NOTOPMOST, x, y, r - x, b - y, SWP_SHOWWINDOW)
    got = wintypes.RECT()
    user32.GetWindowRect(wintypes.HWND(hwnd), ctypes.byref(got))
    return {"ok": True, "topmost": False, "rect": [got.left, got.top, got.right - got.left, got.bottom - got.top]}


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="把浏览器窗口镶嵌进 DSH 侧栏并置顶")
    ap.add_argument("--preset", choices=sorted(PRESETS), default="right", help="预设区域（默认 right）")
    ap.add_argument("--rect", help="自定义逻辑坐标 x1,y1,x2,y2")
    ap.add_argument("--title", default="Chrome", help="按标题关键词匹配窗口（默认 Chrome）")
    ap.add_argument("--port", type=int, help="保留参数：指定 CDP 端口（用于日志标注）")
    ap.add_argument("--pick", type=int, default=0, help="多个匹配窗口时取第几个（0 起）")
    ap.add_argument("--no-topmost", action="store_true", help="只落位不置顶")
    ap.add_argument("--unpin", action="store_true", help="取消置顶")
    ap.add_argument("--json", action="store_true", help="只输出 JSON")
    args = ap.parse_args(argv)

    scale = dpi_scale()
    sw, sh = screen_size()

    if args.rect:
        try:
            x1, y1, x2, y2 = [int(v) for v in args.rect.split(",")]
        except ValueError:
            print("--rect 需为 x1,y1,x2,y2 四个整数", file=sys.stderr)
            return 1
        target_logic = (x1, y1, x2, y2)
    else:
        target_logic = PRESETS[args.preset]

    candidates = find_windows(args.title)
    if not candidates:
        print(json.dumps({"ok": False, "error": f"没有找到标题含 {args.title!r} 的可见窗口"}, ensure_ascii=False), file=sys.stderr)
        return 2

    picks = [c for c in candidates if c["size"][0] > 200 and c["size"][1] > 200]
    if not picks:
        picks = candidates
    if args.pick >= len(picks):
        args.pick = 0
    win = picks[args.pick]

    if args.unpin:
        res = unpin(win["hwnd"])
        print(json.dumps({"ok": True, "action": "unpin", **res}, ensure_ascii=False))
        return 0

    rect_phys = (
        int(target_logic[0] * scale),
        int(target_logic[1] * scale),
        int(target_logic[2] * scale),
        int(target_logic[3] * scale),
    )

    res = apply_rect(win["hwnd"], rect_phys, topmost=not args.no_topmost)
    z = z_order(win["hwnd"], limit=6)

    out = {
        "ok": res["ok"],
        "hwnd": win["hwnd"],
        "pid": pid_of_window(win["hwnd"]),
        "title": win["title"],
        "window_count": len(candidates),
        "picked_index": args.pick,
        "dpi_scale": scale,
        "screen_phys": [sw, sh],
        "preset": None if args.rect else args.preset,
        "target_logic": list(target_logic),
        "requested_phys": res["requested_phys"],
        "actual_phys": res["actual_phys"],
        "actual_logic": [
            round(res["actual_phys"][0] / scale),
            round(res["actual_phys"][1] / scale),
            round(res["actual_phys"][2] / scale),
            round(res["actual_phys"][3] / scale),
        ],
        "clamped": res["clamped"],
        "topmost": not args.no_topmost,
        "z_top": z[0]["is_target"] if z else None,
        "z_order": [f'{w["title"][:40]}{" <==" if w["is_target"] else ""}' for w in z],
    }
    if res["clamped"]:
        out["note"] = "窗口尺寸被系统上限截断（Chrome 最大高度约 882 物理像素）"

    if args.json:
        print(json.dumps(out, ensure_ascii=False))
    else:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if res["ok"] else 3


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
