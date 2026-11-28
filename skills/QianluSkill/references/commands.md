# Qianlu CLI 命令

本文件只记录已经由当前 CLI 实现并通过 `--help` 暴露的命令。

## 登录

```bash
qianlu login
```

- 打开千鹿登录页面。
- 等待用户在浏览器完成登录。
- 登录成功后返回用户信息。
- Agent 不接触用户密码或 Token。

## 查看当前账号

```bash
qianlu account
```

- 验证本地登录状态并返回账户全景（用户 uuid、算力、团队、会员）。
- 成功时返回 user / team / point_balance 三块，不含 Token。
- 向用户呈现账户信息时，应包含 `user.uuid`（当前登录用户唯一标识）。
- 所有业务命令默认返回机器可解析的 JSON，不需要额外参数。
- 若提示尚未登录，引导用户执行 `qianlu login`。
- 详细返回字段见下方"账户详情"。

## 退出登录

```bash
qianlu logout
```

- 退出登录，清除本地登录状态。
- 这是状态变更操作；仅在用户要求退出登录时执行。

## 账户详情

```bash
qianlu account
```

- 查询当前登录账户的算力、团队、会员状态。
- 无参数；未登录时引导执行 `qianlu login`。
- 返回 JSON 包含 user / team / point_balance 三块，不含购买地址。
- 所有 VIP/会员信息均来自 `team`（对应服务端 `current_team`），`user` 仅返回 `uuid`。

成功返回示例（个人账号）：

```json
{
  "success": true,
  "user": {
    "uuid": "123456789"
  },
  "team": {
    "team_name": "千鹿rpiZrC",
    "team_kind": "personal",
    "plan_name": "V4 个人会员",
    "plan_status": "已过期",
    "vip_expire_time": "已过期"
  },
  "point_balance": {
    "total": 400,
    "general": {
      "point": 400,
      "text": "可用算力：\n · 400算力（永久有效）"
    },
    "image": {
      "point": 0,
      "text": "暂无通用/图片算力"
    }
  }
}
```

成功返回示例（团队账号，`team_kind` 为 `team`）：

```json
{
  "success": true,
  "user": {
    "uuid": "123456789"
  },
  "team": {
    "team_id": "abc123",
    "team_name": "示例团队",
    "team_kind": "team",
    "plan_name": "团队版",
    "plan_status": "生效中",
    "vip_expire_time": "2026-12-31"
  },
  "point_balance": {
    "total": 10000,
    "general": {
      "point": 10000,
      "text": "可用算力：\n · 8000算力（永久有效）\n · 2000算力（365天后到期）"
    },
    "image": {
      "point": 0,
      "text": "暂无通用/图片算力"
    }
  }
}
```

- `user.uuid`：当前登录用户唯一标识。
- `team.team_id`：团队 ID。**仅团队账号返回**（`team_kind == "team"`）；个人账号不返回此字段。
- `team.team_name`：团队/账号名称。个人账号下即用户昵称；团队账号下为团队名称。
- `team.team_kind`：会员类型，`team` 表示团队会员，其他值（如 `personal`）表示个人会员。
- `team.plan_name`：当前会员套餐名称（如 `V4 个人会员`），可直接体现个人/团队会员属性。
- `team.plan_status`：会员状态，已映射为中文（`生效中` / `已过期`），不返回原始英文值。
- `team.vip_expire_time`：VIP 有效期，已格式化为可读字符串（如 `2026-12-31`、`已过期`、`未开通`），**不是**纯数字时间戳。
- `point_balance.total`：总可用算力。
- `point_balance.general`：通用算力余额及可读说明。
- `point_balance.image`：图片算力余额及可读说明。

## 页面 URL 获取

```bash
qianlu urls buy-vip      # 获取购买/升级会员页面 URL
qianlu urls home         # 获取千鹿官网首页 URL
qianlu urls --open buy-vip    # 获取 URL 并立即在默认浏览器打开
```

- 复用本地凭证向服务端换取目标地址（`home` 无需占位符替换，`buy-vip` 替换占位符）。
- 默认不打开浏览器，仅在 JSON 中返回 `url` 字段。加 `--open` 后 CLI 立即在用户默认浏览器打开目标 URL，并在 JSON 中追加 `"opened": true`。
- **不要猜测或手动拼接 URL**：所有地址必须由 CLI 通过已登录凭证换取，避免泄露登录态或拼错地址。
- 成功返回 `{"success":true,"action":"<动作>","url":"<目标地址>","opened":<bool>}`，`url` 为已替换占位符的可访问地址。
- **agent 环境呈现约束**：目标 URL 含登录态参数，agent 不要把原始 URL 文本贴进对话正文。默认以 Markdown 链接或平台按钮形式呈现供用户点击跳转（链接文案用"升级会员"等描述，不显示地址）；`--open` 仅在用户明确要求"直接打开浏览器"时使用。
- 当用户算力不足或需升级会员时，统一调用 `qianlu urls buy-vip` 引导到购买/升级会员页面；要求跳转官网时调用 `qianlu urls home`。

## 能力发现

```bash
qianlu --help
qianlu login --help
qianlu logout --help
qianlu account --help
qianlu urls --help
```

## 素材库

```bash
qianlu assets add <FILE_OR_URL> [--pid FOLDER_ID]
```

上传图片、视频或音频并加入素材库。支持本地文件路径或远程 URL（远程 URL 内部自动处理转存到素材库）。该命令不关联或修改画布节点，结果默认返回 JSON。

**支持的文件格式（扩展名白名单，大小写不敏感）：**
- 图片：`jpg` / `jpeg` / `jpe` / `png` / `webp` / `dib` / `bmp` / `tif` / `tiff` / `avif`
- 视频：`mp4` / `mov`
- 音频：`mp3` / `wav`

不在白名单内的扩展名（如 `gif`、`svg`、`webm`、`m4v`、`ogg`、`m4a`、`aac`、`flac` 等）会被 CLI 拒绝。SVG 始终被拒绝（防止存储型 XSS）。

> 文件路径在 Windows 上同时支持正斜杠（`C:/Users/...`）和反斜杠（`C:\Users\...`），两种格式均可使用。

成功返回示例：

```json
{
  "success": true,
  "url": "https://cdn.example.com/res/userdata/up/example.png",
  "material": {
    "material_id": "mat-demo01",
    "name": "example",
    "type": "image",
    "mime_type": "image/png",
    "ext": "png",
    "url": "https://cdn.example.com/res/userdata/up/example.png",
    "cover": "https://cdn.example.com/res/userdata/up/example.png",
    "width": 1807,
    "height": 2065,
    "duration": 0,
    "size": 4411,
    "pid": "",
    "project_id": "",
    "team_id": "team-demo01",
    "uid": "user-10001",
    "source": "upload",
    "record_type": "material",
    "tags": [],
    "node_ids": [],
    "use_count": 1,
    "create_time": 1785288004,
    "update_time": 1785288004
  }
}
```

- `success`：是否添加成功。
- `url`：上传后素材的可访问地址，通常与 `material.url` 相同。
- `material.material_id`：素材库中的素材 ID，后续引用素材时优先使用此字段。
- `material.type`：素材类型，当前为 `image`、`video` 或 `audio`。
- `material.width`、`material.height`：图片或视频尺寸；不适用时可能为 `0`。
- `material.duration`：视频或音频时长；图片为 `0`。
- `material.size`：文件大小，单位为字节。
- `material.pid`：素材所在文件夹 ID；空字符串表示根目录。
- `material` 中的其他字段由素材库服务返回，Agent 应允许服务端增加字段，不要依赖固定字段顺序。

失败时返回 `{"success":false,"error":"错误信息"}`，并使用非零退出码。若 `error` 含"空间不足/升级会员/购买会员/需要会员"，调用 `qianlu urls buy-vip` 取回 URL 后以超链接/按钮形式呈现给用户点击；含"算力不足"时统一调用 `qianlu urls buy-vip` 引导升级会员；**无法识别的错误不调用任何 `urls` 子命令**，直接把 CLI 返回的原始错误关键部分提示给用户，并附一句"建议联系千鹿官方支持或稍后重试"。所有引导地址必须通过 `qianlu urls` 获取，严禁自行猜测或拼接。详见 SKILL.md"错误引导"。

## 生图

### 列出可用模型

```bash
qianlu images models
```

返回当前可用的生图模型列表及其参数配置（分辨率、比例、质量等）。成功返回示例（精简）：

```json
{
  "success": true,
  "models": [
    {
      "key": "gpt-image-2",
      "name": "GPT Image 2",
      "params": {
        "image_size": ["1K", "2K", "4K"],
        "aspect_ratio": ["1:1", "1:2", "2:1", "2:3", "3:2", "3:4", "4:3", "4:5", "5:4", "9:16", "16:9", "9:21", "21:9"],
        "aspect_ratio_auto": true,
        "quality": ["low", "medium", "high"],
        "input_limit": ["audio", "video"]
      },
      "defaults": { "aspect_ratio": null, "image_size": null, "quality": null }
    }
  ]
}
```

- `params.image_size`：支持的分辨率列表（大写，如 `1K`、`2K`、`4K`）。
- `params.aspect_ratio`：支持的宽高比列表。部分模型还支持 `auto`（见 `params.aspect_ratio_auto`）。`auto` 不在 `aspect_ratio` 列表中，由 `aspect_ratio_auto` 字段单独控制：`false` 表示不支持，`true` 或字段缺失表示支持。`--ratio auto` 提交时映射为空字符串，由后端自动决定比例。
- `params.quality`：支持的质量选项，仅部分模型有此字段。
- `params.input_limit`：列出**不支持**的输入类型（黑名单，如 `["audio", "video"]` 表示该模型**不支持**音频和视频参考）。判断"模型支持哪些输入"时从此列表**反推**：未列入的类型才支持；字段缺失时按"仅支持图片"处理。
- `params.image_num`：图生图时**最大参考图片数量**（即 `--ref` 可传入的图片上限），**不是**单次出图数量。仅部分模型有此字段。
- `defaults`：模型默认参数，`null` 表示由后端决定。

> **Agent 总结模型能力时注意**：CLI 不暴露"单次可出图数"字段，不要在总结里编造此项；"是否支持视频/音频输入"须从 `input_limit` 反推，不要把列表里的类型当成支持项。

**模型与参数选取（强制，详见 SKILL.md"模型与参数选取"）**：
- 默认模型 = `models[0].key`。
- 每个参数默认值：优先用 `defaults` 中非 `null` 的值；为 `null` 或缺失时取 `params` 对应列表的第一个元素。
- **无论用户是否指定模型或参数，都必须先查 `models` 校验**：用户未指定时按上述默认值下发；用户指定的值必须在对应 `params` 列表中存在，不支持则向用户说明并给出可选范围，不得静默采用也不得擅自替换。`--ratio auto` 是特例：不要求出现在 `aspect_ratio` 列表中，改由 `params.aspect_ratio_auto` 判断（`false` 不支持，`true` 或缺失则支持）。
- 不得"猜一个参数 → 失败 → 换一个再试"地循环试错。

### 文生图

```bash
qianlu images generate <PROMPT> [--model <KEY>] [--size <SIZE>] [--ratio <RATIO>] [--quality <QUALITY>] [--ref <FILE_OR_URL>]
```

提交生图任务并等待完成，返回 JSON 结果。

**参数**：

| CLI 参数 | 说明 | 默认值 |
|---|---|---|
| `<PROMPT>` (位置参数) | 图片描述文本，必填 | - |
| `--model` | 模型标识，如 `gpt-image-2`、`banana-basic2` | 后端默认模型 |
| `--size` | 分辨率：`1k`/`2k`/`3k`/`4k` | 模型默认分辨率 |
| `--ratio` | 宽高比，如 `1:1`、`16:9`、`auto` | 模型默认比例 |
| `--quality` | 质量：`low`/`medium`/`high`（仅部分模型支持） | 模型默认质量 |
| `--ref` | 参考图本地路径或远程 URL，可多次指定（图生图）。均自动注册到素材库后填充 `image_urls` | 无 |

**用法示例**：

```bash
# 使用默认模型生图
qianlu images generate "一只站在月球上的橘猫"

# 指定模型、分辨率和比例
qianlu images generate "极简风格海报" --model banana-basic2 --size 4k --ratio 16:9

# 指定质量（仅 gpt-image-2 等支持质量的模型）
qianlu images generate "高质量人像" --model gpt-image-2 --quality high --size 4k

# 带参考图（图生图）
qianlu images generate "把背景换成星空" --model banana-pro --ref /path/to/photo.jpg

# 使用远程 URL 作为参考图
qianlu images generate "把背景换成星空" --model banana-pro --ref https://example.com/photo.jpg

# 多张参考图（混合本地路径和远程 URL）
qianlu images generate "融合风格" --model banana-basic2 --ref a.jpg --ref https://example.com/b.png
```

**成功返回示例**：

```json
{
  "success": true,
  "run_id": "run_demo01",
  "task_id": "task-demo-0001",
  "estimated_credit": 32,
  "model": "banana-basic2",
  "image_size": "4k",
  "aspect_ratio": "16:9",
  "quality": null,
  "prompt": "万物新生，建筑外面裹着牡丹花...",
  "outputs": [
    {
      "url": "https://cdn.example.com/res/userdata/ud/.../xxx.png",
      "width": "5504",
      "height": "3072",
      "size": 22278,
      "material_id": "mat-demo02"
    }
  ]
}
```

- `outputs[].url`：生成图片的可访问 URL。
- `outputs[].width`、`outputs[].height`：图片尺寸（字符串类型）。
- `outputs[].size`：文件大小，单位字节。
- `outputs[].material_id`：素材库中的素材 ID（如有）。
- `task_id`：任务 ID，可用于后续查询。
- `estimated_credit`：预估算力消耗，基于算力规则配置本地计算，仅供参考。

**失败时**返回 `{"success":false,"error":"错误信息"}`，并使用非零退出码。命中"算力不足"或"需要会员"等错误时按 SKILL.md"错误引导"处理：统一调用 `qianlu urls buy-vip` 引导升级会员，取回 URL 后以超链接/按钮形式呈现给用户点击，不暴露原始地址；**无法识别的错误不调用任何 `urls` 子命令**，直接把 CLI 返回的原始错误关键部分提示给用户，并附一句"建议联系千鹿官方支持或稍后重试"。所有引导地址必须通过 `qianlu urls` 获取，严禁自行猜测或拼接。

> 生图前**必须**先执行 `qianlu images models` 获取当前可用模型及参数范围，按 SKILL.md"模型与参数选取"规则取值，禁止凭空猜测模型 key 或参数（分辨率、比例、质量等）。

## 生视频

### 列出可用模型

```bash
qianlu videos models [--mode <MODE>]
```

返回指定模式下可用的生视频模型列表及其参数配置。`--mode` 默认为 `t2vi`，可选值：`t2vi`（文生视频）、`i2vi`（图生视频）、`r2vi`（全能参考）、`f2vi`（首尾帧）。

成功返回示例（精简）：

```json
{
  "success": true,
  "models": [
    {
      "key": "viduq3-turbo",
      "name": "vidu q3 turbo",
      "defaults": { "duration": 5 },
      "params": {
        "resolution": ["540p", "720p", "1080p"],
        "ratio": ["adaptive", "16:9", "4:3", "3:4", "1:1", "9:16", "21:9"],
        "duration": [3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15],
        "audio": [{"label": "无声视频", "value": false}, {"label": "有声视频", "value": true}],
        "prompt": {
          "t2vi": { "need": 1 },
          "i2vi": { "need": 0 },
          "r2vi": { "need": 1 },
          "f2vi": { "need": 0 }
        },
        "prompt_num": [0, 5000],
        "prompt_text": "提示词长度不能超过5000个字符"
      }
    },
    {
      "key": "happyhorse-1-1",
      "name": "happyhorse 1.1",
      "defaults": { "duration": 5 },
      "params": {
        "resolution": ["720p", "1080p"],
        "ratio": ["16:9", "9:16", "3:4", "4:3", "1:1", "4:5", "5:4", "9:21", "21:9"],
        "duration": [3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15],
        "audio": [{"label": "无声视频", "value": false}, {"label": "有声视频", "value": true}],
        "prompt": {
          "t2vi": { "need": 1 },
          "i2vi": { "need": 1 },
          "r2vi": { "need": 1 },
          "f2vi": { "need": 0 }
        },
        "last_frame": 0
      }
    }
  ]
}
```

> 上例为 `--mode t2vi` 的返回，`t2vi` 模式不输出 `image_num`/`video_num`/`audio_num`（文生视频不接受任何参考输入）。`--mode i2vi` 时仅输出 `image_num`；`--mode r2vi` 时输出全部三个；`--mode f2vi` 时三个都不输出（首尾帧模式走 `--first-frame`/`--last-frame`，不接受 `--ref`/`--ref-video`/`--ref-audio`）。

- `params.resolution`：支持的分辨率列表（如 `540p`、`720p`、`1080p`、`4k`）。
- `params.ratio`：支持的宽高比列表，部分模型支持 `adaptive`。
- `params.duration`：支持的时长列表（秒），`-1` 表示自适应。
- `params.audio`：音频选项列表，每个元素包含 `label`（显示名）和 `value`（布尔值）。
- `params.image_num`：**最大参考图片数量**（即 `--ref` 可传入的图片上限），**不是**单次出片数量。仅在 `i2vi`/`r2vi` 模式下输出；`t2vi`/`f2vi` 模式不输出（这两个模式不接受 `--ref` 参考图）。
- `params.video_num`：**最大参考视频数量**（即 `--ref-video` 可传入的视频上限），**不是**单次出片数量。仅在 `r2vi` 模式下输出；其他模式不接受参考视频。
- `params.audio_num`：**最大参考音频数量**（即 `--ref-audio` 可传入的音频上限），**不是**单次出片数量。仅在 `r2vi` 模式下输出；其他模式不接受参考音频。
- `params.prompt`：对象，key 为模式名（`t2vi`/`i2vi`/`r2vi`/`f2vi`），`need=1` 表示该模式下提示词必填，`need=0` 表示可选。字段缺失按 `need=0` 处理。
- `params.prompt_num`：提示词长度范围 `[min, max]`，如 `[0, 5000]`。字段缺失时按 CLI 默认值 100000 处理。
- `params.prompt_text`：提示词超长时的错误文案，agent 可直接展示给用户。
- `params.last_frame`：`0` 表示首尾帧模式下仅支持首帧（不支持 `--last-frame`），`1` 或缺失表示支持尾帧。
- `params.f2vi_ban_ratio`：`true` 表示首尾帧模式下不支持宽高比参数（`--ratio`），分辨率（`--resolution`）仍支持。
- `defaults.duration`：默认时长，`null` 表示由后端决定。

> **字段缺失语义**：`image_num`/`video_num`/`audio_num` 不存在或为 0，表示该模型**不支持**对应类型的参考输入（不是"无限制"）。agent 据此判断模型能力时，缺失字段应视为"不支持"，而非"不限数量"。**注意：这些字段按模式条件输出**——`t2vi`/`f2vi` 模式下三个字段都不输出，`i2vi` 模式仅输出 `image_num`，`r2vi` 模式输出全部三个。某模式下未输出某字段，即表示该模式下不接受对应参考类型。

> **Agent 总结模型能力时注意**：CLI 不暴露"单次可出片数"字段，不要在总结里编造此项；`image_num`/`video_num`/`audio_num` 一律指**参考素材上限**，与出片数量无关；`params.prompt.{mode}.need` 判断当前模式下提示词是否必填；`params.prompt_num[1]` 为提示词最大长度，转述限制时使用 `params.prompt_text` 文案；`params.last_frame=0` 时首尾帧模式仅支持 `--first-frame`；`params.f2vi_ban_ratio=true` 时首尾帧模式不支持 `--ratio`（分辨率仍支持）；`image_num`/`video_num`/`audio_num` **缺失即不支持**对应输入类型，不要当作"无限制"；**首尾帧模式下不输出 `image_num`/`video_num`/`audio_num`**，不要据此总结"首尾帧模式支持 N 张参考图/参考视频"——首尾帧模式的图片输入走 `--first-frame`/`--last-frame`，不接受 `--ref`/`--ref-video`/`--ref-audio`。

**模型与参数选取（强制，详见 SKILL.md"模型与参数选取"）**：
- 先按所需 `--mode` 执行 `qianlu videos models --mode <MODE>`，默认模型 = 返回 `models[0].key`。
- 每个参数默认值：优先用 `defaults` 中非 `null` 的值；为 `null` 或缺失时取 `params` 对应列表的第一个元素（`params.audio` 取第一个元素的 `value`）。
- **无论用户是否指定模型或参数，都必须先查 `models` 校验**：用户未指定时按上述默认值下发；用户指定的值必须在对应 `params` 列表中存在，不支持则向用户说明并给出可选范围，不得静默采用也不得擅自替换。
- 不得"猜一个参数 → 失败 → 换一个再试"地循环试错。

### 生视频

```bash
qianlu videos generate <PROMPT> [--model <KEY>] [--mode <MODE>] [--resolution <RES>] [--ratio <RATIO>] [--duration <SEC>] [--audio] [--no-audio] [--network] [--ref <FILE_OR_URL>] [--ref-video <FILE_OR_URL>] [--ref-audio <FILE_OR_URL>] [--first-frame <FILE_OR_URL>] [--last-frame <FILE_OR_URL>]
```

提交生视频任务并等待完成，返回 JSON 结果。

**参数**：

| CLI 参数 | 说明 | 默认值 |
|---|---|---|
| `<PROMPT>` (位置参数) | 视频描述文本，部分模型可省略 | - |
| `--model` | 模型标识，如 `viduq3-turbo`、`seedance2-0-fast` | 模式列表第一个 |
| `--mode` | 生成模式：`t2vi`/`i2vi`/`r2vi`/`f2vi` | `t2vi` |
| `--resolution` | 分辨率：`480p`/`540p`/`720p`/`1080p`/`4k` | 模型默认 |
| `--ratio` | 宽高比，如 `16:9`、`1:1`、`adaptive` | 模型默认 |
| `--duration` | 时长（秒） | 模型默认 |
| `--audio` | 生成有声视频 | 模型默认 |
| `--no-audio` | 生成无声视频 | - |
| `--network` | 联网搜索（仅部分模型支持） | 关闭 |
| `--ref` | 参考图本地路径或远程 URL，可多次指定 | 无 |
| `--ref-video` | 参考视频本地路径或远程 URL，可多次指定（仅 `r2vi`） | 无 |
| `--ref-audio` | 参考音频本地路径或远程 URL，可多次指定（仅 `r2vi`） | 无 |
| `--first-frame` | 首帧图片路径或远程 URL（仅 `f2vi`，必填） | 无 |
| `--last-frame` | 尾帧图片路径或远程 URL（仅 `f2vi`，部分模型不支持） | 无 |

**模式说明**：

- `t2vi`（文生视频）：仅使用提示词生成视频，不接受 `--ref`/`--ref-video`/`--ref-audio`。
- `i2vi`（图生视频）：使用 `--ref` 传入参考图（1~`image_num` 张），不接受参考视频/音频。
- `r2vi`（全能参考）：支持 `--ref`（图片）、`--ref-video`（视频）、`--ref-audio`（音频），各自有独立数量上限。
- `f2vi`（首尾帧）：使用 `--first-frame`（必填）和 `--last-frame`（可选，部分模型不支持）指定首尾帧。不接受 `--ref`/`--ref-video`/`--ref-audio`（传入会被 CLI 自动忽略并提示）。

**用法示例**：

```bash
# 文生视频
qianlu videos generate "一只猫在月球上行走" --model viduq3-turbo --resolution 1080p

# 指定宽高比和时长
qianlu videos generate "海浪拍打沙滩" --model seedance2-0 --ratio 16:9 --duration 10

# 无声视频
qianlu videos generate "安静的森林" --model kling-v3 --no-audio

# 图生视频
qianlu videos generate "让这张图动起来" --mode i2vi --model viduq3-turbo --ref /path/to/image.jpg

# 使用远程 URL 作为参考图
qianlu videos generate "让这张图动起来" --mode i2vi --model viduq3-turbo --ref https://example.com/image.jpg

# 全能参考
qianlu videos generate "参考这些素材" --mode r2vi --model seedance2-0-fast \
  --ref img1.jpg --ref img2.jpg --ref-video video.mp4 --ref-audio audio.mp3

# 首尾帧（支持远程 URL）
qianlu videos generate "从白天到黑夜" --mode f2vi --model kling-v3 \
  --first-frame frame1.jpg --last-frame https://example.com/night.jpg
```

**成功返回示例**：

```json
{
  "success": true,
  "task_id": "task-demo-0002",
  "estimated_credit": 60,
  "run_id": "run_demo02",
  "model": "viduq3-turbo",
  "mode": "t2vi",
  "resolution": "1080p",
  "ratio": "16:9",
  "duration": 3,
  "generate_audio": false,
  "prompt": "一只猫在奔跑",
  "outputs": [
    {
      "url": "https://cdn.example.com/res/userdata/ud/.../xxx.mp4",
      "width": 1920,
      "height": 1080,
      "duration": 3,
      "size": 8376,
      "material_id": "mat-demo03"
    }
  ]
}
```

- `outputs[].url`：生成视频的可访问 URL。
- `outputs[].width`、`outputs[].height`：视频尺寸（数字类型）。
- `outputs[].duration`：视频时长（秒）。
- `outputs[].size`：文件大小，单位字节。
- `outputs[].material_id`：素材库中的素材 ID（如有）。
- `task_id`：任务 ID，可用于后续查询。
- `estimated_credit`：预估算力消耗，基于算力规则配置本地计算，仅供参考。

**失败时**返回 `{"success":false,"error":"错误信息"}`，并使用非零退出码。命中"算力不足"或"需要会员"等错误时按 SKILL.md"错误引导"处理：统一调用 `qianlu urls buy-vip` 引导升级会员，取回 URL 后以超链接/按钮形式呈现给用户点击，不暴露原始地址；**无法识别的错误不调用任何 `urls` 子命令**，直接把 CLI 返回的原始错误关键部分提示给用户，并附一句"建议联系千鹿官方支持或稍后重试"。所有引导地址必须通过 `qianlu urls` 获取，严禁自行猜测或拼接。

> 生视频前**必须**先执行 `qianlu videos models --mode <MODE>` 获取当前可用模型及参数范围，按 SKILL.md"模型与参数选取"规则取值，禁止凭空猜测模型 key 或参数（分辨率、比例、时长、音频等）。

## 算力预估

```bash
qianlu credit estimate --type <TYPE> [--model <KEY>] [--mode <MODE>] [--size <SIZE>] [--quality <QUALITY>] [--duration <SEC>] [--audio]
```

根据任务参数本地计算预估算力消耗，不提交任务、不上传文件。算力规则由 CLI 内部接口下发，CLI 按规则配置中的 `formula` 和 `inputs` 进行本地计算。

**参数**：

| CLI 参数 | 说明 | 默认值 |
|---|---|---|
| `--type` | 任务类型：`image` / `video`，必填 | - |
| `--model` | 模型标识，如 `banana-basic2`、`kling-v3` | 必填 |
| `--mode` | 生成模式（video）：`t2vi`/`i2vi`/`r2vi`/`f2vi` | `t2vi` |
| `--size` | 分辨率（image: `1K`/`2K`/`4K`, video: `480p`/`720p`/`1080p`/`4k`） | image: `1K`, video: `720p` |
| `--quality` | 质量（image）：`low`/`medium`/`high`/`auto` | `auto` |
| `--duration` | 时长秒数（video） | `5` |
| `--audio` | 生成有声视频（video） | 关闭 |
| `--image-count` | 参考图片数量（video，部分模型算力受图片数量影响，如首尾帧模式按首尾帧数计） | `0` |
| `--input-duration` | 参考视频总时长秒数（video，部分模型算力受参考视频时长影响） | `0` |

**用法示例**：

```bash
# 预估图片任务算力
qianlu credit estimate --type image --model banana-basic2 --size 2K

# 预估 GPT Image 2 高质量 4K
qianlu credit estimate --type image --model gpt-image-2 --size 4K --quality high

# 预估视频任务算力
qianlu credit estimate --type video --mode t2vi --model kling-v3 --size 1080p --duration 5 --audio

# 预估 r2vi 模式
qianlu credit estimate --type video --mode r2vi --model seedance2-0 --size 720p --duration 5

# 预估首尾帧模式（含图片数量和参考视频时长）
qianlu credit estimate --type video --mode f2vi --model minimax-h3 --size 2K --duration 6 --image-count 2 --input-duration 4
```

**成功返回示例**：

```json
{
  "success": true,
  "task_key": "banana-basic2",
  "model": "default",
  "formula": "image_size",
  "estimated_credit": 16,
  "rule_found": true
}
```

```json
{
  "success": true,
  "task_key": "t2vi",
  "model": "kling-v3",
  "formula": "duration * video_rate",
  "estimated_credit": 150,
  "rule_found": true
}
```

- `task_key`：算力规则中的任务 key（image 为模型 key，video 为模式）。
- `model`：算力规则中的模型标识（image 为 `default`，video 为模型 key）。
- `formula`：命中的算力公式字符串。
- `estimated_credit`：预估算力消耗（向上取整）。
- `rule_found`：是否找到匹配的算力规则；为 `false` 时 `estimated_credit` 为 `0`。

**失败时**返回 `{"success":false,"error":"错误信息"}`，并使用非零退出码。

> 算力规则可能随时调整，预估结果仅供参考。详细规则说明见 [credit-rules.md](credit-rules.md)。

## 任务状态查询

```bash
qianlu task query <TASK_ID>
```

按 `task_id` 单次查询任务状态，不轮询。配合 `images generate --no-poll` / `videos generate --no-poll` 使用，适合 agent 环境避免长轮询被超时终止。

**参数**：

| CLI 参数 | 说明 | 默认值 |
|---|---|---|
| `task_id` | 任务 ID（由 `generate --no-poll` 返回） | 必填 |

**进行中返回示例**：

```json
{
  "success": true,
  "task_id": "a8dbae51-12ef-4a1e-9df0-62ca04a214a1-qianlu_api",
  "state": "running",
  "progress": 0,
  "completed": false
}
```

**成功完成返回示例**：

```json
{
  "success": true,
  "task_id": "a8dbae51-12ef-4a1e-9df0-62ca04a214a1-qianlu_api",
  "state": "completed",
  "progress": 100,
  "completed": true,
  "outputs": [
    {
      "url": "https://cdn.example.com/res/userdata/ud/example/qianlu_api/example.mp4",
      "width": 864,
      "height": 496,
      "duration": 4,
      "size": 1461,
      "material_id": "6rfrja"
    }
  ]
}
```

**任务失败返回示例**：

```json
{
  "success": true,
  "task_id": "a8dbae51-12ef-4a1e-9df0-62ca04a214a1-qianlu_api",
  "state": "failed",
  "progress": -1,
  "completed": true,
  "error": "任务失败原因"
}
```

**字段说明**：

- `state`：任务状态（`running` / `completed` / `failed`）。
- `progress`：进度百分比（0-100，失败时为 -1）。
- `completed`：任务是否已结束（`true` 时不再需要继续查询）。
- `outputs`：任务输出数组（仅 `completed: true` 且成功时存在），每项含 `url`、`width`、`height`、`duration`（视频）、`size`、`material_id`。
- `error`：失败原因（仅 `completed: true` 且失败时存在）。

**agent 轮询策略**：提交 `--no-poll` 任务后，间隔 5-10 秒调用 `task query`，直到 `completed: true`。不要因为 `progress=0` 判定失败。

**失败时**返回 `{"success":false,"error":"错误信息"}`，并使用非零退出码（如 task_id 不存在、网络异常等）。

## --no-poll 提交模式

`qianlu images generate` 和 `qianlu videos generate` 支持 `--no-poll` 选项：

```bash
qianlu images generate <PROMPT> [--model <KEY>] ... [--no-poll]
qianlu videos generate <PROMPT> [--model <KEY>] [--mode <MODE>] ... [--no-poll]
```

加 `--no-poll` 后，CLI 提交任务并立即返回 JSON，不进入轮询循环：

```json
{
  "success": true,
  "task_id": "a8dbae51-12ef-4a1e-9df0-62ca04a214a1-qianlu_api",
  "run_id": "nHjxMz44",
  "estimated_credit": 40,
  "state": "submitted",
  "completed": false,
  "prompt": "...",
  "model": "seedance2-0-mini",
  "mode": "r2vi",
  "resolution": "480p",
  "ratio": "adaptive",
  "duration": 4,
  "generate_audio": false
}
```

后续用 `qianlu task query <task_id>` 查询状态，直到 `completed: true`。
