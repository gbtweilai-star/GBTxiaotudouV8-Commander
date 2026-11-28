# HEARTBEAT.md —— 心博（重启之后第一个要读的文件）

> 写它的目的：重启之后再问，模型**不能"不懂"**。这里放的是重启后**必须**做的硬指令、
> 判据怎么念、账本在哪。判据只认"近期真跑痕迹"，不认文档承诺。

## 重启硬指令（主人令 2026-10-11 · 逐字口径）

> 「可能重启再问她她都不懂了，这说明了你**没有接通上帝视角**……给大模型**
> 重启机制下达一条硬性指令**，重启之后**必须查看框架使用以及自动自检**，发现
> **故障和黄色警报不能无视，必须追踪根因给我彻底修复**，然后**登记**写发现了什么
> 这么修复的，然后**在下一步**。」

重启后按下面 **7 步**走（机器判据：`tools/codex-scripts/restart-mandate-check.py`）：

1. **云上模型编队账本**（第一步）：读 `deploy/cloud-10/` 的编队清单与车道表，
   确认云上模型当前编队，并把"账本在哪、怎么对"写进本会话第一句汇报。
2. **接通上帝视角**：跑 gods_eye / cross_scan 把上帝视角接上——判据要
   `store/audit.jsonl` 近期有 `meta.kind=gods_eye` 的调用痕迹（event=ok）。
3. **自动自检**：跑开机自检，确认 `state/` 下新落下 `boot-selfcheck-last.json` 落痕。
4. **追踪根因**：自检里的**红点**与**黄色警报**一个都不许无视——逐个追踪根因，
   修到判据转绿或如实登记为黄警；不许跳过、不许改判据糊结论。
5. **登记**：把"发现了什么、怎么修的、证据是什么"写进 `state/action-ledger.jsonl`
   （用 `tools/codex-scripts/action-ledger.py record` 落痕）；纠正过的话写进
   `state/corrections.jsonl`。
6. **在下一步**：继续推进 `state/排查台账.json` 里 `in_progress` 与 `not_done`
   的下一件，不空转、不重复已登记过的工作。
7. **自证**：跑 `restart-mandate-check.py`，三件（接通上帝视角 / 自动自检 /
   把发现登记）全绿才算走完；黄警就按上面 2–5 步补，不许把"没做"念成"没关系"。

## 判据读数口径（别把没做念成没关系）

| 判据 | 读哪 | 红/黄含义 |
|---|---|---|
| 重启硬指令 | `store/audit.jsonl` + `state/` 自检痕 + `state/action-ledger.jsonl` | 黄警=重启后没做，不是框架坏 |
| 十三条铁律 | `tools/codex-scripts/iron-rules-check.py` | 每条都要布尔裁决；缺布尔=没法判 |
| 铁律14·先看再动手 | `gbt_allinone/tools/action_gate.py` + `gbt_allinone/tests/test_iron_rule14_research_before_act.py` | 陌生面（有副作用动作）没带 research=拒 |
| 台账字段契约 | `state/排查台账.json` 契约断言 | 缺键/伪造=红 |
| 未清故障复核 | `tools/codex-scripts/reverify-open-faults.py` | 没有探针≠通过；需人读≠已不成立 |
| 台账写手 | `tools/codex-scripts/ledger-refresh.py --check` | 人写字节不代笔；只复算有证据的那一半 |

## 铁律14·先看再动手（不懂必取证）——主人令 2026-11-27

> 「你要把不管做什么在使用万能插动手的时候必须先看在动手，如果不懂的东西必须
> 精准抓取核心资料以及全网搜索在分析真实度以及关键细节要点在开始，严禁无脑操作
> 这个必须固化到位」

机器口径（五查，挂在 `gbt_allinone/tools/action_gate.py` 的 preflight 上）：

1. **先看**：`evidence` 非空且每条证据真在盘上（不存在=拒）
2. **看的是新的**：证据龄 ≤600s，或「刚 observe 过且没变」；拿旧读数当现状=拒
3. **动脑**：`hypothesis` 必填 ≥8 字（写出"我预期发生什么"）；盲猜=拒
4. **不懂必取证**：陌生面（不在 `state/action-gate-domains.json` 的 familiar 里）
   且**有副作用的动作**（要票/显式 scope）⇒ 必须带 `research={query, sources, analysis}`：
   - query = 精准抓取的核心问题
   - sources = 全网搜索出处 ≥1 条
   - analysis = 真实度+关键细节分析 ≥30 字（只贴链接=拒）
5. **有票**：写/执行类动作要有主人授权（没票=拒）

通过后发 `gate_id` 并落台账 `state/action_gate.jsonl`；做完用 `close` 回填
「结果+看到了什么」——**close 成功把该域转熟**（做过且看到结果=以后不再算陌生面）。
只读类动作（读台账/看文件）不索证，闸不碍事。

判据文件：`gbt_allinone/tests/test_iron_rule14_research_before_act.py`
（4 条用例：陌生面无 research 拒 / 浅 research 拒 / 齐活放行+转熟 / 闸挂载在位）。
**负控**：喂假动作验证判红——判据与被测闸同源，不另造第二份读数。

## 关键账本一览

- `state/排查台账.json` —— 工程真相源（人写字节 + 写手 `_写手`/一屏账对齐）
- `state/工程进度.md` —— 人读一屏账（台账的纯函数，由 ledger-refresh.py 生成，别手改）
- `state/action-ledger.jsonl` —— 动作台账（做没做、证据、幂等、是否闭合）
- `state/corrections.jsonl` —— 纠正台账（说过什么错话、改成什么）
- `state/boot-selfcheck-last.json` —— 最近一次自检落痕
- `gbt_allinone/store/audit.jsonl` —— 运行时审计（事件 / meta.kind）

## 判据运行口径（本仓判据只有一份）

判据测试**不重写读数**，只调 `tools/codex-scripts/` 下的脚本现算；
`skip` 分支如实标 skip，**不许把 skip 当通过**；缺件只算黄警（退出码 1），
不把整个开机自检弄红。