#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
video_renderer.py - 基于 ffmpeg 的竖屏短剧视频渲染合成引擎
支持静态画面动态推拉（Ken Burns 运镜）、字幕烧录、音画精准对齐与一键成片。
"""

import os
import sys
import subprocess
from pathlib import Path

# 确保在 Windows 控制台支持 UTF-8 打印
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass


def create_placeholder_image(scene: dict, output_path: str, width: int = 1080, height: int = 1920):
    """
    当尚未接入第三方生图 API 时，自动生成电影级视觉卡片分镜图
    """
    from PIL import Image, ImageDraw, ImageFont

    # 营造冷峻夜雨电影质感深色背景
    img = Image.new("RGB", (width, height), color=(15, 18, 26))
    draw = ImageDraw.Draw(img)

    # 绘制高雅暗红/深蓝渐变装饰块
    idx = scene.get("scene_id", 1)
    if idx % 2 == 0:
        accent_color = (60, 20, 25)
    else:
        accent_color = (20, 35, 60)
    
    draw.rectangle([60, 100, width - 60, height - 100], outline=(40, 50, 70), width=4)
    draw.rectangle([80, 120, width - 80, 420], fill=accent_color)

    # 绘制文字信息
    try:
        font_large = ImageFont.truetype("msyh.ttc", 68)
        font_mid = ImageFont.truetype("msyh.ttc", 44)
        font_small = ImageFont.truetype("msyh.ttc", 32)
    except Exception:
        font_large = ImageFont.load_default()
        font_mid = ImageFont.load_default()
        font_small = ImageFont.load_default()

    draw.text((120, 160), f"SCENE {idx:02d}", fill=(240, 180, 60), font=font_large)
    shot_type = scene.get("shot_type", "特写 CLOSE-UP")
    draw.text((120, 260), shot_type, fill=(220, 220, 230), font=font_mid)
    camera_move = scene.get("camera_move", "Slow Zoom In")
    draw.text((120, 330), f"运镜: {camera_move}", fill=(160, 180, 200), font=font_small)

    # 中部：画面描述与 Prompt
    draw.text((120, 520), "【分镜画面视觉构想】", fill=(240, 200, 80), font=font_mid)
    visual_text = scene.get("visual_desc", "")
    # 自动折行
    margin = 120
    y_pos = 600
    for i in range(0, len(visual_text), 16):
        line = visual_text[i:i+16]
        draw.text((margin, y_pos), line, fill=(240, 240, 240), font=font_mid)
        y_pos += 60

    # 底部台词
    draw.rectangle([80, height - 600, width - 80, height - 140], fill=(25, 28, 38))
    draw.text((120, height - 560), f"【台词 / 旁白】 - {scene.get('character', '旁白')}", fill=(240, 180, 60), font=font_mid)
    
    dialogue = scene.get("subtitle_text") or scene.get("audio_text", "")
    y_dialogue = height - 480
    for i in range(0, len(dialogue), 15):
        line = dialogue[i:i+15]
        draw.text((120, y_dialogue), line, fill=(255, 255, 255), font=font_large)
        y_dialogue += 80

    img.save(output_path, quality=95)


def render_scene_clip(image_path: str, audio_path: str, duration: float, output_clip: str):
    """
    使用 ffmpeg 将单张分镜图和对应音频合成为带缓动运镜（Slow Zoom In）的视频切片
    """
    total_frames = int(duration * 30)
    # 电影级慢推缩放滤镜 (Ken Burns)
    vf_filter = (
        f"scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
        f"zoompan=z='min(zoom+0.0012,1.20)':d={total_frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=30,"
        f"format=yuv420p"
    )

    cmd = [
        "ffmpeg", "-y",
        "-loop", "1", "-i", image_path,
        "-i", audio_path,
        "-vf", vf_filter,
        "-c:v", "libx264", "-tune", "stillimage",
        "-c:a", "aac", "-b:a", "192k",
        "-t", str(duration),
        "-pix_fmt", "yuv420p",
        "-shortest",
        output_clip
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)


def concatenate_clips(clip_files: list, output_video: str, srt_file: str = None):
    """
    将所有分镜切片无缝拼接，并烧录艺术字幕生成最终成片
    """
    concat_list_file = Path(output_video).parent / "concat_list.txt"
    with open(concat_list_file, "w", encoding="utf-8") as f:
        for c in clip_files:
            norm_path = Path(c).resolve().as_posix()
            f.write(f"file '{norm_path}'\n")

    temp_merged = Path(output_video).parent / "temp_merged.mp4"

    # 先做流拷贝极速拼接
    cmd_concat = [
        "ffmpeg", "-y",
        "-f", "concat", "-safe", "0",
        "-i", str(concat_list_file),
        "-c", "copy",
        str(temp_merged)
    ]
    subprocess.run(cmd_concat, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

    # 烧录居中醒目双语/加黑描边短视频字幕
    if srt_file and Path(srt_file).exists():
        srt_posix = Path(srt_file).resolve().as_posix().replace(":", "\\:")
        # 设置字体样式：黄色字体加粗、黑边描边、居中偏下方（短视频经典黄金位置）
        sub_style = "Fontname=Microsoft YaHei,Fontsize=22,PrimaryColour=&H0000FFFF,OutlineColour=&H00000000,BorderStyle=1,Outline=2.5,Shadow=1,Alignment=2,MarginV=65"
        vf_sub = f"subtitles='{srt_posix}':force_style='{sub_style}'"

        cmd_sub = [
            "ffmpeg", "-y",
            "-i", str(temp_merged),
            "-vf", vf_sub,
            "-c:v", "libx264", "-crf", "18", "-preset", "fast",
            "-c:a", "copy",
            str(output_video)
        ]
        res = subprocess.run(cmd_sub, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if res.returncode == 0:
            if temp_merged.exists(): temp_merged.unlink()
            return output_video

    # 若无需字幕或烧录失败，直接使用 temp_merged
    if temp_merged.exists():
        temp_merged.replace(output_video)
    return output_video
