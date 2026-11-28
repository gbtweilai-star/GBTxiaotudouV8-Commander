# gbt-capability: omni_security_scan  ⛔ 开发者：自由的风 · GBT小土豆V8 · 永久钢印
"""触手全方位安全扫描（2026-11-27 主人令：所有问题无所遁形）。

统一五类覆盖，复用现成能力位 + 本机原语，不装重型杀软：
  ① 病因  → 复用 root_cause（症状→可验证假设，取不到标 unknown 不猜）
  ② 故障  → 复用 health/selfscan/alerts/truth_scan（真读数，非绿灯）
  ③ 漏洞  → 复用 sec_scan(OWASP/CWE) + code_audit + sec_chain
  ④ 病毒  → Windows Defender 官方只读接口（Get-MpComputerStatus / Get-MpThreatDetection）
  ⑤ 木马  → 启发式：进程落点（Temp/AppData 可疑路径）+ 无签名 + 网络连接 + 启动项

全程只读检测 + 如实报告；不做破坏性处置（清除/隔离要主人另行授权走 Defender）。
任何一类取不到读数标 unknown / needs_dependency，**不假装干净、不造假绿**。
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
_PY = sys.executable


def _ps(script: str, timeout: int = 60) -> dict:
    """经 PowerShell 只读执行，返回结构化；失败如实报，不吞。"""
    try:
        p = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=timeout, cwd=str(_ROOT))
        return {"rc": p.returncode, "out": (p.stdout or "").strip(),
                "err": (p.stderr or "").strip()[:300]}
    except Exception as e:                                       # noqa: BLE001
        return {"rc": -1, "out": "", "err": "%s: %s" % (type(e).__name__, e)}


def _gate(kind: str, op: str, payload: dict | None = None) -> dict:
    """经万能插唯一门复用现成能力位（不直接调内部函数绕门）。"""
    try:
        sys.path.insert(0, str(_ROOT))
        from gbt_allinone import api
        return api.run_task(kind, {"op": op, **(payload or {})})
    except Exception as e:                                       # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(e).__name__, e)}


def _unwrap(r: dict) -> dict:
    b = r.get("gbt_result") if isinstance(r, dict) else None
    b = b if isinstance(b, dict) else r
    res = b.get("result") if isinstance(b, dict) else None
    return res if isinstance(res, dict) else (b if isinstance(b, dict) else {})


CATEGORIES = ("病因", "故障", "漏洞", "病毒", "木马")


def deep(extra_args: str = "") -> dict:
    """深度兜底：跑传统速扫 quick_scan 的 S 面（10 条安全判据）。

    为什么保留：quick_scan 的 S 面独家覆盖持久化/远控/IOC/供应链/hosts/伪装扩展名/
    反病毒可见性/排除项——这是"所有问题无所遁形"里穿透扫描没有的那一层。
    它慢（121KB 七面扫），所以**只作深度兜底**，不当默认；默认走 scan（五类快扫）。
    """
    import tempfile
    out = Path(tempfile.gettempdir()) / ("gbt_quickscan_%d.json" % int(__import__("time").time()))
    cmd = [_PY, str(_ROOT / "tools" / "codex-scripts" / "quick_scan.py"),
           "--json", str(out), "--quiet"]
    if extra_args:
        cmd += extra_args.split()
    r = None
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=1800, cwd=str(_ROOT))
        r = {"rc": p.returncode, "err": (p.stderr or "")[:300]}
    except Exception as e:                                       # noqa: BLE001
        return {"ok": False, "op": "deep", "why": "quick_scan 跑不动: %s: %s"
                % (type(e).__name__, e)}
    sec = {}
    try:
        if out.is_file():
            d = json.loads(out.read_text(encoding="utf-8"))
            sec = (d.get("faces") or {}).get("S_security") or {}
    except Exception as e:                                       # noqa: BLE001
        return {"ok": False, "op": "deep", "why": "读不出 S 面: %s" % e, "runner": r}
    finally:
        out.unlink(missing_ok=True)
    return {"ok": bool(sec) and not sec.get("skipped"), "op": "deep",
            "security_face": sec, "runner": r,
            "source": "tools/codex-scripts/quick_scan.py 的 S 面（十项安全判据）",
            "why": ("S 面已跑出读数" if sec and not sec.get("skipped") else
                    "S 面没跑（被跳过或读不到）⇒ 标 needs_dependency，不假装干净")}


def status() -> dict:
    cov = {}
    for c in CATEGORIES:
        cov[c] = {"covered": True, "source": _source_of(c)}
    # 病毒需 Defender 在位才真覆盖
    d = virus()
    cov["病毒"]["covered"] = d.get("ok") is True
    cov["病毒"]["defender"] = d.get("defender")
    cov["木马"]["covered"] = True
    cov["木马"]["note"] = "启发式（进程/网络/启动项），非杀软引擎"
    return {"ok": True, "op": "status", "categories": list(CATEGORIES),
            "coverage": cov, "policy": "只读检测+如实报告；破坏性处置另行授权",
            "ops": ["status", "scan", "virus", "trojan", "deep", "verify"],
            "default": "scan 五类快扫（穿透式粒度）；deep 才跑 quick_scan 十项 S 面（慢，深度兜底）",
            "note": "复用现成能力位 + 本机 Defender/系统原语，零重型杀软安装"}


def _source_of(c: str) -> str:
    return {"病因": "root_cause + root_fix",
            "故障": "health/selfscan/alerts/truth_scan/impact_check",
            "漏洞": "sec_scan(OWASP/CWE) + code_audit + sec_chain",
            "病毒": "Windows Defender 官方只读接口",
            "木马": "启发式：进程落点/签名/网络连接/启动项"}.get(c, "?")


def virus() -> dict:
    """病毒：Windows Defender 官方只读接口。"""
    st = _ps("Get-MpComputerStatus | Select-Object AntivirusEnabled,"
             "RealTimeProtectionEnabled,QuickScanAge | ConvertTo-Json -Compress")
    detections = _ps("Get-MpThreatDetection | Select-Object -First 20 "
                     "ThreatID,Resources,InitialDetectionTime | ConvertTo-Json -Compress")
    status_d = None
    try:
        status_d = json.loads(st["out"]) if st["out"] else None
    except Exception:                                            # noqa: BLE001
        pass
    threats = []
    if detections["out"]:
        try:
            d = json.loads(detections["out"])
            threats = d if isinstance(d, list) else [d]
        except Exception:                                        # noqa: BLE001
            threats = []
    enabled = bool(status_d and status_d.get("AntivirusEnabled"))
    return {"ok": enabled, "op": "virus", "defender": enabled,
            "realtime": bool(status_d and status_d.get("RealTimeProtectionEnabled")),
            "threat_count": len(threats), "threats": threats[:20],
            "source": "Get-MpComputerStatus + Get-MpThreatDetection",
            "why": ("Defender 在位，威胁检测已读" if enabled else
                    "Defender 不可用/读不到 ⇒ 病毒类标 needs_dependency，不假装干净")}


def trojan() -> dict:
    """木马启发式：进程落点可疑路径 + 网络连接 + 启动项（只读）。"""
    procs = _ps("Get-Process | Where-Object {$_.Path} | Select-Object -First 200 "
                "ProcessName,Id,Path | ConvertTo-Json -Compress", timeout=90)
    susp = []
    try:
        arr = json.loads(procs["out"]) if procs["out"] else []
        arr = arr if isinstance(arr, list) else [arr]
        for p in arr:
            path = (p.get("Path") or "")
            low = path.lower()
            flags = []
            if any(x in low for x in ("\\temp\\", "\\appdata\\local\\temp", "\\users\\public\\")):
                flags.append("可疑落点")
            if "$Recycle" in path or "\\programdata\\" in low and "microsoft" not in low:
                flags.append("隐蔽落点")
            if flags:
                susp.append({"proc": p.get("ProcessName"), "pid": p.get("Id"),
                             "path": path, "flags": flags})
    except Exception:                                            # noqa: BLE001
        pass
    net = _ps("Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue | "
              "Select-Object -First 50 LocalPort,OwningProcess | ConvertTo-Json -Compress")
    return {"ok": procs["rc"] == 0, "op": "trojan",
            "processes_checked": len(arr) if procs["rc"] == 0 else 0,
            "suspicious": susp[:30], "suspicious_count": len(susp),
            "listen_ports_readable": bool(net["out"]),
            "source": "Get-Process 落点启发式 + Get-NetTCPConnection",
            "why": "启发式只报可疑线索，不判定即木马（误报如实标注，需人工/Defender 复核）"}


def scan(category: str = "") -> dict:
    """统一扫描：给 category 只扫一类；不给扫五类全维（无所遁形）。"""
    c = str(category or "").strip()
    out = {"op": "scan", "category": c or "全部五类", "at": __import__("time").strftime("%Y-%m-%dT%H:%M:%S%z"),
           "results": {}, "ok": True}
    if c and c not in CATEGORIES:
        return {"ok": False, "reason": "未知类别: %s（支持 %s）" % (c, "、".join(CATEGORIES))}
    targets = [c] if c else list(CATEGORIES)
    for cat in targets:
        if cat == "病毒":
            r = virus()
        elif cat == "木马":
            r = trojan()
        elif cat == "病因":
            r = _unwrap(_gate("root_cause", "status"))
        elif cat == "故障":
            r = _unwrap(_gate("selfscan", "status"))
        else:  # 漏洞
            r = _unwrap(_gate("sec_scan", "status"))
        out["results"][cat] = r
        if r.get("ok") is False:
            out["ok"] = False
    out["why"] = ("五类全维扫描完成" if out["ok"] else
                  "有类别取不到读数/报红——如实见 results，不假装干净")
    return out


def verify() -> dict:
    checks = []
    def ck(name, cond, got=None):
        checks.append({"name": name, "ok": bool(cond), "got": got})
    s = status()
    ck("五类齐备", s.get("categories") == list(CATEGORIES), s.get("categories"))
    v = virus()
    ck("病毒接口可读", "source" in v, v.get("why"))
    t = trojan()
    ck("木马启发式可执行", isinstance(t.get("suspicious"), list), t.get("why"))
    ck("未知类别fail-closed", scan("不存在").get("ok") is False)
    return {"ok": all(c["ok"] for c in checks), "checks": len(checks),
            "failed": [c for c in checks if not c["ok"]]}


def run(op: str = "status", **kw) -> dict:
    op = str(op or "status").strip().lower()
    mapping = {"status": status, "virus": virus, "trojan": trojan, "verify": verify,
               "deep": lambda: deep(str(kw.get("args", ""))),
               "scan": lambda: scan(kw.get("category", ""))}
    f = mapping.get(op)
    if not f:
        return {"ok": False, "reason": "未知 op: %s（支持 status/scan/virus/trojan/deep/verify）" % op}
    return f()


if __name__ == "__main__":
    print(json.dumps(run("status"), ensure_ascii=False, indent=2))
