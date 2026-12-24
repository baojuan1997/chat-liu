# -*- coding: utf-8 -*-
"""
对话模块 (chat.py)

功能：调用大模型API进行对话
支持多种API：OpenAI、Azure OpenAI、Claude（通过API兼容）、国内兼容API
"""

import os
import json
import time
from typing import List, Dict, Optional, Tuple
from abc import ABC, abstractmethod


class ChatAPI(ABC):
    """聊天API抽象基类"""

    @abstractmethod
    def chat(self, messages: List[Dict], **kwargs) -> str:
        """发送对话请求"""
        pass

    @abstractmethod
    def get_name(self) -> str:
        """获取API名称"""
        pass


class OpenAIAPI(ChatAPI):
    """OpenAI API 实现"""

    def __init__(self, api_key: str = None, base_url: str = None, model: str = "gpt-3.5-turbo"):
        """
        初始化OpenAI API

        Args:
            api_key: API密钥
            base_url: API地址（用于代理或兼容服务）
            model: 模型名称
        """
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY", "")
        self.base_url = base_url or os.environ.get("OPENAI_API_BASE", "https://api.openai.com/v1")
        self.model = model
        self.client = None
        self._init_client()

    def _init_client(self):
        """初始化客户端"""
        try:
            from openai import OpenAI
            self.client = OpenAI(
                api_key=self.api_key,
                base_url=self.base_url if self.base_url != "https://api.openai.com/v1" else None
            )
        except ImportError:
            print("警告: 未安装 openai 库，将使用HTTP请求")
            self.client = None

    def chat(self, messages: List[Dict], **kwargs) -> str:
        """发送对话请求"""
        temperature = kwargs.get('temperature', 0.8)
        max_tokens = kwargs.get('max_tokens', 500)

        if self.client:
            try:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    temperature=temperature,
                    max_tokens=max_tokens
                )
                return response.choices[0].message.content
            except Exception as e:
                return f"API调用失败: {str(e)}"
        else:
            return self._chat_http(messages, temperature, max_tokens)

    def _chat_http(self, messages: List[Dict], temperature: float, max_tokens: int) -> str:
        """使用HTTP请求发送对话"""
        import urllib.request
        import urllib.error

        url = f"{self.base_url}/chat/completions"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}"
        }

        data = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens
        }

        try:
            req = urllib.request.Request(
                url,
                data=json.dumps(data).encode('utf-8'),
                headers=headers,
                method='POST'
            )
            with urllib.request.urlopen(req, timeout=60) as response:
                result = json.loads(response.read().decode('utf-8'))
                return result['choices'][0]['message']['content']
        except urllib.error.HTTPError as e:
            error_body = e.read().decode('utf-8') if e.fp else str(e)
            return f"HTTP错误 {e.code}: {error_body}"
        except Exception as e:
            return f"请求失败: {str(e)}"

    def get_name(self) -> str:
        return f"OpenAI ({self.model})"


class AzureOpenAIAPI(ChatAPI):
    """Azure OpenAI API 实现"""

    def __init__(self, api_key: str = None, endpoint: str = None, model: str = None):
        """
        初始化Azure OpenAI API

        Args:
            api_key: API密钥
            endpoint: API端点
            model: 部署名称
        """
        self.api_key = api_key or os.environ.get("AZURE_OPENAI_API_KEY", "")
        self.endpoint = endpoint or os.environ.get("AZURE_OPENAI_ENDPOINT", "")
        self.model = model or os.environ.get("AZURE_OPENAI_DEPLOYMENT", "")
        self.api_version = "2023-05-15"
        self.client = None
        self._init_client()

    def _init_client(self):
        """初始化客户端"""
        try:
            from openai import AzureOpenAI
            self.client = AzureOpenAI(
                api_key=self.api_key,
                azure_endpoint=self.endpoint,
                api_version=self.api_version
            )
        except ImportError:
            self.client = None

    def chat(self, messages: List[Dict], **kwargs) -> str:
        """发送对话请求"""
        temperature = kwargs.get('temperature', 0.8)
        max_tokens = kwargs.get('max_tokens', 500)

        if self.client:
            try:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    temperature=temperature,
                    max_tokens=max_tokens
                )
                return response.choices[0].message.content
            except Exception as e:
                return f"API调用失败: {str(e)}"
        else:
            return "错误: 需要安装 openai 库"

    def get_name(self) -> str:
        return f"Azure OpenAI ({self.model})"


class ClaudeAPI(ChatAPI):
    """Claude API 实现 (通过Anthropic API)"""

    def __init__(self, api_key: str = None, model: str = "claude-3-sonnet-20240229"):
        """
        初始化Claude API

        Args:
            api_key: API密钥
            model: 模型名称
        """
        self.api_key = api_key or os.environ.get("ANTHROPIC_API_KEY", "")
        self.model = model
        self.client = None
        self._init_client()

    def _init_client(self):
        """初始化客户端"""
        try:
            from anthropic import Anthropic
            self.client = Anthropic(api_key=self.api_key)
        except ImportError:
            self.client = None

    def chat(self, messages: List[Dict], **kwargs) -> str:
        """发送对话请求"""
        temperature = kwargs.get('temperature', 0.8)
        max_tokens = kwargs.get('max_tokens', 500)

        if not self.client:
            return "错误: 需要安装 anthropic 库"

        # 转换消息格式
        system = ""
        converted_messages = []
        for msg in messages:
            if msg.get('role') == 'system':
                system = msg.get('content', '')
            else:
                converted_messages.append({
                    'role': msg.get('role', 'user'),
                    'content': msg.get('content', '')
                })

        try:
            response = self.client.messages.create(
                model=self.model,
                system=system,
                messages=converted_messages,
                temperature=temperature,
                max_tokens=max_tokens
            )
            return response.content[0].text
        except Exception as e:
            return f"API调用失败: {str(e)}"

    def get_name(self) -> str:
        return f"Claude ({self.model})"


class ZhipuAPI(ChatAPI):
    """智谱AI API 实现"""

    def __init__(self, api_key: str = None, model: str = "glm-4"):
        self.api_key = api_key or os.environ.get("ZHIPU_API_KEY", "")
        self.model = model

    def chat(self, messages: List[Dict], **kwargs) -> str:
        """发送对话请求"""
        import urllib.request
        import urllib.error

        url = "https://open.bigmodel.cn/api/paas/v4/chat/completions"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}"
        }

        # 转换消息格式
        converted_messages = []
        for msg in messages:
            if msg.get('role') != 'system':
                converted_messages.append({
                    'role': msg.get('role', 'user'),
                    'content': msg.get('content', '')
                })
            else:
                converted_messages.insert(0, {
                    'role': 'system',
                    'content': msg.get('content', '')
                })

        data = {
            "model": self.model,
            "messages": converted_messages,
            "temperature": kwargs.get('temperature', 0.8),
            "max_tokens": kwargs.get('max_tokens', 500)
        }

        try:
            req = urllib.request.Request(
                url,
                data=json.dumps(data).encode('utf-8'),
                headers=headers,
                method='POST'
            )
            with urllib.request.urlopen(req, timeout=60) as response:
                result = json.loads(response.read().decode('utf-8'))
                return result['choices'][0]['message']['content']
        except urllib.error.HTTPError as e:
            return f"HTTP错误 {e.code}"
        except Exception as e:
            return f"请求失败: {str(e)}"

    def get_name(self) -> str:
        return f"智谱AI ({self.model})"


def create_api(api_type: str = "openai", **kwargs) -> ChatAPI:
    """
    创建API实例

    Args:
        api_type: API类型 (openai, azure, claude, zhipu)
        **kwargs: 其他参数

    Returns:
        API实例
    """
    api_type = api_type.lower()

    if api_type == "openai":
        return OpenAIAPI(
            api_key=kwargs.get('api_key'),
            base_url=kwargs.get('base_url'),
            model=kwargs.get('model', 'gpt-3.5-turbo')
        )
    elif api_type == "azure":
        return AzureOpenAIAPI(
            api_key=kwargs.get('api_key'),
            endpoint=kwargs.get('endpoint'),
            model=kwargs.get('model')
        )
    elif api_type == "claude":
        return ClaudeAPI(
            api_key=kwargs.get('api_key'),
            model=kwargs.get('model', 'claude-3-sonnet-20240229')
        )
    elif api_type == "zhipu":
        return ZhipuAPI(
            api_key=kwargs.get('api_key'),
            model=kwargs.get('model', 'glm-4')
        )
    else:
        raise ValueError(f"不支持的API类型: {api_type}")


class PersonaChat:
    """带Persona的对话管理器"""

    def __init__(self, api: ChatAPI, persona_prompt: str, context: str = ""):
        """
        初始化对话管理器

        Args:
            api: API实例
            persona_prompt: Persona描述
            context: 检索上下文
        """
        self.api = api
        self.persona_prompt = persona_prompt
        self.context = context
        self.conversation_history: List[Dict] = []

        # 构建系统消息
        self.system_message = persona_prompt
        if context:
            self.system_message += f"\n\n{context}"

    def update_context(self, context: str):
        """更新上下文"""
        self.context = context
        self.system_message = self.persona_prompt
        if context:
            self.system_message += f"\n\n{context}"

    def chat(self, user_input: str, **kwargs) -> str:
        """
        发送对话

        Args:
            user_input: 用户输入
            **kwargs: 其他参数

        Returns:
            AI回复
        """
        # 构建消息列表
        messages = [{"role": "system", "content": self.system_message}]

        # 添加对话历史（限制长度）
        max_history = kwargs.get('max_history', 10)
        history = self.conversation_history[-max_history:]
        messages.extend(history)

        # 添加当前用户输入
        messages.append({"role": "user", "content": user_input})

        # 调用API
        response = self.api.chat(messages, **kwargs)

        # 更新对话历史
        self.conversation_history.append({"role": "user", "content": user_input})
        self.conversation_history.append({"role": "assistant", "content": response})

        return response

    def clear_history(self):
        """清空对话历史"""
        self.conversation_history = []

    def get_api_name(self) -> str:
        """获取API名称"""
        return self.api.get_name()
