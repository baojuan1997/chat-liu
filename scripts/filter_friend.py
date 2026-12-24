#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
微信聊天记录好友筛选脚本

功能：根据好友名字筛选聊天记录，提取指定好友的所有发言

使用方法：
    python filter_friend.py                              # 交互式
    python filter_friend.py input.json                   # 交互式选择好友
    python filter_friend.py input.json -n 张三           # 指定好友名字
    python filter_friend.py input.json -n 张三 -o out.json  # 指定输出文件
"""

import json
import sys
import os
from typing import List, Dict, Optional
from pathlib import Path


class FriendFilter:
    """好友消息筛选器"""

    def __init__(self, json_path: str):
        """初始化筛选器"""
        self.json_path = json_path
        self.data: Dict = {}
        self.messages: List[Dict] = []

    def load_json(self) -> bool:
        """加载JSON文件"""
        try:
            with open(self.json_path, 'r', encoding='utf-8') as f:
                self.data = json.load(f)
            self.messages = self.data.get('messages', [])
            return True
        except FileNotFoundError:
            print(f"❌ 文件不存在: {self.json_path}")
            return False
        except json.JSONDecodeError as e:
            print(f"❌ JSON格式错误: {str(e)}")
            return False
        except Exception as e:
            print(f"❌ 读取文件出错: {str(e)}")
            return False

    def get_all_speakers(self) -> List[str]:
        """获取所有发言人列表"""
        speakers = set()
        for msg in self.messages:
            if 'speaker' in msg:
                speakers.add(msg['speaker'])
        return sorted(list(speakers))

    def get_message_count(self, speaker: str) -> int:
        """获取指定发言人的消息数量"""
        return sum(1 for msg in self.messages if msg.get('speaker') == speaker)

    def filter_by_friend(self, friend_name: str) -> List[Dict]:
        """
        筛选指定好友的消息

        Args:
            friend_name: 好友名称（支持模糊匹配）

        Returns:
            筛选后的消息列表
        """
        friend_name_lower = friend_name.lower().strip()

        # 精确匹配优先
        exact_match = [msg for msg in self.messages if msg.get('speaker') == friend_name.strip()]

        if exact_match:
            return exact_match

        # 模糊匹配
        fuzzy_match = []
        for msg in self.messages:
            speaker = msg.get('speaker', '')
            if friend_name_lower in speaker.lower():
                fuzzy_match.append(msg)

        return fuzzy_match

    def display_speakers(self):
        """显示所有发言人及其消息数量"""
        speakers = self.get_all_speakers()

        print("\n📋 发现以下发言人:")
        print("-" * 40)

        for i, speaker in enumerate(speakers, 1):
            count = self.get_message_count(speaker)
            print(f"  {i:2}. {speaker} ({count} 条消息)")

        print("-" * 40)
        print(f"  共 {len(speakers)} 位发言人")

    def save_to_json(self, messages: List[Dict], output_path: str):
        """保存筛选结果到JSON文件"""
        output_data = {
            'metadata': {
                'source_file': self.json_path,
                'friend_name': messages[0]['speaker'] if messages else 'Unknown',
                'total_messages': len(messages),
                'filtered_at': self.data.get('metadata', {}).get('converted_at', '')
            },
            'messages': messages
        }

        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(output_data, f, ensure_ascii=False, indent=2)

    def interactive_select(self) -> Optional[str]:
        """交互式选择好友"""
        speakers = self.get_all_speakers()

        if not speakers:
            print("❌ 未找到任何发言人")
            return None

        self.display_speakers()
        print()

        while True:
            choice = input("请选择好友编号（或直接输入好友名字）: ").strip()

            if not choice:
                print("❌ 请输入有效选择")
                continue

            # 尝试作为编号处理
            if choice.isdigit():
                idx = int(choice) - 1
                if 0 <= idx < len(speakers):
                    return speakers[idx]
                else:
                    print(f"❌ 编号超出范围，有效范围: 1-{len(speakers)}")
                    continue

            # 尝试作为名字处理
            for speaker in speakers:
                if choice.lower() in speaker.lower():
                    return speaker

            print(f"❌ 未找到匹配的好友: {choice}")
            print("请从列表中选择或输入更完整的名字")


def filter_and_save(input_path: str, friend_name: str = None, output_path: str = None) -> str:
    """
    筛选好友消息并保存

    Args:
        input_path: 输入JSON文件路径
        friend_name: 好友名字（可选）
        output_path: 输出文件路径（可选）

    Returns:
        输出文件路径
    """
    if not os.path.exists(input_path):
        raise FileNotFoundError(f"输入文件不存在: {input_path}")

    # 初始化筛选器
    filter_tool = FriendFilter(input_path)

    # 加载数据
    if not filter_tool.load_json():
        raise Exception("加载JSON文件失败")

    # 如果未指定好友名，交互式选择
    if friend_name is None:
        print(f"📂 已加载文件: {input_path}")
        print(f"📊 共 {len(filter_tool.messages)} 条消息")
        friend_name = filter_tool.interactive_select()

        if friend_name is None:
            raise Exception("未选择好友")

    # 筛选消息
    print(f"\n⏳ 正在筛选好友 '{friend_name}' 的消息...")
    filtered_messages = filter_tool.filter_by_friend(friend_name)

    if not filtered_messages:
        raise Exception(f"未找到好友 '{friend_name}' 的消息")

    # 显示筛选结果
    print(f"\n✅ 找到 {len(filtered_messages)} 条消息")
    print("\n消息预览（前5条）:")
    for i, msg in enumerate(filtered_messages[:5], 1):
        content = msg.get('content', '')[:50]
        if len(msg.get('content', '')) > 50:
            content += '...'
        print(f"  {i}. [{msg.get('timestamp', 'N/A')}] {content}")

    if len(filtered_messages) > 5:
        print(f"  ... 还有 {len(filtered_messages) - 5} 条")

    # 确定输出路径
    if output_path is None:
        # 使用默认命名：{原文件名}_{好友名}.json
        input_file = Path(input_path)
        safe_name = friend_name.replace('/', '_').replace('\\', '_').replace('<', '_').replace('>', '_')
        output_path = str(input_file.parent / f"{input_file.stem}_{safe_name}.json")

    # 保存结果
    filter_tool.save_to_json(filtered_messages, output_path)
    print(f"\n💾 已保存到: {output_path}")

    return output_path


def interactive_mode():
    """交互式模式"""
    print("=" * 50)
    print("  微信聊天记录 - 好友筛选工具")
    print("=" * 50)
    print()

    # 获取输入文件
    while True:
        input_path = input("请输入JSON文件路径: ").strip().strip('"')
        if not input_path:
            print("❌ 请输入有效的文件路径")
            continue
        if os.path.exists(input_path):
            break
        print(f"❌ 文件不存在: {input_path}")
        retry = input("是否重新输入？(y/n): ").strip().lower()
        if retry != 'y':
            return

    try:
        filter_and_save(input_path)
    except Exception as e:
        print(f"❌ 操作失败: {str(e)}")

    input("\n按回车键退出...")


def main():
    """主函数"""
    if len(sys.argv) > 1:
        # 命令行模式
        input_path = sys.argv[1]
        friend_name = None
        output_path = None

        # 解析参数
        i = 2
        while i < len(sys.argv):
            if sys.argv[i] in ('-n', '--name'):
                friend_name = sys.argv[i + 1] if i + 1 < len(sys.argv) else None
                i += 2
            elif sys.argv[i] in ('-o', '--output'):
                output_path = sys.argv[i + 1] if i + 1 < len(sys.argv) else None
                i += 2
            else:
                output_path = sys.argv[i]
                i += 1

        try:
            filter_and_save(input_path, friend_name, output_path)
        except Exception as e:
            print(f"❌ 错误: {str(e)}")
            sys.exit(1)
    else:
        # 交互式模式
        interactive_mode()


if __name__ == '__main__':
    main()
