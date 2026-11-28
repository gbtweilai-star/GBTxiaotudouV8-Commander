#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
voice_synthesizer.py - 小说短剧多角色语音配音与精准时间戳字幕生成器
支持 edge-tts 多角色音色分配，生成音频文件与标准 SRT 格式字幕。
"""

import os
import sys
import json
import asyncio
import subprocess
from pathlib import Path

# 确保在 Windows 控制台支持 UTF-8 打印
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

import edge_tts


def format_srt_time(seconds: float) -> str:
    """将秒数转为 SRT 时间格式 00:00:00,000"""
    millis = int(round(seconds * 1000))
    hours = millis // (3600 * 1000)
    millis %= (3600 * 1000)
    mins = millis // (60 * 1000)
    millis %= (60 * 1000)
    secs = millis // 1000
    millis %= 1000
    return f"{hours:02d}:{mins:02d}:{secs:02d},{millis:03d}"


def get_audio_duration(audio_file: str) -> float:
    """使用 ffprobe 精确读取音频时长（秒）"""
    cmd = [
        "ffprobe", "-v", "error", "-show_entries",
        "format=duration", "-of", "default=noprint_wrappers=1:nokey=1",
        audio_file
    ]
    try:
        output = subprocess.check_output(cmd, stderr=subprocess.STDOUT).decode("utf-8").strip()
        return float(output)
    except Exception:
        return 4.0


async def synthesize_single_scene(text: str, voice: str, output_path: str):
    """合成单个镜头的配音"""
    communicate = edge_tts.Communicate(text, voice)
    await communicate.save(output_path)


async def synthesize_all_scenes(scenes: list, output_dir: Path) -> list:
    """为每一个镜头合成音频并生成时间戳"""
    output_dir.mkdir(parents=True, exist_ok=True)
    results = []
    
    current_offset = 0.0
    srt_entries = []

    for idx, scene in enumerate(scenes, 1):
        audio_filename = f"scene_{idx:02d}.mp3"
        audio_path = output_dir / audio_filename
        text = scene.get("audio_text", "").strip()
        voice = scene.get("voice", "zh-CN-YunxiNeural")

        print(f"[*] 正在为镜头 {idx} 合成配音 [{scene.get('character', '旁白')} / {voice}]...")
        await synthesize_single_scene(text, voice, str(audio_path))
        
        # 精确读取实际生成的音频时长
        dur = get_audio_duration(str(audio_path))
        start_time = current_offset
        end_time = current_offset + dur

        scene["audio_file"] = str(audio_path)
        scene["actual_duration"] = dur
        scene["time_start"] = start_time
        scene["time_end"] = end_time

        # 生成该镜头的字幕条目
        sub_text = scene.get("subtitle_text") or text
        srt_entries.append({
            "index": idx,
            "start": format_srt_time(start_time),
            "end": format_srt_time(end_time),
            "text": sub_text
        })

        current_offset = end_time
        results.append(scene)

    # 导出完整的 master_subtitles.srt
    srt_file = output_dir / "master_subtitles.srt"
    with open(srt_file, "w", encoding="utf-8") as f:
        for entry in srt_entries:
            f.write(f"{entry['index']}\n")
            f.write(f"{entry['start']} --> {entry['end']}\n")
            f.write(f"{entry['text']}\n\n")

    print(f"[+] 配音与时间戳生成完成，字幕写入: {srt_file.name} (总时长: {round(current_offset, 2)}秒)")
    return results


def run_synthesis(scenes: list, output_dir: Path):
    return asyncio.run(synthesize_all_scenes(scenes, output_dir))


if __name__ == "__main__":
    from novel_script_parser import parse_novel_to_scenes, SAMPLE_NOVEL_TEXT
    parsed = parse_novel_to_scenes(SAMPLE_NOVEL_TEXT)
    test_dir = Path("skills/novel-video-pipeline/assets/test_run")
    res = run_synthesis(parsed["scenes"], test_dir)
    print("Synthesis finished.")
