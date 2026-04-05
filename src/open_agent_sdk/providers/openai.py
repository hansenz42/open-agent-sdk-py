"""
OpenAI Chat Completions API Provider.

Converts between the SDK's internal Anthropic-like message format
and OpenAI's Chat Completions API format.

Uses httpx (no openai SDK dependency required).
"""

from __future__ import annotations

import json
from typing import Any

import httpx

from open_agent_sdk.providers.types import (
    ApiType,
    CreateMessageParams,
    CreateMessageResponse,
    NormalizedMessageParam,
    NormalizedResponseBlock,
    NormalizedTool,
    TokenUsageInfo,
)


class OpenAIProvider:
    """LLM provider for OpenAI Chat Completions API.

    Works with OpenAI GPT, DeepSeek, Qwen, and other compatible endpoints.
    """

    def __init__(
        self, *, api_key: str | None = None, base_url: str | None = None
    ) -> None:
        self._api_key = api_key or ""
        self._base_url = (base_url or "https://api.openai.com/v1").rstrip("/")

    @property
    def api_type(self) -> ApiType:
        return "openai-completions"

    async def create_message(
        self, params: CreateMessageParams
    ) -> CreateMessageResponse:
        # Convert to OpenAI format
        messages = self._convert_messages(params.system, params.messages)
        tools = self._convert_tools(params.tools) if params.tools else None

        body: dict[str, Any] = {
            "model": params.model,
            "max_tokens": params.max_tokens,
            "messages": messages,
        }

        if tools:
            body["tools"] = tools

        async with httpx.AsyncClient(timeout=300) as client:
            response = await client.post(
                f"{self._base_url}/chat/completions",
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {self._api_key}",
                },
                json=body,
            )

        if response.status_code != 200:
            err_body = response.text
            error = Exception(
                f"OpenAI API error: {response.status_code} {response.reason_phrase}: {err_body}"
            )
            # Attach status for retry logic
            setattr(error, "status", response.status_code)  # noqa: B010
            raise error

        data = response.json()
        return self._convert_response(data)

    # --------------------------------------------------------------------------
    # Message Conversion: Internal → OpenAI
    # --------------------------------------------------------------------------

    def _convert_messages(
        self,
        system: str,
        messages: list[NormalizedMessageParam],
    ) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = []

        # System prompt as first message
        if system:
            result.append({"role": "system", "content": system})

        for msg in messages:
            if msg.role == "user":
                self._convert_user_message(msg, result)
            elif msg.role == "assistant":
                self._convert_assistant_message(msg, result)

        return result

    def _convert_user_message(
        self,
        msg: NormalizedMessageParam,
        result: list[dict[str, Any]],
    ) -> None:
        if isinstance(msg.content, str):
            result.append({"role": "user", "content": msg.content})
            return

        text_parts: list[str] = []
        tool_results: list[dict[str, str]] = []

        for block in msg.content:
            if isinstance(block, dict):
                if block.get("type") == "text":
                    text_parts.append(block["text"])
                elif block.get("type") == "tool_result":
                    content = block.get("content", "")
                    if not isinstance(content, str):
                        content = json.dumps(content)
                    tool_results.append(
                        {
                            "tool_use_id": block["tool_use_id"],
                            "content": content,
                        }
                    )

        # Tool results become separate tool messages
        for tr in tool_results:
            result.append(
                {
                    "role": "tool",
                    "tool_call_id": tr["tool_use_id"],
                    "content": tr["content"],
                }
            )

        # Text parts become a user message
        if text_parts:
            result.append({"role": "user", "content": "\n".join(text_parts)})

    def _convert_assistant_message(
        self,
        msg: NormalizedMessageParam,
        result: list[dict[str, Any]],
    ) -> None:
        if isinstance(msg.content, str):
            result.append({"role": "assistant", "content": msg.content})
            return

        text_parts: list[str] = []
        tool_calls: list[dict[str, Any]] = []

        for block in msg.content:
            if isinstance(block, dict):
                if block.get("type") == "text":
                    text_parts.append(block["text"])
                elif block.get("type") == "tool_use":
                    inp = block.get("input", {})
                    tool_calls.append(
                        {
                            "id": block["id"],
                            "type": "function",
                            "function": {
                                "name": block["name"],
                                "arguments": (
                                    inp if isinstance(inp, str) else json.dumps(inp)
                                ),
                            },
                        }
                    )

        assistant_msg: dict[str, Any] = {
            "role": "assistant",
            "content": "\n".join(text_parts) if text_parts else None,
        }

        if tool_calls:
            assistant_msg["tool_calls"] = tool_calls

        result.append(assistant_msg)

    # --------------------------------------------------------------------------
    # Tool Conversion: Internal → OpenAI
    # --------------------------------------------------------------------------

    def _convert_tools(self, tools: list[NormalizedTool]) -> list[dict[str, Any]]:
        return [
            {
                "type": "function",
                "function": {
                    "name": t.name,
                    "description": t.description,
                    "parameters": t.input_schema,
                },
            }
            for t in tools
        ]

    # --------------------------------------------------------------------------
    # Response Conversion: OpenAI → Internal
    # --------------------------------------------------------------------------

    def _convert_response(self, data: dict[str, Any]) -> CreateMessageResponse:
        choices = data.get("choices", [])
        if not choices:
            return CreateMessageResponse(
                content=[NormalizedResponseBlock(type="text", text="")],
                stop_reason="end_turn",
                usage=TokenUsageInfo(),
            )

        choice = choices[0]
        message = choice.get("message", {})
        content: list[NormalizedResponseBlock] = []

        # Add text content
        if message.get("content"):
            content.append(
                NormalizedResponseBlock(type="text", text=message["content"])
            )

        # Add tool calls
        for tc in message.get("tool_calls", []):
            func = tc.get("function", {})
            try:
                inp = json.loads(func.get("arguments", "{}"))
            except (json.JSONDecodeError, TypeError):
                inp = func.get("arguments", "")

            content.append(
                NormalizedResponseBlock(
                    type="tool_use",
                    id=tc.get("id", ""),
                    name=func.get("name", ""),
                    input=inp,
                )
            )

        if not content:
            content.append(NormalizedResponseBlock(type="text", text=""))

        stop_reason = self._map_finish_reason(choice.get("finish_reason", "stop"))

        usage_data = data.get("usage", {})
        return CreateMessageResponse(
            content=content,
            stop_reason=stop_reason,
            usage=TokenUsageInfo(
                input_tokens=usage_data.get("prompt_tokens", 0),
                output_tokens=usage_data.get("completion_tokens", 0),
            ),
        )

    @staticmethod
    def _map_finish_reason(reason: str) -> str:
        mapping = {
            "stop": "end_turn",
            "length": "max_tokens",
            "tool_calls": "tool_use",
        }
        return mapping.get(reason, reason)
