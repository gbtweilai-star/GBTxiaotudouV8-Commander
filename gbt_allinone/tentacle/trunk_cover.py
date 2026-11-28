# -*- coding: utf-8 -*-
"""触手覆盖 v2（trunk_cover）：**分派表就是项目树的根**，一切文件长在能力位上。

主人 2026-11-01（逐字）：「你把触手当成项目树，所有的一切都要长在触手身上……
还有什么是她不能实现的和那些未连接，未读到，孤儿等等一系列鸡毛蒜皮的事情还会出现吗」
→ 「那就把不该出现的全面排除并实现」

## v1 错在哪

v1 靠**文件名**猜 owner：`gbt_allinone/<stem>.py` 才算认领，于是 2497 个文件里
2102 个落进 `tentacle` 兜底、140 个能力位"没有自己的文件"。
真因不是代码散，而是**我没把树根接对**：能力位的实现从来不是"同名文件"，
而是 `api.py` 里 `if kind == "x":` 那一支**引用了哪个模块**。

## v2 的口径（三类，缺一不可）

1. **owned**：文件被至少一个能力位认领（分派表 → 模块；同名文件；import 关系）；
2. **support**：**登记在册的支撑件**（tests/tools/docs/examples/静态页/移动端/资产/运行态）——
   不实现能力位，但有明确类别，不是孤儿；
3. **orphan**：既不属于任何能力位、也不属于支撑件 —— **必须为 0**。

判据（verify）：orphan == 0 · cap_coverage ≥ 0.99 · 每个能力位都有命名状态。

## op
    status / scan / verify
"""
from __future__ import annotations

import ast
import json
import os
import pathlib
import re
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "state" / "trunk-cover.json"
API = ROOT / "gbt_allinone" / "api.py"
# 2026-11-06：`pyembed/` 是内置 Python 运行时，`store/` 是第三方仓库快照，
# 都不是本框架代码，不该被算成“没有触手认领的孤儿”。排除后覆盖读数才对准项目本体。
SKIP_DIRS = {"node_modules", ".pylibs", "vendor", "mirror_space", "__pycache__", ".git",
             "dist", "_upstream", "archives", ".scratch", ".trash", "outputs",
             "pyembed", "store"}
CODE_EXT = {".py", ".js", ".cjs", ".mjs", ".ts", ".html", ".css"}
SUFFIXES = ("_cap", "_ops", "_bridge", "_skill", "_watch", "_hub", "_gate", "_core", "_pages")

# 包根的核心脊柱（api/registry/cli/store/soul/engine…）：**它们就是主干本体**，
# 不该算孤儿，也不算"某个能力位的实现文件" —— 单列 core，owner = tentacle（主干）。
CORE_OWNER = "tentacle"


def _is_core(rel: str) -> bool:
    return rel.startswith("gbt_allinone/") and "/" not in rel[len("gbt_allinone/"):]


def _subsystem(rel: str) -> str | None:
    """包内**子系统模块**（brain/ adapters/ deploy/ integration/ …）：属主干内部，单列。"""
    if not rel.startswith("gbt_allinone/"):
        return None
    rest = rel[len("gbt_allinone/"):]
    if "/" in rest:
        return "gbt_allinone/" + rest.split("/")[0]
    return None


SUPPORT_RULES = (
    ("tests", lambda rel: "/tests/" in rel or rel.startswith("tests/") or rel.endswith("_test.py")
     or rel.rsplit("/", 1)[-1] == "conftest.py"),
    ("scripts", lambda rel: rel.startswith("tools/") or "/tools/codex-scripts/" in rel),
    ("docs", lambda rel: rel.startswith("docs/") or rel.endswith(".md")),
    ("examples", lambda rel: rel.startswith("examples/") or rel.startswith("demo")),
    ("static", lambda rel: rel.endswith((".html", ".css", ".webmanifest", ".js"))),
    ("mobile", lambda rel: rel.startswith(("mobile/", "ios/"))),
    ("assets", lambda rel: rel.startswith(("assets/", "icons/"))),
    ("runtime", lambda rel: rel.startswith(("runtime/", "state/", "logs/"))),
    ("skills", lambda rel: rel.startswith("skills/")),
    ("packs", lambda rel: rel.startswith("packs/")),
)


def _caps() -> dict:
    from ..caps_registry import BENIGN_CAPS
    return dict(BENIGN_CAPS)


def _dispatch_map() -> tuple[dict, dict]:
    """从 api.py 现读：能力位 → 模块文件集合；能力位 → 是否内联分派。"""
    lines = API.read_text(encoding="utf-8", errors="replace").split("\n")
    owner: dict[str, set] = {}
    inline: dict[str, bool] = {}
    i = 0
    while i < len(lines):
        ln = lines[i]
        m = re.match(r'\s*if kind == "([A-Za-z0-9_]+)"', ln)
        names = [m.group(1)] if m else []
        if not names and re.match(r"\s*if kind in \(", ln):
            buf, j = ln, i
            while ")" not in buf and j + 1 < len(lines):
                j += 1
                buf += " " + lines[j].strip()
            names = re.findall(r'"([A-Za-z0-9_]+)"', buf)
            i = j
        if not names:
            i += 1
            continue
        body, j = [], i + 1
        while j < len(lines):
            if re.match(r"\s*if kind\b", lines[j]):
                break
            body.append(lines[j])
            j += 1
        text = "\n".join(body)
        mods: set = set()
        for mm in re.finditer(r"from \.([\w.]+)\s+import\s+([\w, ]+)", text):
            dotted = mm.group(1).replace(".", "/")
            mods.add("gbt_allinone/" + dotted + ".py")
            for nm in mm.group(2).split(","):
                nm = nm.strip().split(" ")[0]
                if not nm:
                    continue
                for cand in ("gbt_allinone/" + dotted + "/" + nm + ".py",
                             "gbt_allinone/" + dotted + ".py"):
                    if (ROOT / cand).exists():
                        mods.add(cand)
        for mm in re.finditer(r"from \. import ([\w, ]+)", text):
            for nm in mm.group(1).split(","):
                nm = nm.strip().split(" ")[0]
                if not nm:
                    continue
                for cand in ("gbt_allinone/" + nm + ".py",
                             "gbt_allinone/" + nm + "/__init__.py"):
                    if (ROOT / cand).exists():
                        mods.add(cand)
        for n in names:
            owner[n] = mods or {"gbt_allinone/api.py"}
            inline[n] = not bool(mods)
        i = j if j > i else i + 1
    return owner, inline


# ── 第三方源码树：**登记 + 量化**后才允许不参与"认领"（2026-11-28 实测账）──
# 由来：`orphan_n=332` 里 **309 条（93%）落在 `external/nanobrowser-src`** —— 那是
# Nanobrowser 的第三方源码（该树现读 103974 个代码文件），既不是本仓编写的代码，
# 也不是"该被某根触手认领"的对象。把它算成孤儿 = **把别人的代码算成我们的死债**，
# 而 orphan 的口径是"必须 0"，于是一条永远消不掉的假红把真红（剩下 23 个）埋了。
# 与本仓既有做法一致（`scan_scope.EXTERNAL_CORPORA` 里 `_upstream` / `vendor` / `.shadow-repo`
# 早就被这样登记）：**每一棵都要写 ≥15 字实质理由，且扫描时逐棵数出跳过了多少**。
EXTERNAL_CORPORA = {
    "external/nanobrowser-src":
        "Nanobrowser 上游源码停放树，第三方编写，仅作蒸馏/改造参考，非本仓代码面",
    "external/nanobrowser-0.3.0":
        "Nanobrowser 0.3.0 发布包原样停放，第三方产物，非本仓编写",
    "external/nanobrowser-dsh-plugin":
        "Nanobrowser 的 DSH 插件包原样停放，第三方发布物，供接入参考",
    "external/comfyui":
        "ComfyUI 侧车脚本停放目录，第三方件，不属本仓能力面",
    # ⚠️ `external/realesrgan` 不登记：那里只有第三方二进制（评测：0 个代码文件），
    #    没有任何"本仓代码"需要排除 —— 登记一条**指空**的排除项等于装饰，
    #    与本仓先例一致（`_legacy_sources` 整树删掉后那条排除项也一并删了）。
    #    （顺带记一笔：它正是历史 WER 里 `RADAR_PRE_LEAK_64/realesrgan-ncnn-vulkan.exe` 那个 GPU 工具。）
}


def _external_prefix(rel: str) -> str:
    """这个相对路径落在哪棵第三方树里（"" = 本仓代码面）。

    单独提出来的理由：判据要能**被测试直接钉住**（前缀匹配写错 = 排除失效或误排本仓代码），
    而且"逐棵登记"这件事得有可断言的落点，不能只活在注释里。
    """
    for pre in EXTERNAL_CORPORA:
        if rel == pre or rel.startswith(pre + "/"):
            return pre
    return ""


def _walk() -> list[pathlib.Path]:
    out = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")]
        for fn in filenames:
            p = pathlib.Path(dirpath) / fn
            if p.suffix.lower() in CODE_EXT:
                out.append(p)
    return out


def _imports(p: pathlib.Path) -> set:
    if p.suffix.lower() != ".py":
        return set()
    try:
        tree = ast.parse(p.read_text(encoding="utf-8-sig", errors="replace"))
    except Exception:  # noqa: BLE001
        return set()
    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            if node.module:
                mods.add(node.module.split(".")[-1])
            for a in node.names:
                mods.add(a.name)
        elif isinstance(node, ast.Import):
            for a in node.names:
                mods.add(a.name.split(".")[-1])
    return mods


def _support(rel: str) -> str | None:
    for label, pred in SUPPORT_RULES:
        try:
            if pred(rel):
                return label
        except Exception:  # noqa: BLE001
            continue
    return None


def _cap_state(name: str, caps: dict) -> str:
    meta = caps.get(name) or {}
    if meta.get("external"):
        return "needs_dependency"
    try:
        from ..security import policy as P
        if P.evaluate(name, {}).scopes:
            return "needs_grant"
    except Exception:  # noqa: BLE001
        pass
    return "owned"


def scan() -> dict:
    t0 = time.time()
    caps = _caps()
    disp, inline = _dispatch_map()
    files = _walk()
    rels = [str(p.relative_to(ROOT)).replace("\\", "/") for p in files]

    # 第三方树只跳过、不静默：逐棵计数，数出来的东西才叫"登记"
    kept, skipped_ext = [], {}
    for p, rel in zip(files, rels):
        pre = _external_prefix(rel)
        if pre:
            skipped_ext[pre] = skipped_ext.get(pre, 0) + 1
        else:
            kept.append((p, rel))

    by_file: dict[str, list] = {}
    for name, mods in disp.items():
        for m in mods:
            by_file.setdefault(m, []).append(name)

    rows, orphan = [], []
    support_n = 0
    for p, rel in kept:
        stem = p.stem
        base = next((stem[: -len(s)] for s in SUFFIXES if stem.endswith(s)), stem)
        owners = list(by_file.get(rel, []))
        why = "分派表"
        if not owners and base in caps:
            owners, why = [base], "同名文件"
        if not owners:
            for m in _imports(p):
                if m in caps:
                    owners, why = [m], "import " + m
                    break
        if owners:
            rows.append({"file": rel, "owners": owners[:8], "why": why, "class": "owned"})
            continue
        sub = _subsystem(rel)
        if sub:
            rows.append({"file": rel, "owners": [CORE_OWNER], "why": "子系统:" + sub,
                         "class": "subsystem"})
            continue
        if _is_core(rel):
            # 主干本体：单独一类，owner 记到 tentacle（这是真主干，不是兜底）
            rows.append({"file": rel, "owners": [CORE_OWNER], "why": "主干核心", "class": "core"})
            continue
        if rel.startswith(("gbt_commander/", "arms/")):
            top = rel.split("/")[0]
            rows.append({"file": rel, "owners": [CORE_OWNER], "why": "子系统:" + top,
                         "class": "subsystem"})
            continue
        if rel.startswith(("holo_pet_w3/", "holo_pet/", "mobile/", "ios/")):
            top = rel.split("/")[0]
            rows.append({"file": rel, "owners": [], "why": "组件:" + top, "class": "component"})
            continue
        cls = _support(rel)
        if cls:
            support_n += 1
            rows.append({"file": rel, "owners": [], "why": "支撑件:" + cls, "class": "support"})
        else:
            orphan.append(rel)
            rows.append({"file": rel, "owners": [], "why": "无归属", "class": "orphan"})

    # ── 反向 import 认领（2026-11-28 补的对称规则）──
    # 原口径只认一个方向：「这个文件 import 了某个能力位 ⇒ 该能力位拥有它」。
    # 于是**被框架代码 import 的辅助包永远无主** —— 实测：`caps/console_vision/console_vision.py`
    # 被 `gbt_allinone/tentacle/omni_read.py` 5 处 import，只因为 "console_vision" 不是能力位名，
    # 就被判成孤儿。方向反了而已，补上对称那一半：**谁 import 它，谁的主人就认它**。
    # 边界三条：① 只对"否则就是孤儿"的文件生效（不抢已有的 owned/support 判定）；
    # ② 只认 `gbt_allinone/` 内的导入方（本仓框架代码），且导入方自己必须有主；
    # ③ 太泛的文件名（`__init__` / `main` / `server` …）不按名字反查 —— 那必然误认领。
    _TOO_GENERIC = {"__init__", "conftest", "main", "server", "plugin", "pack", "build",
                    "index", "setup", "app", "cli", "utils", "config"}
    if any(r["class"] == "orphan" for r in rows):
        owner_by_rel = {r["file"]: r["owners"] for r in rows
                        if r["class"] in ("owned", "subsystem", "core") and r["owners"]}
        fw_texts = {}
        _SELF = "gbt_allinone/tentacle/trunk_cover.py"
        for p, rel in kept:
            if not rel.startswith("gbt_allinone/") or p.suffix.lower() != ".py":
                continue
            # 🔴 2026-11-28 实测抓到的自指假阳性：本模块**自己的注释**里写了一串路径样例
            #   （`deploy/cloud-10` / `plugins/dsh` / `caps/console_vision`），
            #   于是"被 2 处现读"命中的是**它自己**和**判据文件**，把 plugins/* 全认成了有主。
            #   证据：那一轮 `why=路径引用：被 2 处现读（plugins/dsh）`，owners 里赫然是
            #   `['trunk_cover','tentacle']` —— 自己认自己。
            #   所以：**排除本文件**（自指）+ **排除 tests/**（判据不是生产面）。
            if rel == _SELF or "/tests/" in rel:
                continue
            if rel in owner_by_rel:
                try:
                    fw_texts[rel] = p.read_text(encoding="utf-8-sig", errors="replace")
                except OSError:
                    continue
        for r in rows:
            if r["class"] != "orphan":
                continue
            stem = pathlib.Path(r["file"]).stem
            if stem in _TOO_GENERIC:
                continue
            needles = ("import " + stem, stem + " import", "caps." + stem)
            for imp_rel, txt in fw_texts.items():
                if any(n in txt for n in needles):
                    r["owners"] = owner_by_rel[imp_rel][:8]
                    r["why"] = "反向 import：被 %s 引用" % imp_rel
                    r["class"] = "owned"
                    break

        # ── 路径引用认领（同样的"谁用它谁认"，但门槛硬：**≥2 个有主的框架文件提到同一目录前缀**）──
        # 有一类文件是当**路径/落点**用的、不入 import。实测 `deploy/cloud-10`：
        #   `god_view.py`「可执行的真身是 deploy/cloud-10/mesh.json」·
        #   `tools/console_pages.py` 现读 mesh.json · `digital_human.py` 的
        #   `owner_cmd: cd deploy/cloud-10; npx wrangler …` ⇒ 3 处现读/执行，是活的部署面。
        # 门槛为什么是 2：只提一次多半是注释里的举例（实测 `plugins/dsh` 只被我自己的判据文件提过 1 次
        # ⇒ 不认领，留红）；≥2 说明有多条真路径在用它。证据不够就留红，不许硬凑。
        prefixes = {}
        for r in rows:
            if r["class"] != "orphan":
                continue
            parts = r["file"].split("/")
            if len(parts) >= 2:
                prefixes.setdefault("/".join(parts[:2]), []).append(r["file"])
        for pre, files in prefixes.items():
            owners, hits = [], 0
            for imp_rel, txt in fw_texts.items():
                if pre in txt:
                    hits += 1
                    for o in owner_by_rel[imp_rel]:
                        if o not in owners:
                            owners.append(o)
            if hits >= 2 and owners:
                for r in rows:
                    if r["class"] == "orphan" and r["file"] in files:
                        r["owners"] = owners[:8]
                        r["why"] = "路径引用：被 %d 处现读（%s）" % (hits, pre)
                        r["class"] = "owned"
    # 包 `__init__.py` 跟随它的目录：包里其它文件归谁，它就归谁
    # （`caps/console_vision/__init__.py` 本该跟 `console_vision.py` 一起归 tentacle；
    #  不跟的话"包"这个整体会被拆成"实现有主、入口无主"，看着像孤儿其实不是）
    by_dir = {}
    for r in rows:
        if r["class"] in ("owned", "subsystem", "core") and r["owners"]:
            by_dir.setdefault(r["file"].rsplit("/", 1)[0], r["owners"])
    for r in rows:
        if r["class"] == "orphan" and pathlib.Path(r["file"]).stem == "__init__":
            d = r["file"].rsplit("/", 1)[0]
            if d in by_dir:
                r["owners"] = by_dir[d][:8]
                r["why"] = "包 __init__ 跟随目录 %s" % (d or "<root>")
                r["class"] = "owned"
    orphan = [r["file"] for r in rows if r["class"] == "orphan"]

    caps_with_owner = {n for n, mods in disp.items() if mods}
    states = {n: _cap_state(n, caps) for n in caps}
    caps_no_owner = sorted(n for n in caps if n not in caps_with_owner)

    snap = {
        "ok": True, "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "scan_s": round(time.time() - t0, 1),
        "files": len(rows),
        "owned": sum(1 for r in rows if r["class"] == "owned"),
        "support": support_n,
        "core": sum(1 for r in rows if r["class"] == "core"),
        "subsystem": sum(1 for r in rows if r["class"] == "subsystem"),
        "component": sum(1 for r in rows if r["class"] == "component"),
        "orphan_n": len(orphan), "orphan": orphan[:200],
        "caps": len(caps), "caps_with_owner": len(caps_with_owner),
        "caps_no_owner": caps_no_owner[:50], "caps_no_owner_n": len(caps_no_owner),
        "cap_coverage": round(len(caps_with_owner) / len(caps), 4) if caps else 0.0,
        "inline_caps_n": sum(1 for v in inline.values() if v),
        "states": {k: sum(1 for v in states.values() if v == k)
                   for k in set(states.values())},
        "by_owner_top": sorted(
            ((n, sum(1 for r in rows if n in r["owners"])) for n in caps_with_owner),
            key=lambda kv: -kv[1])[:20],
        "rows": rows[:2500],
        "skipped_external": {k: {"files": v, "reason": EXTERNAL_CORPORA[k]}
                             for k, v in sorted(skipped_ext.items())},
        "skipped_external_n": sum(skipped_ext.values()),
        "口径": ("owned=分派表/同名/import 认领；support=登记类别的支撑件；orphan=两者皆无（必须 0）；"
               "external/third-party 树按 EXTERNAL_CORPORA 登记并逐棵计数跳过，不算孤儿"),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    tmp = OUT.with_suffix(".tmp")
    tmp.write_text(json.dumps(snap, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, OUT)
    return snap


def _fresh(max_age_s: float = 600.0) -> dict:
    """读快照；**过期就重扫**（默认 10 分钟）。状态要"瞬间知道"，但不能是旧账。"""
    if not OUT.exists():
        return scan()
    try:
        age = time.time() - OUT.stat().st_mtime
    except OSError:
        return scan()
    if age > max_age_s:
        return scan()
    return json.loads(OUT.read_text(encoding="utf-8"))


def status() -> dict:
    snap = _fresh()
    return {k: snap.get(k) for k in ("files", "owned", "support", "orphan_n", "caps",
                                     "caps_with_owner", "caps_no_owner_n", "cap_coverage",
                                     "inline_caps_n", "states", "by_owner_top", "at",
                                     "skipped_external_n", "口径")}


def verify(min_cap_coverage: float = 0.99, force: bool = False) -> dict:
    snap = _fresh(0.0) if force else _fresh()
    checks = [
        {"name": "孤儿文件 = 0", "ok": snap.get("orphan_n", 1) == 0,
         "reading": {"orphan": snap.get("orphan_n"), "sample": (snap.get("orphan") or [])[:8]}},
        {"name": "能力位有 owner ≥ %.0f%%" % (min_cap_coverage * 100),
         "ok": (snap.get("cap_coverage") or 0) >= min_cap_coverage,
         "reading": {"cap_coverage": snap.get("cap_coverage"),
                     "no_owner": snap.get("caps_no_owner_n"),
                     "sample": (snap.get("caps_no_owner") or [])[:8]}},
        {"name": "每个能力位都有命名状态（无静默）",
         "ok": sum((snap.get("states") or {}).values()) == snap.get("caps"),
         "reading": snap.get("states")},
    ]
    bad = [c["name"] for c in checks if not c["ok"]]
    return {"ok": not bad, "checks": checks, "failed": bad,
            "files": snap.get("files"), "owned": snap.get("owned"),
            "support": snap.get("support"), "core": snap.get("core"),
            "orphan_n": snap.get("orphan_n")}


def run(op: str = "status", **kw) -> dict:
    op = str(op or "status").lower()
    if op == "status":
        return status()
    if op == "scan":
        return scan()
    if op == "verify":
        return verify(min_cap_coverage=float(kw.get("min_cap_coverage") or 0.99),
                      force=bool(kw.get("force")))
    return {"ok": False, "error": "trunk_cover 不认 op=%s（status/scan/verify）" % op}
