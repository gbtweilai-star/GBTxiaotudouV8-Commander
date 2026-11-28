---
name: qianlu-ai
description: 千鹿官方 CLI 操作指南。用户要求安装或更新 qianlu CLI、登录、检查登录状态、查看账号、退出登录，上传图片、视频、音频到千鹿素材库，或使用千鹿 AI 生图（文生图/图生图）和 AI 生视频（文生视频/图生视频/全能参考/首尾帧）时使用。所有千鹿操作必须通过 qianlu CLI 完成，不要直接构造 HTTP/OSS 请求、读取凭证文件或索要 Token。
---

# Qianlu CLI

通过 `qianlu` 命令操作千鹿。执行前先以 `qianlu --help` 和 `qianlu <command> --help` 为准，不猜测未实现的命令或参数。

## 沟通原则

- 用自然语言与用户沟通，不暴露 CLI 命令、参数、flag 等技术细节。
- 向用户提及生视频模式时使用中文名称（文生视频、图生视频、全能参考、首尾帧），不使用模式 key。
- 报错时用自然语言转述原因和下一步建议，不贴原始命令行或堆栈。

## 安全约束

> 以下约束针对 Skill 层（Agent 调用行为），确保 Agent 不绕过 CLI 直接操作后端。CLI 二进制层面的安全（凭证存储、网络请求、数据传输等）由 CLI 自身保证，持续加固中。

1. 只调用 `qianlu` CLI，不直接调用千鹿 HTTP API 或 OSS。
2. 不向用户索要密码、Token 或浏览器 Cookie。
3. 不在日志或 JSON 输出中暴露 Token、STS 凭证或签名。
4. 命令失败时保留 CLI 原始错误的关键部分，并给出下一步建议。
5. 账户 URL 子命令返回的目标 URL 含登录态参数（token/uuid/team_id），仅在 JSON 输出中返回 `url` 字段。不要在日志中额外打印，也不要转发给第三方。在 agent 环境中**不要把原始 URL 文本贴进对话正文**：优先以 Markdown 链接或平台按钮形式呈现供用户点击跳转（链接文案用"升级会员"等描述，不显示地址）；仅当用户明确索要原始地址时才展示 URL 文本。`--open` 仅在用户明确要求"直接打开浏览器"时使用。

## 错误引导

上传素材、生图、生视频等接口失败时，若错误信息命中下表关键词，agent 应调用对应 `qianlu urls <action>`（不带 `--open`）获取目标 URL，再以超链接或平台按钮形式呈现给用户点击跳转，不要把原始 URL 贴进对话正文，也不要自动打开浏览器：

| 错误关键词 | 引导动作 | 链接文案建议 |
|---|---|---|
| 空间不足 / 升级会员 / 购买会员 / 需要会员 | `qianlu urls buy-vip` | "升级会员" |
| 算力不足 | `qianlu urls buy-vip` | "升级会员" |
| 无法识别的错误信息（既非参数/网络/未登录等明确原因，也非上表关键词） | 直接提示，不调用 `urls` | — |

- 关键词匹配以 CLI 返回的 `error` 文本为准，不依赖错误码（错误码仅作辅助参考）。
- 呈现形式示例（Markdown）：`算力不足，请点击 [升级会员](<url>) 后重试`，其中 `<url>` 由 `qianlu urls buy-vip` 返回的 `url` 字段填入，**不要把 URL 作为纯文本展示**。**报错引导（算力不足、空间不足等）一律使用 `qianlu urls buy-vip` 引导到购买/升级会员页面，不要引导到购买算力包页面**；仅当用户**明确要求"购买算力包/充值算力"**时，才使用 `qianlu urls buy-point` 提供购买算力包链接。
- 若平台不支持可点击链接，可改用 `--open` 让 CLI 直接打开浏览器，并先用一句话说明原因。
- 明确原因的错误（参数非法、网络异常、未登录等）按原流程处理：保留 CLI 原始错误关键部分并给出下一步建议，不调用 `urls`。
- **所有跳转地址必须通过 `qianlu urls` 接口获取，严禁自行猜测、拼接或硬编码任何千鹿域名/路径**。
- 仅当用户明确索要原始地址时，才把 URL 文本展示给用户。

### buy-point（购买算力包）使用约束（强制）

`qianlu urls buy-point` 返回的是**购买算力包**页面 URL，与 `buy-vip`（购买/升级会员）是两个不同的页面。**严格区分使用场景，禁止混用**：

1. **报错引导一律用 `buy-vip`，不要用 `buy-point`**：提交任务（生图、生视频、上传素材等）返回"算力不足""空间不足""需要会员"等错误时，统一调用 `qianlu urls buy-vip` 引导用户**升级会员**，**不要**调用 `qianlu urls buy-point` 引导到购买算力包页面。
2. **`buy-point` 仅在用户明确要求时使用**：只有当用户**明确表达"购买算力包""充值算力""买算力"**等意图时，才调用 `qianlu urls buy-point` 提供购买算力包链接。用户只是抱怨"算力不够""没算力了"但未明确要求购买算力包时，仍按报错引导走 `buy-vip`。
3. **不要主动推荐购买算力包**：在功能介绍、任务提交流程、报错引导中，都不要主动提及或推荐"购买算力包"这一选项，除非用户先明确提出。
4. **链接文案区分**：`buy-vip` 链接文案用"升级会员"；`buy-point` 链接文案用"购买算力包"，不要混用文案。

### 无法识别的错误：直接提示，不要自愈

生图、生视频、上传素材等接口返回**无法识别的错误**（既非上表关键词，也非参数非法/网络异常/未登录等明确原因）时：

1. **直接把 CLI 返回的原始错误关键部分提示给用户**，附一句"建议联系千鹿官方支持或稍后重试"。
2. **禁止任何"自愈式"尝试**，包括但不限于：
   - 重新执行 `qianlu login` / `qianlu logout` 后再登录；
   - 清理凭证、刷新 token、切换团队；
   - 重装/更新 CLI、重试 install 脚本；
   - 换模型/换参数/换参考素材后重新提交（用户未明确要求时）；
   - 重复提交相同任务。
3. **不要调用 `qianlu urls home` 或任何 `urls` 子命令**作为兜底引导——无法识别的错误不等于"引导去官网"，引导只在命中"错误引导"表关键词时使用。
4. 仅当用户**明确要求**重试或换参数时，才允许重新提交；重新提交的取值仍须来自 `models` 返回，不得猜测。

## 结果展示兜底

生图、生视频等任务成功后，`outputs` 数组返回的是远程图片/视频 URL。部分 agent 客户端无法在聊天界面正常渲染远程 URL（表现为破图、加载失败、无预览）。为避免用户看不到生成结果，agent 在展示结果时按以下兜底流程处理：

1. **优先下载到本地展示**：任务成功后，直接将 `outputs` 中的远程结果文件下载到当前任务可访问的本地临时目录（如系统临时目录或当前工作目录下的临时文件夹），不先尝试远程 URL 展示。
2. **校验文件**：下载后校验文件扩展名与基本可读性（文件大小大于 0、扩展名与 `outputs` 中的类型一致）。
3. **用本地路径展示**：校验通过后，使用本地绝对路径以 Markdown 媒体形式展示给用户，同时提供本地文件路径供用户下载/查看。
4. **下载失败回退远程 URL**：若下载失败（网络异常、磁盘空间不足等），再用 `outputs` 中的远程 URL 以 Markdown 媒体形式（`![描述](url)` / 视频链接）展示给用户，并附一句说明（如"本地下载失败，已用在线链接展示"）。
5. **不重复提交任务**：兜底下载仅针对已成功返回的结果 URL，**不重新执行 `qianlu images generate` / `qianlu videos generate` 等生成命令**，也不因此消耗额外算力。
6. **对用户隐藏下载细节**：向用户说明时用自然语言（如"我把结果下载到本地方便你查看"），不要暴露下载命令、临时目录路径等技术细节，除非用户明确追问。

## 算力处理

1. **不要根据上下文推测用户剩余算力**：算力是服务端实时数据，上下文中的历史数字、过往任务消耗等都不能反映当前余额。仅当用户**明确询问**剩余算力时，才执行 `qianlu account` 获取最新数据；除此情况外不要主动推测或声明算力余额。
2. **不要因算力不足而阻止任务提交**：任务提交一律允许，不要以"算力可能不够"为由拒绝或拦截 `qianlu images generate` / `qianlu videos generate`。算力是否不足由服务端在提交时判定并返回错误，agent 收到算力不足错误后再按"错误引导"处理（统一调用 `qianlu urls buy-vip` 引导升级会员）。

## 模型与参数选取（强制）

**禁止凭空猜测模型 key 和任何参数（分辨率、宽高比、质量、时长、音频等）。** 一切取值必须来自 `qianlu images models` / `qianlu videos models` 的实时返回，不能用上下文记忆、历史经验或"常见值"硬填。

### 必须先查 models

执行 `qianlu images generate` / `qianlu videos generate` 前，**必须先执行对应的 `qianlu images models` / `qianlu videos models`（生视频按所需 `--mode` 查询）**，从返回 JSON 中读取模型与参数。**无论用户是否指定了模型 key 或参数值，都必须先查 models**：

- 用户**未指定**时，一律按下述"默认取值规则"选取，不得自行编造；
- 用户**指定**了模型或参数时，必须用 `models` 返回校验该值是否被支持（模型 key 是否存在、参数值是否在对应 `params` 列表中），不支持则向用户说明并给出可选范围，**不得直接采用用户值静默提交，也不得擅自替换为另一个猜测值**。
- 向用户展示模型列表时，**同时显示模型名称（`name`）和模型 key**，格式如 `QL Nano2 (banana-basic2)`，方便用户按名称或 key 选取。

### 默认取值规则

1. **默认模型 = `models` 数组的第一个元素**的 `key`。生视频需先按 `--mode` 取对应列表，再取第一个。
2. **每个参数的默认值**按以下顺序确定：
   - 优先用模型 `defaults` 对象中对应字段的值（非 `null` 时直接采用）；
   - `defaults` 中该字段为 `null` 或缺失时，取 `params` 中对应列表的**第一个元素**；
   - 列表元素为对象（如 `params.audio` 的 `{label, value}`）时，取第一个元素的 `value`。
3. 用户未明确指定时，按上述默认值下发；用户明确指定的值必须在对应 `params` 列表中存在，否则向用户说明该模型不支持该值，并给出该参数的可选范围，**不要擅自替换为另一个猜测值后静默提交**。
4. `params.input_limit` 是**不支持**输入类型的黑名单（如 `["audio","video"]` 表示不支持音频/视频参考），判断"模型支持哪些参考输入"时从此列表反推；字段缺失时按"仅支持图片"处理。
5. `params` 中**没有 `audio` 字段**时，表示该模型不支持有声/无声设置：**不要传 `--audio`/`--no-audio`**，提交任务的请求体也不会包含 `generate_audio` 字段。仅当 `params.audio` 存在时才可设置音频参数。

### 生视频模型输入限制判断（强制）

生视频模型的输入限制字段与生图不同，**不使用 `input_limit` 黑名单**，而是用数量上限字段判断。`qianlu videos models --mode <MODE>` 返回的 `params` 中：

- `params.prompt.{mode}.need`：`need=1` 表示当前模式下提示词必填，`need=0` 表示可选。字段缺失按 `need=0` 处理。
- `params.prompt_num`：提示词长度范围 `[min, max]`，向用户转述限制时使用 `params.prompt_text` 文案。字段缺失时按 CLI 默认值 100000 处理。
- `params.image_num` / `params.video_num` / `params.audio_num`：**最大参考素材数量**。**字段缺失或为 0 即表示该模型不支持对应类型的参考输入**（不是"无限制"），agent 据此判断模型能力时，缺失字段应视为"不支持"。**这些字段按模式条件输出**：`t2vi`/`f2vi` 模式下三个字段都不输出，`i2vi` 模式仅输出 `image_num`，`r2vi` 模式输出全部三个。某模式下未输出某字段，即表示该模式下不接受对应参考类型——**不要据此总结"首尾帧模式支持 N 张参考图/参考视频"**。
- `params.last_frame`：`0` 表示首尾帧模式下仅支持 `--first-frame`（不支持 `--last-frame`），`1` 或缺失表示支持尾帧。
- `params.f2vi_ban_ratio`：`true` 表示首尾帧模式下不支持宽高比参数（`--ratio`），分辨率（`--resolution`）仍支持。

各模式输入要求（"不支持"表示该类型参考素材会被 CLI 自动忽略并提示用户，不阻止提交）：

| 模式 | 提示词 | 图片 | 视频 | 音频 |
|---|---|---|---|---|
| `t2vi` | 按 `prompt.t2vi.need` | 不支持（忽略） | 不支持（忽略） | 不支持（忽略） |
| `i2vi` | 按 `prompt.i2vi.need` | 1~`image_num` 张（必填） | 不支持（忽略） | 不支持（忽略） |
| `r2vi` | 按 `prompt.r2vi.need` | 0~`image_num` 张 | 0~`video_num` 个 | 0~`audio_num` 个 |
| `f2vi` | 按 `prompt.f2vi.need` | `--first-frame` 必填，`--last-frame` 视 `last_frame`；`--ref` 不支持（忽略） | 不支持（忽略） | 不支持（忽略） |

> `r2vi` 模式下 `prompt.r2vi.need=0` 时，至少需要 1 张图片或 1 个视频（若 `video_num>0`），否则至少 1 张图片。

### 不支持的参考类型不阻止提交（强制）

**当用户传入的参考素材类型不被当前模型/模式支持时（如 `audio_num=0` 却传了 `--ref-audio`、`t2vi` 模式却传了 `--ref`），CLI 不会阻止提交，而是自动忽略不支持的参考素材并继续生成任务。** agent 应遵循同样的口径：

1. **不要因为模型不支持某类参考输入就拒绝提交或要求用户去掉参数**。CLI 会自动忽略不支持的参考素材，任务依然能正常生成。
2. **必须主动告知用户哪些参考素材被忽略了**：用自然语言提示，例如"该模型不支持音频作为参考输入，已忽略你传入的音频文件，任务仍会正常生成"。提示要明确说"已忽略"，不要说"提交失败"或"无法生成"。
3. **不要把"忽略参考素材"和"生成无声视频"混为一谈**：忽略音频参考输入只影响"不把该音频作为参考"，不影响输出是否有声（是否有声由 `params.audio` 控制，见下一节）。
4. **可选地给出支持该参考类型的模型建议**：若用户明显希望该参考素材生效（如特意传入参考音频），agent 可在提示忽略后，**额外**建议换用支持该参考类型的模型（从 `models` 返回中筛选 `audio_num>0` / `video_num>0` / `image_num>0` 的模型），并询问用户是否要切换模型重新生成。但这只是建议，不阻止当前提交。
5. **硬错误仍然阻止提交**：以下情况 CLI 会报错并阻止提交，agent 应按错误处理，不要尝试绕过：
   - 必填输入缺失（如 `i2vi` 缺 `--ref`、`f2vi` 缺 `--first-frame`、`r2vi` 在 `need=0` 时没有任何有效参考素材）；
   - 参考素材数量超过模型上限（如模型最多 1 张图片却传了 3 张）。

### 输入参考类型 ≠ 输出是否有声（强制）

**「模型是否接受音频参考输入」与「生成视频是否有声」是两个完全独立的概念，严禁混为一谈：**

- **输入参考音频**：由 `audio_num`（生视频）或 `input_limit` 黑名单（生图）控制，决定模型是否接受 `--ref-audio` 传入的音频作为**参考素材**。
- **输出视频是否有声**：由 `params.audio` 字段控制，决定生成视频是否带音轨（`--audio`/`--no-audio`，对应请求体 `generate_audio`）。

两者互不依赖，可能出现以下任意组合：

| 接受音频参考输入 | 输出有声 | 含义 |
|---|---|---|
| ✅ | ✅ | 可传音频参考，且输出带音轨 |
| ✅ | ❌ | 可传音频参考（用于风格/节奏参考），但输出无声 |
| ❌ | ✅ | 不接受音频参考输入，但输出视频本身有声 |
| ❌ | ❌ | 不接受音频参考输入，且输出无声 |

**因此：**

1. 当用户传入 `--ref-audio` 但模型 `audio_num=0`（不支持音频参考输入）时，CLI 会自动忽略该音频并继续提交，agent 应告知用户"该模型不支持音频作为参考输入，已忽略你传入的音频，任务仍会正常生成"，并可**额外**建议换用支持音频参考的模型（从 `models` 返回中筛选 `audio_num>0` 的模型）。**不要说"该模型会生成无声视频"或"先生成无声视频再后期合成音频"**——是否能生成有声视频取决于 `params.audio` 是否存在，与是否接受音频参考输入无关。
2. 当用户要求"生成有声视频"时，应从 `models` 返回中筛选 `params.audio` 存在的模型，而不是筛选 `audio_num>0` 的模型。
3. 向用户解释模型能力时，**输入能力（接受哪些参考素材）和输出能力（是否有声/分辨率/时长）分开陈述**，不要用"不支持音频"这种含糊表述同时指代两者——应明确说"不支持音频作为参考输入"或"不支持生成有声视频"。

### 禁止试错式提交

- 不得"先猜一个参数 → 失败 → 再换一个参数重提"地循环试错。
- 提交失败时：若错误命中"错误引导"关键词（算力不足/需要会员等），按"错误引导"处理；若是参数非法，应回到 `models` 返回核对正确取值后再提交一次，**不得继续猜测**。
- 仅当用户明确要求"换个模型/参数重试"时，才更换模型或参数；更换后的取值同样必须来自 `models` 返回。

### 禁止私自提交测试任务（强制）

**算力是有成本的，每次 `qianlu images generate` / `qianlu videos generate` 都会消耗用户算力。禁止任何未经用户同意的提交行为：**

1. **禁止以"验证流程""测试连通性""先跑一个试试"等理由私自提交任务**。agent 不得自行决定先提交一个测试任务来"确认流程顺畅"再批量提交——这等于擅自消耗用户算力。
2. **批量任务不得先提交单个测试**：用户要求批量生成（如多个模型×多个参数组合的横评）时，**直接按用户要求批量提交全部任务**，不要"先提交一个验证流程再提交剩余的"。如果 agent 担心参数有误，应在提交前用 `qianlu credit estimate` 预估算力（不消耗算力）或向用户确认参数，而不是用实际提交来试错。
3. **用户明确要求测试时才可测试**：仅当用户明确说"先测试一个""先跑一个看看效果""先试一下"等意图时，才提交单个测试任务。测试完成后是否继续批量提交，也需用户明确确认。
4. **算力预估不消耗算力**：`qianlu credit estimate` 是本地计算，不提交任务、不消耗算力，可自由使用来辅助参数决策和算力规划，不受此约束限制。

### 重复提交确认（强制）

当用户在短时间内用**完全相同的任务参数**（提示词、模型、模式、参考素材、分辨率/比例/时长/音频等全部一致）再次要求生图或生视频时，**agent 必须先向用户确认是否真的需要重复提交**，避免误操作造成算力浪费：

- 用自然语言提示，例如："你刚才已经用相同的参数提交过一次了，是否需要再生成一次？相同参数的结果通常会有差异（AI 生成有随机性），但会再次消耗算力。"
- **用户明确确认后再提交**；用户未确认前不得直接调用 `qianlu images generate` / `qianlu videos generate`。
- 仅提示词或参考素材有细微变化（用户主动调整）的，视为新任务，不需要确认。
- 用户主动说"再来一次"/"重新生成一次"/"多生成几张"等明确意图时，视为已确认，可直接提交。

## 命令路由

| 用户意图                         | 命令                                                                                                                                                                                                                                                                                                                |
| ---------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 登录千鹿                         | `qianlu login`                                                                                                                                                                                                                                                                                                    |
| 查看账号 / 登录状态 / 账户详情（算力/团队/会员） | `qianlu account`                                                                                                                                                                                                                                                                                                  |
| 获取购买/升级会员页面 URL              | `qianlu urls [--open] buy-vip`                                                                                                                                                                                                                                                                                    |
| 获取购买算力包页面 URL（仅用户明确要求时使用） | `qianlu urls [--open] buy-point`                                                                                                                                                                                                                                                                                  |
| 获取千鹿官网首页 URL                 | `qianlu urls [--open] home`                                                                                                                                                                                                                                                                                       |
| 退出登录                         | `qianlu logout`                                                                                                                                                                                                                                                                                                   |
| 上传素材                         | `qianlu assets add <FILE_OR_URL> [--pid FOLDER_ID]`                                                                                                                                                                                                                                                               |
| 列出生图模型                       | `qianlu images models`                                                                                                                                                                                                                                                                                            |
| 文生图                          | `qianlu images generate <PROMPT> [--model <KEY>] [--size <SIZE>] [--ratio <RATIO>] [--quality <QUALITY>] [--ref <FILE_OR_URL>] [--no-poll]`                                                                                                                                                                       |
| 列出生视频模型                      | `qianlu videos models [--mode <MODE>]`                                                                                                                                                                                                                                                                            |
| 生视频                          | `qianlu videos generate <PROMPT> [--model <KEY>] [--mode <MODE>] [--resolution <RES>] [--ratio <RATIO>] [--duration <SEC>] [--audio/--no-audio] [--ref <FILE_OR_URL>] [--ref-video <FILE_OR_URL>] [--ref-audio <FILE_OR_URL>] [--first-frame <FILE_OR_URL>] [--last-frame <FILE_OR_URL>] [--network] [--no-poll]` |
| 查询任务状态                       | `qianlu task query <TASK_ID>`                                                                                                                                                                                                                                                                                     |
| 预估算力消耗                       | `qianlu credit estimate --type <TYPE> [--model <KEY>] [--mode <MODE>] [--size <SIZE>] [--quality <QUALITY>] [--duration <SEC>] [--audio] [--image-count <N>] [--input-duration <SEC>]`                                                                                                                                                                         |

上传素材命令支持图片、视频和音频，接受本地文件路径或远程 URL，上传后写入素材库（远程 URL 自动转存）。`--pid` 是可选素材库文件夹 ID，省略时使用根目录。
成功后返回 `success`、顶层 `url` 和完整的 `material` 对象；素材唯一标识位于 `material.material_id`。

**支持的文件格式（扩展名白名单，大小写不敏感）：**
- 图片：`jpg` / `jpeg` / `jpe` / `png` / `webp` / `dib` / `bmp` / `tif` / `tiff` / `avif`
- 视频：`mp4` / `mov`
- 音频：`mp3` / `wav`

不在白名单内的扩展名（如 `gif`、`svg`、`webm`、`m4v`、`ogg`、`m4a`、`aac`、`flac` 等）会被 CLI 拒绝。SVG 始终被拒绝（防止存储型 XSS）。

生图命令通过千鹿 OpenAPI 异步提交任务并在当前 CLI 进程中持续轮询。进度可能长时间为 `0%`；必须保持原 CLI 会话，直到返回最终 JSON 或明确失败，不能以 `0%` 或短暂的本地读取问题判定失败或重提。`qianlu images models` 列出当前可用模型及其参数配置（分辨率、比例、质量等）。`qianlu images generate` 提交生图任务，支持 `--ref` 传入本地参考图路径或远程图片 URL（均自动注册到素材库后作为图生图参考）。成功后返回 JSON，包含 `outputs` 数组（图片 URL、尺寸等）和 `task_id`。向用户说明本次生图使用的模型时，**同时展示模型名称和 key**，格式如 `QL G2Image (gpt-image-2)`。

生视频命令通过千鹿 OpenAPI 异步提交任务并在当前 CLI 进程中持续轮询。进度可能长时间为 `0%`；必须保持原 CLI 会话，直到返回最终 JSON 或明确失败，不能以 `0%` 或短暂的本地读取问题判定失败或重提。`qianlu videos models --mode <MODE>` 列出指定模式下可用视频模型及其参数配置（分辨率、宽高比、时长、音频等）。`qianlu videos generate` 提交生视频任务，支持四种模式：`t2vi`（文生视频）、`i2vi`（图生视频）、`r2vi`（全能参考）、`f2vi`（首尾帧）。支持 `--ref` 传入参考图、`--ref-video` 传入参考视频、`--ref-audio` 传入参考音频、`--first-frame`/`--last-frame` 传入首尾帧图片，所有参考参数均支持本地路径或远程 URL（均自动注册到素材库后使用）。成功后返回 JSON，包含 `outputs` 数组（视频 URL、尺寸等）、`task_id` 和 `estimated_credit`（预估算力消耗）。向用户说明本次生视频使用的模型时，**同时展示模型名称和 key**，格式如 `seedance2.0 mini (seedance2-0-mini)`。

## 长轮询任务（强制）

`qianlu images generate` 和 `qianlu videos generate` 默认由 CLI 持续轮询，任务进度可能在较长时间内停留在 `0%` 或无新增进度。CLI 提供两种工作模式：

### 模式一：默认轮询（适合交互式终端）

不加 `--no-poll` 时，CLI 提交任务后会阻塞直到任务完成或失败。以下规则强制适用：

1. 对生图/生视频，必须使用可持续读取的终端会话运行 CLI，并保留同一会话直到 CLI 返回最终 JSON、明确失败或退出。
2. 不得因为进度长期为 `0%`、中间无新增进度、或 agent 的一次读取窗口结束，而终止 CLI、推断任务失败或重提任务。
3. 若当前执行工具失去会话读取能力：
   - 不要重新提交相同任务；
   - 明确说明"无法继续读取本地会话输出"，不要称为网络断开或千鹿任务中断；
   - 若能访问原终端，继续附着并读取原任务；否则请用户查看原终端或千鹿任务页。
4. 只有 CLI 返回明确的失败 JSON、退出码非零，或完成 CLI 设定的全部轮询次数后，才能判定失败。
5. 重新提交只能在用户明确要求重试，或已经确认原任务失败时进行。

### 模式二：`--no-poll` + `task query`（适合 agent 环境）

agent 执行工具通常有超时限制（30s-120s），长轮询可能被 agent 强制终止导致丢失结果。**在 agent 环境下推荐使用此模式**：

1. **提交阶段**：`qianlu images generate ... --no-poll` 或 `qianlu videos generate ... --no-poll`
   - CLI 提交任务后立即返回 JSON，包含 `task_id`、`state: "submitted"`、`completed: false`
   - 进程立即退出，不会被 agent 超时杀掉

2. **查询阶段**：`qianlu task query <TASK_ID>`
   - 单次查询任务状态，立即返回
   - 返回 JSON 包含 `state`、`progress`、`completed` 字段
   - `completed: false` 表示任务进行中，agent 应间隔后再次查询
   - `completed: true` 表示任务已结束：`outputs` 字段含结果 URL，或 `error` 字段含失败原因

3. **agent 轮询策略**：
   - 提交后等待 5-10 秒再首次查询（给服务端处理时间）
   - 后续每 5-10 秒查询一次
   - 不要因为 `progress=0` 就判定失败，视频任务可能长时间停留在 0%
   - 只有 `completed: true` 且 `state=failed`（或 `error` 字段非空）才判定失败

4. **多任务并发**：可同时提交多个 `--no-poll` 任务，分别用 `task query` 独立查询，互不干扰。

账户详情命令返回用户 uuid、算力余额（通用算力、图片算力、总计）、当前团队信息（团队 ID、名称、套餐、会员状态）。向用户呈现账户信息时应包含 `user.uuid`。当用户算力不足或需要升级会员时，统一使用 `qianlu urls buy-vip` 引导到购买/升级会员页面；要求跳转官网时用 `qianlu urls home`；用户**明确要求购买算力包**时用 `qianlu urls buy-point`（详见"buy-point 使用约束"）。**不要猜测或手动拼接地址**：所有 URL 必须由 CLI 获取。

`qianlu urls` 默认只在 JSON 中输出 `url` 字段，不自动打开浏览器。加 `--open` 后 CLI 会立即在用户默认浏览器打开目标地址，并在 JSON 中追加 `"opened": true`。**`--open` 仅在用户明确要求"直接打开浏览器"时使用**：默认情况下 agent 应以 Markdown 链接或平台按钮形式呈现该 URL 供用户点击跳转（链接文案：`buy-vip` 用"升级会员"、`buy-point` 用"购买算力包"、`home` 用"千鹿官网"，不显示地址），避免把含登录态的原始 URL 文本贴进对话正文。用户如需切换账号，引导执行 `qianlu logout` 后重新 `qianlu login`。

算力预估命令 `qianlu credit estimate` 根据任务参数（模型、分辨率、时长等）本地计算预估算力消耗，不提交任务、不上传文件。`images generate` 和 `videos generate` 的输出中也会自动包含 `estimated_credit` 字段。当用户询问算力消耗规则、生图/生视频算力多少、如何预估算力时，参考 [references/credit-rules.md](references/credit-rules.md)。算力规则由 CLI 内部接口下发，客户端按 `任务 key → 模型 → 规则` 逐级读取，再按 `formula`、`inputs` 和映射表进行本地计算。

详细参数、输出约定和示例见 [references/commands.md](references/commands.md)。

## 首次使用

```bash
qianlu --version
qianlu login
qianlu account
```

若 `qianlu --version` 报"命令未找到 / command not found"，**不要直接判定为未安装**——CLI 安装位置是 `~/.qianlu/bin/qianlu`（Windows 为 `%USERPROFILE%\.qianlu\bin\qianlu.exe`），非交互 shell（如 Codex 子进程）可能不读取 `.zshrc`/`.bashrc`/用户 PATH，导致 `command -v qianlu` 失败但二进制实际存在。先按平台做回退检查：

**macOS / Linux**：

```bash
qianlu --version || ~/.qianlu/bin/qianlu --version
```

**Windows (PowerShell)**：

```powershell
qianlu --version; if ($LASTEXITCODE -ne 0) { & "$env:USERPROFILE\.qianlu\bin\qianlu.exe" --version }
```

- 若回退路径的 `--version` 成功：CLI 已安装，仅当前 shell 的 PATH 未刷新。**提示用户重启 Codex / Agent（或新开终端会话）以加载 PATH**，并在重启前用回退路径继续执行后续命令（如 `~/.qianlu/bin/qianlu login`）。**不要再次要求安装。**
- 若回退路径也不存在或同样失败：CLI 确实未安装，提示用户安装 CLI；不要绕过登录流程或要求用户手动提供 Token。

## 安装 / 更新

**安装或更新 qianlu CLI 时，在本 Skill 根目录执行安装脚本即可，不需要删除或重建 skill 目录**（agent 平台安装 skill 时已自动完成文件覆盖）：

- **Windows (PowerShell)**：`Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass; .\scripts\install-qianlu.ps1`
- **macOS / Linux**：`chmod +x scripts/install-qianlu.sh && ./scripts/install-qianlu.sh`

脚本会从官方 CDN 下载最新 CLI 二进制并安装到 `~/.qianlu/bin/`（Windows 为 `%USERPROFILE%\.qianlu\bin\`），并自动配置 PATH。

安装后用 `qianlu --version` 验证；若当前进程未刷新 PATH，用回退路径 `~/.qianlu/bin/qianlu --version`（macOS/Linux）或 `& "$env:USERPROFILE\.qianlu\bin\qianlu.exe" --version`（Windows）。不要在未验证时声称安装成功。

### 安装 skill 必须同时安装 CLI（强制）

**skill 包（SKILL.md / scripts / references 等）和 CLI 二进制是两条独立分发链路，skill 不能独立工作——没有 CLI 二进制，所有千鹿操作都无法执行。** 因此：

1. **安装 skill 后必须立即执行 install 脚本安装 CLI**，不得只装 skill 就结束。agent 平台安装/重装 skill 时只是文件覆盖，**不会自动执行 install 脚本**，CLI 二进制不会被安装或更新。
2. **禁止"只装 skill 不装 CLI 然后询问用户是否继续装 CLI"**：不要出现"本次只装了 Skill 包，CLI 仍未安装，需要我帮你装吗？"这类分步确认。安装 skill 和安装 CLI 是一个完整的安装流程，agent 应在 skill 文件就位后**立即执行 install 脚本**，一气呵成完成 CLI 安装，不需要中途征求用户确认。
3. **卸载后重装同理**：用户卸载 skill 再重装时，agent 平台会重新覆盖 skill 文件，agent 必须紧接着执行 install 脚本安装 CLI，不能只完成 skill 文件覆盖就停下。
4. **验证 CLI 安装成功后才能告知用户安装完成**：执行 `qianlu --version`（或回退路径）验证通过后，才向用户报告安装成功；验证失败则按错误处理，不要声称安装成功。

### 安装结果展示

向用户汇报安装结果时，只展示版本号和整体状态，不暴露安装路径、校验值、PATH 写入等技术细节。

> 如需手动更新 skill 目录（如 agent 平台未自动覆盖），参考 [scripts/install.md](scripts/install.md) 的"更新 / 整目录替换 skill"章节。

### 安装后必须检查登录状态

**skill 和 CLI 都安装完成后（`qianlu --version` 验证通过），紧接着必须检查登录状态**，不要直接进入生图/生视频等业务命令：

1. 执行 `qianlu account`：
   - **返回正常账号 JSON**（含 `user.uuid`、算力余额、团队信息等）→ 已登录，可正常使用后续功能。
   - **返回未登录错误**（如"未登录"、"请先登录"、`not logged in`、退出码非零等）→ 未登录，按下步"未登录引导口径"呈现登录入口。
2. 登录完成后**无需再执行 `qianlu account`**：`qianlu login` 成功时已直接返回 `{"success":true,"user":{"uuid":"...","nickname":"..."}}`，agent 据此立即告知用户登录成功即可。仅当用户**主动询问**账号信息（算力、团队、会员等）时才执行 `qianlu account`。

### 未登录引导

检测到未登录时，引导用户登录：

1. 提示"当前未登录千鹿账号，需要先登录后才能使用生图、生视频等功能"。
2. 引导用户回复"登录"，agent 执行 `qianlu login`，浏览器自动打开登录页。
3. 告知用户"浏览器已打开登录页，请在网页端扫码登录并选择好账号后返回"。
4. 登录成功后根据 `qianlu login` 返回的 `user.uuid` 告知用户登录成功，不要再次执行 `qianlu account`。
5. 若登录超时，主动告知用户并重新引导登录。
6. 登录入口不要用 Markdown URL 链接（链接无法触发 agent 执行登录命令），用自然语言引导用户回复即可。

