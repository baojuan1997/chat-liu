# -*- coding: utf-8 -*-
"""
简易RAG检索模块 (retriever.py)

功能：基于检索增强生成（RAG）的聊天记录检索
- 向量化消息
- 语义相似度检索
- 上下文窗口构建
"""

import math
from typing import List, Dict, Tuple, Optional
from collections import Counter


class SimpleVectorizer:
    """简单的词向量工具（基于词频的轻量实现）"""

    def __init__(self):
        self.vocabulary: Dict[str, int] = {}
        self.idf: Dict[str, float] = {}

    def build_vocabulary(self, texts: List[str]):
        """构建词汇表"""
        word_counts = Counter()
        doc_count = Counter()

        for text in texts:
            words = self._tokenize(text)
            unique_words = set(words)
            word_counts.update(words)
            doc_count.update(unique_words)

        # 构建词汇表（按词频排序）
        sorted_words = sorted(word_counts.items(), key=lambda x: x[1], reverse=True)
        self.vocabulary = {word: idx for idx, (word, _) in enumerate(sorted_words)}

        # 计算IDF
        n_docs = len(texts) if texts else 1
        self.idf = {word: math.log(n_docs / (count + 1)) + 1
                    for word, count in doc_count.items()}

    def _tokenize(self, text: str) -> List[str]:
        """简单分词"""
        import re
        # 移除标点，提取中文和英文
        text = re.sub(r'[^\u4e00-\u9fa5a-zA-Z0-9]', ' ', text)
        words = text.split()
        return [w for w in words if len(w) >= 1]

    def vectorize(self, text: str) -> List[float]:
        """将文本转换为向量"""
        words = self._tokenize(text)
        words_set = set(words)

        # 计算TF
        tf = Counter(words)
        tf_normalized = {w: count / len(words) for w, count in tf.items()} if words else {}

        # 构建向量
        dim = len(self.vocabulary) if self.vocabulary else 1
        vector = [0.0] * dim

        for word, tf_val in tf_normalized.items():
            if word in self.vocabulary:
                idx = self.vocabulary[word]
                idf_val = self.idf.get(word, 1.0)
                vector[idx] = tf_val * idf_val

        # 归一化
        norm = math.sqrt(sum(v * v for v in vector))
        if norm > 0:
            vector = [v / norm for v in vector]

        return vector

    def cosine_similarity(self, vec1: List[float], vec2: List[float]) -> float:
        """计算余弦相似度"""
        if len(vec1) != len(vec2):
            # 扩展短向量
            max_len = max(len(vec1), len(vec2))
            vec1 = vec1 + [0.0] * (max_len - len(vec1))
            vec2 = vec2 + [0.0] * (max_len - len(vec2))

        dot_product = sum(a * b for a, b in zip(vec1, vec2))
        norm1 = math.sqrt(sum(a * a for a in vec1))
        norm2 = math.sqrt(sum(b * b for b in vec2))

        if norm1 == 0 or norm2 == 0:
            return 0.0

        return dot_product / (norm1 * norm2)


class ChatRetriever:
    """聊天记录检索器"""

    def __init__(self, messages: List[Dict]):
        """
        初始化检索器

        Args:
            messages: 消息列表
        """
        self.messages = messages
        self.vectorizer = SimpleVectorizer()
        self.message_vectors: List[List[float]] = []
        self._build_index()

    def _build_index(self):
        """构建检索索引"""
        texts = [msg.get('content', '') for msg in self.messages]
        texts = [t for t in texts if t.strip()]  # 过滤空文本

        if texts:
            self.vectorizer.build_vocabulary(texts)
            self.message_vectors = [self.vectorizer.vectorize(text) for text in texts]

    def retrieve(self, query: str, top_k: int = 5, similarity_threshold: float = 0.1) -> List[Dict]:
        """
        检索相关消息

        Args:
            query: 查询文本
            top_k: 返回前K条
            similarity_threshold: 相似度阈值

        Returns:
            相关消息列表
        """
        if not self.message_vectors:
            return []

        query_vector = self.vectorizer.vectorize(query)

        # 计算相似度
        results = []
        for i, msg_vector in enumerate(self.message_vectors):
            similarity = self.vectorizer.cosine_similarity(query_vector, msg_vector)
            if similarity >= similarity_threshold:
                results.append({
                    'message': self.messages[i],
                    'similarity': similarity
                })

        # 排序并返回top_k
        results.sort(key=lambda x: x['similarity'], reverse=True)
        return results[:top_k]

    def retrieve_with_context(self, query: str, context_size: int = 2) -> List[Dict]:
        """
        检索相关消息并包含上下文

        Args:
            query: 查询文本
            context_size: 前后包含的消息数量

        Returns:
            带上下文的消息列表
        """
        results = self.retrieve(query, top_k=3)

        expanded_results = []
        for result in results:
            idx = self.messages.index(result['message'])
            start = max(0, idx - context_size)
            end = min(len(self.messages), idx + context_size + 1)

            for i in range(start, end):
                expanded_results.append({
                    'message': self.messages[i],
                    'similarity': result['similarity'] if i == idx else 0.5,
                    'is_context': i != idx
                })

        return expanded_results

    def build_context_for_llm(self, query: str, max_messages: int = 10) -> str:
        """
        为LLM构建检索上下文

        Args:
            query: 用户查询
            max_messages: 最大消息数

        Returns:
            格式化的上下文字符串
        """
        results = self.retrieve(query, top_k=max_messages)

        if not results:
            return "（没有找到相关的历史聊天记录）"

        context_lines = ["【相关聊天记录】"]
        for i, result in enumerate(results, 1):
            msg = result['message']
            speaker = msg.get('speaker', '未知')
            content = msg.get('content', '')
            timestamp = msg.get('timestamp', '')
            similarity = result['similarity']

            context_lines.append(f"{i}. [{speaker}] {content}")
            if timestamp:
                context_lines[-1] = context_lines[-1][:-1] + f" ({timestamp})]"

        return '\n'.join(context_lines)


class KeywordRetriever:
    """基于关键词的检索器（无AI依赖）"""

    def __init__(self, messages: List[Dict]):
        self.messages = messages

    def _extract_keywords(self, text: str) -> set:
        """提取关键词"""
        import re
        # 移除标点
        text = re.sub(r'[^\u4e00-\u9fa5a-zA-Z0-9]', ' ', text)
        words = text.split()
        # 过滤停用词和短词
        stop_words = {'的', '了', '是', '在', '有', '我', '你', '他', '这', '那', '和', '就', '都', '也', '很', '要', '会', 'a', 'an', 'the'}
        return {w for w in words if len(w) >= 2 and w.lower() not in stop_words}

    def retrieve(self, query: str, top_k: int = 5) -> List[Dict]:
        """基于关键词检索"""
        query_keywords = self._extract_keywords(query)

        if not query_keywords:
            return []

        results = []
        for i, msg in enumerate(self.messages):
            content = msg.get('content', '')
            content_keywords = self._extract_keywords(content)

            if content_keywords:
                # 计算重叠度
                overlap = len(query_keywords & content_keywords)
                union = len(query_keywords | content_keywords)
                similarity = overlap / union if union > 0 else 0

                if similarity > 0:
                    results.append({
                        'message': msg,
                        'similarity': similarity,
                        'matched_keywords': list(query_keywords & content_keywords)
                    })

        results.sort(key=lambda x: x['similarity'], reverse=True)
        return results[:top_k]

    def build_context_for_llm(self, query: str, max_messages: int = 10) -> str:
        """为LLM构建上下文"""
        results = self.retrieve(query, top_k=max_messages)

        if not results:
            return "（没有找到相关的历史聊天记录）"

        context_lines = ["【相关聊天记录】"]
        for i, result in enumerate(results, 1):
            msg = result['message']
            speaker = msg.get('speaker', '未知')
            content = msg.get('content', '')
            matched = result.get('matched_keywords', [])

            context_lines.append(f"{i}. [{speaker}] {content}")
            if matched:
                context_lines[-1] += f" (匹配词: {', '.join(matched)})"

        return '\n'.join(context_lines)


def create_retriever(messages: List[Dict], use_vector: bool = True) -> Tuple:
    """
    创建检索器实例

    Args:
        messages: 消息列表
        use_vector: 是否使用向量检索（False则使用关键词检索）

    Returns:
        检索器实例
    """
    if use_vector and len(messages) > 10:
        retriever = ChatRetriever(messages)
        print(f"已创建向量检索器，索引 {len(messages)} 条消息")
    else:
        retriever = KeywordRetriever(messages)
        print(f"已创建关键词检索器，索引 {len(messages)} 条消息")

    return retriever
