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
  get       读当前模型（天真导演/剪辑调用这个）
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

# 外部云端接口（沿用已验活的供应商；key 只记槽名，不落明文）
DEFAULT_EXTERNAL = {
    "agnes": {"base": "https://apihub.agnes-ai.com/v1", "key_slot": "agnes_config.json",
              "models": ["agnes-3.0-flash", "agnes-image-2.5-flash", "agnes-video-2.5-flash"],
              "use": ["director", "image", "video"]},
    "deepseek": {"base": "https://api.deepseek.com/v1", "key_slot": "vault:deepseek",
                 "models": ["deepseek-chat"], "use": ["director", "tts_text"]},
    "openai": {"base": "https://api.openai.com/v1", "key_slot": "vault:openai",
               "models": ["gpt-4o-mini"], "use": ["director"]},
    "kilo": {"base": "kilo-gateway", "key_slot": "vault:kilo",
             "models": ["openrouter/free"], "use": ["director"]},
    "note": "key 只回槽名；真钥从 DPAPI 保险箱或 agnes_config.json 现取，不写本文件",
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


def run(op: str = "status", **kw):
    op = (op or "status").strip().lower()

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

    if op in ("get", "status"):
        cur = _read(CURRENT, {})
        # 🔴 2026-11-28 自动跟随：真源超过 15 分钟（会话重启/切模型后）自动
        #    从 cloud_llm 实时取当前 lane；cloud_llm 成功 chat 时也会回写本真源，
        #    两条路都通 ⇒ 不用手动 announce 也能跟随当前会话模型。
        stale = False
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
        if stale and not kw.get("no_auto"):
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
            except Exception as e:
                cur["auto_refresh_error"] = str(e)[:120]
        connected = bool(cur.get("model"))
        return {
            "ok": True, "op": op,
            "model": cur.get("model") or "",
            "provider": cur.get("provider") or "",
            "identity": cur.get("identity") or "",
            "synced_at": cur.get("synced_at") or "",
            "connected": connected,
            "refreshed": bool(stale and cur.get("source") == "cloud_llm_live"),
            "note": "天真导演/剪辑读 model 字段跟随；真源过期自动从 cloud_llm 实时取",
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
            "known": ["status", "announce", "get", "set", "external", "verify"]}
