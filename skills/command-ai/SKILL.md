---
name: command-ai
description: 指挥触手总纲（蒸馏自 Hands-on-AA part_2 第七章 外部工具调用 + 吴恩达 Agentic AI 四范式 + 交大 AgentConductor 思想）—— 工具面怎么接、按难度怎么派、失败了怎么归因、连接怎么登记。当用户说「指挥 AI 干活 / 指挥触手 / 接工具 / 工具调用 / MCP / 这次该派几根触手」时使用。
---

# command-ai · 指挥触手总纲（主脑照着做）

**出处（可现读）**：vendor/hands-on-aa/part_2/chapter_7.ipynb（第七章 外部工具调用，44 cells / 38 节：
7.1 简介 · 7.2 必要性 · 7.3 三类工具[信息检索/计算执行/设备控制] · 7.4 如何选择并使用工具）；
part_2/chapter_6 记忆与检索增强 · chapter_8 推理规划与树搜索；
吴恩达 Agentic AI 四范式；交大 AgentConductor「指挥家」（按难度动态编排）。**只蒸馏方法，不搬代码。**

## 一、指挥五步（每次下活都走这条）

1. **判活**：这条是读还是写？要不要授权？—— 读类直连，写类过门（`five-dim.py cap` 唯一门）。
2. **派单**：**按难度决定派几根触手**（指挥家思想）——
   简单活 1 根；有依赖就 `wf_define` 画 DAG 再 `wf_run` 跑；**不要固定几根，也不要无脑全上**。
3. **接工具**：她内部=能力位；给外部用=**MCP 工具**（`command-ai-mcp.py`，每个工具代理到 `run_task`，**不是旁路**）。
4. **归因**：失败先分**授权墙**还是**真失败**（`failure-attribution-check.py`）—— **先补钥匙，再谈修故障**。
5. **留痕 + 登记**：每次调用落审计；新增连接**必须登记**（`tentacle-link-registry.py --check`，AGENTS.md 0b）。

## 二、四范式 → 她已有的位（不许重复造）

| 范式 | 她的位 | 用法 |
|---|---|---|
| **Tool Use** | `omni_plug` 五类插座 · 295 能力位 | 工具面已存在；要么 cap 调，要么封 MCP 给外部 |
| **Reflection** | `truth_scan` · `cross_scan` · `selfscan` · `gbt-audit` | 交付前先自检 |
| **Planning** | `wf_define` + `wf_run`（DAG / 分层并行 / 断点续跑） | 大问题拆 TODO 图 |
| **Multi-agent** | `stigmergy` · `collab_gateway` · `gbt-delm-swarm` | 去中心协作，不设中央编排器 |

## 三、三条铁律（翻车点都在这）

1. **工具描述就是契约**：名字 / 入参 / 返回写死；含糊 = 乱调（chapter_7 的失败案例）；
2. **先授权后动作**：工具自己不许绕门；缺授权**如实报缺哪个作用域**，**不许找旁路**；
3. **不许当绿**：取不到读数写「未读到」；空账 ≠ 没违规（假绿比报错更坏）。

## 四、今天的真读数（照这个优化，别拍脑袋）

- **失败归因**（audit 尾部 45,180 行）：`ok 37,671` · **授权墙 3,657** · **真失败 530** · other 3,321
  ⇒ **87.3% 的失败是缺钥匙，不是她坏**（墙:真 ≈ 6.9:1）——**优化顺序：先发钥匙，再修故障**。
- **真失败 top**：`omni_plug 13` · `code_patch 11` · `security_status 5` · `llm_chat 4`（个位数，正常）。
- **触手连接**：7,660 资产 · 209 真触手 · 8 个 `domain:` 命名空间 · 真连接 2,102 条（头名 23.1%，健康）。
- **提速已做**：CLI 重复调用 4–8x（6.3/5.5/12.9s → 2.2/1.6/1.7s）· 同进程热发 1ms。

## 五、可复制的命令（主脑直接用）

    py -3.14 tools/codex-scripts/tentacle-link-registry.py --check      # 连接登记有没有漏/泛绑
    py -3.14 tools/codex-scripts/failure-attribution-check.py --build   # 失败归因（墙 vs 真失败）
    py -3.14 tools/codex-scripts/context-window-watch.py                # 开工先量窗口
    py -3.14 tools/codex-scripts/five-dim.py cap <能力位> <payload>      # 唯一门
    claude mcp add command-ai --transport stdio -- py -3.14 <本仓>\tools\codex-scripts\command-ai-mcp.py  # 让外部 CLI 调她

## 六、开工即盯（监工）+ 双插（主人令 2026-10-15）

**① 监工**：任务一开始就盯触手干活 ——

    py -3.14 tools/codex-scripts/tentacle-watch.py --watch 300     # 每 15 秒一读数（活动 / 授权墙 / 真失败）
    py -3.14 tools/codex-scripts/tentacle-watch.py --check         # 静态体检：账可读 + 双插率

- 读数规则：**只有授权墙、没有真失败 ⇒ 先补钥匙，不是她坏**（判据会自己提示）；
- 卡住检测：有事件但 60 秒内**零新事件**且派单未回执 ⇒ 报「可能卡住」。

**② 双插**：**每个上下文（资产）至少两根触手插着**（冗余，不许孤挂单点）；

- 判据：`tentacle-watch.py --check` 的 **W3 双插率**（≥2 根触手）；
- **今日真读数：双插仅 7.5%，单插/无插 7,084 个 ⇒ 不达标**（待办红线，不许当绿）；
- 补法：优先给**产线/成片/在役件**补第二根触手（读一根、写一根，或主用+备用通道）。

## 七、双插 = 双通道（context-mode 思路落在触手上 · 主人令 2026-10-15）

**出处（现读）**：github.com/mksglu/context-mode —— `ctx_execute` 起隔离子进程，**只有 stdout 进上下文**，
原始数据永不离开沙箱；hooks 在调用前**阻断/改道**（指令文件只能引导，**hooks 才能拦**）。

**每根触手插两根线**：

| 插口 | 干什么 | 落在哪 |
|---|---|---|
| **① 原生口（raw）** | 真实输出**全量落盘**，留证、可复查、可核哈希 | **镜像沙箱** `store/mirror_space/dimension/tentacle-raw/<ts>-<位>.txt` |
| **② 沙箱口（slim）** | 只把**摘要(≤2KB) + 指针 + sha256** 送进上下文 | 同左（返回值） |

```powershell
py -3.14 tools/codex-scripts/tentacle-sandbox-plug.py --call <能力位> --payload-json '{...}'   # 双通道调用
py -3.14 tools/codex-scripts/tentacle-sandbox-plug.py --selftest                            # S1–S4 自测
py -3.14 tools/codex-scripts/tentacle-double-plug.py --check                                # 双插率（登记面）
```

**判据（fail-closed）**：S1 原生口落盘可读 · S2 摘要 ≤2KB · S3 削减率可算 · S4 取不到读数=红 · **S5 raw 必须落在镜像沙箱内** · **S6 原生口已登记进触手表**（真能力位名，过在册闸）；
登记面：`tentacle-watch.py --check` 的 **W3 双插率**（现 **95.6%**，剩 334 条全在 `_upstream` 第三方 ⇒ 保留）。

**规矩**：raw 只留本地 ⇒ **记忆/原始数据永不外发**；上下文只过瘦身件。

## 八、执行任务时自纠（自纠环 · 主人令 2026-10-15）

**她执行任务时，上下文里一出现异常就第一时间纠正** —— 四类可检异常，纠正动作白名单：

```powershell
py -3.14 tools/codex-scripts/self-correct-loop.py --check     # 开工/干活中随时看
py -3.14 tools/codex-scripts/self-correct-loop.py --selftest  # 10/10（含越权负控 + 虚报负控）
```

| 异常 | 检出依据 | 纠正 |
|---|---|---|
| `auth_wall` | 审计里 `auth_denied` | **只提示主人补钥匙**（AI 无权自给）· **不自动** |
| `real_fail` | `error`/`exception` | 自动重试（≤2 次 · 退避 2 s） |
| `unregistered_output` | 产出未进登记表 | 自动补登记 |
| `unreadable` | 取不到读数 | **如实报「未读到」** · 绝不当绿 |

🔴 **越权闸**：`grant_scope` / `edit_policy` / `edit_gate` / `deploy` / `publish` / `revoke_grant` ——
**一律拒绝**（自纠环永不给自己发钥匙、永不改门）；白名单外的动作 fail-closed 拒。

**与监工的分工**：`tentacle-watch` 是**看**（活动/墙/真失败）；本件是**看+纠**（检出→白名单纠正→留痕）。

## 九、开工自检（一发全跑 · 主人令 2026-10-15）

```powershell
py -3.14 tools/codex-scripts/selfcheck-all.py            # 全跑（含窗口，约 2 分钟）
py -3.14 tools/codex-scripts/selfcheck-all.py --quick    # 5 件 · 约 1 秒（干活中随时跑）
```

六件：**窗口先量** · **连接登记** · **监工双插** · **双插率** · **失败归因** · **自纠环** ——
**哪条红当场知道**；有红即非零退出（可直接接进 AGENTS.md 的 0/0b 步）。

实测（quick）：连接登记 PASS 6/0 · 监工 PASS 4/0 · 双插 PASS 3/0 · 失败归因 PASS 3/0 · 自纠 PASS 2/0 ⇒ **合计 OK 5 · 红 0**。
⚠️ 窗口先量那件实测 **114 s**（慢），且它输出格式与判据行不同 ⇒ 本件对它只报 rc，**不当判据行念**（如实）。

## 十、边界与回滚

- 本件只**指挥与接线**：不新增算力、不装外部包、不碰 `policy.py`；
- 与 `gbt-command`（指挥人视角）· `gbt-audit`（审计动作）· `gbt-integration`（用外部 CLI）分工明确；
- 回滚：删本目录即恢复。

> 开发者：自由的风 · 守护者：公主土豆 · GBT小土豆V8 · 本署名不可删除、不可篡改归属
