# -*- coding: utf-8 -*-
"""
Persona构建模块 (persona.py)

功能：从聊天记录中分析和提取人物性格特征
- 分析语言风格（用词、句式、语气）
- 提取常用表达和口头禅
- 分析话题偏好
- 生成Persona描述
"""

import re
from typing import List, Dict, Set, Tuple
from collections import Counter, defaultdict
from modules.cleaner import ChatCleaner


class PersonaAnalyzer:
    """人物性格分析器"""

    # 语气词和口语化表达
    COLLOQUIAL_WORDS = [
        '啊', '呀', '吧', '呢', '嘛', '哈', '哦', '噢', '嗯', '诶',
        '哈哈', '嘿嘿', '呵呵', '嘻嘻', '嗯嗯', '对对', '好的', '嗯呐',
        '哇塞', '我去', '卧槽', '牛逼', '厉害', '666', '哈哈哈'
    ]

    # 常见口语化句式
    COLLOQUIAL_PATTERNS = [
        r'.*吧$', r'.*啊$', r'.*呀$', r'.*呢$', r'.*嘛$',
        r'.*呗$', r'.*哈$', r'.*哦$', r'.*噢$', r'.*嗯$',
        r'好[的呢吧嘛]|行[的呗]|可以[的啊]|知道[的了]|明白[的哈]'
    ]

    def __init__(self):
        self.cleaner = ChatCleaner()

    def extract_conversational_style(self, messages: List[Dict], speaker: str) -> Dict:
        """
        提取对话风格

        Args:
            messages: 消息列表
            speaker: 目标发言人

        Returns:
            对话风格分析结果
        """
        speaker_messages = [m for m in messages if m.get('speaker') == speaker]

        if not speaker_messages:
            return {}

        contents = [m.get('content', '') for m in speaker_messages]

        # 分析平均消息长度
        avg_length = sum(len(c) for c in contents) / len(contents) if contents else 0

        # 分析是否喜欢用短句
        short_messages = sum(1 for c in contents if len(c) <= 10)
        short_ratio = short_messages / len(contents) if contents else 0

        # 分析问句比例
        question_count = sum(1 for c in contents if '？' in c or '?' in c)
        question_ratio = question_count / len(contents) if contents else 0

        # 分析感叹句比例
        exclamation_count = sum(1 for c in contents if '！' in c)
        exclamation_ratio = exclamation_count / len(contents) if contents else 0

        return {
            'avg_message_length': round(avg_length, 1),
            'short_message_ratio': round(short_ratio, 2),
            'question_ratio': round(question_ratio, 2),
            'exclamation_ratio': round(exclamation_ratio, 2),
            'total_messages': len(speaker_messages)
        }

    def extract_favorite_words(self, messages: List[Dict], speaker: str, top_n: int = 20) -> List[Tuple[str, int]]:
        """
        提取常用词汇

        Args:
            messages: 消息列表
            speaker: 目标发言人
            top_n: 返回前N个高频词

        Returns:
            高频词列表 [(词, 次数), ...]
        """
        speaker_messages = [m for m in messages if m.get('speaker') == speaker]

        if not speaker_messages:
            return []

        # 合并所有内容
        all_content = ' '.join(m.get('content', '') for m in speaker_messages)

        # 简单分词（按字符过滤）
        # 过滤掉常见停用词
        stop_words = set('的了是在有我你他她它这那和与或但所以因为所以如果怎样怎么什么多少等被给从到把用')
        stop_words.update('的一是不了人有个我他这那说人们和就都也还很要会')

        # 提取2-4字的词语
        words = []
        for i in range(len(all_content)):
            for length in [2, 3, 4]:
                if i + length <= len(all_content):
                    word = all_content[i:i+length]
                    # 过滤掉包含停用字或纯数字的词
                    if not any(c in stop_words for c in word) and not word.isdigit():
                        if re.match(r'^[\u4e00-\u9fa5]+$', word):  # 纯中文
                            words.append(word)

        # 统计词频
        word_counts = Counter(words)
        return word_counts.most_common(top_n)

    def extract_habits(self, messages: List[Dict], speaker: str) -> Dict:
        """
        提取语言习惯

        Args:
            messages: 消息列表
            speaker: 目标发言人

        Returns:
            语言习惯分析结果
        """
        speaker_messages = [m for m in messages if m.get('speaker') == speaker]

        if not speaker_messages:
            return {}

        contents = [m.get('content', '') for m in speaker_messages]

        habits = {
            'ends_with_question': 0,
            'ends_with_exclamation': 0,
            'uses_ellipsis': 0,
            'uses_dots': 0,
            'uses_emoji': 0,
            'uses_capslock': 0,
            'mixes_chinese_english': 0
        }

        for content in contents:
            # 结尾标点分析
            if content.endswith(('？', '?')):
                habits['ends_with_question'] += 1
            if content.endswith(('！', '!')):
                habits['ends_with_exclamation'] += 1

            # 省略号使用
            if '……' in content or '...' in content:
                habits['uses_ellipsis'] += 1

            # 连续标点
            if re.search(r'[。！？]{2,}', content):
                habits['uses_dots'] += 1

            # 表情符号（简单检测）
            if re.search(r'[\U0001F600-\U0001F64F]', content):
                habits['uses_emoji'] += 1

            # 中英混合
            if re.search(r'[\u4e00-\u9fa5].*[a-zA-Z]|[a-zA-Z].*[\u4e00-\u9fa5]', content):
                habits['mixes_chinese_english'] += 1

        total = len(contents) if contents else 1

        # 转换为比例
        return {k: round(v / total, 3) for k, v in habits.items()}

    def extract_topics(self, messages: List[Dict], speaker: str, top_n: int = 10) -> List[str]:
        """
        提取话题偏好

        Args:
            messages: 消息列表
            speaker: 目标发言人
            top_n: 返回前N个话题词

        Returns:
            高频话题词列表
        """
        # 定义话题关键词
        topic_keywords = {
            '工作': ['工作', '上班', '加班', '开会', '老板', '同事', '项目', '客户', '工资', '辞职'],
            '学习': ['学习', '考试', '学校', '老师', '作业', '成绩', '毕业', '大学', '考研', '上课'],
            '生活': ['吃饭', '睡觉', '做饭', '家务', '购物', '租房', '买房', '装修', '旅行', '健身'],
            '娱乐': ['电影', '电视剧', '游戏', '音乐', '综艺', '抖音', '微博', '小说', '漫画', '追星'],
            '情感': ['恋爱', '分手', '结婚', '相亲', '朋友', '家人', '孤独', '开心', '难过', '生气'],
            '美食': ['吃', '喝', '餐厅', '外卖', '火锅', '烧烤', '奶茶', '咖啡', '做饭', '食谱'],
            '科技': ['手机', '电脑', '数码', 'AI', '编程', '互联网', '科技', '苹果', '小米', '华为'],
            '时事': ['新闻', '疫情', '天气', '政治', '经济', '社会', '热点', '热搜', '热搜'],
        }

        speaker_messages = [m for m in messages if m.get('speaker') == speaker]

        if not speaker_messages:
            return []

        all_content = ' '.join(m.get('content', '') for m in speaker_messages)

        topic_scores = {}
        for topic, keywords in topic_keywords.items():
            score = sum(all_content.count(kw) for kw in keywords)
            topic_scores[topic] = score

        # 排序并返回top N
        sorted_topics = sorted(topic_scores.items(), key=lambda x: x[1], reverse=True)
        return [t[0] for t in sorted_topics[:top_n] if t[1] > 0]

    def build_persona_description(self, messages: List[Dict], speaker: str) -> str:
        """
        构建人物性格描述

        Args:
            messages: 消息列表
            speaker: 目标发言人

        Returns:
            Persona描述文本
        """
        style = self.extract_conversational_style(messages, speaker)
        habits = self.extract_habits(messages, speaker)
        topics = self.extract_topics(messages, speaker)
        words = self.extract_favorite_words(messages, speaker, top_n=10)

        description = f"【{speaker}的聊天人格】\n\n"

        # 语言风格描述
        description += "【基本特征】\n"
        if style:
            description += f"- 平均消息长度: {style.get('avg_message_length', 0)} 字符\n"
            description += f"- 短消息比例: {style.get('short_message_ratio', 0)*100:.0f}%\n"
            description += f"- 问句比例: {style.get('question_ratio', 0)*100:.0f}%\n"
            description += f"- 感叹句比例: {style.get('exclamation_ratio', 0)*100:.0f}%\n"
        description += "\n"

        # 语言习惯描述
        description += "【表达习惯】\n"
        if habits:
            if habits.get('ends_with_question', 0) > 0.3:
                description += "- 喜欢用问句结尾\n"
            if habits.get('ends_with_exclamation', 0) > 0.3:
                description += "- 说话带感叹号，较为激动\n"
            if habits.get('uses_ellipsis', 0) > 0.1:
                description += "- 经常使用省略号...\n"
            if habits.get('mixes_chinese_english', 0) > 0.2:
                description += "- 喜欢中英混杂表达\n"
        description += "\n"

        # 话题偏好
        if topics:
            description += "【话题偏好】\n"
            description += f"- 主要谈论: {', '.join(topics[:5])}\n"
            description += "\n"

        # 常用词汇
        if words:
            description += "【高频词汇】\n"
            description += "- " + ", ".join([w[0] for w in words[:10]]) + "\n"

        return description

    def generate_persona_for_llm(self, messages: List[Dict], speaker: str) -> str:
        """
        生成供LLM使用的Persona提示

        Args:
            messages: 消息列表
            speaker: 目标发言人

        Returns:
            Persona系统提示
        """
        style = self.extract_conversational_style(messages, speaker)
        habits = self.extract_habits(messages, speaker)
        topics = self.extract_topics(messages, speaker)

        persona = f"""你正在扮演角色：{speaker}

【角色背景】
请基于以下聊天记录的风格和内容，模仿这个人的说话方式。

【语言风格】
"""

        if style:
            if style.get('short_message_ratio', 0) > 0.5:
                persona += "- 说话简短直接，不啰嗦\n"
            elif style.get('avg_message_length', 0) > 50:
                persona += "- 说话比较详细，愿意长篇大论\n"

            if style.get('question_ratio', 0) > 0.3:
                persona += "- 喜欢提问，爱问问题\n"

            if style.get('exclamation_ratio', 0) > 0.3:
                persona += "- 说话情绪饱满，常用感叹\n"

        persona += "\n【表达习惯】\n"

        if habits:
            if habits.get('ends_with_question', 0) > 0.3:
                persona += "- 经常以问句结尾\n"
            if habits.get('uses_ellipsis', 0) > 0.1:
                persona += "- 喜欢用省略号...\n"
            if habits.get('mixes_chinese_english', 0) > 0.2:
                persona += "- 会中英混杂表达\n"

        if topics:
            persona += f"\n【感兴趣的话题】\n"
            persona += f"- {', '.join(topics[:5])}\n"

        persona += f"""
【重要提醒】
1. 请尽量模仿{speaker}的说话风格
2. 回答要简洁自然，符合日常聊天习惯
3. 可以适当使用{speaker}常用的口头禅
4. 避免过于正式或书面化的表达
"""

        return persona


class PersonaBuilder:
    """Persona构建器 - 用于构建和管理角色"""

    def __init__(self):
        self.analyzer = PersonaAnalyzer()

    def build_from_chat_data(self, messages: List[Dict], speaker: str) -> Dict:
        """
        从聊天数据构建完整Persona

        Args:
            messages: 消息列表
            speaker: 目标发言人

        Returns:
            完整的Persona数据
        """
        style = self.analyzer.extract_conversational_style(messages, speaker)
        habits = self.analyzer.extract_habits(messages, speaker)
        topics = self.analyzer.extract_topics(messages, speaker)
        words = self.analyzer.extract_favorite_words(messages, speaker, top_n=20)

        return {
            'name': speaker,
            'style': style,
            'habits': habits,
            'topics': topics,
            'top_words': words,
            'description': self.analyzer.build_persona_description(messages, speaker),
            'llm_prompt': self.analyzer.generate_persona_for_llm(messages, speaker)
        }

    def save_persona(self, persona: Dict, output_path: str):
        """保存Persona到文件"""
        import json
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(persona, f, ensure_ascii=False, indent=2)

    def load_persona(self, input_path: str) -> Dict:
        """从文件加载Persona"""
        import json
        with open(input_path, 'r', encoding='utf-8') as f:
            return json.load(f)
