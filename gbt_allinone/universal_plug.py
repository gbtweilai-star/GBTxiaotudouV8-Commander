# -*- coding: utf-8 -*-
# gbt-capability: gbt_universal_plug  ⛔ 开发者：自由的风 · GBT小土豆V8 · 永久钢印
"""GBT万能插 · 动态接口融合层（没有固定插座 · 有连接点即自动生成接口并插入调用）。

## 主人原话（2026-11-26）
「把能力全部整合融入触手实现真正的万能插能力，改名GBT万能插，
 没有固定插座，只要有接口和连接点他都能自动识别生成接口插入使用调用和操控」

## 这一层补的是什么（不另起炉灶）
现成链路**已有**且复用，本层只补"持久化 + 自动生成接口 + 触手可见"三环：

  ┌───────────── 已有（复用，不改）─────────────┐
  │ tools/omni_adapter.classify()  现场判类        │  ← 识别（纯分析）
  │ tools/omni_adapter.execute()   现场生成适配器  │  ← 生成接口 + 执行
  │ run_task("omni_plug", op=universal)  唯一门    │  ← 执行入口（门照旧）
  │ policy.py omni_plug 分支：现场判类挂作用域     │  ← 安全门（fail-closed）
  │ tentacle/bridge.call_capability() 触手回主门   │  ← 触手调用
  └──────────────────────────────────────────────┘

  ┌───────────── 本层新增（补齐缺口）─────────────┐
  │ ① port 登记：给任意连接点 → classify → 生成     │
  │    接口描述符（ops 签名）→ **落盘持久化**        │  ← "插上去"要持久，不能只在进程里
  │ ② 动态能力位：每个已插 port 暴露 schema/        │
  │    status/invoke，触手能发现并 call_capability   │  ← "融入触手"
  │ ③ 自动识别：autoconnect 扫连接点，能插的都插上   │  ← "自动识别生成接口插入"
  └──────────────────────────────────────────────┘

## 三条纪律（与 omni_plug 逐字同源，绝不放松）
  ① **门照旧**：本层不执行任何真动作，invoke 一律转 run_task("omni_plug")，
     由 policy 现场判类挂作用域；本层绕门 = 开后门，绝不允许。
  ② **落盘不落密**：port 描述符只存 target/类/op 签名；凭据只写环境变量**引用名**，
     绝不回显原文。
  ③ **如实报缺**：认不出的连接点标 unknown、执行器没接的标 not_wired，
     不伪造"插上就能用"。

## op
  schema        接口契约（只读、零作用域）
  plug          登记一个连接点：target→classify→生成接口描述符→落盘
  unplug        拔掉一个连接点
  ports/list    列出所有已插连接点及其接口签名
  describe      看某个连接点的接口描述符
  invoke        **经 run_task("omni_plug")** 调用已插连接点的某个 op（门照旧）
  dispatch      兼容入口：把既有 omni_plug payload 经唯一门转发（旧能力不丢，供路由器统一挂 GBT万能插）
  parallel      触手并发执行：[{kind,payload},...] → 大脑执行层线程池（每项仍过 run_task 唯一门，门照旧）
  autoconnect   现场扫可插面，把能识别的都登记上（只登记，不执行）
  verify        判据自检
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
_STATE = _ROOT / "state" / "universal_plug"
_PORTS = _STATE / "ports.json"
MAX_PORTS = 64
NAME_RX = __import__("re").compile(r"^[a-z][a-z0-9_]{1,47}$")

# 每个 kind 能暴露的动词（= 自动生成的"接口"）；execute 支持的才列，不列没实现的。
_KIND_OPS = {
    "http": ("get",),
    "tcp": ("probe",),
    "path": ("read", "stat", "view"),
    "dir": ("list", "stat"),
    "bin": ("exec", "stat"),
    "cmd": ("run",),
    "scheme": ("open",),
    "unix": ("connect",),
    # 🔴 2026-11-26：图片/视频用原生视觉皮层看（view=understand_image/understand_video），
    #   不再只是"认得出文件但没执行器"的空壳。
    "image": ("view",),
    "video": ("view", "watch"),
    # 🔴 2026-11-26：浏览器接管（CDP）—— 人类级操作要的是**真动作**，不是只读读数。
    #   click/type/scroll 这类会改页面状态 ⇒ 门在 browser_control（下游 policy 判，本层不绕）。
    "browser": ("open", "click", "type", "scroll", "key", "drag", "wait", "script"),
    "mcp": ("call",),   # 🔴 2026-11-26：融入 mcp_bridge 专门通道（转 mcp_call，门照旧）
    "ws": (),           # 认得出，执行器未接 —— 不假装能调
    "remote": (),       # 执行器未接
    "unknown": (),
}
# 执行器未接的种类：如实标，不冒充可用。mcp 已接（转 mcp_bridge），从缺口里移除。
_NOT_WIRED = frozenset({"ws", "remote", "unknown"})


class UniversalPlugError(ValueError):
    pass


def _load() -> dict:
    try:
        d = json.loads(_PORTS.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except Exception:                                              # noqa: BLE001
        return {}


def _save(ports: dict) -> None:
    _STATE.mkdir(parents=True, exist_ok=True)
    tmp = _PORTS.with_suffix(".tmp")
    tmp.write_text(json.dumps(ports, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, _PORTS)


def _adapter():
    """现场加载 tools/omni_adapter.py（与 omni_plug.py 同一姿势，不 import 两次真身）。"""
    import importlib.util as _iu
    ap = _iu.spec_from_file_location("_gbt_universal_adapter", _ROOT / "tools" / "omni_adapter.py")
    m = _iu.module_from_spec(ap)                                   # type: ignore[union-attr]
    ap.loader.exec_module(m)                                       # type: ignore[union-attr]
    return m


def _descriptor(name: str, target: str, info: dict) -> dict:
    """由 classify 结果**自动生成接口描述符**（这就是"生成接口"）。"""
    kind = str(info.get("kind") or "unknown")
    ops = list(_KIND_OPS.get(kind, ()))
    return {
        "name": name,
        "target": target,
        "kind": kind,
        "why": str(info.get("why") or "")[:200],
        "ops": ops,                       # 自动生成的可用动词
        "executor": "not_wired" if kind in _NOT_WIRED or not ops else "omni_plug",
        "plugged_at": time.time(),
        "signature": hashlib.sha256((kind + "|" + target).encode("utf-8")).hexdigest()[:12],
    }


def plug(target: str, name: str = "", **opts) -> dict:
    """登记一个连接点：任意 target → 自动识别 → 生成接口 → 落盘。不执行任何动作。"""
    tgt = str(target or "").strip()
    if not tgt:
        raise UniversalPlugError("需要 target（一个连接点：路径 / URL / 命令 / 端点）")
    info = _adapter().classify(tgt)
    ports = _load()
    nm = str(name or "").strip() or ("port_%s" % hashlib.sha256(
        tgt.encode("utf-8")).hexdigest()[:8])
    if not NAME_RX.match(nm):
        raise UniversalPlugError("name 只许小写字母开头 + 小写字母数字_（2..48）")
    if nm in ports and not opts.get("replace"):
        raise UniversalPlugError("连接点 %s 已插（replace=true 可覆盖）" % nm)
    if nm not in ports and len(ports) >= MAX_PORTS:
        raise UniversalPlugError("连接点已满（上限 %d）" % MAX_PORTS)
    d = _descriptor(nm, tgt, info)
    d["options"] = {k: v for k, v in opts.items() if k != "replace"}  # 不存敏感值由调用方自律；见文档
    ports[nm] = d
    _save(ports)
    return {"ok": True, "op": "plug", "port": d,
            "note": "已登记并生成接口（未执行）；真调用走 invoke，门由 omni_plug 现场判"}


def unplug(name: str) -> dict:
    ports = _load()
    nm = str(name or "")
    if nm not in ports:
        return {"ok": False, "error": "no_such_port", "name": nm}
    d = ports.pop(nm)
    _save(ports)
    return {"ok": True, "op": "unplug", "removed": nm, "port": d}


def describe(name: str) -> dict:
    ports = _load()
    d = ports.get(str(name or ""))
    if not d:
        return {"ok": False, "error": "no_such_port", "name": str(name or "")}
    return {"ok": True, "op": "describe", "port": d}


def ports() -> dict:
    ports_d = _load()
    return {"ok": True, "op": "ports", "count": len(ports_d), "max": MAX_PORTS,
            "ports": list(ports_d.values())}


def dispatch(payload: dict | None = None) -> dict:
    """保留底层既有 omni_plug 执行器的兼容总线：本层只转发，真执行仍走 omni_plug 唯一门。

    用于让 capability_router/其他入口统一以 GBT万能插为主执行器；不会重新解释或削减
    原 omni_plug payload，因此旧能力/插座/op 一个不丢，作用域仍由 policy 的 omni_plug 分支判。
    """
    p = dict(payload or {})
    if not p:
        return {"ok": False, "error": "missing_payload", "note": "dispatch 需要原 omni_plug payload"}
    from .api import run_task
    return run_task("omni_plug", p)


def parallel(tasks: list | None = None, *, max_workers: int | None = None) -> dict:
    """触手并发执行：一次派多根触手同时跑，**上限交给设备，代码不设天花板**。

    2026-11-28 主人令：「上线不要设限制，触手本身就是亿万数量，只要设备允许
    同时亿万触手同步执行都可以」。所以线程池 workers = 任务数（来多少开多少），
    不再沿用 brain_exec.execute 里的 min(8)；设备扛不住是设备的事，不由代码封顶。
    只有调用方**显式**传 max_workers 正整数才覆盖（逃生口，默认 None=不设限）。

    每项仍走 run_task 唯一门（门由各自 policy 判），本层只并派、不绕门、不削权限。
    按 (index, kind) 作 key，允许同名能力多位并发不互相覆盖。
    """
    items = [t for t in (tasks or []) if isinstance(t, dict)]
    if not items:
        return {"ok": False, "error": "missing_parallel",
                "note": "parallel 需要非空 tasks=[{kind,payload},...]"}
    bad = [i for i, t in enumerate(items) if not str(t.get("kind") or "").strip()]
    if bad:
        return {"ok": False, "error": "bad_parallel_item", "indexes": bad,
                "note": "每项都要有 kind（能力位名）"}
    # workers = 任务数（不设上限）；显式 max_workers 为正整数时按调用方要求覆盖
    try:
        mw = int(max_workers) if max_workers is not None else 0
    except Exception:                                              # noqa: BLE001
        mw = 0
    workers = mw if mw > 0 else len(items)

    import time as _t
    from concurrent.futures import ThreadPoolExecutor
    from .api import run_task
    t0 = _t.time()
    results: dict = {}
    with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="gbt_tentacle") as pool:
        futs = {}
        for i, item in enumerate(items):
            key = "%d:%s" % (i, str(item.get("kind") or ""))
            futs[key] = pool.submit(run_task, str(item.get("kind") or ""), item.get("payload") or {})
        for key, f in futs.items():
            try:
                results[key] = f.result()
            except Exception as e:                                 # noqa: BLE001
                results[key] = {"status": "error", "message": str(e)[:100]}

    per_ok: dict = {}
    for key, v in results.items():
        if isinstance(v, dict):
            body = v.get("gbt_result", v)
            per_ok[key] = body.get("status") == "ok" if isinstance(body, dict) else False
        else:
            per_ok[key] = False
    return {"ok": all(per_ok.values()), "op": "parallel",
            "parallel": len(items), "workers": workers,
            "results": results, "per_task_ok": per_ok,
            "elapsed_ms": round((_t.time() - t0) * 1000, 1),
            "limit_policy": "device_bound" if max_workers is None else "caller_capped",
            "note": "workers=任务数（上限交给设备，代码不封顶）；每项经 run_task 唯一门，门照旧"}


def _monitor_sync_after_run(kind: str = "") -> dict:
    """万能插跑完一次 ⇒ **默认同步一次多域监控**并把读数固化进台账。

    2026-11-28 主人令：「多域监控默认跟追万能插同步固化好，别每次都要我提醒」。
    病根是 `omni_monitor` 此前**没有任何 Python 调用方**（只有页面轮询），所以靠人喊。
    现在焊在唯一门 `capability()` 上：不经人、不经定时器，经万能插就顺带同步。

    两条纪律：① 拖慢不许 —— 内部有节流（默认 20s，`GBT_MONITOR_SYNC_S` 可调），
    被节流时回执如实写 `skipped=True` + `age_s`，不假装刚采过；
    ② 失败不许静默 —— 本函数自身异常也返回 `ok=False` + `error` 挂进信封。
    """
    try:
        from . import omni_monitor as _OM
        r = _OM.sync()
        r.pop("baseline", None)                 # 落点路径不必每次都塞进回执，台账里有
        if kind:
            r["after"] = kind
        return r
    except Exception as e:                      # noqa: BLE001
        return {"ok": False, "after": kind,
                "error": "%s: %s" % (type(e).__name__, str(e)[:140])}


def capability(kind: str, payload: dict | None = None, *, radial: bool = True) -> dict:
    """把既有框架能力经 GBT万能插统一派发；默认**沿域臂放射伸出**（中心→域臂→能力节）。

    2026-11-26 主人令「触手从万能插向外伸就像手臂一样」：能力不再平铺直派，
    而是从中心 run_task 出发，沿所属域臂逐节伸到能力节，末端才落目标唯一门。
    每节留痕（回执带 `radial_path`）；伸不到就如实停在某节，不冒充到达。
    `radial=False` 是逃生口（测试夹具/循环依赖），退化成旧直派，行为不变。
    """
    k = str(kind or "").strip()
    if not k:
        return {"ok": False, "error": "missing_kind", "note": "capability 需要能力位名"}
    if k == "gbt_universal_plug":
        return {"ok": False, "error": "recursive_dispatch", "note": "禁止万能插自递归"}
    from .caps_registry import BENIGN_CAPS
    if k not in BENIGN_CAPS:
        return {"ok": False, "error": "unknown_capability", "kind": k}
    from .api import run_task

    radial_path = None
    if radial:
        try:
            from . import radial_dispatch as _RD
            reach = _RD.reach(k)
            if not reach.get("ok"):
                # 能力在册却不在任何域臂上 = 拓扑漏登记，如实报（像手臂伸不到）
                return {"ok": False, "status": "radial_arm_not_found", "kind": k,
                        "radial_path": reach.get("path"),
                        "why": "这根触手不在任何域臂上（拓扑未登记），未执行"}
            radial_path = reach.get("path")
        except Exception:                                      # noqa: BLE001
            radial_path = None                                 # 拓扑模块缺失 → 降级直派，不造假

    out = run_task(k, dict(payload or {}))
    if radial_path is not None and isinstance(out, dict):
        out.setdefault("radial_path", radial_path)             # 关节留痕：中心→臂→节
    if isinstance(out, dict):
        # 直接调 capability() 的路径（测试/内部）也要同步；经 run() 进来时 run() 层
        # 的 setdefault 幂等，内部 20s 节流保证不重复采。
        out.setdefault("monitor_sync", _monitor_sync_after_run(k))
    return out


def invoke(name: str, op: str = "", args: dict | None = None) -> dict:
    """调用已插连接点的某个接口 —— **只转交唯一门 omni_plug，本层不执行**。"""
    ports_d = _load()
    nm = str(name or "")
    d = ports_d.get(nm)
    if not d:
        return {"ok": False, "error": "no_such_port", "name": nm}
    verb = str(op or "").strip()
    # 🔴 执行器未接优先判：连执行器都没有，谈不上"动词是否生成"，直接如实报 not_wired
    if d.get("executor") == "not_wired":
        return {"ok": False, "status": "not_wired", "name": nm, "op": verb,
                "evidence": "已识别为 %s，但执行器未接 —— 不冒充成功" % d.get("kind")}
    if not verb:
        verb = d["ops"][0] if d.get("ops") else ""
    if verb and verb not in d.get("ops", ()):
        return {"ok": False, "error": "op_not_generated",
                "name": nm, "op": verb, "available_ops": d.get("ops", []),
                "note": "这个接口生成时没有该动词（不支持），不冒充可调"}
    from .api import run_task
    # 🔴 2026-11-26：MCP 连接点转 mcp_bridge 专门通道（不是通用 execute），门照旧走 process_execute
    if d.get("kind") == "mcp":
        opts = d.get("options") or {}
        server = str(opts.get("server") or "")
        tool = str(opts.get("tool") or verb)
        if not server:
            return {"ok": False, "error": "mcp_missing_server", "name": nm,
                    "evidence": "MCP 连接点需要 options.server（哪个 MCP 服务器），不冒充可调用"}
        r = run_task("mcp_call", {"server": server, "tool": tool,
                                  "arguments": dict(args or {})})
        body = r.get("gbt_result", r) if isinstance(r, dict) else r
        out = dict(body) if isinstance(body, dict) else {"result": body}
        out.setdefault("ok", (body or {}).get("status") == "ok" if isinstance(body, dict) else False)
        out["port"] = nm
        out["gate"] = "mcp_call（process_execute 门，本层不绕门）"
        return out
    # 🔴 2026-11-26：图片/视频连接点的 view 动词 → 原生视觉皮层（万能插原生视觉看图片/视频）
    #   原来 image 只声明了 "view" 却没接执行器 ⇒ 插上了也调不动（又一个空壳承诺）。
    #   现在 view = understand_image / understand_video，走同一套云端视觉+本地兜底。
    if d.get("kind") in ("image", "video"):
        from .api import run_task as _rt_v
        _op = "understand_video" if d.get("kind") == "video" or verb in ("watch", "video") \
            else "understand_image"
        _vp = {"op": _op, "path": d.get("target") or ""}
        _vp.update(dict(args or {}))
        r = _rt_v("vision_loop", _vp)
        body = r.get("gbt_result", r) if isinstance(r, dict) else r
        inner = (body or {}).get("result") if isinstance(body, dict) else None
        out = dict(inner) if isinstance(inner, dict) else (dict(body) if isinstance(body, dict) else {"result": body})
        out.setdefault("ok", bool(out.get("ok")))
        out["port"] = nm
        out["gate"] = "vision_loop/%s（原生视觉读文件，只读无副作用）" % _op
        return out
    # 🔴 唯一出口：转 run_task("omni_plug", op=universal)，门在 policy 现场判类挂作用域
    r = run_task("omni_plug", {"op": "universal", "target": d["target"],
                                "do": verb, "args": dict(args or {})})
    body = r.get("gbt_result", r) if isinstance(r, dict) else r
    out = dict(body) if isinstance(body, dict) else {"result": body}
    out.setdefault("ok", (body or {}).get("status") == "ok" if isinstance(body, dict) else False)
    out["port"] = nm
    out["gate"] = "omni_plug/universal（policy 现场判类，本层不绕门）"
    return out


def autoconnect(targets: list | None = None, deep: bool = False) -> dict:
    """扫连接点，把认得出的都登记上（只登记+生成接口，不执行任何动作）。"""
    if targets is None:
        # 复用 omni_plug.discover 的本机可插面；它返回结构复杂，这里只取 target 形状
        try:
            from . import omni_plug as _OP
            disc = _OP.discover(deep=deep)
            targets = []
            for key, val in (disc or {}).items():
                if isinstance(val, list):
                    for x in val:
                        if isinstance(x, str):
                            targets.append(x)
                        elif isinstance(x, dict) and x.get("target"):
                            targets.append(str(x["target"]))
                elif isinstance(val, str) and key in ("target", "url", "path"):
                    targets.append(val)
        except Exception:                                           # noqa: BLE001
            targets = []
    targets = [str(t) for t in (targets or []) if str(t or "").strip()]
    added, skipped = [], []

    # 🔴 2026-11-26：融入 MCP 生态 —— 把已配置 MCP 服务器的每个 tool 当作动态连接点登记，
    #   这样"整个 MCP 工具生态"自动成为万能插的接口（invoke 转 mcp_call，门照旧）。
    # 🔴 2026-11-26 真跑再修：原来**只扫注册表**（state/mcp-servers.json），
    #   于是「本轮已 connect 上、但没登记进注册表」的 server 一个都进不来
    #   （实测：本机 connect 了一个真 MCP server ⇒ autoconnect 插了 0 个 mcp 口）。
    #   修法：**注册表 ∪ 当前会话**两处都扫 —— 登记过的、连着的，都算数。
    mcp_tools = []
    seen_mcp = set()
    try:
        from .api import run_task as _rt
        ms = _rt("mcp_servers", {})
        msb = ms.get("gbt_result", ms) if isinstance(ms, dict) else ms
        servers = (msb.get("result") or {}).get("servers") if isinstance(msb, dict) else None
        if isinstance(servers, dict):
            for srv in servers:
                if not srv:
                    continue
                tl = _rt("mcp_tools", {"server": srv})
                tlb = tl.get("gbt_result", tl) if isinstance(tl, dict) else tl
                tools = (tlb.get("result") or {})
                lst = tools.get("tools") if isinstance(tools, dict) else tools
                if isinstance(lst, list):
                    for t in lst:
                        tn = str(t.get("name") if isinstance(t, dict) else t or "")
                        if tn and (srv, tn) not in seen_mcp:
                            seen_mcp.add((srv, tn))
                            mcp_tools.append((srv, tn))
    except Exception:                                               # noqa: BLE001
        pass
    # 当前**已连接**的会话（不等注册表登记过才算数）
    try:
        from .api import run_task as _rt2
        mt = _rt2("mcp_tools", {})
        mtb = mt.get("gbt_result", mt) if isinstance(mt, dict) else mt
        mres = (mtb.get("result") or {}) if isinstance(mtb, dict) else {}
        sv_map = mres.get("servers") or {}
        if isinstance(sv_map, dict):
            for srv, entry in sv_map.items():
                if not srv or not isinstance(entry, dict):
                    continue
                for t in (entry.get("tools") or []):
                    tn = str((t or {}).get("name") or "") if isinstance(t, dict) else str(t or "")
                    if tn and (srv, tn) not in seen_mcp:
                        seen_mcp.add((srv, tn))
                        mcp_tools.append((srv, tn))
    except Exception:                                               # noqa: BLE001
        pass

    for t in targets:
        info = _adapter().classify(t)
        nm = "port_%s" % hashlib.sha256(t.encode("utf-8")).hexdigest()[:8]
        if info.get("kind") in _NOT_WIRED:
            skipped.append({"target": t, "kind": info.get("kind"), "why": "执行器未接，登记但不标可用"})
        try:
            r = plug(t, name=nm, replace=True)
            added.append(r["port"])
        except Exception as e:                                      # noqa: BLE001
            skipped.append({"target": t, "why": "%s: %s" % (type(e).__name__, str(e)[:80])})

    for srv, tool in mcp_tools:
        nm = "mcp_%s" % hashlib.sha256(("%s|%s" % (srv, tool)).encode("utf-8")).hexdigest()[:8]
        try:
            d = _descriptor(nm, "mcp://%s/%s" % (srv, tool), {"kind": "mcp", "why": "MCP 工具 %s.%s" % (srv, tool)})
            d["options"] = {"server": srv, "tool": tool}
            ports_d = _load()
            ports_d[nm] = d
            _save(ports_d)
            added.append(d)
        except Exception as e:                                      # noqa: BLE001
            skipped.append({"target": "%s.%s" % (srv, tool), "why": "%s" % type(e).__name__})

    return {"ok": True, "op": "autoconnect", "scanned": len(targets) + len(mcp_tools),
            "added": len(added), "skipped": skipped, "ports": added,
            "mcp_tools": len(mcp_tools),
            "note": "只登记+生成接口，没有执行；实际调用走 invoke（门照旧）"}


def verify() -> dict:
    checks = []

    def ck(name, cond, got=None):
        checks.append({"name": name, "ok": bool(cond), "got": got})

    m = _adapter()
    # 🔴 2026-11-27 修（验收审计抓出）：原用 "README.md" 做样本，但它是**裸文件名且
    #   当前 cwd 不一定存在** —— 在仓库根过、在 default-workspace 就掉进「裸域名⇒https」，
    #   verify 变成环境依赖的假红/假绿。改用 "./README.md"（带路径分隔符），
    #   omni_adapter 第 110 行 `"/" in t` 必进 path 分支，判定与 cwd 无关、确定性。
    ck("识别-路径", m.classify("./README.md")["kind"] == "path")
    ck("识别-URL", m.classify("https://example.com")["kind"] == "http")
    ck("识别-命令", m.classify("python")["kind"] == "bin")
    # 🔴 2026-11-26：原生视觉看图片/视频的两条正门要在自检里钉住。
    ck("识别-图片文件→image", m.classify("a.png")["kind"] == "image")
    ck("识别-视频文件→video", m.classify("a.mp4")["kind"] == "video")
    ck("图片有 view 接口", "view" in _KIND_OPS.get("image", ()))
    ck("视频有 view 接口", "view" in _KIND_OPS.get("video", ()))
    ck("接口生成-有 ops", bool(_descriptor("t", "https://x", {"kind": "http"})["ops"]))
    ck("未接执行器如实标", _descriptor("t", "ws://x", {"kind": "ws"})["executor"] == "not_wired")
    ck("schema 有 ops", "ops" in run("schema"))
    ck("旧 payload 兼容 dispatch 在位", "dispatch" in run("schema")["ops"])
    ck("并发 parallel 在 schema ops", "parallel" in run("schema")["ops"])
    ck("并发空 tasks 拒(fail-closed)", parallel([]).get("ok") is False)
    ck("并发缺 kind 拒", parallel([{"payload": {}}]).get("ok") is False)
    ck("ports 只读", run("ports")["ok"] is True)
    try:
        plug("")
        ck("空 target 拒", False)
    except UniversalPlugError:
        ck("空 target 拒", True)
    return {"ok": all(c["ok"] for c in checks), "checks": len(checks),
            "failed": [c for c in checks if not c["ok"]],
            "sha": hashlib.sha256(str(checks).encode()).hexdigest()[:12]}


def _run_op(op: str = "schema", **params):
    """单一 op 的实际分派（不含监控同步）——由 run() 包裹。"""
    op = str(op or "schema").lower()
    if op in ("schema", "契约"):
        return {"ok": True, "name": "gbt_universal_plug", "brand": "GBT万能插",
                "ops": ["schema", "plug", "unplug", "ports", "list", "describe",
                        "invoke", "dispatch", "parallel", "capability", "radial", "topology", "autoconnect",
                        "verify", "monitor_sync", "monitor_drift"],
                "kind_ops": {k: list(v) for k, v in _KIND_OPS.items()},
                "not_wired": sorted(_NOT_WIRED), "max_ports": MAX_PORTS,
                "gate": "所有 invoke 转 run_task('omni_plug')，门由 policy 现场判类"}
    if op in ("plug", "插", "register"):
        return plug(str(params.get("target") or ""), str(params.get("name") or ""),
                    **{k: v for k, v in params.items() if k in ("replace",)})
    if op in ("unplug", "拔"):
        return unplug(str(params.get("name") or ""))
    if op in ("ports", "list", "列表"):
        return ports()
    if op in ("describe", "描述"):
        return describe(str(params.get("name") or ""))
    if op in ("invoke", "call", "调用"):
        # 动词从 verb/do/op 任一取（op 与外层 op 同名会被 api 展开覆盖，优先用 verb/do）
        verb = str(params.get("verb") or params.get("do") or params.get("op") or "")
        return invoke(str(params.get("name") or ""), verb, params.get("args") or {})
    if op in ("dispatch", "execute", "转发"):
        return dispatch(params.get("payload"))
    if op in ("parallel", "并发", "并派"):
        # 默认 None = workers=任务数（上限交设备，不封顶）；只有显式正整数才覆盖
        mw = params.get("max_workers")
        return parallel(params.get("parallel") or params.get("tasks"),
                        max_workers=(int(mw) if mw not in (None, "", 0) else None))
    if op in ("capability", "run_capability", "能力"):
        return capability(str(params.get("kind") or ""), params.get("payload") or {},
                          radial=bool(params.get("radial", True)))
    if op in ("radial", "放射", "沿臂"):
        from . import radial_dispatch as _RD
        return _RD.dispatch(str(params.get("kind") or ""), params.get("payload"))
    if op in ("topology", "拓扑", "触手拓扑"):
        from . import radial_dispatch as _RD
        return _RD.topology()
    if op in ("autoconnect", "auto", "自动插", "scan"):  
        return autoconnect(params.get("targets"), deep=bool(params.get("deep", False)))
    if op == "verify":
        return verify()
    if op in ("monitor_sync", "monitor", "多域监控"):
        # 手动强制同步口：绕过节流立刻采一次并固化（run() 包裹层不会再重复挂，见下）
        from . import omni_monitor as _OM
        return _OM.sync(force=bool(params.get("force", True)),
                        interval_s=params.get("interval_s"))
    if op in ("monitor_drift", "drift", "多域漂移"):
        # 与上次固化基线比：新增 / **消失** / 变了 / 新红（只读，不推进台账）
        from . import omni_monitor as _OM
        return _OM.drift(top=int(params.get("top", 20) or 20))
    raise ValueError("未知 op: %s（schema/plug/unplug/ports/describe/invoke/dispatch/"
                     "parallel/capability/radial/topology/autoconnect/verify/monitor_sync）" % op)


# 手动同步类 op —— 自身就是同步动作，包裹层不再重复挂监控
_SYNC_OPS = {"monitor_sync", "monitor", "多域监控", "monitor_drift", "drift", "多域漂移"}


def run(op: str = "schema", **params):
    """万能插**唯一入口**：任何 op 成功后都默认同步一次多域监控并挂 `monitor_sync`。

    2026-11-28 主人令：「多域监控是主动能力，只要万能插启动她就同步使用，
    必须同步使用」。此前只在 `capability()` 一处挂 ⇒ 走 `run(plug/invoke/dispatch/
    verify/...)` 的调用全都不同步，等于靠人喊。现在收口到 run()：
      · 所有 op 经此一层，成功后统一 `_monitor_sync_after_run`（内部 20s 节流，不拖慢）；
      · 被节流如实写 `skipped/age_s`，失败 `ok=False` 挂进回执，不静默；
      · 手动同步 op（monitor_sync/monitor_drift）自身就是同步，不重复挂；
      · 非 dict 返回（如 verify 里的布尔分支）保持原样，不硬塞字段。
    """
    op_key = str(op or "schema").lower()
    out = _run_op(op, **params)
    if op_key in _SYNC_OPS or not isinstance(out, dict):
        return out
    out.setdefault("monitor_sync", _monitor_sync_after_run(op_key))
    return out
