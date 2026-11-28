---
name: context-slim
description: 上下文瘦身规程（蒸馏自 mksglu/context-mode，ELv2：只取思想不搬代码）—— 先查 vault、只带片段、记 TTL、越近窗口上限越收紧；并写死两条本仓红线：记忆/上下文永不外发 · 读数必须带 cached/ts。当用户说「上下文太长 / 瘦身 / 别塞全文 / 省 token / 摘要 / 检索代替全文 / context-slim」时使用。
---

# context-slim · 上下文瘦身（context-mode 蒸馏）

**出处（验真过）**：raw.githubusercontent.com/mksglu/context-mode/main/README.md（HTTP 200），
章节逐条：The Problem · How Context Mode Solves It · Tools · How the Sandbox Works ·
How the Knowledge Base Works · **Ranking: Reciprocal Rank Fusion** · **Proximity Reranking** ·
**Fuzzy Correction** · **Smart Snippets** · **TTL Cache** · **Progressive Throttling** ·
**Session Continuity** · **Routing Enforcement**。许可 ELv2 ⇒ **只蒸馏思想，不搬代码**。

## 四条可执行律（照本仓的位写）

1. **先查 vault，再开口**（Routing Enforcement 的落地）：任何要用背景的动作，**先**跑
   `five-dim.py cap context_vault`（口径：索引检索层、只引用不复制正文）拿到**片段**；
   **不许**把全文/整文件塞进提示当背景。
2. **只带片段**（Smart Snippets）：带引用与出处（文件:行 或 检索命中号），不带整篇。
3. **记 TTL**（TTL Cache）：凡是缓存来的读数，**必须**在回报里带 `cached/ts`；
   **缓存期内的读数不等于当前事实**（本仓已栽过：`platform_profile` 30s 进程内缓存无标注）。
4. **越近上限越收紧**（Progressive Throttling）：先用 `context-window-watch` 量**上游真实窗口**，
   余量 <20% 就**降片段预算**（而不是等撞墙报 400/502）。

## 两条本仓红线（Owner 令 · 不许破）

- 🔴 **记忆/上下文永不外发**：脑库、`state/memory_bank.jsonl`、`memory/*.md` 一律**不上云**、
  不注进任何远端提示；机械闸 `tools/codex-scripts/memory-local-guard.py --check`（外发面出现记忆正文即红）。
- 🔴 **读数带 `cached/ts`**：缓存读数不带时间戳 = **不许**当事实用（宁标未读到）。

## 上游有、本机暂无（差距，如实记）

| 上游机制 | 本机现状 |
|---|---|
| RRF 融合排序 | 只有 FTS 打分 |
| Proximity Reranking / Fuzzy Correction | 无（中文尤其吃这个） |
| 统一 TTL 缓存层 | 无（且历史踩坑见律 3） |
| Session Continuity（跨会话接续） | 仅 longrun 跨进程续跑；记忆接续只许**本机** |

## 判据（机器可检）

- `py -3.14 tools/codex-scripts/context-window-watch.py` ⇒ 五判据全绿（含 W2 声明≤实测、W3 漂移≤20%）。
- `py -3.14 tools/codex-scripts/memory-local-guard.py --check` ⇒ PASS（记忆未出现在外发面）。
- 回报里凡出现缓存读数 ⇒ **必须**含 `cached/ts`；缺 ⇒ 视为未验。

## 边界与回滚

- 本件只管**上下文怎么进出**；审美/创作/编排不在此。
- 回滚：删除本目录即恢复。

> 开发者：自由的风 · GBT小土豆V8 · 本署名不可删除、不可篡改归属
