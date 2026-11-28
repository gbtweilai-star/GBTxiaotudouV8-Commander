---
name: cloud-ai-i2v
description: 真正的 AI 图生视频（画面内容/人物会动，不是运镜）。用智谱 CogVideoX-Flash 免费通道，把一张静态图 + 动作描述变成 5 秒动态视频。不需要显卡、不需要隧道，只用标准库；免费、按次不计费，有并发上限和内容审核。当用户说「让这张图/人物真正动起来 / AI 图生视频 / 人物转头眨眼 / 云飘动 / 头发飘 / 照片变视频（要内容动）」时使用。只是镜头推拉平移（内容不动）用 cpu-image-motion。
---

# 云端 AI 图生视频（人物/内容真的会动）

和 `cpu-image-motion` 的区别：那个是镜头动、画面内容不变；这个是**AI 重新生成每一帧**，图里的人能转头、眨眼、走动，物体能真实运动。

## 本机事实（2026-11-26 实测）

| 项 | 值 |
|---|---|
| 模型 | 智谱 **CogVideoX-Flash**（`cogvideox-flash`），免费，按次不计费 |
| 脚本 | `C:\Users\ADMIN\Documents\deepseek-harness\default-workspace\i2v-zero-cost\zhipu_i2v.py` |
| 解释器 | 任意 Python（脚本只用标准库）。推荐 `C:\Users\ADMIN\.dsh\dsh-runtimes\dsh-next-primary-runtime\dependencies\python\python.exe` |
| Key | `~/.dsh/zhipu.key` 已配置（和 pixelle-video 的 GLM key 是同一个，49 字符） |
| 输出目录 | `<repo>\i2v-zero-cost\i2v-out\` |
| 实测耗时 | 42 秒出片（speed 模式，1280x720） |
| 实测成片 | H.264 / 1280x720 / 5.1s / 189 帧 / 1.1 MB |

## 调用

```powershell
$py = "C:\Users\ADMIN\.dsh\dsh-runtimes\dsh-next-primary-runtime\dependencies\python\python.exe"
$repo = "C:\Users\ADMIN\Documents\deepseek-harness\default-workspace"
& $py "$repo\i2v-zero-cost\zhipu_i2v.py" `
  --image "人物图.png" `
  --prompt "人物缓缓转头看向镜头，头发被风吹动，眼神自然" `
  --quality speed --size 1080x1920 `
  --out "$repo\i2v-zero-cost\i2v-out\my.mp4"
```

## 参数

- `--image` 首帧图（jpg/png/webp，**<5MB**）
- `--prompt` 动作描述（**关键**：描述真实运动，别只写"让画面动起来"）
- `--quality` `quality`（画质优先）或 `speed`（速度优先）
- `--size` `1280x720` / `1080x1920` 等
- `--with-audio` 带音轨
- `--out` 输出路径
- `--timeout` 最长等待秒数（默认 900）
- `--debug` 打印原始返回排错

## 关键坑（实测）

1. **内容审核会拦**：用文字排版海报当首帧 + 提示词含"人物"→ `HTTP 400 code 1301 系统检测到输入或生成内容可能包含不安全或敏感内容`。**首帧要用真实场景/人像照片，别用文字截图**；提示词避开敏感词。被拦时换图和提示词，不是 key 坏了。
2. **key 位置**：优先读 `~/.dsh/zhipu.key`，也支持环境变量 `ZHIPU_API_KEY` 或 `--key`。这台机器上它和 pixelle 的 GLM key 是同一个。
3. **免费通道有并发上限**（约 30），高峰期 `HTTP 429` 脚本会自动退避重试。
4. **异步任务**：提交拿 `id` → 轮询 `async-result/{id}` → SUCCESS 后下载。提交成功即证明 API/key 正常，即使后续审核被拦也不是配置问题。
5. **本机图片库人像有限**：only 民宿/餐饮/健身/美妆/服饰题材；健身图是空场馆，服饰图是"颈部以下"。要露脸人物近照需用户提供自己的照片，或用 ComfyUI/出图技能先生成一张首帧。

## 边界

- 这是**云端**能力，需要联网 + 智谱账号可用；不是纯本地。
- 生成的是 5 秒短片；要长视频需多段生成后用 ffmpeg 拼接。
- 人物一致性：多段之间同一个人物可能长相漂移，重要项目要固定 seed 或参考图（CogVideoX-Flash 对 seed 控制弱）。
- 想要"文案→配音→整条短视频"仍走 `pixelle-video`；这个技能只负责"图→会动的短片"。
