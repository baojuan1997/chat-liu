#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
微信聊天记录人格模拟机器人 - 主程序

功能：
1. 加载和清洗聊天记录
2. 分析人物性格特征
3. 基于RAG检索相关上下文
4. 调用大模型API进行对话

使用方法：
    python app.py                                    # 交互式配置
    python app.py --config config.json              # 使用配置文件
    python app.py --json data/chat.json --friend 张三  # 命令行参数
"""

import os
import sys
import json
import argparse
import random
import time
from pathlib import Path
from typing import Optional

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent))

from modules.loader import ChatLoader
from modules.cleaner import ChatCleaner
from modules.persona import PersonaBuilder
from modules.retriever import create_retriever
from modules.chat import create_api, PersonaChat


class WeChatPersonaBot:
    """微信人格模拟聊天机器人"""

    def __init__(self):
        self.loader: Optional[ChatLoader] = None
        self.cleaner = ChatCleaner()
        self.persona_builder = PersonaBuilder()
        self.retriever = None
        self.chat: Optional[PersonaChat] = None
        self.config = {}

    def load_config(self, config_path: str = None) -> dict:
        """加载配置"""
        if config_path and os.path.exists(config_path):
            with open(config_path, 'r', encoding='utf-8') as f:
                return json.load(f)

        # 默认配置
        return {
            "data_dir": "data",
            "chat_file": "chat.json",
            "api_type": "openai",
            "api_key": os.environ.get("OPENAI_API_KEY", ""),
            "model": "gpt-3.5-turbo",
            "temperature": 0.8,
            "max_tokens": 500,
            "use_rag": True,
            "context_size": 5
        }

    def setup(self, args):
        """初始化设置"""
        print("=" * 60)
        print("  微信聊天记录人格模拟机器人")
        print("=" * 60)
        print()

        # 保存命令行参数
        self.args = args

        # 加载配置
        self.config = self.load_config(args.config if args.config else None)

        # 1. 加载聊天记录
        print("📂 步骤1: 加载聊天记录")
        print("-" * 40)

        self.loader = ChatLoader(self.config.get("data_dir", "data"))

        # 确定聊天文件路径
        data_dir = Path(self.config.get("data_dir", "data"))
        if args.json:
            # 命令行指定的JSON文件
            chat_file = args.json if os.path.isabs(args.json) else str(data_dir / args.json)
        elif args.friend:
            # 如果指定了好友，尝试找到对应的文件
            potential_files = list(data_dir.glob(f"*_{args.friend}.json"))
            if potential_files:
                chat_file = str(potential_files[0])
            else:
                chat_file = str(data_dir / self.config.get("chat_file", "chat.json"))
        else:
            # 使用配置中的默认文件
            chat_file = str(data_dir / self.config.get("chat_file", "chat.json"))

        if not self.loader.load_json(chat_file):
            print(f"❌ 无法加载聊天记录: {chat_file}")
            return False

        self.loader.display_info()
        print()

        # 2. 清洗数据
        print("🧹 步骤2: 清洗数据")
        print("-" * 40)

        raw_messages = self.loader.get_messages()
        print(f"原始消息数: {len(raw_messages)}")

        cleaned_messages = self.cleaner.clean_messages(raw_messages, remove_media=True)
        cleaned_messages = self.cleaner.remove_duplicates(cleaned_messages)
        print(f"清洗后消息数: {len(cleaned_messages)}")

        stats = self.cleaner.get_statistics(cleaned_messages)
        print(f"平均消息长度: {stats['avg_length']:.1f} 字符")
        print()

        # 3. 选择目标好友
        print("👤 步骤3: 选择目标好友")
        print("-" * 40)

        speakers = self.loader.get_speakers()
        if not speakers:
            print("❌ 未找到发言好友")
            return False

        # 显示好友列表
        print("可用好友:")
        for i, speaker in enumerate(speakers, 1):
            count = len([m for m in cleaned_messages if m.get('speaker') == speaker])
            print(f"  {i}. {speaker} ({count} 条消息)")

        # 选择好友
        if args.friend and args.friend in speakers:
            target_speaker = args.friend
        elif args.friend:
            # 模糊匹配
            for speaker in speakers:
                if args.friend.lower() in speaker.lower():
                    target_speaker = speaker
                    break
            else:
                target_speaker = speakers[0]
        else:
            print()
            while True:
                choice = input("请选择要模拟的好友编号: ").strip()
                if choice.isdigit():
                    idx = int(choice) - 1
                    if 0 <= idx < len(speakers):
                        target_speaker = speakers[idx]
                        break
                print("无效选择，请重新输入")

        print(f"\n✅ 已选择: {target_speaker}")
        print()

        # 4. 构建Persona
        print("🎭 步骤4: 分析人格特征")
        print("-" * 40)

        persona_data = self.persona_builder.build_from_chat_data(
            cleaned_messages,
            target_speaker
        )

        # 只显示友的消息用于分析
        speaker_messages = [m for m in cleaned_messages if m.get('speaker') == target_speaker]

        print(f"消息统计:")
        print(f"  - 总消息数: {len(speaker_messages)}")
        print(f"  - 平均长度: {sum(len(m.get('content', '')) for m in speaker_messages) / len(speaker_messages):.1f} 字符")

        style = persona_data.get('style', {})
        if style:
            print(f"  - 问句比例: {style.get('question_ratio', 0)*100:.1f}%")
            print(f"  - 感叹句比例: {style.get('exclamation_ratio', 0)*100:.1f}%")

        topics = persona_data.get('topics', [])
        if topics:
            print(f"  - 话题偏好: {', '.join(topics[:5])}")

        print(f"\n人格描述:")
        print(persona_data['description'][:500] + "..." if len(persona_data['description']) > 500 else persona_data['description'])
        print()

        # 5. 设置RAG检索
        print("🔍 步骤5: 构建检索索引")
        print("-" * 40)

        use_rag = not args.no_rag if hasattr(args, 'no_rag') else self.config.get("use_rag", True)

        if use_rag:
            self.retriever = create_retriever(cleaned_messages, use_vector=True)
            print("✅ RAG检索已启用")
        else:
            from modules.retriever import KeywordRetriever
            self.retriever = KeywordRetriever(cleaned_messages)
            print("✅ 使用关键词检索模式")

        print()

        # 6. 初始化对话API
        print("🤖 步骤6: 初始化对话API")
        print("-" * 40)

        api_type = args.api or self.config.get("api_type", "openai")
        api_key = args.key or self.config.get("api_key", "") or os.environ.get("OPENAI_API_KEY", "")
        model = args.model or self.config.get("model", "gpt-3.5-turbo")
        base_url = self.config.get("base_url", "")

        if not api_key:
            print("⚠️ 未设置API密钥，请设置环境变量 OPENAI_API_KEY")
            print("  或使用 --key 参数直接传入")
            return False

        try:
            self.chat_api = create_api(
                api_type=api_type,
                api_key=api_key,
                model=model,
                base_url=base_url
            )
            print(f"✅ API已初始化: {self.chat_api.get_name()}")
        except Exception as e:
            print(f"❌ API初始化失败: {str(e)}")
            return False

        print()

        # 7. 创建对话管理器
        print("💬 步骤7: 创建对话管理器")
        print("-" * 40)

        # 生成RAG上下文
        rag_context = ""
        if self.retriever:
            rag_context = self.retriever.build_context_for_llm(
                "日常问候和闲聊",
                max_messages=self.config.get("context_size", 5)
            )

        self.chat = PersonaChat(
            api=self.chat_api,
            persona_prompt=persona_data['llm_prompt'],
            context=rag_context
        )

        print("✅ 对话管理器已就绪")
        print()
        print("=" * 60)
        print("  🎉 初始化完成！开始对话吧！")
        print("=" * 60)
        print()
        print("提示:")
        print("  - 输入消息与机器人对话")
        print("  - 输入 '刷新' 或 'refresh' 重新加载上下文")
        print("  - 输入 '清空' 或 'clear' 清空对话历史")
        print("  - 输入 '退出' 或 'quit' 退出程序")
        print()

        return True

    def chat_loop(self):
        """对话循环"""
        if not self.chat:
            print("❌ 聊天机器人未初始化")
            return

        display_name = self.args.display_name or self.friend_name or "对方"

        # 主动开场
        print(f"\n{display_name}正在输入...")
        greeting = self.chat.chat(
            "以这个人的聊天风格，主动发起一个话题开始聊天。可以问对方最近怎么样、在做什么，或者分享点什么。保持简短自然的聊天风格，不要太长。",
            temperature=0.9,
            max_tokens=150
        )
        print(f"\n{display_name}: {greeting}\n")

        while True:
            try:
                user_input = input("你: ").strip()
            except (KeyboardInterrupt, EOFError):
                print("\n\n再见！")
                break

            if not user_input:
                continue

            # 处理特殊命令
            if user_input.lower() in ['quit', '退出', 'exit', 'q']:
                print("再见！")
                break

            if user_input.lower() in ['clear', '清空', 'reset']:
                self.chat.clear_history()
                print("✅ 对话历史已清空")
                continue

            if user_input.lower() in ['refresh', '刷新', 'reload']:
                print("⏳ 重新加载上下文...")
                if self.retriever:
                    rag_context = self.retriever.build_context_for_llm(
                        user_input,
                        max_messages=self.config.get("context_size", 5)
                    )
                    self.chat.update_context(rag_context)
                print("✅ 上下文已刷新")
                continue

            # 更新检索上下文
            if self.retriever:
                rag_context = self.retriever.build_context_for_llm(
                    user_input,
                    max_messages=self.config.get("context_size", 5)
                )
                self.chat.update_context(rag_context)

            # 获取显示名字
            display_name = self.args.display_name or self.friend_name or "对方"
            typing_text = f"\n{display_name}正在输入..."

            # 发送对话
            print(typing_text)
            response = self.chat.chat(
                user_input,
                temperature=self.config.get("temperature", 0.8),
                max_tokens=self.config.get("max_tokens", 500)
            )

            print(f"\n{display_name}: {response}\n")

            # 随机主动发问（对话开始时概率更高）
            proactive_prob = self.config.get("proactive_probability", 0.5)
            if proactive_prob > 0 and random.random() < proactive_prob:
                time.sleep(1)
                print(f"\n{display_name}正在输入...")
                follow_up = self.chat.chat(
                    "基于对话内容，自然地追问一句，不要太长，保持简短的聊天风格。",
                    temperature=0.9,
                    max_tokens=100
                )
                print(f"\n{display_name}: {follow_up}\n")


def parse_args():
    """解析命令行参数"""
    parser = argparse.ArgumentParser(
        description="微信聊天记录人格模拟机器人",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )

    parser.add_argument(
        "--config", "-c",
        help="配置文件路径 (JSON格式)"
    )

    parser.add_argument(
        "--json", "-j",
        help="聊天记录JSON文件路径"
    )

    parser.add_argument(
        "--friend", "-f",
        help="要模拟的好友名字"
    )

    parser.add_argument(
        "--api", "-a",
        choices=["openai", "azure", "claude", "zhipu"],
        help="API类型"
    )

    parser.add_argument(
        "--key", "-k",
        help="API密钥"
    )

    parser.add_argument(
        "--model", "-m",
        help="模型名称"
    )

    parser.add_argument(
        "--no-rag",
        action="store_true",
        help="禁用RAG检索"
    )

    parser.add_argument(
        "--display-name",
        help="对话中显示的名字，默认使用好友名字"
    )

    return parser.parse_args()


def interactive_setup():
    """交互式设置"""
    print("\n📋 交互式设置")
    print("=" * 40)

    api_type = input("API类型 (1: OpenAI, 2: Claude, 3: 智谱AI) [1]: ").strip()
    api_type_map = {"1": "openai", "2": "claude", "3": "zhipu"}
    api_type = api_type_map.get(api_type, "openai")

    api_key = input("API密钥: ").strip()
    if not api_key:
        print("❌ API密钥不能为空")
        return None

    model = input("模型名称 (默认: gpt-3.5-turbo): ").strip()
    if not model:
        model = "gpt-3.5-turbo"

    return {
        "api_type": api_type,
        "api_key": api_key,
        "model": model
    }


def main():
    """主函数"""
    args = parse_args()

    # 创建机器人实例
    bot = WeChatPersonaBot()

    # 初始化
    if not bot.setup(args):
        print("\n初始化失败，请检查配置和数据文件")
        sys.exit(1)

    # 开始对话
    bot.chat_loop()


if __name__ == "__main__":
    main()
