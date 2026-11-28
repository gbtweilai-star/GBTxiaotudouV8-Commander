#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
novel_script_parser.py - 小说剧本智能结构化与分镜拆解引擎（v2.0）
基于短剧留存黄金五法则，将长文本/小说段落切分为标准竖屏短视频分镜序列。
升级：人物角色识别、跨镜头一致性锁定、声线固定映射、视觉描述固定。
"""

import re
import json
from typing import List, Dict, Any

# 角色声线固定映射表（确保同一角色跨镜头声音一致）
CHARACTER_VOICE_MAP = {
    # 九道神龙诀角色
    "张小风": "zh-CN-YunjianNeural",   # 男主：青年热血、修仙少年
    "云闲": "zh-CN-YunxiNeural",       # 云闲道士：沉稳有礼
    "云闲子": "zh-CN-YunxiNeural",
    "师父": "zh-CN-YunyangNeural",     # 师父：老成深沉
    "龙钟派": "zh-CN-YunyangNeural",
    # 通用角色映射
    "主角": "zh-CN-YunjianNeural",
    "男主": "zh-CN-YunjianNeural",
    "女主": "zh-CN-XiaoxiaoNeural",
    "女性角色": "zh-CN-XiaoxiaoNeural",
    "反派": "zh-CN-YunyangNeural",
    "旁白": "zh-CN-YunxiNeural",
    "叙述者": "zh-CN-YunxiNeural",
}

# 角色视觉描述固定表（确保同一角色跨镜头形象一致）
CHARACTER_VISUAL_MAP = {
    "张小风": "年轻修仙少年，十六岁，青云城张氏公子，眉清目秀，身着素白长衫，腰间挂玉佩，眼神明亮有神",
    "云闲": "青年道士，龙钟派云字辈弟子，身着青色道袍，手持拂尘，仙风道骨",
    "云闲子": "青年道士，龙钟派云字辈弟子，身着青色道袍，手持拂尘，仙风道骨",
    "师父": "老态龙钟的老道士，发须皆白，身着灰色道袍，深邃眼神，返璞归真",
    "龙钟派": "龙钟派山门，海拔九千米，仙气缭绕，石龙盘踞，气派庄严",
}

DEFAULT_VOICES = {
    "narrator": "zh-CN-YunxiNeural",
    "male_lead": "zh-CN-YunjianNeural",
    "female_lead": "zh-CN-XiaoxiaoNeural",
    "antagonist": "zh-CN-YunyangNeural"
}

# 修仙题材视觉场景库
XIANXIA_SCENES = {
    "mountain": "Cinematic 9:16 vertical shot, misty mountain peak, ancient Chinese temple, ethereal clouds, golden sunlight breaking through, 8k resolution, photorealistic, Unreal Engine 5 render",
    "temple": "Cinematic 9:16 vertical shot, grand ancient Chinese temple hall, ornate decorations, incense smoke, dramatic lighting, shallow depth of field, cinematic drama",
    "doorway": "Cinematic 9:16 vertical shot, young man standing before mountain gate, stone dragons flanking, misty atmosphere, epic scale, cinematic masterpiece",
    "conversation": "Cinematic 9:16 vertical shot, two characters in ancient Chinese setting, dramatic dialogue scene, moody lighting, shallow depth of field, high contrast",
    "action": "Cinematic 9:16 vertical shot, dynamic action scene, ancient Chinese martial arts, motion blur, dramatic lighting, epic cinematic",
    "landscape": "Cinematic 9:16 vertical shot, vast mountain landscape, clouds and peaks, ethereal atmosphere, golden hour lighting, 8k resolution, photorealistic",
}


def extract_characters(text: str) -> List[str]:
    """从文本中提取人物名称 - 使用已知角色名匹配"""
    # 九道神龙诀已知角色
    known_list = ["张小风", "云闲", "云闲子", "师父", "龙钟"]
    found = []
    for name in known_list:
        if name in text:
            found.append(name)
    # 通用：匹配引号前的2-3字人名
    pattern = r'([\u4e00-\u9fa5]{2,3})(?:道|说|喝|笑|跪|拜|作揖|道：|说道)'
    names = re.findall(pattern, text)
    exclude = {'龙钟', '青云', '修真', '今日', '未来', '天下', '金银', '佳女', '父辈', '祖辈', '众人', '年轻', '一位', '一个', '什么', '怎么', '因为', '所以', '但是', '如果', '虽然', '然而', '因此', '于是', '然后', '而且', '或者', '以及', '张小', '小风', '云闲'}
    for name in names:
        if name not in exclude and len(name) >= 2 and name not in found:
            found.append(name)
    return found if found else ["张小风", "云闲", "师父"]


def identify_character(chunk, known_chars):
    sorted_chars = sorted(known_chars, key=len, reverse=True)
    for char in sorted_chars:
        if char in chunk and char in CHARACTER_VOICE_MAP:
            return char
    m = re.search(chr(0x201c) + r'([^' + chr(0x201d) + r']+)' + chr(0x201d), chunk)
    if m:
        speech_start = chunk.index(m.group(0))
        before = chunk[:speech_start]
        for char in sorted_chars:
            if char in before and char in CHARACTER_VOICE_MAP:
                return char
    return chr(0x65c1) + chr(0x767d)


def parse_novel_to_scenes(text: str) -> Dict[str, Any]:
    """
    将小说文本自动拆解为竖屏短视频分镜脚本。
    升级：人物角色识别、跨镜头一致性锁定、声线固定映射。
    """
    lines = [l.strip() for l in text.strip().split("\n") if l.strip()]
    scenes = []
    current_time = 0.0

    # 提取所有人物
    known_chars = extract_characters(text)
    print(f"[*] 识别到人物: {known_chars}")

    # 智能切分：按对话和叙述交替聚合
    chunks = []
    current_chunk = []
    for line in lines:
        current_chunk.append(line)
        if len("".join(current_chunk)) >= 50 or ("“" in line and "”" in line):
            chunks.append("\n".join(current_chunk))
            current_chunk = []
    if current_chunk:
        chunks.append("\n".join(current_chunk))

    shot_types = ["特写 CLOSE-UP", "中景 MEDIUM SHOT", "全景 WIDE SHOT", "特写 REACTION SHOT", "俯拍 HIGH ANGLE", "特写 LOW ANGLE"]
    camera_moves = ["Slow Zoom In", "Camera Push Forward", "Pan Left to Right", "Rapid Whip Pan", "Slow Crane Down", "Dramatic Zoom Out"]

    for idx, chunk in enumerate(chunks, 1):
        dialogue = ""
        character = identify_character(chunk, known_chars)
        
        # 提取对话
        match = re.search(r'“([^”]+)”', chunk)
        if match:
            dialogue = match.group(1)
            narration = re.sub(r'“[^”]+”', '', chunk).strip()
            full_audio_text = f"{narration} {dialogue}" if narration else dialogue
        else:
            full_audio_text = chunk
            dialogue = chunk

        # 声线映射：优先使用角色固定声线
        voice = CHARACTER_VOICE_MAP.get(character, DEFAULT_VOICES["narrator"])

        # 估算时长
        duration = max(3.0, round(len(full_audio_text) / 4.2, 1))

        # 视觉描述：优先使用角色固定视觉 + 场景库
        visual_desc = CHARACTER_VISUAL_MAP.get(character, "")
        if not visual_desc:
            visual_desc = f"情节推进：{full_audio_text[:40]}"

        # 场景生图 Prompt
        prompt_en = ""
        if "龙钟" in chunk or "山门" in chunk or "修真" in chunk:
            prompt_en = XIANXIA_SCENES["doorway"]
        elif "大殿" in chunk or "殿" in chunk:
            prompt_en = XIANXIA_SCENES["temple"]
        elif "山" in chunk or "雾" in chunk or "仙" in chunk:
            prompt_en = XIANXIA_SCENES["mountain"]
        elif "笑" in chunk or "喝" in chunk or "道" in chunk:
            prompt_en = XIANXIA_SCENES["conversation"]
        else:
            prompt_en = XIANXIA_SCENES["landscape"]

        scenes.append({
            "scene_id": idx,
            "shot_type": shot_types[(idx - 1) % len(shot_types)],
            "camera_move": camera_moves[(idx - 1) % len(camera_moves)],
            "character": character,
            "voice": voice,
            "audio_text": full_audio_text.strip(),
            "subtitle_text": dialogue.strip() or full_audio_text.strip(),
            "visual_desc": visual_desc,
            "image_prompt": prompt_en,
            "estimated_duration": duration
        })

    total_est = sum(s["estimated_duration"] for s in scenes)
    script_data = {
        "title": "九道神龙诀·短剧分镜脚本",
        "aspect_ratio": "9:16",
        "target_resolution": "1080x1920",
        "total_estimated_duration": round(total_est, 1),
        "hook_3s": "开局雾海仙山，少年张小风踏修真门",
        "emotional_peak": "张小风面见师尊，获准后山学道",
        "cliffhanger": "后山学道之路，修仙传奇正式开启",
        "characters": known_chars,
        "character_voices": {c: CHARACTER_VOICE_MAP.get(c, DEFAULT_VOICES["narrator"]) for c in known_chars},
        "character_visuals": {c: CHARACTER_VISUAL_MAP.get(c, "") for c in known_chars},
        "scenes": scenes
    }
    return script_data


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        with open(sys.argv[1], "r", encoding="utf-8") as f:
            text = f.read()
    else:
        text = ""
    res = parse_novel_to_scenes(text)
    print(json.dumps(res, ensure_ascii=False, indent=2))

SAMPLE_NOVEL_TEXT = ""
