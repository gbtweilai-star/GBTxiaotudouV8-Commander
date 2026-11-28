---
name: pixelle-video
description: 一键生成竖屏短视频（文案→配音→渲染→合成 MP4）。当用户说「做个视频 / 出条短视频 / 生成口播视频 / 一键成片 / 把这段文案做成视频 / 数字人短视频（无人物）/ 竖屏视频」时使用。本机已装好 Python 依赖、ffmpeg、Playwright Chromium，走静态模板零成本链路；AI 配图/配视频需要额外密钥，默认不可用。
---

# Pixelle-Video 一键成片

阿里 AIDC-AI/Pixelle-Video v0.2.0（Apache-2.0）。本机已完成全部环境配置并实测出片。

## 何时用

- 用户给一段文案或一个主题，要一条竖屏短视频（1080×1920）
- 要口播旁白 + 字幕 + 静态模板排版
- 需要批量出多条短视频

## 何时不用

- 需要 AI 生成画面（图/视频）：本机没有 ComfyUI，也没有 dashscope / ark / kling 密钥，**跑不了**
- 需要真人数字人：走别的技能

## 本机固定路径

| 项 | 值 |
|---|---|
| 仓库 | `C:\Users\ADMIN\Documents\deepseek-harness\default-workspace\pixelle-video` |
| 解释器 | `pixelle-video\.venv\Scripts\python.exe` |
| ffmpeg | `pixelle-video\bin\ffmpeg.exe`（必须加进 PATH） |
| Chromium | `pixelle-video\ms-playwright`（设 `PLAYWRIGHT_BROWSERS_PATH`） |
| 临时目录 | `pixelle-video\tmpw`（设 TEMP/TMP，系统 Temp 有 ACL 限制） |
| 输出 | `pixelle-video\output\<task_id>\final.mp4` |

## 跑法（唯一入口）

```powershell
$repo = "C:\Users\ADMIN\Documents\deepseek-harness\default-workspace\pixelle-video"
& "$repo\.venv\Scripts\python.exe" "$repo\tools\run_min.py"
```

改 `tools\run_min.py` 里的 `text=` 换成用户要的文案或主题，`n_scenes=` 改分镜数。

## 环境变量（脚本内部已设，手写调用时缺一不可）

```python
os.chdir(REPO); sys.path.insert(0, REPO)
os.environ["TEMP"] = os.path.join(REPO, "tmpw"); os.environ["TMP"] = os.environ["TEMP"]
os.environ["PLAYWRIGHT_BROWSERS_PATH"] = os.path.join(REPO, "ms-playwright")
os.environ["PATH"] = os.path.join(REPO, "bin") + os.pathsep + os.environ["PATH"]
import tempfile; tempfile.tempdir = os.environ["TEMP"]
```

## 调用 API

```python
from pixelle_video.service import PixelleVideoCore
core = PixelleVideoCore()
await core.initialize()
result = await core.generate_video(
    text="要讲的文案", n_scenes=3, pipeline="standard",
    output_dir=os.path.join(REPO, "output"),
)
print(result.video_path, result.duration, result.file_size)
```

## 当前配置（config.yaml）

- LLM：智谱 GLM `glm-4-flash-250414`，`https://open.bigmodel.cn/api/paas/v4`
- TTS：Edge-TTS 本地模式，音色 `zh-CN-YunjianNeural`，语速 1.2，无需密钥
- 模板：`1080x1920/static_default.html`（静态排版，不调用任何出图模型，零成本）

## 踩过的坑（已修，别回退）

1. **推理模型返回空正文**：`glm-4.5-flash` / `glm-4.5-air` 是推理模型，`max_tokens` 小时 token 全烧在 `reasoning_content`，正文 `content` 是空串 → 取 JSON 失败。固定用非推理的 `glm-4-flash-250414`；若换推理模型，必须传 `extra_body={"thinking":{"type":"disabled"}}`。
2. **Edge-TTS 403**：`edge_tts==7.2.7` 的 `Sec-MS-GEC-Version` 过期被微软拒。已升到 **7.3.1**，实测出 11232 字节音频。
3. **静态模板仍去调 ComfyUI**：上游 `standard.py` 里 `frame_template` 的硬编码回退是 `"1080x1920/default.html"`（image 类型），会盖掉 config 里的 static 模板；`frame_processor.py` 又只用 `image_prompt is not None` 判断是否出图。**两处已打本地补丁**：回退改为读 `config_manager.config.template.default_template`，出图判断增加模板类型门。
4. **系统 Temp 不可写**：`C:\Users\ADMIN\AppData\Local\Temp` 有 ACL 限制（Python 与 Playwright 都 EPERM）。所有临时写盘必须指向 `repo\tmpw`。
5. **不要装 fastmcp 的完整依赖**：项目代码里 `grep fastmcp` 只在 `pyproject.toml` 出现，**没有任何 Python 文件 import 它**，装它反而引入 mcp 版本冲突。
6. **pip 装不动**：本机 pip resolver 每次索引往返约 40 秒，17 个包解析不完。已用 `tools\fetch_wheels.py` 直连 PyPI JSON API 解析依赖树下载全部 wheel 到 `wheels\`，再 `pip install --no-index --no-deps --find-links wheels` 本地安装。**以后加包沿用这个路子**。

## 已验证的成片读数

```
codec h264 / aac, 1080x1920, duration 9.99s, size 662454 bytes, 3 frames
文案: "AI 剪辑让创意飞起来，效率翻倍。" / "以前要花几天，现在一两个小时搞定。" / "内容创作迎来新时代，人人都是大师。"
```

## 要开 AI 配图/配视频时

1. 换模板为 `1080x1920/image_*.html` 或 `video_*.html`
2. 在 `config.yaml` 填 `comfyui.runninghub_api_key`（云）或 `comfyui.comfyui_url`（本地 8188），或者填 `api_providers.dashscope / ark / kling` 的密钥
3. 注意：这条路**每帧都会真实调用付费模型**，先跟用户确认花费
