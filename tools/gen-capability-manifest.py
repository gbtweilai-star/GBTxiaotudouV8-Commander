# gbt-capability: gen-capability-manifest  ⛔ 开发者：自由的风 · GBT小土豆V8 · 永久钢印
"""生成能力宣言（2026-11-28 主人令：每次重启或切换模型都要自动自检一次，
让模型彻底知道自己都有哪些能力）。

为什么要它：
  `~/.dsh/AGENTS.md` 由 DSH 官方 agent-instructions 插件在**每次会话**（含重启、切换模型）
  重新注入 —— 它是唯一能"每次开局都让模型看见"的通道。但 AGENTS.md 只有 10KB，
  塞不下 443 个能力位全名，也不该塞（每次注入都吃上下文）。

  ⇒ 拆两层：
    ① `~/.dsh/CAPABILITIES.md`：能力宣言（443 位按域分组全列 + 怎么调 + 各层真源），
       由本脚本生成，**永远跟着注册表最新**（绝不手抄）。
    ② `~/.dsh/AGENTS.md` 里写"开工先跑自检"的指令并指到这里 —— 模型每次开局读到指令，
       跑一次 `sensory_neighborhood status` 拿活读数，再按需读 CAPABILITIES.md 查具体名字。

用法：
  python tools/gen-capability-manifest.py            # 生成（写 ~/.dsh/CAPABILITIES.md）
  python tools/gen-capability-manifest.py --print    # 只打印不写
  python tools/gen-capability-manifest.py --check    # 只核对：宣言是否与注册表同步
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from collections import defaultdict
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_DSH_HOME = Path(os.environ.get("DSH_HOME") or (Path.home() / ".dsh"))
_OUT = _DSH_HOME / "CAPABILITIES.md"


def _caps() -> dict:
    sys.path.insert(0, str(_ROOT))
    from gbt_allinone.caps_registry import BENIGN_CAPS
    return dict(BENIGN_CAPS)


def _plugins() -> list:
    p = _DSH_HOME / "profiles" / "desktop" / "cordis.patch.yml"
    if not p.is_file():
        return []
    import re
    txt = p.read_text(encoding="utf-8", errors="replace")
    ids = re.findall(r"^\s*-\s*id:\s*([A-Za-z0-9_.@/-]+)\s*$", txt, flags=re.M)
    out = []
    for i in ids:
        if i not in out:
            out.append(i)
    return out


def _skills() -> list:
    p = _ROOT / "state" / "skill_atlas.json"
    if not p.is_file():
        return []
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except Exception:                                             # noqa: BLE001
        return []
    ks = d.get("skills") or d.get("items") or []
    return [str(s.get("name") if isinstance(s, dict) else s) for s in ks if s]


def render() -> str:
    caps = _caps()
    plugins = _plugins()
    skills = _skills()
    by_domain = defaultdict(list)
    for k, v in caps.items():
        by_domain[str((v or {}).get("domain") or "other")].append(k)

    L = []
    L.append("# GBT小土豆V8 · 能力宣言（自动生成，勿手改）")
    L.append("")
    L.append("> 本文件由 `tools/gen-capability-manifest.py` 从**注册表真源**生成。")
    L.append("> 每次重启 / 切换模型，`~/.dsh/AGENTS.md` 会被重新注入；模型应**先跑自检**拿活读数，")
    L.append("> 再按本文件查具体名字。手改无效——下次生成会覆盖。")
    L.append("")
    L.append("## 三层邻域总账")
    L.append("")
    L.append("| 层 | 数量 | 真源 | 怎么查 |")
    L.append("|---|---|---|---|")
    L.append("| 自身能力位 | **%d** | 注册表 `BENIGN_CAPS` | `op=capability kind=%s` |"
             % (len(caps), "xxx"))
    L.append("| 外部插件 | **%d** | `cordis.patch.yml` 的 `- id:` | 插件管理器 |" % len(plugins))
    L.append("| 技能 | **%d** | `state/skill_atlas.json` | `skill` 工具按名加载 |" % len(skills))
    L.append("")
    L.append("**合计 %d 个单元。** 单点查：`sensory_neighborhood op=nerve unit=<名字>`；"
             "全量扫：`op=scan`；漂移：`op=drift`。" % (len(caps) + len(plugins) + len(skills)))
    L.append("")
    L.append("## 自身能力位按域（%d 个）" % len(caps))
    L.append("")
    for dom in sorted(by_domain):
        ks = sorted(by_domain[dom])
        L.append("### `%s`（%d）" % (dom, len(ks)))
        L.append("")
        L.append("`" + "` · `".join(ks) + "`")
        L.append("")
    L.append("## 外部插件（%d 个）" % len(plugins))
    L.append("")
    L.append("`" + "` · `".join(plugins) + "`" if plugins else "（取不到）")
    L.append("")
    L.append("## 技能（%d 个，按需加载）" % len(skills))
    L.append("")
    L.append("> 全名太多不列全，用 `skill` 工具按名加载，或用 `sensory_neighborhood op=nerve unit=<名>` 先查在不在。")
    L.append("> 前 60 个示例：" + "` · `".join(sorted(skills)[:60]))
    L.append("")
    L.append("---")
    L.append("")
    L.append("## 怎么用（别绕门）")
    L.append("")
    L.append("- 唯一执行入口：`api.run_task(kind, payload)`；框架能力走 "
             "`gbt_universal_plug op=capability kind=<能力位>`。")
    L.append("- 先看再动：`action_gate` 四查 → 拿 gate_id → 做完 close。")
    L.append("- 汇报前必过 `claim_gate op=precheck`（数字/sha/文件/生产台账/能跑，任一不符不许汇报）。")
    L.append("- 该长期保留的：`consolidation_guard.consolidate`（**必须落生产台账**，读回条数>0）。")
    L.append("")
    return "\n".join(L)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="生成 GBT 能力宣言")
    ap.add_argument("--print", action="store_true", dest="do_print")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    body = render()
    if a.do_print:
        print(body)
        return 0
    if a.check:
        if not _OUT.is_file():
            print("❌ 宣言不在盘: %s" % _OUT)
            return 1
        cur = _OUT.read_text(encoding="utf-8")
        caps = len(_caps())
        ok = ("自身能力位 | **%d**" % caps) in cur
        print(("✅ 宣言与注册表同步（%d 个能力位）" % caps) if ok
              else "❌ 宣言与注册表不同步（当前 %d），请重跑生成" % caps)
        return 0 if ok else 1
    _OUT.parent.mkdir(parents=True, exist_ok=True)
    _OUT.write_text(body, encoding="utf-8")
    print("写出: %s（%d 字节）" % (_OUT, len(body.encode("utf-8"))))
    print("  自身能力位 %d · 外部插件 %d · 技能 %d"
          % (len(_caps()), len(_plugins()), len(_skills())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
