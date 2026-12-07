"""
agent_core — LLM 调用抽象

定义 LLMProvider 抽象接口，内置 OpenAI 兼容协议的实现。
业务层可实现自定义 Provider 对接其他协议（Anthropic / Google 等）。
"""

import asyncio
import json
from abc import ABC, abstractmethod
from typing import Any, AsyncGenerator, Optional

import httpx

from .config import LLMConfig
from .schema import ChatResult, ToolCall


class LLMProvider(ABC):
    """LLM 调用抽象接口"""

    @abstractmethod
    async def chat(
        self,
        messages: list[dict],
        tools: list[dict] | None = None,
    ) -> ChatResult:
        """调用 LLM，返回响应"""
        ...

    async def chat_stream(
        self,
        messages: list[dict],
        tools: list[dict] | None = None,
    ) -> AsyncGenerator[tuple[str, Any], None]:
        """流式输出。默认实现：调用 chat() 后一次性产出 ("done", ChatResult)。

        子类可覆盖为真流式，逐段产出：
        ("delta", str)       — 文本增量
        ("done", ChatResult) — 完整结果
        """
        result = await self.chat(messages, tools)
        yield ("done", result)


class OpenAILLM(LLMProvider):
    """OpenAI 兼容协议实现（vLLM / Ollama / 天池 / OpenAI 等）"""

    def __init__(
        self,
        config: Optional[LLMConfig] = None,
        base_url: str = "",
        api_key: str = "",
        model: str = "",
        timeout: int = 120,
        headers: Optional[dict[str, str]] = None,
    ):
        if config:
            cfg = config
        else:
            cfg = LLMConfig(
                base_url=base_url,
                api_key=api_key,
                model=model,
                timeout=timeout,
                headers=dict(headers or {}),
            )
        self.base_url = cfg.base_url.rstrip("/")
        self.api_key = cfg.api_key
        self.model = cfg.model
        self.timeout = cfg.timeout
        self.max_retries = cfg.max_retries
        self.proxy = cfg.proxy
        self.extra_headers = dict(cfg.headers)

    def _build_headers(self) -> dict[str, str]:
        """默认请求头 + 配置中的额外请求头（额外头优先）。"""
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        headers.update(self.extra_headers)
        return headers

    async def chat(
        self,
        messages: list[dict],
        tools: list[dict] | None = None,
    ) -> ChatResult:
        """调用 OpenAI 兼容 API（支持重试和代理）"""
        body: dict[str, Any] = {"model": self.model, "messages": messages}
        if tools:
            body["tools"] = tools

        headers = self._build_headers()

        client_kwargs: dict[str, Any] = {"timeout": self.timeout}
        if self.proxy:
            client_kwargs["proxies"] = self.proxy

        last_exc = None
        for attempt in range(max(1, self.max_retries + 1)):
            try:
                async with httpx.AsyncClient(**client_kwargs) as client:
                    resp = await client.post(
                        f"{self.base_url}/chat/completions",
                        json=body,
                        headers=headers,
                    )
                    if resp.status_code >= 400:
                        body_text = resp.text[:500]
                        raise RuntimeError(
                            f"LLM API 错误 ({resp.status_code}): {body_text}"
                        )
                    data = resp.json()
                    break  # success
            except (httpx.RequestError, RuntimeError) as e:
                if attempt < self.max_retries:
                    await asyncio.sleep(1 * (attempt + 1))  # 退避
                    last_exc = e
                    continue
                raise e from last_exc

        choice = data["choices"][0]["message"]  # type: ignore[possibly-undefined]
        content = choice.get("content", "") or ""

        usage = data.get("usage", {})  # type: ignore[possibly-undefined]
        prompt_tokens = usage.get("prompt_tokens", 0)
        completion_tokens = usage.get("completion_tokens", 0)

        raw_calls = choice.get("tool_calls")

        tool_calls = None
        if raw_calls:
            tool_calls = []
            for tc in raw_calls:
                try:
                    args = json.loads(tc["function"]["arguments"])
                except json.JSONDecodeError:
                    args = {}
                tool_calls.append(
                    ToolCall(
                        id=tc["id"],
                        name=tc["function"]["name"],
                        arguments=args,
                    )
                )

        return ChatResult(
            content=content,
            tool_calls=tool_calls,
            usage={"prompt_tokens": prompt_tokens, "completion_tokens": completion_tokens},
        )

    async def chat_stream(
        self,
        messages: list[dict],
        tools: list[dict] | None = None,
    ) -> AsyncGenerator[tuple[str, Any], None]:
        """流式调用，逐段产出：
        ("delta", str)       — 文本增量
        ("done", ChatResult) — 完整结果（含组装好的 tool_calls + usage）
        """
        body: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "stream": True,
            "stream_options": {"include_usage": True},
        }
        if tools:
            body["tools"] = tools

        headers = self._build_headers()

        client_kwargs: dict[str, Any] = {"timeout": self.timeout}
        if self.proxy:
            client_kwargs["proxies"] = self.proxy

        content_parts: list[str] = []
        tool_call_parts: dict[int, dict[str, str]] = {}
        usage: dict[str, int] = {}

        async with httpx.AsyncClient(**client_kwargs) as client:
            async with client.stream(
                "POST",
                f"{self.base_url}/chat/completions",
                json=body,
                headers=headers,
            ) as resp:
                if resp.status_code >= 400:
                    body_text = (await resp.aread()).decode("utf-8", "replace")[:500]
                    raise RuntimeError(
                        f"LLM API 错误 ({resp.status_code}): {body_text}"
                    )
                async for line in resp.aiter_lines():
                    if not line.startswith("data:"):
                        continue
                    data_str = line[5:].strip()
                    if data_str == "[DONE]":
                        break
                    try:
                        data = json.loads(data_str)
                    except json.JSONDecodeError:
                        continue
                    choices = data.get("choices") or []
                    if not choices:
                        if data.get("usage"):
                            usage = data["usage"]
                        continue
                    choice = choices[0]
                    delta = choice.get("delta", {}) or {}

                    if delta.get("content"):
                        content_parts.append(delta["content"])
                        yield ("delta", delta["content"])

                    for tc in delta.get("tool_calls", []) or []:
                        idx = tc.get("index", 0)
                        part = tool_call_parts.setdefault(
                            idx, {"id": "", "name": "", "arguments": ""}
                        )
                        if tc.get("id"):
                            part["id"] = tc["id"]
                        fn = tc.get("function", {}) or {}
                        if fn.get("name"):
                            part["name"] = fn["name"]
                        if fn.get("arguments"):
                            part["arguments"] += fn["arguments"]

                    if data.get("usage"):
                        usage = data["usage"]

        tool_calls = None
        if tool_call_parts:
            tool_calls = []
            for idx in sorted(tool_call_parts):
                part = tool_call_parts[idx]
                try:
                    args = json.loads(part["arguments"]) if part["arguments"] else {}
                except json.JSONDecodeError:
                    args = {}
                tool_calls.append(
                    ToolCall(id=part["id"], name=part["name"], arguments=args)
                )

        result = ChatResult(
            content="".join(content_parts),
            tool_calls=tool_calls,
            usage={
                "prompt_tokens": usage.get("prompt_tokens", 0),
                "completion_tokens": usage.get("completion_tokens", 0),
            } if usage else None,
        )
        yield ("done", result)
