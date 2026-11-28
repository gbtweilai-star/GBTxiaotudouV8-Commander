---
name: cpu-image-motion
description: 纯 CPU 运镜式图生视频（第一档）。给一张或多张静态图，用 ffmpeg zoompan/rotate/xfade 做推拉、平移、漂移、旋转、交叉淡化，输出 MP4。不需要显卡、不需要密钥、不联网、不绑定模型——镜头在动，画面内容本身不变。当用户说「纯 CPU 图生视频 / 静态图变视频 / 让图片动起来 / 给图片加运镜 / Ken Burns / 推镜拉镜 / 图片转视频（无 AI 生成）」时使用。要画面内容自己动（AI 生成式运动）用别的技能。
---

# 纯 CPU 运镜式图生视频（第一档）

给静态图加镜头运动，纯 ffmpeg CPU 运算。**镜头在动，图里的内容不变**——这是这一档的边界，不是 AI 生成式运动（那需要 GPU 或云 API，本机没有）。

## 本机事实（已实测）

| 项 | 值 |
|---|---|
| 工具 | `C:\Users\ADMIN\Documents\deepseek-harness\default-workspace\pixelle-video\tools\cpu_i2v.py` |
| 解释器 | 脚本只用标准库，任意 python 都行；推荐 `pixelle-video\.venv\Scripts\python.exe` |
| ffmpeg | `pixelle-video\bin\ffmpeg.exe`（脚本内自动引用，无需手动加 PATH） |
| 可用滤镜 | zoompan / rotate / xfade / minterpolate / perspective / displace 全部实测在 |
| 输出 | `<repo>\output\cpu-motion\<名字>_<动作>.mp4` |
| 成本 | 零（离线、无密钥、无显卡） |

## 唯一入口

```powershell
$repo = "C:\Users\ADMIN\Documents\deepseek-harness\default-workspace\pixelle-video"
$py = "$repo\.venv\Scripts\python.exe"

# 单图推近
& $py "$repo\tools\cpu_i2v.py" --image "图.png" --motion zoom-in --duration 5

# 多图交叉淡化
& $py "$repo\tools\cpu_i2v.py" --image a.png b.png c.png --motion fade --duration 8

# 配旁白/背景音乐
& $py "$repo\tools\cpu_i2v.py" --image "图.png" --motion drift --duration 5 --audio voice.mp3

# 横屏 / 指定输出
& $py "$repo\tools\cpu_i2v.py" --image "图.png" --motion pan-right --size 1920x1080 --out out.mp4
```

## 动作预设（--motion）

| 值 | 效果 |
|---|---|
| `zoom-in` | 缓慢推近（默认推荐之一） |
| `zoom-out` | 缓慢拉远 |
| `pan-left` / `pan-right` | 镜头左右移 |
| `pan-up` / `pan-down` | 镜头上下移 |
| `drift` | 推近 + 正弦漂移，最像"活起来"（**默认**） |
| `rotate` | 轻微旋转摆动 |
| `fade` | 多图交叉淡入淡出（需 ≥2 张图） |

## 常用参数

- `--duration` 秒，默认 5
- `--size` 输出分辨率，默认 1080x1920（竖屏）
- `--fps` 默认 30
- `--zoom` 最大缩放倍数，默认 1.12
- `--crf` 质量，越小越好，默认 20
- `--audio` 可选 MP3，配上后视频时长跟随音频
- `--out` 自定义输出路径

## 实测读数（6 个预设全通过）

```
zoom-in  1080x1920 30fps 90帧 3.0s 219601 bytes
zoom-out 1080x1920 30fps 90帧 3.0s 217561 bytes
pan-right 1080x1920 30fps 90帧 3.0s 506752 bytes
drift    1080x1920 30fps 90帧 3.0s 233254 bytes
rotate   1080x1920 30fps 90帧 3.0s 771264 bytes
fade(3图) 1080x1920 30fps 180帧 6.0s 290806 bytes
drift+audio → 时长跟随音频 3.288s
```

## 踩过的坑（已修，别回退）

1. **rotate 报 Invalid argument**：`rotate` 用 `on` 驱动在 zoompan 输出上语义错乱。改用帧号 `n` 驱动并加 `ow=iw:oh=ih:fillcolor=black`。
2. **带音频报"input option applied to output"**：ffmpeg 所有 `-i` 必须先列完，再用 `-vf`/`-filter_complex`/`-map`/`-c` 等输出选项。audio 的 `-i` 放在视频 `-i` 之后、`-vf` 之前。
3. **fade 报"More output link labels than outputs"**：xfade 链式产生 `x1..xN`，filter_complex 末尾不要再重复追加一个 `[xN]` 标签；直接 `;`.join 段与链即可。

## 边界

- 这是**运镜**：镜头推拉平移，画面内容不变。
- 让图里的人转头、云飘动这类**AI 生成式运动**本机做不了（AMD RX 6500M 4G + CPU torch，无 CUDA、无模型权重）；需云 API（百炼/智谱 CogVideoX/Ark）或 GPU。
- 想要"文案 → 配音 → 静态模板排版 → 成片"的完整短视频走 `pixelle-video` 技能；本技能只做"已有图片 → 加运镜"。
