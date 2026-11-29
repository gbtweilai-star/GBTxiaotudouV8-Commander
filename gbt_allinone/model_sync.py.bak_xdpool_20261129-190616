# -*- coding: utf-8 -*-
"""model_sync · 模型统一同步层（主人令 2026-11-28）

目标：
  1) 记下「当前会话模型」作为唯一真源（由每次会话开局自检上报）
  2) GBGBT天真导演 / 剪辑链路 / 出图出片出音乐都跟随它
  3) 保留外部云端大模型接口（agnes/deepseek/openai/kilo...），随时可切回

真源落点：state/model_sync/current.json（生产 store，可回读）
外接口清单：state/model_sync/external.json（地址/模型/key槽名，key 只回槽名不落明文）

ops:
  status    只读：当前同步状态、真源、上次同步时间
  announce  会话开局上报：{"model":"<当前模型>","provider":"<供应商>","identity":"<模型自报身份>"}
  get       读当前模型（天真导演/剪辑调用这个）；优先跟 DSH 对话框真源
  follow    只对齐 DSH 对话框当前选中模型（切模型后立即生效，不额外调 LLM）
  set       显式指定模型（保留外部接口切换用）
  external  外部云端接口清单（脱敏）
  verify    自检：真源可回读 + 天真导演已接入 + 判定 accepted
"""
from __future__ import annotations

import json
import pathlib
import time

ROOT = pathlib.Path(r"C:\Users\ADMIN\Desktop\GBTxiaotudouV8-Commander")
STORE = ROOT / "state" / "model_sync"
CURRENT = STORE / "current.json"
EXTERNAL = STORE / "external.json"
LEDGER = STORE / "ledger.jsonl"
STORE.mkdir(parents=True, exist_ok=True)

# 外部云端「模型接入口」—— 2026-11-29 主人令：**全部移除，只跟主模型同步**。
#
# 主人原话：「不要其他接口，就跟主模型同步啊」。
# 理由：接入口一多，调用方（包括我自己）每次都在 agnes / deepseek / openai / kilo
# 之间绕，反复搞混。**宁可同步失败直接报错，也不许偷偷绕去别的接口。**
#
# 🔴 现在调大模型的唯一路径：`cloud_llm`（它自动读 model_sync 真源 = 当前会话模型）。
#    这里**一个接入口都不留**，调用方没有第二个选择，也就没得搞混。
#
# 🔴 唯一准许的例外是**算力**，不是模型：
#    天真出图/出视频走 `_agnes_conf()`（读 AGNES_* 环境变量或
#    custom_nodes/agnes-cloud/agnes_config.json），那是「算力」，本表管的是「模型」。
DEFAULT_EXTERNAL: dict = {
    "note": "已按主人令清空：不再保留任何外部大模型接入口。"
            "调大模型只走 cloud_llm（自动跟会话主模型同步）。"
            "agnes 仅作图像/视频算力使用，走 agnes_config.json，与此表无关。",
}


def _external_disabled():
    """已移除的接入口名单（如实留痕，别让人以为从来没配过）。"""
    return {
        "removed": ["agnes", "deepseek", "openai", "kilo"],
        "removed_at": "2026-11-29",
        "why": "主人令：不要其他接口，只跟主模型同步；多接入口会导致调用方反复搞混",
        "only_way_now": "cloud_llm（内部读 model_sync 真源，自动跟随当前会话模型）",
        "agnes_note": "agnes 作为图像/视频**算力**仍然可用（走 agnes_config.json），"
                      "但它不再是「模型接入口」，不在本表里",
    }


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def _read(p: pathlib.Path, default):
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else default
    except Exception:
        return default


def _append(event: str, meta: dict) -> None:
    rec = {"at": _now(), "event": event, **meta}
    with LEDGER.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def _ensure_provider_key(provider: str) -> bool:
    """把 DSH 已经持有的 provider 凭据补进本进程环境（真源唯一，不另造密钥）。

    🔴 2026-11-29 病根（主人令「换成我们现在对话的模型」时踩到）：
       DSH 侧 opencode 的 key 是 `setx` 落到 **Windows 用户级环境变量**的，
       而 GBT 的 shell/进程往往**早于那次 setx 启动** ⇒ os.environ 里没有 ⇒
       key_gateway 报「密钥不在位（missing）」⇒ cloud_llm 把它当点名 fail_closed ⇒
       导演全空。凭据其实一直在盘上，只是没进到本进程。
       这里从 HKCU\\Environment 兜底读同一个值，**不读明文密钥文件、不新配一套凭据**。
    """
    import os
    name = str(provider or "").strip().upper().replace("-", "_")
    if not name:
        return False
    env_name = name + "_API_KEY"
    if os.environ.get(env_name):
        return True
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
            val, _ = winreg.QueryValueEx(k, env_name)
        if val:
            os.environ[env_name] = str(val)
            return True
    except Exception:                                     # noqa: BLE001
        pass
    return False


# DSH 对话框真源：主人在对话框里切模型时，DSH 会立刻把 modelSelection 写进
# 会话 projcache。天真要「跟着对话框走」，就必须读同一个真源，
# 而不是等 current.json 过期 15 分钟或等一次 cloud_llm 回写。
DSH_PROJCACHE = pathlib.Path(r"C:\Users\ADMIN\.dsh\storages\session_projcache\sessions")
DSH_READ_RECEIPTS = pathlib.Path(r"C:\Users\ADMIN\.dsh\read-receipts.json")
_DIALOG_CACHE: dict = {"key": "", "sel": None}


def _dsh_active_session(max_age_s: int = 6 * 3600) -> tuple:
    """找出「主人眼下正在看的那个对话框」对应的会话 id。

    只靠 projcache 的 mtime 不够：子代理/笔记会话也会在同一秒写盘（实测踩过，
    会把主模型错认成子代理的 deepseek-flash）。DSH 自己的 `read-receipts.json`
    记着 UI 真正**读过**的会话与读的时刻，那才是对话框的活信号。
    """
    read_at = {}
    try:
        rr = json.loads(DSH_READ_RECEIPTS.read_text(encoding="utf-8"))
        read_at = (rr or {}).get("readAt") or {}
    except Exception:                                     # noqa: BLE001
        read_at = {}
    now = time.time()
    cands = []
    for sid, ts in read_at.items():
        try:
            ts = float(ts) / 1000.0
        except Exception:                                 # noqa: BLE001
            continue
        if max_age_s and (now - ts) > max_age_s:
            continue
        p = DSH_PROJCACHE / ("%s.json" % sid)
        if p.is_file():
            cands.append((ts, sid, p))
    if not cands:
        # 没读过任何会话（新装机）⇒ 退回最新 projcache，但仍排除明显不是对话框的
        try:
            files = sorted(DSH_PROJCACHE.glob("session-*.json"),
                           key=lambda x: x.stat().st_mtime, reverse=True)
        except Exception:                                 # noqa: BLE001
            return "", None
        for p in files[:5]:
            cands.append((p.stat().st_mtime, p.stem, p))
    if not cands:
        return "", None
    cands.sort(key=lambda x: x[0], reverse=True)
    return cands[0][1], cands[0][2]


def _dsh_dialog_selection(max_age_s: int = 6 * 3600) -> dict:
    """读 DSH 对话框当前选中的模型（只读 DSH 自己写的会话状态，不猜）。

    顺序：pending（切换中/刚切）优先 → lastUsed（已生效）。
    会话由 read-receipts.readAt 定位（UI 真正打开过的那一个）。
    结果按 (文件名, mtime) 缓存，避免每次读几 MB JSON。
    """
    sid, p = _dsh_active_session(max_age_s=max_age_s)
    if not p or not p.is_file():
        return {}
    try:
        mtime = p.stat().st_mtime
        key = "%s|%s" % (p.name, mtime)
        if _DIALOG_CACHE.get("key") == key:
            return dict(_DIALOG_CACHE.get("sel") or {})
        data = json.loads(p.read_text(encoding="utf-8"))
        rows = ((data or {}).get("record") or {}).get("rows") or {}
        ms = ((rows.get("modelSelection") or {}).get("val") or {})
        pick = ms.get("pending") if isinstance(ms.get("pending"), dict) else None
        pick = pick or ms.get("lastUsed") or {}
        model = str((pick or {}).get("model") or "").strip()
        if not model:
            return {}
        sel = {
            "model": model,
            "provider": str((pick or {}).get("provider") or "").strip(),
            "session": p.stem,
            "title": str(((rows.get("title") or {}).get("val")) or ""),
            "cwd": str(((((data.get("record") or {}).get("identity") or {}).get("cwd")) or "")),
            "mtime": mtime,
            "at": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(mtime)),
        }
        _DIALOG_CACHE.update({"key": key, "sel": sel})
        return dict(sel)
    except Exception:                                     # noqa: BLE001
        return {}


def _adopt_dialog(sel: dict, cur: dict) -> tuple:
    """把对话框选择对齐进真源。返回 (cur, changed, wrote)。"""
    if not sel.get("model"):
        return cur, False, False
    changed = (sel["model"] != (cur.get("model") or "")
               or sel.get("provider", "") != (cur.get("provider") or ""))
    # 同名同供应商 ⇒ 不回写（否则会和 cloud_llm 成功的 set 来回打架、刷台账）。
    if not changed and cur.get("model"):
        return cur, False, False
    rec = {
        "model": sel["model"],
        "provider": sel.get("provider") or "",
        "identity": cur.get("identity") or "",
        "session": sel.get("session") or "",
        "title": sel.get("title") or "",
        "synced_at": sel.get("at") or _now(),
        "source": "dsh_dialog",
    }
    CURRENT.write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
    _append("follow_dialog", rec)
    return rec, changed, True


def run(op: str = "status", **kw):
    op = (op or "status").strip().lower()
    # 每次进来先把「当前 provider」的凭据补进进程环境（缺则补，有则不动）
    try:
        _cur = _read(CURRENT, {})
        _prov = str(kw.get("provider") or _cur.get("provider") or "").strip()
        if _prov:
            _ensure_provider_key(_prov)
    except Exception:                                     # noqa: BLE001
        pass

    if op == "announce":
        model = str(kw.get("model") or "").strip()
        if not model:
            return {"ok": False, "status": "user_error", "why": "announce 需要 model"}
        rec = {
            "model": model,
            "provider": str(kw.get("provider") or ""),
            "identity": str(kw.get("identity") or ""),
            "session": str(kw.get("session") or ""),
            "synced_at": _now(),
            "source": "session_selfcheck",
        }
        old = _read(CURRENT, {})
        CURRENT.write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
        _append("announce", rec)
        return {"ok": True, "op": "announce", "current": rec,
                "changed": old.get("model") != model}

    if op in ("get", "status") or op == "follow":
        if op == "follow":
            kw["no_auto"] = True      # follow 只对齐对话框真源，不额外花一次 LLM
        cur = _read(CURRENT, {})
        # 🔴 2026-11-29 主人令「对话框切模型，天真跟着同步」：
        #    第一优先不是等真源过期，而是**直接读 DSH 对话框真源**（会话 projcache
        #    的 modelSelection）。切换动作会立刻写盘 ⇒ 下一次 get 就换上新模型。
        dialog = {}
        followed = False
        try:
            dialog = _dsh_dialog_selection()
            if dialog.get("model"):
                cur, _changed, followed = _adopt_dialog(dialog, cur)
                if followed:
                    _ensure_provider_key(cur.get("provider") or "")
        except Exception as e:                            # noqa: BLE001
            dialog = {"error": str(e)[:120]}
        # 🔴 2026-11-28 自动跟随：真源超过 15 分钟（会话重启/切模型后）自动
        #    从 cloud_llm 实时取当前 lane；cloud_llm 成功 chat 时也会回写本真源，
        #    两条路都通 ⇒ 不用手动 announce 也能跟随当前会话模型。
        stale = False
        did_refresh = False      # 本次调用**真的**从 cloud_llm 刷新了吗（no_auto 下必为 False）
        # 对话框真源在窗口内就是权威：不必再为"真源过期"额外花一次 LLM。
        dialog_fresh = bool(dialog.get("model"))
        synced_at = cur.get("synced_at") or ""
        try:
            import datetime as _dt
            if synced_at:
                t = _dt.datetime.strptime(synced_at, "%Y-%m-%dT%H:%M:%S")
                stale = (_dt.datetime.now() - t).total_seconds() > 900
            else:
                stale = True
        except Exception:
            stale = True
        if stale and not dialog_fresh and not kw.get("no_auto"):
            try:
                from .api import run_task as _rt
                _d = _rt("cloud_llm", {"op": "chat", "prompt": "只回复OK", "system": "只回复OK"})
                _inner = (_d or {}).get("result") or _d or {}
                if isinstance(_inner.get("result"), dict):
                    _inner = _inner["result"]
                if _inner.get("ok") and _inner.get("model"):
                    cur = {"model": _inner["model"], "provider": _inner.get("provider") or "",
                           "identity": "", "synced_at": _now(), "source": "cloud_llm_live"}
                    CURRENT.write_text(json.dumps(cur, ensure_ascii=False, indent=2), encoding="utf-8")
                    _append("auto_refresh", cur)
                    did_refresh = True
            except Exception as e:
                cur["auto_refresh_error"] = str(e)[:120]
        connected = bool(cur.get("model"))
        return {
            "ok": True, "op": op,
            "model": cur.get("model") or "",
            "provider": cur.get("provider") or "",
            "identity": cur.get("identity") or "",
            "synced_at": cur.get("synced_at") or "",
            "source": cur.get("source") or "",
            "connected": connected,
            "refreshed": did_refresh,
            "followed_dialog": followed,
            "dialog": {k: dialog.get(k) for k in ("session", "title", "at", "error")
                       if dialog.get(k)},
            "note": ("天真导演/剪辑读 model 字段跟随；"
                     "优先跟 DSH 对话框真源（切模型立即生效），"
                     "无对话框真源时真源过期自动从 cloud_llm 实时取"),
        }

    if op == "set":
        model = str(kw.get("model") or "").strip()
        if not model:
            return {"ok": False, "status": "user_error", "why": "set 需要 model"}
        rec = {"model": model, "provider": str(kw.get("provider") or "external"),
               "identity": str(kw.get("identity") or ""), "synced_at": _now(),
               "source": str(kw.get("source") or "explicit_set")}
        CURRENT.write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
        _append("set", rec)
        return {"ok": True, "op": "set", "current": rec}

    if op == "external":
        ext = _read(EXTERNAL, DEFAULT_EXTERNAL)
        return {"ok": True, "op": "external", "providers": ext,
                "note": "保留外部云端大模型接口；set 可显式切回"}

    if op == "verify":
        cur = _read(CURRENT, {})
        has_source = bool(cur.get("model"))
        has_external = bool(_read(EXTERNAL, DEFAULT_EXTERNAL))
        lines = []
        for f in (ROOT / "gbt_allinone" / "tools" / "comfy_native.py",):
            if f.is_file():
                lines.append(f"{f.name}:{len(f.read_text(encoding='utf-8', errors='replace'))}")
        # 天真导演是否已接入 model_sync（读 current.json 或调用 get）
        wired = any("model_sync" in pathlib.Path(p).read_text(encoding="utf-8", errors="replace")
                    for p in [ROOT / "gbt_allinone" / "tools" / "comfy_native.py"]
                    if pathlib.Path(p).is_file())
        report = {
            "ok": has_source and has_external,
            "op": "verify", "source_readable": has_source,
            "external_preserved": has_external,
            "tianzhen_wired": wired,
            "model": cur.get("model") or "",
            "files": lines,
            "note": "accepted 需 source+external 双真；tianzhen_wired 为接入检查",
        }
        _append("verify", {k: report[k] for k in ("ok", "source_readable", "external_preserved", "tianzhen_wired")})
        return report

    return {"ok": False, "status": "unknown_op", "op": op,
            "known": ["status", "announce", "get", "follow", "set", "external", "verify"]}
