# -*- coding: utf-8 -*-
"""
聊天记录加载模块 (loader.py)

功能：加载和读取JSON格式的微信聊天记录
"""

import json
import os
from typing import List, Dict, Optional
from pathlib import Path


class ChatLoader:
    """聊天记录加载器"""

    def __init__(self, data_dir: str = "data"):
        """
        初始化加载器

        Args:
            data_dir: 数据目录路径
        """
        self.data_dir = Path(data_dir)
        self.current_data: Dict = {}
        self.messages: List[Dict] = []

    def load_json(self, file_path: str) -> bool:
        """
        从JSON文件加载聊天记录

        Args:
            file_path: JSON文件路径

        Returns:
            加载是否成功
        """
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                self.current_data = json.load(f)
            self.messages = self.current_data.get('messages', [])
            return True
        except FileNotFoundError:
            print(f"错误: 文件不存在 - {file_path}")
            return False
        except json.JSONDecodeError as e:
            print(f"错误: JSON格式无效 - {str(e)}")
            return False
        except Exception as e:
            print(f"错误: 加载文件失败 - {str(e)}")
            return False

    def load_default(self) -> bool:
        """
        加载默认数据文件 data/chat.json

        Returns:
            加载是否成功
        """
        default_path = self.data_dir / "chat.json"
        return self.load_json(str(default_path))

    def list_available_files(self) -> List[str]:
        """
        列出data目录下所有可用的JSON文件

        Returns:
            JSON文件路径列表
        """
        if not self.data_dir.exists():
            return []
        return [str(f) for f in self.data_dir.glob("*.json")]

    def get_messages(self) -> List[Dict]:
        """获取所有消息"""
        return self.messages

    def get_speakers(self) -> List[str]:
        """获取所有发言人列表"""
        speakers = set()
        for msg in self.messages:
            if 'speaker' in msg:
                speakers.add(msg['speaker'])
        return sorted(list(speakers))

    def get_message_count(self) -> int:
        """获取消息总数"""
        return len(self.messages)

    def get_metadata(self) -> Dict:
        """获取元数据"""
        return self.current_data.get('metadata', {})

    def filter_by_speaker(self, speaker: str) -> List[Dict]:
        """
        按发言人筛选消息

        Args:
            speaker: 发言人名称

        Returns:
            筛选后的消息列表
        """
        return [msg for msg in self.messages if msg.get('speaker') == speaker]

    def filter_by_date_range(self, start_date: str, end_date: str) -> List[Dict]:
        """
        按日期范围筛选消息

        Args:
            start_date: 开始日期 (YYYY-MM-DD)
            end_date: 结束日期 (YYYY-MM-DD)

        Returns:
            筛选后的消息列表
        """
        filtered = []
        for msg in self.messages:
            timestamp = msg.get('timestamp', '')
            if start_date <= timestamp[:10] <= end_date:
                filtered.append(msg)
        return filtered

    def display_info(self):
        """显示当前加载数据的基本信息"""
        print("=" * 50)
        print("  聊天记录信息")
        print("=" * 50)

        metadata = self.get_metadata()
        if metadata:
            print(f"源文件: {metadata.get('source_file', 'N/A')}")
            print(f"转换时间: {metadata.get('converted_at', 'N/A')}")
            print()

        print(f"消息总数: {self.get_message_count()}")
        print(f"发言人数量: {len(self.get_speakers())}")

        speakers = self.get_speakers()
        if speakers:
            print("\n发言人列表:")
            for speaker in speakers:
                count = len(self.filter_by_speaker(speaker))
                print(f"  - {speaker}: {count} 条消息")
