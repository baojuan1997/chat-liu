# chat-liu

本地聊天机器人实验项目：支持多模型后端（OpenAI / Azure / Anthropic / 智谱等）、角色设定、聊天记录清洗与 RAG 检索增强。

## 快速开始
1. 复制 `config.example.json` 为 `config.json`，填入 API Key，或设置环境变量 `OPENAI_API_KEY`。
2. `pip install -r requirements.txt`
3. 运行 `启动机器人.bat` 或 `python app.py`。

## 脱敏说明
已移除含真实 API Key 的 `config.json` 与私人聊天记录 `data/fengyuluren.json`，仅保留示例数据 `data/demo_chat.json`。
