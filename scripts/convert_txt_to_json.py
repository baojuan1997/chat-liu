#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
微信聊天记录 TXT 转 JSON 转换脚本

功能：将微信导出的TXT格式聊天记录转换为标准JSON格式
支持的时间格式：
    - 2024年1月1日 上午10:00
    - 2024/01/01 10:00
    - 2024-01-01 10:00
    - 2024-01-01 10:00:00

使用方法：
    python convert_txt_to_json.py                    # 交互式
    python convert_txt_to_json.py input.txt          # 指定输入文件
    python convert_txt_to_json.py input.txt -o out.json  # 指定输出文件
"""

import json
import re
import sys
import os
from datetime import datetime
from typing import List, Dict, Optional, Tuple
from pathlib import Path


class WeChatChatParser:
    """微信聊天记录解析器"""

    # 正则表达式匹配规则
    # 匹配格式：2024年1月1日 上午10:00 或 2024/01/01 10:00 等
    TIME_PATTERNS = [
        # 微信标准格式：2024年1月1日 上午10:00 或 2024年1月1日 10:00
        (r'(\d{4})年(\d{1,2})月(\d{1,2})日\s*(上午|下午|晚上)?\s*(\d{1,2}):(\d{2})',
         'datetime_with_era'),
        # 常见格式：2024/01/01 10:00
        (r'(\d{4})/(\d{2})/(\d{2})\s+(\d{1,2}):(\d{2})(?::(\d{2}))?',
         'datetime_slash'),
        # 常见格式：2024-01-01 10:00
        (r'(\d{4})-(\d{2})-(\d{2})\s+(\d{1,2}):(\d{2})(?::(\d{2}))?',
         'datetime_dash'),
    ]

    # 匹配消息行：名字 + 时间 + 消息内容
    MESSAGE_PATTERN = r'^(.+?)\s+(\d{4}[年/]\d{1,2}[月/]\d{1,2}[日]?\s*[上中下午晚]?\s*\d{1,2}:\d{2}(?::\d{2})?)\s*$'

    def __init__(self):
        self.messages: List[Dict] = []
        self.current_speaker: Optional[str] = None
        self.current_time: Optional[str] = None
        self.current_content: List[str] = []
        self.line_count = 0
        self.error_count = 0

    def detect_encoding(self, file_path: str) -> str:
        """检测文件编码，优先尝试UTF-8，然后是GBK"""
        encodings = ['utf-8', 'gbk', 'gb2312', 'utf-16', 'latin-1']

        for encoding in encodings:
            try:
                with open(file_path, 'r', encoding=encoding) as f:
                    f.read(10000)  # 读取前10KB测试
                return encoding
            except (UnicodeDecodeError, UnicodeError):
                continue

        return 'utf-8'  # 默认使用UTF-8

    def parse_time(self, time_str: str) -> str:
        """解析时间字符串，转换为标准格式"""
        time_str = time_str.strip()

        # 尝试各种时间格式
        for pattern, pattern_type in self.TIME_PATTERNS:
            match = re.match(pattern, time_str)
            if match:
                try:
                    if pattern_type == 'datetime_with_era':
                        year, month, day, era, hour, minute = match.groups()
                        hour = int(hour)
                        if era == '下午' or era == '晚上':
                            if hour < 12:
                                hour += 12
                        elif era == '上午' and hour == 12:
                            hour = 0
                        return f"{year}-{int(month):02d}-{int(day):02d} {hour:02d}:{minute}"

                    elif pattern_type in ('datetime_slash', 'datetime_dash'):
                        groups = match.groups()
                        if pattern_type == 'datetime_slash':
                            year, month, day, hour, minute = groups[:5]
                        else:
                            year, month, day, hour, minute = groups[:5]
                        second = groups[5] if len(groups) > 5 and groups[5] else '00'
                        return f"{year}-{int(month):02d}-{int(day):02d} {int(hour):02d}:{minute}"

                except (ValueError, TypeError):
                    continue

        # 如果无法解析，返回原始字符串
        return time_str

    def is_time_header(self, line: str) -> Tuple[bool, Optional[str], Optional[str]]:
        """检查是否是时间头行（包含名字和时间的行）"""
        line = line.strip()
        if not line:
            return False, None, None

        # 尝试匹配 "名字 时间" 格式
        # 例如：张三 2024年1月1日 上午10:00
        patterns = [
            r'^(.+?)\s+(\d{4}年\d{1,2}月\d{1,2}日\s*[上中下午晚]?\s*\d{1,2}:\d{2}(?::\d{2})?)',
            r'^(.+?)\s+(\d{4}/\d{2}/\d{2}\s+\d{1,2}:\d{2}(?::\d{2})?)',
            r'^(.+?)\s+(\d{4}-\d{2}-\d{2}\s+\d{1,2}:\d{2}(?::\d{2})?)',
        ]

        for pattern in patterns:
            match = re.match(pattern, line)
            if match:
                speaker = match.group(1).strip()
                time_str = match.group(2).strip()

                # 过滤掉非人名的行
                if self._is_valid_speaker(speaker):
                    return True, speaker, time_str

        return False, None, None

    def _is_valid_speaker(self, speaker: str) -> bool:
        """检查是否是有效的发言者名称"""
        if not speaker:
            return False

        # 过滤掉系统消息关键词
        invalid_keywords = [
            '微信', '系统', '消息', '通知', '转账', '收款',
            '红包', '语音', '视频', '图片', '表情包',
            '撤回', '取消', '发送', '接收', 'filehelper'
        ]

        for keyword in invalid_keywords:
            if keyword in speaker:
                return False

        # 名字不能太长
        if len(speaker) > 20:
            return False

        return True

    def _is_system_message(self, line: str) -> bool:
        """检查是否是系统消息"""
        system_patterns = [
            r'^【.+】',  # 【系统提示】
            r'^<.+>',    # <表情包>
            r'^\[.*\]$',  # [图片] [语音]
            r'^.+的\s*(手机|语音|表情包|图片)',  # 小明的手机
            r'^(拍了拍|被拍了拍)',
        ]
        for pattern in system_patterns:
            if re.search(pattern, line):
                return True
        return False

    def save_current_message(self):
        """保存当前累积的消息"""
        if self.current_speaker and self.current_content:
            content = '\n'.join(self.current_content).strip()
            if content and not self._is_system_message(content):
                self.messages.append({
                    'speaker': self.current_speaker,
                    'content': content,
                    'timestamp': self.current_time
                })
        self.current_speaker = None
        self.current_time = None
        self.current_content = []

    def parse_line(self, line: str):
        """解析单行内容"""
        self.line_count += 1
        line = line.rstrip('\r\n')

        # 空行处理
        if not line.strip():
            return

        # 检查是否是时间头行（消息开始）
        is_header, speaker, time_str = self.is_time_header(line)

        if is_header:
            # 保存之前的消息
            self.save_current_message()

            # 开始新消息
            self.current_speaker = speaker
            self.current_time = self.parse_time(time_str)
            return

        # 如果没有当前消息头，尝试作为内容行处理
        if self.current_speaker is None:
            # 可能是文件开头或解析失败的行
            # 尝试提取第一行中的名字
            first_match = re.match(r'^(.+?)\s+\d', line)
            if first_match:
                potential_speaker = first_match.group(1).strip()
                if self._is_valid_speaker(potential_speaker):
                    self.current_speaker = potential_speaker
                    self.current_time = datetime.now().strftime('%Y-%m-%d %H:%M')
                    self.current_content.append(line[len(first_match.group(0)):].strip())
            return

        # 作为消息内容处理
        if not self._is_system_message(line):
            self.current_content.append(line)
        elif '拍了拍' in line or '显示' in line:
            # 某些特殊消息也加入
            self.current_content.append(line)

    def parse_file(self, file_path: str) -> List[Dict]:
        """解析聊天记录文件"""
        encoding = self.detect_encoding(file_path)

        try:
            with open(file_path, 'r', encoding=encoding) as f:
                for line in f:
                    self.parse_line(line)
        except FileNotFoundError:
            raise FileNotFoundError(f"文件不存在: {file_path}")
        except Exception as e:
            raise Exception(f"读取文件出错: {str(e)}")

        # 保存最后一条消息
        self.save_current_message()

        return self.messages

    def get_statistics(self) -> Dict:
        """获取解析统计信息"""
        speakers = {}
        for msg in self.messages:
            speaker = msg['speaker']
            speakers[speaker] = speakers.get(speaker, 0) + 1

        return {
            'total_messages': len(self.messages),
            'total_lines': self.line_count,
            'error_lines': self.error_count,
            'speakers': speakers,
            'estimated_accuracy': round((self.line_count - self.error_count) / max(self.line_count, 1) * 100, 2)
        }


def convert_txt_to_json(input_path: str, output_path: str = None) -> str:
    """
    将TXT聊天记录转换为JSON格式

    Args:
        input_path: 输入TXT文件路径
        output_path: 输出JSON文件路径（可选）

    Returns:
        输出文件路径
    """
    # 检查输入文件
    if not os.path.exists(input_path):
        raise FileNotFoundError(f"输入文件不存在: {input_path}")

    # 默认输出路径
    if output_path is None:
        input_file = Path(input_path)
        output_path = str(input_file.parent / f"{input_file.stem}.json")

    print(f"📂 输入文件: {input_path}")
    print(f"📝 输出文件: {output_path}")

    # 检测编码
    parser = WeChatChatParser()
    encoding = parser.detect_encoding(input_path)
    print(f"🔍 检测编码: {encoding}")

    # 解析文件
    print("⏳ 正在解析聊天记录...")
    messages = parser.parse_file(input_path)

    # 获取统计信息
    stats = parser.get_statistics()
    print(f"\n📊 解析完成！")
    print(f"   - 总消息数: {stats['total_messages']}")
    print(f"   - 处理行数: {stats['total_lines']}")
    print(f"   - 发现发言人: {len(stats['speakers'])}")

    print("\n   发言人统计:")
    for speaker, count in sorted(stats['speakers'].items(), key=lambda x: x[1], reverse=True):
        print(f"     - {speaker}: {count} 条消息")

    # 写入JSON文件
    output_data = {
        'metadata': {
            'source_file': input_path,
            'encoding': encoding,
            'converted_at': datetime.now().isoformat(),
            'statistics': stats
        },
        'messages': messages
    }

    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(output_data, f, ensure_ascii=False, indent=2)

    print(f"\n✅ 转换完成！JSON文件已保存到: {output_path}")
    return output_path


def interactive_mode():
    """交互式模式"""
    print("=" * 50)
    print("  微信聊天记录 TXT 转 JSON 工具")
    print("=" * 50)
    print()

    # 获取输入文件
    while True:
        input_path = input("请输入TXT文件路径（拖拽文件也可以）: ").strip().strip('"')
        if not input_path:
            print("❌ 请输入有效的文件路径")
            continue
        if os.path.exists(input_path):
            break
        print(f"❌ 文件不存在: {input_path}")
        retry = input("是否重新输入？(y/n): ").strip().lower()
        if retry != 'y':
            return

    # 获取输出文件
    output_path = input("请输入输出JSON文件路径（直接回车使用默认）: ").strip().strip('"')
    if not output_path:
        output_path = None

    print()

    try:
        convert_txt_to_json(input_path, output_path)
    except Exception as e:
        print(f"❌ 转换失败: {str(e)}")

    input("\n按回车键退出...")


def main():
    """主函数"""
    if len(sys.argv) > 1:
        # 命令行模式
        input_path = sys.argv[1]
        output_path = sys.argv[2] if len(sys.argv) > 2 else None

        # 处理 -o 参数
        if '-o' in sys.argv:
            idx = sys.argv.index('-o')
            if idx + 1 < len(sys.argv):
                output_path = sys.argv[idx + 1]

        try:
            convert_txt_to_json(input_path, output_path)
        except Exception as e:
            print(f"❌ 错误: {str(e)}")
            sys.exit(1)
    else:
        # 交互式模式
        interactive_mode()


if __name__ == '__main__':
    main()
