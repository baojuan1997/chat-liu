#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
简单聊天记录转换器 - 处理 "名字: 消息内容" 格式
"""

import json
import re
from datetime import datetime
from pathlib import Path

def convert_simple_format(input_path, output_path=None):
    """转换简单格式的聊天记录"""

    if output_path is None:
        input_file = Path(input_path)
        output_path = input_file.parent / f"{input_file.stem}_converted.json"

    messages = []
    speakers = {}

    with open(input_path, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line:
                continue

            # 匹配 "名字: 消息" 格式
            match = re.match(r'^(.+?):\s*(.*)$', line)
            if match:
                speaker = match.group(1).strip()
                content = match.group(2).strip()

                # 跳过空消息
                if not content:
                    continue

                # 跳过系统消息
                if any(x in content for x in ['[图片]', '[语音]', '[动画表情]', '[视频]', '[文件]', '[位置]', '[链接]']):
                    continue

                messages.append({
                    'speaker': speaker,
                    'content': content,
                    'timestamp': ''
                })

                speakers[speaker] = speakers.get(speaker, 0) + 1

    # 只保留"风与路人"的消息
    filtered = [m for m in messages if m['speaker'] == '风与路人']

    output_data = {
        'metadata': {
            'source_file': str(input_path),
            'converted_at': datetime.now().isoformat(),
            'statistics': {
                'total_messages': len(messages),
                'target_messages': len(filtered),
                'speakers': speakers
            }
        },
        'messages': messages
    }

    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(output_data, f, ensure_ascii=False, indent=2)

    print(f"Converted! Total: {len(messages)}, Target (fengyuluren): {len(filtered)}")
    print(f"Output: {output_path}")

    return str(output_path)

if __name__ == '__main__':
    import sys

    input_file = r"d:\Desktop\chat.txt"
    output_file = r"d:\skill-liu\data\fengyuluren.json"

    convert_simple_format(input_file, output_file)
