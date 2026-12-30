from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import math
import re
from collections.abc import AsyncIterator
from typing import Any

import httpx

from app.core.config import AppConfig
from app.domain.repositories import BaseLLMProvider


class JsonResponseParser:
    """Safely extracts JSON objects from raw or markdown-fenced LLM outputs."""

    @staticmethod
    def parse(raw: str) -> dict[str, Any]:
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
            cleaned = re.sub(r"\s*```$", "", cleaned)
        try:
            return json.loads(cleaned)
        except json.JSONDecodeError:
            match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
            if match:
                return json.loads(match.group(0))
            raise


class DeterministicEmbedder:
    """Produces lightweight deterministic normalized vectors when external embeddings are unavailable."""

    DIMENSIONS: int = 64

    def embed(self, text: str) -> list[float]:
        tokens = re.findall(r"[\w\u4e00-\u9fff]+", text.lower())
        vec = [0.0] * self.DIMENSIONS
        if not tokens:
            return vec
        for token in tokens:
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            idx = digest[0] % self.DIMENSIONS
            sign = 1.0 if digest[1] % 2 == 0 else -1.0
            vec[idx] += sign
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [round(v / norm, 5) for v in vec]


class MockLLMProvider(BaseLLMProvider):
    """Zero-key local provider enabling full Demo, HITL confirmation, and vision flow offline."""

    def __init__(self) -> None:
        self._embedder = DeterministicEmbedder()

    @property
    def is_live(self) -> bool:
        return False

    async def complete_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        return {"ok": True, "echo": user_prompt[:120]}

    async def chat_with_tools(
        self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]
    ) -> dict[str, Any]:
        return {"content": "", "tool_calls": []}

    async def stream_text(self, messages: list[dict[str, str]]) -> AsyncIterator[str]:
        reply = messages[-1].get("content", "") if messages else ""
        chunk_size = 12
        for idx in range(0, len(reply), chunk_size):
            yield reply[idx : idx + chunk_size]
            await asyncio.sleep(0.015)

    async def analyze_meal_image(
        self, prompt: str, image_bytes: bytes, mime_type: str
    ) -> dict[str, Any]:
        is_en = bool(re.search(r"[a-zA-Z]{4,}", prompt)) and not bool(re.search(r"[\u4e00-\u9fff]", prompt))
        if is_en:
            return {
                "title": "Grilled Chicken & Quinoa Bowl",
                "meal_type": "lunch",
                "calories_kcal": 540.0,
                "protein_g": 44.0,
                "fat_g": 16.0,
                "carbs_g": 52.0,
                "fiber_g": 9.0,
                "items": [
                    {"name": "Grilled Chicken Breast", "portion": "150g", "kcal": 248},
                    {"name": "Cooked Quinoa", "portion": "140g", "kcal": 168},
                    {"name": "Avocado & Greens", "portion": "90g", "kcal": 124},
                ],
            }
        return {
            "title": "香煎鸡胸藜麦能量碗",
            "meal_type": "lunch",
            "calories_kcal": 540.0,
            "protein_g": 44.0,
            "fat_g": 16.0,
            "carbs_g": 52.0,
            "fiber_g": 9.0,
            "items": [
                {"name": "香煎鸡胸肉", "portion": "150g", "kcal": 248},
                {"name": "熟藜麦饭", "portion": "140g", "kcal": 168},
                {"name": "牛油果与时蔬", "portion": "90g", "kcal": 124},
            ],
        }

    async def embed_text(self, text: str) -> list[float]:
        return self._embedder.embed(text)


class OpenAICompatibleProvider(BaseLLMProvider):
    """Adapter for OpenAI / DeepSeek Flash / Qwen / Ollama OpenAI-compatible HTTP APIs."""

    def __init__(
        self,
        base_url: str,
        api_key: str,
        chat_model: str,
        vision_model: str,
        embedding_model: str,
        disable_thinking: bool = True,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._chat_model = chat_model
        self._vision_model = vision_model or chat_model
        self._embedding_model = embedding_model
        self._disable_thinking = disable_thinking
        self._fallback_embedder = DeterministicEmbedder()

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }

    def _apply_thinking_flag(self, payload: dict[str, Any]) -> dict[str, Any]:
        if self._disable_thinking:
            payload["thinking"] = {"type": "disabled"}
        return payload

    async def complete_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        payload = self._apply_thinking_flag(
            {
                "model": self._chat_model,
                "messages": [
                    {
                        "role": "system",
                        "content": f"{system_prompt}\nRespond ONLY with a valid raw JSON object.",
                    },
                    {"role": "user", "content": user_prompt},
                ],
                "temperature": 0.25,
            }
        )
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                f"{self._base_url}/chat/completions",
                headers=self._headers(),
                json=payload,
            )
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"].get("content") or "{}"
            return JsonResponseParser.parse(content)

    async def chat_with_tools(
        self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]
    ) -> dict[str, Any]:
        payload = self._apply_thinking_flag(
            {
                "model": self._chat_model,
                "messages": messages,
                "tools": tools,
                "tool_choice": "auto",
                "temperature": 0.4,
            }
        )
        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = await client.post(
                f"{self._base_url}/chat/completions",
                headers=self._headers(),
                json=payload,
            )
            resp.raise_for_status()
            msg = resp.json()["choices"][0]["message"]
            return {
                "content": msg.get("content") or "",
                "tool_calls": msg.get("tool_calls") or [],
            }

    async def stream_text(self, messages: list[dict[str, str]]) -> AsyncIterator[str]:
        payload = self._apply_thinking_flag(
            {
                "model": self._chat_model,
                "messages": messages,
                "stream": True,
                "temperature": 0.5,
            }
        )
        async with httpx.AsyncClient(timeout=60.0) as client:
            async with client.stream(
                "POST",
                f"{self._base_url}/chat/completions",
                headers=self._headers(),
                json=payload,
            ) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    if not line.startswith("data: "):
                        continue
                    data_str = line[6:].strip()
                    if data_str == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data_str)
                        delta = chunk["choices"][0].get("delta", {}).get("content")
                        if delta:
                            yield delta
                    except (KeyError, IndexError, json.JSONDecodeError):
                        continue

    async def analyze_meal_image(
        self, prompt: str, image_bytes: bytes, mime_type: str
    ) -> dict[str, Any]:
        b64 = base64.b64encode(image_bytes).decode("ascii")
        payload = self._apply_thinking_flag(
            {
                "model": self._vision_model,
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "You are a nutrition estimation engine. Analyze the food photo and return ONLY a valid raw JSON object "
                            "with keys: title (string, match user language or Chinese by default), "
                            "meal_type (breakfast|lunch|dinner|snack), calories_kcal (number), "
                            "protein_g (number), fat_g (number), carbs_g (number), fiber_g (number), "
                            "items (list of {name, portion, kcal})."
                        ),
                    },
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt or "请识别这张餐食照片并估算热量与四大营养素。"},
                            {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{b64}"}},
                        ],
                    },
                ],
                "temperature": 0.2,
            }
        )
        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = await client.post(
                f"{self._base_url}/chat/completions",
                headers=self._headers(),
                json=payload,
            )
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"].get("content") or "{}"
            return JsonResponseParser.parse(content)

    async def embed_text(self, text: str) -> list[float]:
        if not self._embedding_model:
            return self._fallback_embedder.embed(text)
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(
                    f"{self._base_url}/embeddings",
                    headers=self._headers(),
                    json={"model": self._embedding_model, "input": text},
                )
                resp.raise_for_status()
                return resp.json()["data"][0]["embedding"]
        except Exception:
            return self._fallback_embedder.embed(text)


class GeminiProvider(BaseLLMProvider):
    """Native Google Gemini REST adapter supporting text, vision, and embeddings."""

    API_ROOT: str = "https://generativelanguage.googleapis.com/v1beta/models"

    def __init__(self, api_key: str, model: str) -> None:
        self._api_key = api_key
        self._model = model
        self._fallback_embedder = DeterministicEmbedder()

    async def complete_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        url = f"{self.API_ROOT}/{self._model}:generateContent?key={self._api_key}"
        payload = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2},
        }
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(url, json=payload)
            resp.raise_for_status()
            text_out = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
            return JsonResponseParser.parse(text_out)

    async def chat_with_tools(
        self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]
    ) -> dict[str, Any]:
        text_parts: list[str] = []
        async for delta in self.stream_text(messages):
            text_parts.append(delta)
        return {"content": "".join(text_parts), "tool_calls": []}

    async def stream_text(self, messages: list[dict[str, str]]) -> AsyncIterator[str]:
        url = f"{self.API_ROOT}/{self._model}:generateContent?key={self._api_key}"
        system_parts = [m["content"] for m in messages if m["role"] == "system"]
        contents = [
            {
                "role": "model" if m["role"] == "assistant" else "user",
                "parts": [{"text": m["content"]}],
            }
            for m in messages
            if m["role"] != "system"
        ]
        payload: dict[str, Any] = {"contents": contents}
        if system_parts:
            payload["systemInstruction"] = {"parts": [{"text": "\n".join(system_parts)}]}
        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = await client.post(url, json=payload)
            resp.raise_for_status()
            text_out = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
        for idx in range(0, len(text_out), 16):
            yield text_out[idx : idx + 16]
            await asyncio.sleep(0.01)

    async def analyze_meal_image(
        self, prompt: str, image_bytes: bytes, mime_type: str
    ) -> dict[str, Any]:
        url = f"{self.API_ROOT}/{self._model}:generateContent?key={self._api_key}"
        b64 = base64.b64encode(image_bytes).decode("ascii")
        payload = {
            "contents": [
                {
                    "role": "user",
                    "parts": [
                        {
                            "text": (
                                "Estimate nutrition for this meal and return strict JSON with keys: "
                                "title, meal_type, calories_kcal, protein_g, fat_g, carbs_g, fiber_g, items. "
                                f"User note: {prompt}"
                            )
                        },
                        {"inlineData": {"mimeType": mime_type, "data": b64}},
                    ],
                }
            ],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2},
        }
        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = await client.post(url, json=payload)
            resp.raise_for_status()
            text_out = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
            return JsonResponseParser.parse(text_out)

    async def embed_text(self, text: str) -> list[float]:
        return self._fallback_embedder.embed(text)


class LLMProviderFactory:
    """Factory that constructs the configured BaseLLMProvider strategy."""

    @staticmethod
    def create(config: AppConfig) -> BaseLLMProvider:
        if config.llm_provider == "openai_compatible" and config.llm_api_key:
            return OpenAICompatibleProvider(
                base_url=config.llm_base_url,
                api_key=config.llm_api_key,
                chat_model=config.llm_chat_model,
                vision_model=config.llm_vision_model,
                embedding_model=config.llm_embedding_model,
                disable_thinking=config.llm_disable_thinking,
            )
        if config.llm_provider == "gemini" and config.gemini_api_key:
            return GeminiProvider(
                api_key=config.gemini_api_key,
                model=config.gemini_model,
            )
        return MockLLMProvider()
