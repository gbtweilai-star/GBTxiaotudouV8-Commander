# -*- coding: utf-8 -*-
"""万能插 · 多域监控（2026-11-02）

口径（主人令）：「多域监控就是把一个东西的全面都监控住，哪怕是细微的变化都能发现」。

做法：
  · 每次采样把 7 类插座 + 系统 + 记忆链 + 触手绑定 + 蓝图 + 关键状态文件 + 数字人 全部读一遍；
  · 与上一次采样做**逐字段 diff**（数值给 delta，字符串/布尔给 from→to），
    连 +0.1% 的 CPU、文件 mtime/size、记忆版本 +1、绑定数 ±1 都会进 changes；
  · 变化落 state/omni-monitor.jsonl（追加式台账），保留最近 240 次采样在内存里供页面轮询。
"""
from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / "state"
EVENTS = STATE / "omni-monitor.jsonl"
LOCK = threading.RLock()
HISTORY: list = []
EVENT_RING: list = []
MAX_HISTORY = 240
LAST = {"at": 0.0, "snap": None}


def _psutil():
    try:
        import psutil
        return psutil
    except Exception:  # noqa: BLE001
        return None


def _stat_file(p: Path) -> dict:
    try:
        st = p.stat()
        return {"exists": True, "mtime": round(st.st_mtime, 3), "size": st.st_size}
    except Exception:  # noqa: BLE001
        return {"exists": False, "mtime": 0, "size": 0}


def _sha_short(p: Path, limit: int = 2 * 1024 * 1024) -> str:
    try:
        h = hashlib.sha1()
        with p.open("rb") as f:
            while True:
                b = f.read(65536)
                if not b:
                    break
                h.update(b)
                limit -= len(b)
                if limit <= 0:
                    break
        return h.hexdigest()[:12]
    except Exception:  # noqa: BLE001
        return ""


def _read_json(p: Path, default=None):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return default


def _count_bindings() -> dict:
    d = _read_json(STATE / "asset_bindings.json", {}) or {}
    pairs = 0
    for row in d.values():
        pairs += len((row or {}).get("tentacles") or [])
    return {"assets": len(d), "pairs": pairs}


def _tentacle_coverage() -> dict:
    try:
        from . import caps_registry as CR
        from . import dh_tentacle as DT  # noqa: F401
    except Exception:  # noqa: BLE001
        CR = None
    d = _read_json(STATE / "asset_bindings.json", {}) or {}
    bound = set()
    for row in d.values():
        for t in (row or {}).get("tentacles") or []:
            bound.add(t)
    out = {"bound": len(bound)}
    if CR is not None:
        caps = list(getattr(CR, "BENIGN_CAPS", {}).keys())
        out["caps_total"] = len(caps)
        out["caps_bound"] = sum(1 for c in caps if c in bound)
        out["caps_missing"] = out["caps_total"] - out["caps_bound"]
    return out


def _memory_state() -> dict:
    try:
        from .tools import memory_sync as MS
        v = MS.version() or {}
        return {"version": v.get("version"), "count": v.get("count"),
                "head": v.get("h"), "at": v.get("at")}
    except Exception as e:  # noqa: BLE001
        return {"error": "%s: %s" % (type(e).__name__, str(e)[:80])}


def _blueprint_state() -> dict:
    d = STATE / "blueprints"
    if not d.is_dir():
        return {"id": "", "approved": False}
    cands = [p for p in d.glob("*.json")
             if not p.name.endswith((".approved.json", ".mindmap.json", ".revise.json", ".stuck.json"))]
    if not cands:
        return {"id": "", "approved": False}
    p = max(cands, key=lambda x: x.stat().st_mtime)
    b = _read_json(p, {}) or {}
    tasks = b.get("tasks") or []
    done = sum(1 for t in tasks if str((t or {}).get("status")) in ("done", "ok"))
    return {"id": p.stem, "tasks": len(tasks), "done": done,
            "approved": (d / (p.stem + ".approved.json")).is_file(),
            "revise": len((_read_json(d / (p.stem + ".revise.json"), {}) or {}).get("items") or [])}


def _dh_state() -> dict:
    try:
        from gbt_allinone import dh_omni_loop as DL
        ctl = DL.CONTROL
        return {"action": ctl.action, "phase": round(time.time() - ctl.started, 3) if ctl.started else 0,
                "err": round(ctl.last_err, 4), "omni": bool((ctl.omni or {}).get("plugged")),
                "hand": (ctl.hand or {}).get("pose") or ""}
    except Exception as e:  # noqa: BLE001
        return {"error": "%s: %s" % (type(e).__name__, str(e)[:80])}


def _omni_domains() -> dict:
    try:
        from . import omni_plug as OP
        from .security import policy as P
        snap = OP.run(op="sockets") or {}
        plugged = snap.get("插着") or {}
        kinds = list(OP.SOCKET_KINDS)
        counts = {k: 0 for k in kinds}
        for v in plugged.values():
            k = str((v or {}).get("kind") or "")
            if k in counts:
                counts[k] += 1
        keys = {env: bool(os.environ.get(env)) for env in
                ("GBT_LLM_API_KEY", "ABLITERATION_API_KEY", "OPENAI_API_KEY", "DEEPSEEK_API_KEY")}
        try:
            import certifi
            ca = bool(certifi.where()) and os.path.isfile(certifi.where())
        except Exception:  # noqa: BLE001
            ca = False
        return {"kinds": len(kinds), "plugged": counts, "sockets": len(plugged),
                "keys": sum(1 for v in keys.values() if v), "ca": ca,
                "trusted": bool(P.is_trusted()),
                "full_open": (os.environ.get("GBT_OMNI_FULL_OPEN") == "1")}
    except Exception as e:  # noqa: BLE001
        return {"error": "%s: %s" % (type(e).__name__, str(e)[:80])}


def _system_state() -> dict:
    ps = _psutil()
    out = {}
    if ps is not None:
        try:
            out["cpu"] = round(ps.cpu_percent(interval=None), 2)
            vm = ps.virtual_memory()
            out["ram"] = round(vm.percent, 2)
            out["ram_used_mb"] = int(vm.used / 1024 / 1024)
            du = ps.disk_usage(str(ROOT.drive or "C:\\"))
            out["disk_free_gb"] = round(du.free / 1e9, 2)
            out["procs"] = len(ps.pids())
            out["boot_s"] = int(time.time() - ps.boot_time())
        except Exception as e:  # noqa: BLE001
            out["error"] = str(e)[:100]
    else:
        try:
            import shutil
            out["disk_free_gb"] = round(shutil.disk_usage(str(ROOT)).free / 1e9, 2)
            out["cpu"] = None
            out["ram"] = None
        except Exception:  # noqa: BLE001
            pass
    return out


# ── 重活叠加（2026-11-28 加）──────────────────────────────────────────────
# 由来（实测时间窗）：两次 0x50 蓝屏前，机器上同时跑着**两类重活** ——
#   13:13 前：t2v 出片/锁脸（`state/t2v/ep01/cut25_locked.mp4` 13:09:47、`cut26_lowcos.mp4` 13:11:45）
#   13:26 前：heartbeat 定时轮（`state/heartbeat/scan-20261128-132501.json`）
# 这只是**相关**，不是因果（没有 dump 就不能定因，别越线）。但"多路重活叠加"本身是
# **可观测、可预警**的：把它变成监控里的一格，下次叠加时先看到，而不是事后看 mtime 考古。
# 判红只在**≥2 类同时存在**时（单类重活是正常干活，不该红）。
HEAVY_KINDS = {
    "t2v": ("batch_t2v", "face_lock", "cut", "t2v"),
    "render": ("ffmpeg", "ffprobe", "remotion", "chrome-headless"),
    "sr": ("realesrgan",),
    "heartbeat": ("heartbeat", "duty_patrol", "domain_heartbeat"),
    "train": ("gen_corpus", "train", "cl.exe", "nvcc"),
}

# 🔴 外壳进程不算重活（2026-11-28 实测抓到的假阳性）：`pwsh.exe` / `DSH NEXT.exe` 的**命令行里
# 只是"提到"了 ffmpeg、heartbeat 这些词**（比如启动命令文本），它们自己并不干活。
# 实测证据：真起一个 ffmpeg + 一个 python 后，`by_kind` 里出现的是
#   render=["pwsh.exe","DSH NEXT.exe"] · heartbeat=["pwsh.exe","DSH NEXT.exe"]，真干活的 ffmpeg 反而不在列
# ⇒ 先把外壳进程剔掉，再看名字与命令行的匹配。这样"叠加"才代表真的两路在算，而不是两段命令文本。
HEAVY_WRAPPER_NAMES = {
    "pwsh.exe", "powershell.exe", "powershell_ise.exe", "cmd.exe", "conhost.exe",
    "windowsterminal.exe", "dsh next.exe", "windows terminal.exe", "bash.exe", "wsl.exe",
    "openconsole.exe",
}


def _heavy_from_procs(rows) -> dict:
    """从 [(name, cmdline)] 判"哪几类重活在跑"。**纯函数**，方便拿假数据钉判据。"""
    seen = {}
    for name, cmd in rows:
        lname = (name or "").strip().lower()
        if lname in HEAVY_WRAPPER_NAMES:
            continue                       # 外壳进程只"提到"工具名，不算在跑
        blob = (lname + " " + (cmd or "")).lower()
        for kind, needles in HEAVY_KINDS.items():
            if any(n.lower() in blob for n in needles):
                seen.setdefault(kind, []).append((name or "?")[:40])
    kinds = sorted(seen)
    return {"heavy_n": sum(len(v) for v in seen.values()),
            "heavy_kinds": kinds,
            "overlap": len(kinds) >= 2,
            "why": "" if len(kinds) < 2 else "重活叠加：%s" % "+".join(kinds),
            "by_kind": {k: v[:3] for k, v in seen.items()}}


def _heavy_state() -> dict:
    """现读进程表判重活叠加；取不到就如实标 ok=False（不拿空集当"没有"）。"""
    ps = _psutil()
    if ps is None:
        return {"ok": True, "available": False,
                "note": "psutil 不可用：读不到进程表（不冒充'没有重活'）"}
    rows = []
    me = os.getpid()
    try:
        for p in ps.process_iter(["name", "cmdline"]):
            try:
                if p.pid == me:
                    continue          # 🔴 自己不算：本模块的命令行里就写着 ffmpeg/t2v 这些词
                info = p.info or {}
                cmd = info.get("cmdline") or []
                rows.append((info.get("name") or "", " ".join(cmd) if isinstance(cmd, list) else str(cmd)))
            except Exception:  # noqa: BLE001
                continue
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(e).__name__, str(e)[:100])}
    out = _heavy_from_procs(rows)
    out["ok"] = not out["overlap"]          # 叠加 ⇒ 这一格红（单类重活不红）
    out["available"] = True
    return out


def _files_state() -> dict:
    files = {
        "settings": STATE / "app-settings.json",
        "bindings": STATE / "asset_bindings.json",
        "ledger": STATE / "asset_bindings.jsonl",
        "moments": STATE / "moments.json",
        "console_data": ROOT / "state" / "console-data.js",
        "dh_rerig": STATE / "hd" / "rerig" / "dh-tentacle-rerig.glb",
    }
    return {k: _stat_file(p) for k, p in files.items()}


def _lines_state() -> dict:
    try:
        from . import omni_lines as _L
        r = _L.sample()
        ch = r.get("changed") or []
        return {"watched": r.get("watched"), "edges": r.get("edges"),
                "routes": r.get("routes"), "changed": len(ch),
                "last_path": (ch[-1]["path"] if ch else ""),
                "last_related": (ch[-1]["related_count"] if ch else 0),
                "at": r.get("at")}
    except Exception as e:  # noqa: BLE001
        return {"error": "%s: %s" % (type(e).__name__, str(e)[:80])}


def _proactive_state() -> dict:
    try:
        from . import proactive as P
        s = P.status()
        return {"running": s.get("running"), "counts": s.get("counts"),
                "tickets": len(s.get("tickets") or []), "last_error": s.get("last_error")}
    except Exception as e:  # noqa: BLE001
        return {"error": "%s: %s" % (type(e).__name__, str(e)[:80])}


def _tentacle_live() -> dict:
    """触手本体读数 —— 监控的**主视角**（2026-11-06 主人令：「监控使用触手来精准监控」）。

    为什么不重扫：`trunk_cover op=scan` 实测 7.6s（2928 文件 + AST 解析），
    塞进 2.5s 轮询会互相踩。这里只读它上一次落盘的 `state/trunk-cover.json`，
    并带上 `scanned_at` + `stale` 阈值位 —— 旧读数必须自己会说「我旧了」，不许假装实时。

    实测成本（本机 2026-11-06）：`coverage` 0.10s · `self_diagnose` 0.23s · 读缓存 <5ms。
    失败一律落 `error` 字段，不抛 —— 监控炸掉比监控不到更糟。
    """
    out: dict = {}
    cov = {}
    diag = {}
    try:
        from .tentacle import bridge as TB
        cov = TB.coverage() or {}
        diag = TB.self_diagnose() or {}
    except Exception as e:                                        # noqa: BLE001
        out["error"] = "%s: %s" % (type(e).__name__, str(e)[:80])
    if cov:
        out.update({
            "domains": cov.get("total_domains"),
            "actions_used": cov.get("total_tentacle_methods_used"),
            "actions_covered": cov.get("covered_actions"),
            "uncovered": cov.get("uncovered_count"),
            "coverage_pct": cov.get("intent_coverage_pct"),
            "eye_ready": bool(cov.get("eye_ready")),
            "per_domain": {k: (v or {}).get("methods")
                           for k, v in (cov.get("coverage") or {}).items()},
        })
    if diag:
        deps = diag.get("deps") or {}
        out.update({
            "grab_ok": bool(diag.get("grab_ok")),
            "eye_error": diag.get("eye_error"),
            "methods": diag.get("manifest_methods"),
            "deps_missing": sorted(k for k, v in deps.items()
                                   if not (v or {}).get("ok")),
        })
    tc = _read_json(STATE / "trunk-cover.json", {}) or {}
    if tc:
        age = None
        try:
            age = round(time.time() - (STATE / "trunk-cover.json").stat().st_mtime, 1)
        except Exception:  # noqa: BLE001
            age = None
        out["files"] = {
            "total": tc.get("files"),
            "owned": tc.get("owned"),
            "support": tc.get("support"),
            "core": tc.get("core"),
            "orphan": tc.get("orphan_n"),
            "caps": tc.get("caps"),
            "caps_with_owner": tc.get("caps_with_owner"),
            "cap_coverage": tc.get("cap_coverage"),
            "states": tc.get("states"),
            "scanned_at": tc.get("at"),
            # 不许把「会自己走的秒数」放进被 diff 的快照：每次轮询都 +0.1s，
            # 会把台账刷成一堆无意义变化（与 `omni_plug` 的 status 空行同类）。
            # 只报一个稀疏阈值位；精确年龄由前端拿 scanned_at 现算。
            "stale": bool(age is not None and age > 86400),
        }
        out["healthy"] = bool(
            (tc.get("orphan_n") == 0)
            and ((tc.get("cap_coverage") or 0) >= 0.99)
            and out.get("uncovered") == 0
            and out.get("eye_ready")
        )
    return out


def _collect() -> dict:
    """**只采不写**：读一遍所有域，组装快照。

    2026-11-28 拆出来的理由：`sample()` 会推进 `LAST` / `HISTORY` / 事件台账，
    而 `drift()`（与固化基线比"谁消失了"）必须是**只读**的——
    拿一个会改状态的采样器去比对，等于"量一次就动一次"，读数本身就不可复现。
    采什么、怎么算，`sample()` 与 `drift()` 用同一份，口径不会漂。
    """
    now = time.time()
    return {
        "at": round(now, 3),
        "system": _system_state(),
        "heavy": _heavy_state(),
        "omni": _omni_domains(),
        "memory": _memory_state(),
        "tentacle": {**_count_bindings(), **_tentacle_coverage(),
                     **_tentacle_live()},
        "blueprint": _blueprint_state(),
        "files": _files_state(),
        "dh": _dh_state(),
        "lines": _lines_state(),
        "proactive": _proactive_state(),
    }


def sample() -> dict:
    """读一遍所有域；与上次做逐字段 diff（并写事件台账）。"""
    now = time.time()
    snap = _collect()
    with LOCK:
        prev = LAST.get("snap")
        LAST["snap"] = snap
        LAST["at"] = now
        changes = _diff(prev, snap, "") if prev else []
        HISTORY.append(snap)
        if len(HISTORY) > MAX_HISTORY:
            del HISTORY[: len(HISTORY) - MAX_HISTORY]
        if changes:
            rec = {"at": snap["at"], "changes": changes}
            EVENT_RING.append(rec)
            if len(EVENT_RING) > 500:
                del EVENT_RING[: len(EVENT_RING) - 500]
            try:
                EVENTS.parent.mkdir(parents=True, exist_ok=True)
                with EVENTS.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            except Exception:  # noqa: BLE001
                pass
        return {"snap": snap, "changes": changes,
                "history": len(HISTORY), "events": len(EVENT_RING)}


def _diff(a, b, prefix=""):
    out = []
    if a is None:
        return out
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a.keys()) | set(b.keys())):
            if k == "at":
                continue
            path = (prefix + "." + k) if prefix else k
            if k not in a:
                out.append({"path": path, "from": None, "to": b[k], "kind": "added"})
            elif k not in b:
                out.append({"path": path, "from": a[k], "to": None, "kind": "removed"})
            else:
                out.extend(_diff(a[k], b[k], path))
        return out
    try:
        if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
            if abs(float(b) - float(a)) > 1e-9:
                return [{"path": prefix, "from": a, "to": b,
                         "delta": round(float(b) - float(a), 4), "kind": "changed"}]
            return []
        if str(a) != str(b):
            return [{"path": prefix, "from": a, "to": b, "kind": "changed"}]
    except Exception:  # noqa: BLE001
        pass
    return out


def monitor(force: bool = True) -> dict:
    if force or LAST.get("snap") is None:
        r = sample()
    else:
        with LOCK:
            r = {"snap": LAST.get("snap"), "changes": [], "history": len(HISTORY)}
    snap = r["snap"]
    recent = EVENT_RING[-12:]
    return {"ok": True, "sampled_at": snap["at"], "domains": snap,
            "changes": r["changes"], "recent": recent,
            "history": r.get("history", len(HISTORY)),
            "summary": {
                # 域数**现算**，不写死：2026-11-28 加 `heavy` 那一格时，写死的 8 立刻变成谎报。
                "domains": len([k for k in snap if k != "at"]),
                "changes": len(r["changes"]),
                "recent_events": len(EVENT_RING),
            }}


# ── 默认跟随万能插同步（主人令 2026-11-28：「多域监控默认跟追万能插同步固化」）──
# 病根：本模块此前**没有任何 Python 调用方**（全仓只有 omni_lines 的一行文件清单提过它），
# 页面要轮询才有读数 ⇒ 实际靠人喊。这里把它焊进万能插唯一门 `universal_plug.capability()`：
# 每次经万能插派发完，自动同步采样一次并把读数固化成台账 + 基线，不需要任何人提醒。
# 落点走统一 store 基址（`_paths.STORE_DIR`，`GBT_STORE_DIR` 可隔离）——
# 台账属"固化产物"，测试必须落临时区，不许写生产账。
SYNC_LAST = {"at": 0.0, "result": None}
DEFAULT_SYNC_INTERVAL_S = 20.0                   # 节流：20s 内只真采一次（热采样实测 ~0.09s/次）


def _sync_paths() -> tuple[Path, Path]:
    """(台账, 基线) 两个落点；store 基址动态解析，尊重 GBT_STORE_DIR。"""
    try:
        from ._paths import STORE_DIR as _STORE
    except Exception:  # noqa: BLE001
        _STORE = STATE
    base = Path(_STORE) / "monitor"
    return base / "sync.jsonl", base / "baseline.json"


def _sync_enabled() -> tuple[bool, str]:
    """默认开；GBT_MONITOR_SYNC=0/off/false 才关（关掉要说明是显式关的）。"""
    raw = str(os.environ.get("GBT_MONITOR_SYNC", "1")).strip().lower()
    if raw in ("0", "off", "false", "no"):
        return False, "GBT_MONITOR_SYNC=%s 显式关闭" % raw
    return True, ""


def _sync_interval() -> float:
    try:
        return float(os.environ.get("GBT_MONITOR_SYNC_S", DEFAULT_SYNC_INTERVAL_S))
    except Exception:  # noqa: BLE001
        return DEFAULT_SYNC_INTERVAL_S


def _red_domains(snap: dict) -> list:
    """挑出"红"的域。判据取各域自己的自评字段，不另发明标准：

    `ok is False` / `healthy is False` / `stale is True` / `uncovered > 0` / `eye_ready is False`。
    取不到自评字段的域不判红（不拿"我没看懂"当"它坏了"）。
    """
    red = []
    for name, dom in (snap or {}).items():
        if name == "at" or not isinstance(dom, dict):
            continue
        why = []
        if dom.get("ok") is False:
            why.append("ok=False")
        if dom.get("healthy") is False:
            why.append("healthy=False")
        if dom.get("stale") is True:
            why.append("stale=True")
        if isinstance(dom.get("uncovered"), (int, float)) and dom.get("uncovered") > 0:
            why.append("uncovered=%s" % dom.get("uncovered"))
        if dom.get("eye_ready") is False:
            why.append("eye_ready=False")
        if why:
            red.append({"domain": name, "why": ",".join(why)})
    return red


def _ledger_lines(p: Path) -> int:
    try:
        with p.open("r", encoding="utf-8") as f:
            return sum(1 for _ in f)
    except Exception:  # noqa: BLE001
        return 0


def sync(force: bool = False, interval_s: float | None = None) -> dict:
    """多域监控的**默认同步入口**：采样 → 判红 → 固化台账/基线。

    给 `universal_plug.capability()` 每次用完调用（节流防拖慢）。
    回执口径：被节流时 `skipped=True` 并给 `age_s`（**不假装刚采过**）；
    真采样失败就 `ok=False` + `error`（fail-closed，不返回一个好看的空壳）。
    """
    enabled, why_off = _sync_enabled()
    if not enabled:
        return {"ok": True, "skipped": True, "disabled": True, "why": why_off}
    iv = _sync_interval() if interval_s is None else float(interval_s)
    now = time.time()
    if not force and SYNC_LAST.get("result") and (now - SYNC_LAST["at"]) < iv:
        r = dict(SYNC_LAST["result"])
        r.update({"skipped": True, "age_s": round(now - SYNC_LAST["at"], 2),
                  "note": "距上次真采样不足 %ss，沿用上次读数（不是刚采的）" % iv})
        return r
    try:
        m = monitor(force=True)
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "skipped": False,
                "error": "%s: %s" % (type(e).__name__, str(e)[:160])}
    snap = m["domains"]
    red = _red_domains(snap)
    ledger_p, baseline_p = _sync_paths()
    rec = {
        "at": snap["at"],
        "domains_n": m["summary"]["domains"],
        "changes_n": len(m["changes"]),
        "changes": m["changes"][:20],
        "red": red,
        "source": "universal_plug",
    }
    try:
        ledger_p.parent.mkdir(parents=True, exist_ok=True)
        with ledger_p.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        baseline_p.write_text(json.dumps(
            {"at": snap["at"], "domains": snap, "red": red}, ensure_ascii=False),
            encoding="utf-8")
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "skipped": False,
                "error": "采样成功但固化失败：%s: %s" % (type(e).__name__, str(e)[:140]),
                "domains_n": m["summary"]["domains"]}
    out = {"ok": True, "skipped": False,
           "sampled_at": snap["at"],
           "domains_n": m["summary"]["domains"],
           "changes_n": len(m["changes"]),
           "red": red,
           "ledger_lines": _ledger_lines(ledger_p),
           "ledger": str(ledger_p)}
    SYNC_LAST["at"], SYNC_LAST["result"] = now, out
    return out


def drift(top: int = 20) -> dict:
    """与**上次固化基线**比：谁新增、谁**消失**、谁变了、有没有新红。

    为什么要有它：`sync()` 已经把基线落盘，但**只落不比** —— 等于把"变了没、少了啥"
    留给人肉回忆。主人给的口径是「哪怕是细微的变化都能发现」，而**消失比新增更该查**：
    东西不见了不会自己喊。

    三条纪律：
      ① **只读**：用 `_collect()` 而不是 `sample()` —— 不推进 `LAST/HISTORY`、不写事件台账，
         免得"量一次就动一次"，读数不可复现；
      ② 基线不存在就如实说 `available=False`，不拿空结果冒充"没变化"；
      ③ 判词只有两种：`DRIFT` / `ALIGNED`，外加 `new_red` 单列（老红不算新变化，但照样报）。
    """
    _, baseline_p = _sync_paths()
    if not baseline_p.exists():
        return {"ok": True, "available": False,
                "note": "还没有基线：经万能插跑一次（capability 会自动落），"
                        "或 run(op='monitor_sync', force=True)"}
    try:
        base = json.loads(baseline_p.read_text(encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "available": False,
                "error": "基线读不出来：%s: %s" % (type(e).__name__, str(e)[:120])}
    if not isinstance(base, dict) or not isinstance(base.get("domains"), dict):
        return {"ok": False, "available": False, "error": "基线结构不对（缺 domains）"}
    cur = _collect()
    changes = _diff(base["domains"], cur, "")
    added = [c for c in changes if c.get("kind") == "added"]
    removed = [c for c in changes if c.get("kind") == "removed"]
    changed = [c for c in changes if c.get("kind") == "changed"]
    red = _red_domains(cur)
    old_red = [r for r in (base.get("red") or []) if isinstance(r, dict)]
    new_red = [r for r in red if r not in old_red]
    base_at = float(base.get("at") or 0)
    return {"ok": True, "available": True,
            "baseline_at": base.get("at"), "now_at": cur["at"],
            "age_s": round(max(0.0, cur["at"] - base_at), 1),
            "counts": {"added": len(added), "removed": len(removed),
                       "changed": len(changed), "red": len(red), "new_red": len(new_red)},
            "added": added[:top], "removed": removed[:top], "changed": changed[:top],
            "red": red, "new_red": new_red,
            "verdict": "DRIFT" if (changes or new_red) else "ALIGNED",
            "rule": "removed（消失）比 added 更该查；只读比对，不写台账"}
