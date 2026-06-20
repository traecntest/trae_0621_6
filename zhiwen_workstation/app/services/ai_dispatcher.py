import json
import asyncio
from typing import Optional, Dict, Any, List
import httpx


class AIDispatcher:
    SYSTEM_PROMPTS = {
        "official": (
            "你是一位资深的公文写作专家。请将给定文本改写为符合中国国家标准的正式公文风格，"
            "要求：1) 语言严谨规范，使用公文惯用语；2) 结构清晰，逻辑严密；3) 删除口语化、情绪化表达；"
            "4) 保留原文核心信息，不添加新内容；5) 确保用词准确，符合党政机关公文格式要求。"
        ),
        "formal": (
            "你是一位专业编辑。请将给定文本改写为正式书面语风格，"
            "要求：1) 语言规范、准确、简洁；2) 保持客观中立；3) 消除口语和冗余表达；"
            "4) 保留原文核心信息。"
        ),
        "casual": (
            "你是一位内容编辑。请将给定文本改写为轻松自然的表达风格，"
            "要求：1) 语言通俗易懂，接地气；2) 保持阅读流畅；3) 适当使用口语化表达；"
            "4) 保留原文核心信息。"
        ),
        "academic": (
            "你是一位学术编辑。请将给定文本改写为学术论文风格，"
            "要求：1) 使用学术规范术语；2) 逻辑严谨，论证充分；3) 表述客观精确；"
            "4) 删除主观情绪化内容；5) 保留原文关键观点和数据。"
        ),
    }

    ACTION_PROMPTS = {
        "polish": "请润色以下文本，保持原意不变，提升表达质量：\n\n",
        "correct": "请检查并纠正以下文本中的错别字、语法错误和不当用词，保持原意：\n\n",
        "expand": "请对以下文本进行扩充和深化，补充相关细节和论述，保持核心观点：\n\n",
        "summarize": "请对以下文本进行摘要提炼，保留核心要点，字数为原文的20%-30%：\n\n",
    }

    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self._client: Optional[httpx.AsyncClient] = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(timeout=60.0)
        return self._client

    async def close(self):
        if self._client and not self._client.is_closed:
            await self._client.aclose()

    async def call_llm(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        client = await self._get_client()

        model = self.config.get("model", "")
        base_url = self.config.get("base_url", "").rstrip("/")
        api_key = self.config.get("api_key", "")

        headers = {
            "Content-Type": "application/json",
        }
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"

        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": model,
            "messages": messages,
            "temperature": 0.3,
            "max_tokens": 4096,
        }

        api_urls = [
            f"{base_url}/chat/completions",
            f"{base_url}/v1/chat/completions",
        ]

        last_error = None
        for api_url in api_urls:
            try:
                resp = await client.post(api_url, headers=headers, json=payload)
                if resp.status_code == 200:
                    data = resp.json()
                    return self._extract_content(data)
                else:
                    last_error = f"HTTP {resp.status_code}: {resp.text[:200]}"
            except Exception as e:
                last_error = str(e)
                continue

        raise Exception(f"AI模型调用失败: {last_error or '未知错误'}")

    def _extract_content(self, data: Dict[str, Any]) -> str:
        try:
            return data["choices"][0]["message"]["content"].strip()
        except (KeyError, IndexError):
            return str(data)

    async def process_text(self, content: str, style: str = "official", action: str = "polish") -> str:
        system_prompt = self.SYSTEM_PROMPTS.get(style, self.SYSTEM_PROMPTS["official"])
        action_prompt = self.ACTION_PROMPTS.get(action, self.ACTION_PROMPTS["polish"])
        full_prompt = action_prompt + content
        return await self.call_llm(full_prompt, system_prompt)

    async def generate_outline(self, topic: str) -> List[Dict[str, Any]]:
        prompt = f"请为以下主题生成一份公文写作大纲，包含3-6个一级标题，每个一级标题下包含2-4个二级标题：\n\n主题：{topic}\n\n请以JSON格式返回，格式示例：[{{\"title\":\"一级标题1\",\"children\":[{{\"title\":\"二级标题1\"}}]}}]"
        system_prompt = "你是一位公文写作专家，擅长制定公文写作大纲。请严格按照JSON格式返回，不要包含其他解释文字。"
        raw = await self.call_llm(prompt, system_prompt)
        try:
            json_str = raw
            start = raw.find("[")
            end = raw.rfind("]") + 1
            if start >= 0 and end > start:
                json_str = raw[start:end]
            return json.loads(json_str)
        except Exception:
            return [{"title": "一、概述", "children": [{"title": "（一）背景"}, {"title": "（二）目的"}]}]


_ai_dispatchers: Dict[str, AIDispatcher] = {}


def get_ai_dispatcher(model_key: str, model_config: Dict[str, Any]) -> AIDispatcher:
    global _ai_dispatchers
    if model_key not in _ai_dispatchers:
        _ai_dispatchers[model_key] = AIDispatcher(model_config)
    return _ai_dispatchers[model_key]
