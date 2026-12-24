# -*- coding: utf-8 -*-
"""
数据清洗模块 (cleaner.py)

功能：对聊天记录进行清洗和预处理
- 去除无关内容（系统消息、表情包等）
- 标准化文本格式
- 过滤短消息
- 处理特殊符号
"""

import re
from typing import List, Dict
from collections import Counter


class ChatCleaner:
    """聊天记录清洗器"""

    def __init__(self):
        # 需要过滤的系统消息关键词
        self.system_keywords = [
            '拍了拍', '撤回了一条消息', '已收到',
            '已发送', '对方已开通', '对方已读',
            '语音通话', '视频通话', '转账', '红包',
            '微信团队', '微信支付', '微信运动'
        ]

        # 需要过滤的消息前缀模式
        self.filter_patterns = [
            r'^\[图片\]$',
            r'^\[表情包\]$',
            r'^\[语音\]\[.*秒\]$',
            r'^\[视频\]$',
            r'^\[文件\]\[.*\]$',
            r'^.+的.*$',  # "小明的手机" 等
            r'^<.*>$',
            r'^\[.*\]$',
        ]

        # 最小有效消息长度
        self.min_message_length = 2

    def is_valid_message(self, message: Dict) -> bool:
        """
        判断消息是否为有效消息

        Args:
            message: 消息字典

        Returns:
            是否有效
        """
        content = message.get('content', '').strip()

        # 检查是否为空
        if not content:
            return False

        # 检查长度
        if len(content) < self.min_message_length:
            return False

        # 检查是否是系统消息
        for keyword in self.system_keywords:
            if keyword in content:
                return False

        # 检查是否匹配过滤模式
        for pattern in self.filter_patterns:
            if re.match(pattern, content):
                return False

        # 检查是否主要是标点符号
        punctuation_only = re.match(r'^[\s，。！？、：；""''（）【】《》～…—\.\,\!\?\:\;\"\'\(\)\[\]\-\~]+$', content)
        if punctuation_only:
            return False

        return True

    def clean_text(self, text: str) -> str:
        """
        清洗文本内容

        Args:
            text: 原始文本

        Returns:
            清洗后的文本
        """
        if not text:
            return ""

        # 移除多余空白
        text = re.sub(r'\s+', ' ', text)

        # 移除特殊控制字符
        text = re.sub(r'[\x00-\x1f\x7f-\x9f]', '', text)

        # 规范化标点符号
        text = text.replace('"', '"').replace('"', '"')
        text = text.replace(''', "'").replace(''', "'")

        return text.strip()

    def remove_urls(self, text: str) -> str:
        """移除URL链接"""
        pattern = r'https?://[^\s<>"{}|\\^`\[\]]+'
        return re.sub(pattern, '[链接]', text)

    def remove_mentions(self, text: str) -> str:
        """移除@提及"""
        pattern = r'@[\w]+'
        return re.sub(pattern, '', text)

    def remove_emojis(self, text: str) -> str:
        """移除表情符号（基础版）"""
        # 常见的emoji范围
        emoji_pattern = re.compile(
            "["
            "\U0001F600-\U0001F64F"  # emoticons
            "\U0001F300-\U0001F5FF"  # symbols & pictographs
            "\U0001F680-\U0001F6FF"  # transport & map symbols
            "\U0001F1E0-\U0001F1FF"  # flags
            "\U00002702-\U000027B0"
            "\U000024C2-\U0001F251"
            "]+",
            flags=re.UNICODE
        )
        return emoji_pattern.sub(r'', text)

    def clean_message(self, message: Dict, remove_media: bool = True) -> Dict:
        """
        清洗单条消息

        Args:
            message: 原始消息
            remove_media: 是否移除媒体类消息

        Returns:
            清洗后的消息
        """
        content = message.get('content', '')

        if remove_media:
            content = self.remove_urls(content)
            content = self.remove_mentions(content)

        content = self.clean_text(content)

        return {
            'speaker': message.get('speaker', ''),
            'content': content,
            'timestamp': message.get('timestamp', '')
        }

    def clean_messages(self, messages: List[Dict], remove_media: bool = True) -> List[Dict]:
        """
        批量清洗消息

        Args:
            messages: 原始消息列表
            remove_media: 是否移除媒体类消息

        Returns:
            清洗后的消息列表
        """
        cleaned = []

        for msg in messages:
            # 先判断是否有效
            if not self.is_valid_message(msg):
                continue

            # 清洗消息
            cleaned_msg = self.clean_message(msg, remove_media)

            # 再次检查清洗后的内容
            if cleaned_msg['content']:
                cleaned.append(cleaned_msg)

        return cleaned

    def remove_duplicates(self, messages: List[Dict]) -> List[Dict]:
        """
        移除重复消息

        Args:
            messages: 消息列表

        Returns:
            去重后的消息列表
        """
        seen = set()
        unique = []

        for msg in messages:
            key = (msg.get('speaker', ''), msg.get('content', ''))
            if key not in seen:
                seen.add(key)
                unique.append(msg)

        return unique

    def filter_by_length(self, messages: List[Dict], min_length: int = 5, max_length: int = 500) -> List[Dict]:
        """
        按长度过滤消息

        Args:
            messages: 消息列表
            min_length: 最小长度
            max_length: 最大长度

        Returns:
            过滤后的消息列表
        """
        filtered = []
        for msg in messages:
            content = msg.get('content', '')
            if min_length <= len(content) <= max_length:
                filtered.append(msg)
        return filtered

    def split_conversations(self, messages: List[Dict], max_gap_minutes: int = 30) -> List[List[Dict]]:
        """
        按时间间隔分割会话

        Args:
            messages: 消息列表（需按时间排序）
            max_gap_minutes: 最大时间间隔（分钟）

        Returns:
            会话列表
        """
        from datetime import datetime, timedelta

        if not messages:
            return []

        conversations = []
        current_conv = [messages[0]]

        for i in range(1, len(messages)):
            try:
                prev_time = datetime.strptime(messages[i-1].get('timestamp', ''), '%Y-%m-%d %H:%M')
                curr_time = datetime.strptime(messages[i].get('timestamp', ''), '%Y-%m-%d %H:%M')
                gap = (curr_time - prev_time).total_seconds() / 60

                if gap <= max_gap_minutes:
                    current_conv.append(messages[i])
                else:
                    if current_conv:
                        conversations.append(current_conv)
                    current_conv = [messages[i]]
            except (ValueError, TypeError):
                current_conv.append(messages[i])

        if current_conv:
            conversations.append(current_conv)

        return conversations

    def get_statistics(self, messages: List[Dict]) -> Dict:
        """
        获取消息统计信息

        Args:
            messages: 消息列表

        Returns:
            统计信息字典
        """
        if not messages:
            return {
                'total': 0,
                'speakers': {},
                'avg_length': 0,
                'max_length': 0,
                'min_length': 0
            }

        lengths = [len(msg.get('content', '')) for msg in messages]
        speakers = Counter([msg.get('speaker', '') for msg in messages])

        return {
            'total': len(messages),
            'speakers': dict(speakers),
            'avg_length': sum(lengths) / len(lengths) if lengths else 0,
            'max_length': max(lengths) if lengths else 0,
            'min_length': min(lengths) if lengths else 0
        }
