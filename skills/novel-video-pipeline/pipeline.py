#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
pipeline.py - 小说生成短视频端到端自动化总控工作流
全自动串联：小说分镜提取 ➜ 多角色AI配音 ➜ 视觉卡片/分镜渲染 ➜ Ken Burns运镜 ➜ 字幕烧录 ➜ 联动nologin免登录工具
"""

import os
import sys
import json
import argparse
import time
from pathlib import Path

# 确保在 Windows 控制台支持 UTF-8 打印
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

from novel_script_parser import parse_novel_to_scenes, SAMPLE_NOVEL_TEXT
from voice_synthesizer import run_synthesis
from video_renderer import create_placeholder_image, render_scene_clip, concatenate_clips

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "output"

# 联动免登录工具的场景意图表（100% 免费、免登录、零注册）
NOLOGIN_ASSIST_TOOLS = {
    "script": {
        "tool": "duck-ai",
        "name": "Duck.ai",
        "task": "免登录 AI 提炼小说大纲、黄金前3秒冲突与短剧台词",
        "alt_target": "ChatGPT"
    },
    "cover": {
        "tool": "photopea-com",
        "name": "Photopea",
        "task": "制作短视频爆款大字封面、调整人物图层与调色",
        "alt_target": "Photoshop"
    },
    "compress": {
        "tool": "squoosh-app",
        "name": "Squoosh",
        "task": "封面图与背景图批量超轻量无损压缩 (<300KB)",
        "alt_target": "TinyPNG"
    },
    "audio": {
        "tool": "audiomass-co",
        "name": "AudioMass",
        "task": "多轨音频背景音乐混音、人声EQ均衡降噪、-1dB母带标准化",
        "alt_target": "Adobe Audition"
    },
    "cut": {
        "tool": "audiotrimmer-com",
        "name": "AudioTrimmer",
        "task": "剪切片头片尾与提取 30 秒爆款预告片声音",
        "alt_target": "Audacity"
    },
    "subtitle": {
        "tool": "www-allsubconverter-com",
        "name": "AllSubConverter",
        "task": "纯本地校准、编辑、同步、清洗短剧 SRT/VTT 字幕",
        "alt_target": "Subtitle Edit"
    },
    "motion": {
        "tool": "photomosh-com",
        "name": "PhotoMosh",
        "task": "为人物画面施加粒子、动态流光、雨雾与故障艺术动效",
        "alt_target": "After Effects"
    },
    "gif": {
        "tool": "ezgif-com",
        "name": "ezGIF",
        "task": "制作动态表情贴纸、动作序列帧合成、视频调速与剪切",
        "alt_target": "GIF Editor"
    },
    "share": {
        "tool": "wormhole-app",
        "name": "Wormhole",
        "task": "端到端加密零知识分发成片与成套素材包 (最大10GB)",
        "alt_target": "WeTransfer"
    }
}


def run_pipeline(novel_text: str, project_name: str = None) -> str:
    """端到端全自动运行小说转短视频工作流"""
    if not project_name:
        project_name = f"novel_video_{int(time.time())}"
    
    work_dir = OUTPUT_DIR / project_name
    work_dir.mkdir(parents=True, exist_ok=True)
    images_dir = work_dir / "images"
    clips_dir = work_dir / "clips"
    images_dir.mkdir(exist_ok=True)
    clips_dir.mkdir(exist_ok=True)

    print(f"\n=======================================================")
    print(f"🎬 [小说生成短视频自动化工作流] 项目启动: {project_name}")
    print(f"=======================================================")

    # 1. 小说智能剧本拆解
    print(f"[*] 第 1 步：分析小说情节，应用短剧留存法则拆解竖屏分镜...")
    script_data = parse_novel_to_scenes(novel_text)
    scenes = script_data["scenes"]
    print(f"    - 成功拆解出 {len(scenes)} 个关键镜头")
    print(f"    - 黄金3秒钩子: {script_data['hook_3s']}")
    print(f"    - 情绪反转爆点: {script_data['emotional_peak']}")

    with open(work_dir / "script.json", "w", encoding="utf-8") as f:
        json.dump(script_data, f, ensure_ascii=False, indent=2)

    # 2. 多角色高保真配音与时间戳生成
    print(f"\n[*] 第 2 步：分配多角色声线，调用神经语音引擎合成配音与生成SRT字幕...")
    scenes_with_audio = run_synthesis(scenes, work_dir)

    # 3. 视觉分镜生成与动态运镜渲染
    print(f"\n[*] 第 3 步：渲染 9:16 竖屏分镜视觉卡片并施加 Ken Burns 慢推运镜...")
    rendered_clips = []
    for idx, s in enumerate(scenes_with_audio, 1):
        img_path = images_dir / f"scene_{idx:02d}.png"
        clip_path = clips_dir / f"clip_{idx:02d}.mp4"
        
        # 生成电影感分镜画面
        create_placeholder_image(s, str(img_path))
        print(f"    - 正在渲染镜头 {idx}/{len(scenes)} 动态切片 (时长: {round(s['actual_duration'], 2)}s, 运镜: {s['camera_move']})...")
        render_scene_clip(str(img_path), s["audio_file"], s["actual_duration"], str(clip_path))
        rendered_clips.append(str(clip_path))

    # 4. 音画对齐拼接与艺术字幕烧录
    print(f"\n[*] 第 4 步：合成音画轨道，烧录黄金醒目字幕...")
    final_video_path = work_dir / f"{project_name}_final.mp4"
    srt_path = work_dir / "master_subtitles.srt"
    concatenate_clips(rendered_clips, str(final_video_path), srt_file=str(srt_path))

    print(f"\n🎉 [成片交付] 小说短视频已全自动生成完成！")
    print(f"    - 最终视频路径: {final_video_path}")
    print(f"    - 分辨率: 1080x1920 (竖屏 9:16)")
    print(f"    - 配音与字幕: 多角色自动对齐")
    print(f"=======================================================\n")
    return str(final_video_path)


def invoke_nologin_tool(intent: str):
    """按需调用 nologin 免登录工具链辅助生产"""
    key = intent.strip().lower()
    matched = None
    for k, v in NOLOGIN_ASSIST_TOOLS.items():
        if key in k or k in key or key in v["task"].lower():
            matched = v
            break

    if not matched:
        print(f"[!] 未找到匹配的内置免登录工具，正在调用 nologin search 搜索 '{intent}'...")
        os.system(f"nologin search \"{intent}\"")
        return

    print(f"[*] 正在为任务【{matched['task']}】唤起免登录王牌工具: {matched['name']} ({matched['tool']})...")
    os.system(f"nologin open {matched['tool']}")


def main():
    parser = argparse.ArgumentParser(description="小说生成短视频端到端自动化生产引擎")
    subparsers = parser.add_subparsers(dest="command", help="子命令")

    # 1. demo
    sub_demo = subparsers.add_parser("demo", help="使用内置经典爽文片段，一键跑通出样片")

    # 2. run
    sub_run = subparsers.add_parser("run", help="输入小说文本或文件一键生成短视频")
    sub_run.add_argument("-t", "--text", help="小说纯文本内容")
    sub_run.add_argument("-f", "--file", help="小说文本文件路径 (.txt)")
    sub_run.add_argument("-n", "--name", help="项目名称")

    # 3. tool
    sub_tool = subparsers.add_parser("tool", help="按需调用免登录工具辅助处理 (如: cover, compress, audio, cut, gif, share)")
    sub_tool.add_argument("task", help="需要辅助的任务，如 cover (封面制作), audio (混音去噪), compress (图片压缩)")

    args = parser.parse_args()

    if not args.command or args.command == "demo":
        run_pipeline(SAMPLE_NOVEL_TEXT, project_name="demo_novel_short_drama")
        return

    if args.command == "run":
        content = ""
        if args.file and Path(args.file).exists():
            with open(args.file, "r", encoding="utf-8") as f:
                content = f.read()
        elif args.text:
            content = args.text
        else:
            print("[!] 请提供小说文本 (-t) 或文本文件路径 (-f)")
            return
        run_pipeline(content, project_name=args.name)
        return

    if args.command == "tool":
        invoke_nologin_tool(args.task)
        return


if __name__ == "__main__":
    main()
