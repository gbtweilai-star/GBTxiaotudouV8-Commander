# -*- coding: utf-8 -*-
# gbt-capability: filesystem_write  ⏻ 开发者：自由的风 · GBT小土豆V8 · 永久钢印
"""编码纪律 · **判据层**（对 `coding_discipline` 的机检增补，2026-11-28 主人令）。

## 分层（这条分层是本模块存在的理由，别混）

| 层 | 模块 | 管什么 | 形态 |
|---|---|---|---|
| **懂** | `gbt_allinone/coding_discipline.py`（原有，296 行） | 8 阶段工作流 + 9 条不变量 + 10 级验证阶梯 + 28 章宪章摘要；`detect()` 认出编程意图，`apply_llm()` 自动注入 | 提示词（自动生效但靠自觉） |
| **拦** | **本模块** | 只做两件能机检的事：改动归因、成功判据 | 纯函数判据（可拒、可复跑、可证伪） |

原版已经把「不改无关代码、不做顺手大重构、不清理任务范围外的文件」写进 `PHASES["implement"]`
与 `INVARIANTS[2]`，「验证阶梯」写进 `VERIFICATION_ORDER` —— 但那些是**语言**，不是**闸**：
模型完全可以读懂、同意、然后照样改。本模块把其中最硬的两条变成**能拒的判据**，接进
`action_gate`。因此本模块**不重复定义任何原则文本**（重复 = 两处漂移），只从原版引用。

## K3 交易式改动的机器口径（原判据："每一行改动都必须能直接指回用户请求"）

1. **越界文件**：diff 里出现的文件必须 ⊆ 本次声明 `touched_files`。没声明的被改了 ⇒ `orphans`。
2. **纯格式化 hunk**：某 hunk 的 added 行与 removed 行**去掉全部空白后完全相同** ⇒ 语义零变化。
   判据是"去空白后集合相等"而不是"行数相等"：只改缩进/对齐/换行必被抓，
   真改语义哪怕只差一个字符**不会**误杀。

## K4 目标驱动的机器口径（原判据："定义成功判据，循环直到验证通过"）

`verify_steps=[{step, verify}]` 每步都要有 `step`、有 `verify`，且 `verify` 不许是弱判据
（"能跑"/"看起来对"/"make it work"/"works" —— 原文点明弱判据会退化成"每次回来问人"）。

## 边界（诚实声明）

**不跑 git、不改文件、不删代码、不读仓库状态。** 只吃调用方传进来的 diff 文本与清单做判定。
真跑 `git diff` 与真做归因声明由调用方（`action_gate.close` 的调用者）负责。

## 来源

`multica-ai/andrej-karpathy-skills`（MIT，68 行纯提示词，236,285★）。整包塞进能力位没用：
取到文字 ≠ 遵守文字，且模型得先想到"去取一次"——那是循环论证。所以只吸收可机检部分。
"""
from __future__ import annotations

import re

# ── 与原版对齐：本模块负责的只是原版里的这两块（引用，不复制）──
PRINCIPLES_BUILT_ON = {
    "K3_surgical_changes": {
        "judges": ["越界文件", "纯格式化 hunk"],
        "originates_from": "coding_discipline.INVARIANTS[2]（不覆盖用户未提交改动/不清理任务范围外文件）"
                           " + PHASES['implement']（不改无关代码/不做顺手大重构）",
        "test": "「每一行改动都必须能直接指回用户请求」",
        "entry": "gate_surgical(diff_text, touched_files)",
    },
    "K4_goal_driven_execution": {
        "judges": ["每步都有 verify", "verify 不许是弱判据"],
        "originates_from": "coding_discipline.VERIFICATION_ORDER（10 级验证阶梯）",
        "test": "「定义成功判据，循环直到验证通过」",
        "entry": "gate_goal(verify_steps)",
    },
}

# 弱判据黑名单（原文："weak criteria ('make it work') require constant clarification"）
_WEAK_VERIFY = frozenset({
    "能跑", "跑起来", "跑得起来", "看起来对", "看起来没问题", "应该可以", "试试看",
    "make it work", "works", "it works", "should work", "seems fine", "looks good",
    "ok", "done", "完成", "搞定", "修好了", "改好了",
})
_WEAK_VERIFY_MIN_CHARS = 6          # 弱判据之外，verify 至少这么长才算描述了判据

# ── unified diff 解析 ────────────────────────────────────────────────────────
_HUNK_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
_NEWFILE_RE = re.compile(r"^\+\+\+ (?:b/)?(.+?)(?:\t.*)?$")
_DIFFGIT_RE = re.compile(r"^diff --git a/(.+?) b/(.+?)$")


def parse_diff(diff_text: str) -> list:
    """把 unified diff 解析成 [{file, hunks:[{header, added[], removed[]}]}]。

    ｜只认 `diff --git` / `+++ b/` 与 `@@` 头；`/dev/null`（新增/删除文件）按字面文件记。
    解析不了的行一律跳过 —— 本函数不抛异常，坏输入得到空目录比炸掉调用方好。
    """
    files, cur_file, cur_hunk = [], None, None
    for raw in (diff_text or "").splitlines():
        m = _DIFFGIT_RE.match(raw)
        if m:
            cur_file = {"file": m.group(2), "hunks": []}
            files.append(cur_file)
            cur_hunk = None
            continue
        m = _NEWFILE_RE.match(raw)
        if m and not raw.startswith("+++ /dev/null"):
            name = m.group(1).strip()
            if cur_file is None or cur_file.get("file") != name:
                cur_file = {"file": name, "hunks": []}
                files.append(cur_file)
            cur_hunk = None
            continue
        m = _HUNK_RE.match(raw)
        if m and cur_file is not None:
            cur_hunk = {"header": raw.strip(), "added": [], "removed": []}
            cur_file["hunks"].append(cur_hunk)
            continue
        if cur_hunk is None:
            continue
        if raw.startswith("+") and not raw.startswith("+++"):
            cur_hunk["added"].append(raw[1:])
        elif raw.startswith("-") and not raw.startswith("---"):
            cur_hunk["removed"].append(raw[1:])
    return files


def _nows(lines: list) -> list:
    """去掉行内全部空白字符（缩进/换行/对齐都不算语义）。"""
    return sorted(re.sub(r"\s+", "", ln) for ln in lines)


def is_formatting_hunk(hunk: dict) -> bool:
    """这个 hunk 是不是纯格式化（去空白后增删完全一致 ⇒ 语义零变化）。

    判据是"去空白后集合相等"，不是"行数相等"：
    - 只改缩进/对齐/换行 ⇒ 去空白后逐行相同 ⇒ True（抓出来）
    - 真改了语义（哪怕改一个字符）⇒ 去空白后必有差异 ⇒ False（不误杀）
    空 hunk（增删都空）不算格式化噪声 —— 那是解析残留。
    """
    added, removed = hunk.get("added") or [], hunk.get("removed") or []
    if not added and not removed:
        return False
    return _nows(added) == _nows(removed)


def gate_surgical(diff_text: str, touched_files=None) -> dict:
    """K3 判据：diff 逐 hunk 归因。

    参数：
      diff_text     unified diff 全文（调用方真跑 `git diff` 拿到的）
      touched_files 本次任务显式声明的改动文件（相对路径或文件名均可）

    返回 ok / files_seen / files_declared / orphans / formatting_noise / refuses。
      - `touched_files` 为 None ⇒ 只报事实不判红（`declared=False`），
        因为"没声明"不等于"越界"，本模块不替调用方编白名单。
      - 给了 `touched_files` ⇒ diff 里每个文件都必须能对上声明，对不上就是 orphan。
    """
    files = parse_diff(diff_text)
    seen = [f["file"] for f in files if f.get("file")]
    noise = []
    for f in files:
        for h in f.get("hunks") or []:
            if is_formatting_hunk(h):
                noise.append({"file": f["file"], "hunk": h["header"]})

    declared = None
    if touched_files is not None:
        if isinstance(touched_files, str):
            declared = {x.strip() for x in touched_files.split(",") if x.strip()}
        else:
            declared = {str(x).strip() for x in touched_files if str(x).strip()}

    if declared is None:
        return {"ok": True, "principle": "K3_surgical_changes", "declared": False,
                "files_seen": seen, "files_declared": None,
                "orphans": [], "formatting_noise": noise,
                "why": "没声明 touched_files ⇒ 只报事实不判红（本模块不替你编白名单）"}

    def _hit(fp: str) -> bool:
        base = fp.replace("\\", "/")
        while base.startswith("./"):
            base = base[2:]
        for d in declared:
            dd = d.replace("\\", "/")
            while dd.startswith("./"):
                dd = dd[2:]
            if base == dd or base.endswith("/" + dd) or dd.endswith("/" + base):
                return True
        return False

    orphans = [fp for fp in seen if not _hit(fp)]
    refuses = []
    if orphans:
        refuses.append({"rule": "越界文件",
                        "why": (f"这些文件被改了但没在 touched_files 里声明：{orphans[:4]} ⇒ "
                                "K3「每一行改动都必须能直接指回用户请求」")})
    if noise:
        refuses.append({"rule": "纯格式化 hunk",
                        "why": (f"{len(noise)} 个 hunk 去掉空白后增删完全相同（语义零变化）："
                                f"{[n['file'] for n in noise][:4]} ⇒ 不许顺手重新格式化")})
    return {"ok": not refuses, "principle": "K3_surgical_changes", "declared": True,
            "files_seen": seen, "files_declared": sorted(declared),
            "orphans": orphans, "formatting_noise": noise, "refuses": refuses,
            "why": ("改动可逐 hunk 归因" if not refuses
                    else "**有改动指不回本次请求，按 K3 红**")}


def _is_weak(text: str) -> bool:
    t = (text or "").strip().lower()
    if not t:
        return True
    if t in _WEAK_VERIFY:
        return True
    return len(t) < _WEAK_VERIFY_MIN_CHARS


def gate_goal(verify_steps) -> dict:
    """K4 判据：verify 清单必须每步都有可验证判据。

    `verify_steps` 形如 [{"step": "改 action_gate 加判据", "verify": "python -m unittest ..."}]，
    也接受 "步骤 → verify" 的纯字符串列表（按第一个箭头切）。
    弱判据（"能跑"/"看起来对"/"make it work"）按缺判据算 —— 原文点明弱判据会
    退化成"每次都要回来问人"。
    """
    if not verify_steps:
        return {"ok": False, "principle": "K4_goal_driven_execution", "count": 0,
                "missing": ["整个 verify_steps 为空 ⇒ 没有成功判据，模型只能猜"],
                "why": "**K4 红：没给任何成功判据**"}
    items = verify_steps if isinstance(verify_steps, (list, tuple)) else [verify_steps]
    missing, parsed = [], []
    for i, it in enumerate(items, 1):
        if isinstance(it, dict):
            step, verify = str(it.get("step") or "").strip(), str(it.get("verify") or "").strip()
        else:
            parts = re.split(r"\s*(?:→|->|=>)\s*", str(it), maxsplit=1)
            step = parts[0].strip()
            verify = parts[1].strip() if len(parts) > 1 else ""
        if not step:
            missing.append(f"第 {i} 步没有 step（干什么）")
        if _is_weak(verify):
            missing.append(f"第 {i} 步的 verify 缺失或太弱（{verify or '空'}）"
                           f" ⇒ 要写成可跑的判据：命令 / 断言 / 阈值")
        parsed.append({"step": step, "verify": verify})
    return {"ok": not missing, "principle": "K4_goal_driven_execution",
            "count": len(parsed), "steps": parsed, "missing": missing,
            "why": ("每步都有可验证判据" if not missing
                    else "**K4 红：有步骤没有可验证的成功判据**")}


def status() -> dict:
    """自描述：本模块是判据层，原则文本在 coding_discipline（不重复定义）。"""
    return {"ok": True, "module": "coding_judges", "layer": "judges（拦）",
            "principles_layer": "gbt_allinone/coding_discipline.py（懂：8 阶段+宪章+自动注入）",
            "built_on": dict(PRINCIPLES_BUILT_ON),
            "does_not": ["不跑 git", "不改文件", "不删代码", "不读仓库状态", "不重复定义原则文本"],
            "wired_at": "action_gate.preflight(verify_steps=) / action_gate.close(diff=, touched_files=)",
            "source": "multica-ai/andrej-karpathy-skills (MIT, 68 行提示词) — 只吸收可机检两条",
            "主人令": "2026-11-28「直接把这个能力融合进万能插的大脑执行层」"}
