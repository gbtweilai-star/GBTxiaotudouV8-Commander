---
name: novel-video-pipeline
description: "novel-video-pipeline · 小说生成短视频端到端自动化工作流"
---
# novel-video-pipeline · 小说生成短视频端到端自动化工作流

> 以**小说/爽文/短剧文本转竖屏短视频**为主干全自动生产流水线，融合短剧留存黄金五法则，集成分镜拆解、多角色AI配音、毫秒级字幕对齐、Ken Burns动态慢推运镜，并**按需联动 nologin.tools 免登录工具库**（做封面、音频混音、图片压缩等），实现 100% 本地闭环一键成片。

---

## 核心流程与技术架构

```
[输入小说文本]
       │
       ▼
【步骤 1：智能剧本分镜拆解】 (novel_script_parser.py)
   ├─ 提炼前 3 秒黄金冲突钩子（羞辱/背叛/震惊）
   ├─ 拆解 6~8 个镜头（含景别：特写/全景、运镜：Slow Zoom In/Pan）
   ├─ 自动生成 AI 生图英文 Prompt（9:16 vertical, cinematic lighting, 8k）
   └─ 规划情绪高潮波峰与集尾悬念（Cliffhanger）
       │
       ▼
【步骤 2：多角色神经语音合成与精准字幕】 (voice_synthesizer.py)
   ├─ 自动分配多角色声线：
   │    • 旁白：zh-CN-YunxiNeural（沉稳有张力，短剧解说标配）
   │    • 主角：zh-CN-YunjianNeural（青年热血/隐忍霸气）
   │    • 反派：zh-CN-YunyangNeural（尖锐挑衅）
   │    • 女主：zh-CN-XiaoxiaoNeural（清脆情感丰富）
   ├─ ffprobe 毫秒级提取真实音频时长
   └─ 自动输出严格对齐的 master_subtitles.srt
       │
       ▼
【步骤 3：动态运镜视觉切片渲染】 (video_renderer.py)
   ├─ 生成 1080x1920 竖屏电影级视觉卡片（或对接生图分镜）
   ├─ ffmpeg 硬件级 Ken Burns 慢推缩放滤镜 (Slow Zoom In)
   └─ 逐镜头音画精准对齐切片
       │
       ▼
【步骤 4：音画合成与黄金字幕烧录】
   ├─ 流拷贝拼接全部镜头切片
   ├─ 烧录加粗描边黄色醒目短视频字幕
   └─ 输出交付级 1080x1920 MP4 成片
       │
       ▼
【按需联动：NoLogin 免登录王牌工具链】
   ├─ 封面制作排版：联动 Photopea (`novel2video tool cover`)
   ├─ 音频母带与去噪：联动 AudioMass (`novel2video tool audio`)
   ├─ 封面与切片极限压缩：联动 Squoosh (`novel2video tool compress`)
   └─ 阅后即焚分发：联动 Wormhole (`novel2video tool share`)
```

---

## 全局命令行使用指南

在任何路径下均可直接输入 `novel2video`：

### 1. 快速样片演示 (`demo`)
```bash
# 使用内置都市战神经典雨夜休夫反转片段，一键跑通生成 60 秒竖屏样片
novel2video demo
```

### 2. 传入小说内容一键成片 (`run`)
```bash
# 直接传入小说纯文本
novel2video run -t "大雨倾盆的江城，苏家大院内...传我龙神令，全面终止对苏家的百亿注资！" -n my_novel_ep01

# 从本地小说 txt 文件生成
novel2video run -f "path/to/novel_chapter1.txt" -n chapter_01
```

### 3. 按需调用免登录辅助工具 (`tool`)
短视频生产过程中，如需处理相关周边素材，一秒唤起免登录端侧工具：
```bash
# 制作/编辑短视频爆款大字封面 ➜ 自动唤起 Photopea
novel2video tool cover

# 多轨背景音乐混音与 -1dB 响度均衡 ➜ 自动唤起 AudioMass
novel2video tool audio

# 封面图或图片无损压缩 (<300KB) ➜ 自动唤起 Squoosh
novel2video tool compress

# 截取 30 秒短视频预告片音频 ➜ 自动唤起 AudioTrimmer
novel2video tool cut

# 生成临时加密提取链接交付成片 ➜ 自动唤起 Wormhole
novel2video tool share
```

---

## 交付产物结构

每次运行将在 `output/<project_name>/` 下完整交付：
- `<project_name>_final.mp4`：最终 1080x1920 竖屏高清成片
- `master_subtitles.srt`：完整对齐的时间戳字幕
- `script.json`：包含每幕景别、生图 Prompt、台词的角色脚本
- `images/`：各分镜视觉图
- `clips/`：单镜头运镜切片
