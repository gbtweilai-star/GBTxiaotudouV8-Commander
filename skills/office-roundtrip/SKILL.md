---
name: office-roundtrip
description: Univer 蒸馏件 —— 改**既有** Office 文件（xlsx/docx/pptx）时只动目标，公式/批注/样式与其余成员**一字不许变**，且必须能读回。当用户说「改一下这个表/文档/PPT / 保留格式 / 往返编辑 / roundtrip / 别动别的地方」时使用。
---

# office-roundtrip · 往返编辑（Univer 蒸馏）

**出处（验真过）**：dream-num/univer README —— The Office Harness for AI Agents，
Spreadsheets · Documents · Presentations · Bases · Boards · PDFs；plugin architecture · formula engine ·
one Facade API（浏览器与 Node 同用）。原读取 raw.githubusercontent.com/dream-num/univer/dev/README.md（HTTP 200）。
**只蒸馏「可编辑产物」这一条；SDK/Canvas 那套本仓不照搬。**

## 本机差距（落稿时现读）

| Univer 内核 | 本机 genoffice 面 | 差距 |
|---|---|---|
| Facade 统一 API | CLI 子命令（info/convert/create/…） | 偏一次性生成/转换 |
| formula engine | 有 sheet，未见公式往返口径 | **缺公式往返判据** |
| **可编辑产物** | 偏生成与导出 | ★ **缺往返编辑**（本件补的就是这条） |

## 三不许（往返编辑的第一原则）

1. **只许动目标**：其余 zip 成员（xl/styles.xml、docProps/*、批注、关系表）**逐字节不许变**。
2. **不许顺手重算**：公式只在被显式要求时改；不许因为工具过一遍就把公式换成值。
3. **不许产出坏件**：改完必须还能被 genoffice info 读回。

## 判据（机器可检 · 已过门跑过）

    py -3.14 tools/codex-scripts/office-roundtrip-check.py --old <改前> --new <改后> --expect-changed <成员名片段>
    py -3.14 tools/codex-scripts/office-roundtrip-check.py --selftest

- 口径：OOXML 就是 zip ⇒ **逐成员 sha256**：①目标成员**必须**变 ②非目标成员**必须一字不变** ③成员集合不许变 ④仍能读回。
- 实测：--selftest **3/3**（正例绿 · 「顺手动了别处」红 · 「啥都没改」红）；**过门跑** rc=0 · ms=694（auth_consumed 有号）。

## 边界与回滚

- 本件只管「**改已有件**」；从零生成仍走 genoffice/office-*。
- 回滚：删除本目录即恢复。

> 开发者：自由的风 · GBT小土豆V8 · 本署名不可删除、不可篡改归属
