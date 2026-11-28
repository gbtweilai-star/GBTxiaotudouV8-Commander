# 千鹿算力规则与预估

> **重要：算力规则可能随时调整，本文档仅说明规则结构和计算原理，不包含具体算力数值。**
> **获取具体算力消耗时，必须通过 `qianlu credit estimate` 命令实时请求接口获取，不要从本文档读取固定数值。**

## 获取算力预估

```bash
# 图片任务算力预估
qianlu credit estimate --type image --model <MODEL_KEY> [--size <SIZE>] [--quality <QUALITY>]

# 视频任务算力预估
qianlu credit estimate --type video --mode <MODE> --model <MODEL_KEY> [--size <RES>] [--duration <SEC>] [--audio]
```

`images generate` 和 `videos generate` 的输出中也会自动包含 `estimated_credit` 字段。

## 算力规则接口

算力规则由 CLI 内部获取，需要登录态，无需额外参数，返回完整算力规则 JSON。具体接口路径和认证细节不对外暴露。

## 规则数据结构

```json
{
  "data": {
    "<task_key>": {
      "<model>": {
        "formula": "<公式字符串>",
        "inputs": {
          "<变量名>": { "type": "<输入类型>", "source": "<数据字段>", ... }
        },
        "<map_name>": { ... }
      }
    }
  }
}
```

- **第一层 key**：任务提交时使用的 task key
  - 生图：模型 key（如 `banana-basic2`、`gpt-image-2`）
  - 生视频：模式（`t2vi`/`i2vi`/`r2vi`/`f2vi`）
- **第二层 key**：模型标识
  - 生图：统一为 `default`
  - 生视频：具体模型名（如 `kling-v3`、`seedance2-0`）
- **formula**：算力计算公式，如 `image_size`、`duration * resolution`、`max(duration, (input_duration + duration) * reference_duration_factor) * resolution`、`(duration + input_duration) * resolution + max(0, image_count - 5) * extra_image_point`
- **inputs**：公式中每个变量的取值规则
- **map 表**：枚举值到算力值的映射

## 输入类型

| 类型 | 语义 | 关键字段 |
|------|------|---------|
| `number` | 从任务数据中读取数值 | `source` |
| `map` | 枚举值映射到单价 | `source`, `map` |
| `constant` | 固定常量 | `value` |
| `step` | 按步长分段向上取整 | `source`, `step`, `min` |
| `range_map` | 数值区间映射 | `source`, `map` |
| `case_range_map` | 先选区间表再做区间映射 | `source`, `selector_source`, `map` |
| `case_map` | 先选枚举表再做枚举映射 | `source`, `selector_source`, `map` |

## 公式引擎

公式支持：
- 四则运算：`+ - * /`
- 括号：`( )`
- `max(a, b, ...)` / `min(a, b, ...)` 函数
- 变量引用（由 `inputs` 解析后代入）

计算结果向上取整。

## 生图算力规则结构

- task key = 模型 key，model 子键 = `default`
- 常见公式：`image_size`（按分辨率映射）、`quality_size`（按质量+分辨率拼接映射）、`base`（固定值）
- `quality_size` 构造规则：`{quality}_{image_size}`，如 `high_2K`、`auto_1K`；质量为 `auto` 或未指定时用 `auto`；分辨率大写
- 图片编辑类（放大/重绘/扩图/消除等）按像素面积（`pixel = width * height`）区间映射

## 生视频算力规则结构

- task key = 模式（`t2vi`/`i2vi`/`r2vi`/`f2vi`），model 子键 = 具体模型名
- 常见公式：`duration * resolution`（时长乘分辨率单价）、`duration * video_rate`（时长乘二维单价）
- `case_map` 二维单价：按 `resolution` 选择子表，再按 `audio`（true/false）取单价
- r2vi 模式含参考视频计费：`max(duration, (input_duration + duration) * reference_duration_factor) * resolution`，`reference_duration_factor` 从规则配置读取
- 部分模型含参考图片超额计费：`(duration + input_duration) * resolution + max(0, image_count - 5) * extra_image_point`，其中 `input_duration` 为参考视频时长（由上传接口回传），`image_count` 为参考图片数量（f2vi 模式按首尾帧数计），`extra_image_point` 为超出免费额度后的单张图片算力（从规则配置读取）

## Agent 回答指引

当用户询问算力相关问题时：

1. **"这个任务要消耗多少算力"** → 使用 `qianlu credit estimate` 命令实时获取，不要从文档读取固定数值
2. **"生图/生视频算力规则是什么"** → 说明规则结构（公式类型、影响因素），具体数值引导用户使用 `qianlu credit estimate` 命令获取
3. **"算力规则接口是什么"** → 由 CLI 内部接口下发，仅需登录态，返回完整算力规则 JSON
4. **"我的算力够不够"** → 先 `qianlu account` 查看余额，再 `qianlu credit estimate` 获取预估消耗，对比判断

**禁止从本文档中读取具体算力数值回答用户，必须通过命令实时获取。**
