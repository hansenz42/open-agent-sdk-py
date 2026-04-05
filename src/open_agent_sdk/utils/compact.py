"""
Context Compression / Auto-Compaction.

Summarizes long conversation histories when context window fills up.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from open_agent_sdk.utils.tokens import (
    estimate_messages_tokens,
    get_auto_compact_threshold,
)


@dataclass
class AutoCompactState:
    compacted: bool = False
    turn_counter: int = 0
    consecutive_failures: int = 0


def create_auto_compact_state() -> AutoCompactState:
    return AutoCompactState()


def should_auto_compact(
    messages: list[dict[str, Any]],
    model: str,
    state: AutoCompactState,
) -> bool:
    """Check if auto-compaction should trigger."""
    if state.consecutive_failures >= 3:
        return False
    estimated_tokens = estimate_messages_tokens(messages)
    threshold = get_auto_compact_threshold(model)
    return estimated_tokens >= threshold


async def compact_conversation(
    provider: Any,  # LLMProvider
    model: str,
    messages: list[dict[str, Any]],
    state: AutoCompactState,
) -> tuple[list[dict[str, Any]], str, AutoCompactState]:
    """Compact conversation by summarizing with the LLM.

    Returns (compacted_messages, summary, new_state).
    """
    try:
        from open_agent_sdk.providers.types import (
            CreateMessageParams,
            NormalizedMessageParam,
        )

        stripped = _strip_images_from_messages(messages)
        compaction_prompt = _build_compaction_prompt(stripped)

        params = CreateMessageParams(
            model=model,
            max_tokens=8192,
            system=(
                "You are a conversation summarizer. Create a detailed summary of the "
                "conversation that preserves all important context, decisions made, "
                "files modified, tool outputs, and current state. The summary should "
                "allow the conversation to continue seamlessly."
            ),
            messages=[
                NormalizedMessageParam(
                    role="user",
                    content=compaction_prompt,
                )
            ],
        )

        response = await provider.create_message(params)

        summary_parts: list[str] = []
        for block in response.content:
            if block.type == "text" and block.text:
                summary_parts.append(block.text)
        summary = "\n".join(summary_parts)

        compacted_messages: list[dict[str, Any]] = [
            {
                "role": "user",
                "content": (
                    f"[Previous conversation summary]\n\n{summary}\n\n"
                    "[End of summary - conversation continues below]"
                ),
            },
            {
                "role": "assistant",
                "content": (
                    "I understand the context from the previous conversation. "
                    "I'll continue from where we left off."
                ),
            },
        ]

        new_state = AutoCompactState(
            compacted=True,
            turn_counter=state.turn_counter,
            consecutive_failures=0,
        )
        return compacted_messages, summary, new_state

    except Exception:
        new_state = AutoCompactState(
            compacted=state.compacted,
            turn_counter=state.turn_counter,
            consecutive_failures=state.consecutive_failures + 1,
        )
        return messages, "", new_state


def _strip_images_from_messages(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    result = []
    for msg in messages:
        content = msg.get("content")
        if isinstance(content, str):
            result.append(msg)
        elif isinstance(content, list):
            filtered = [
                b
                for b in content
                if not (isinstance(b, dict) and b.get("type") == "image")
            ]
            result.append(
                {
                    **msg,
                    "content": (
                        filtered if filtered else "[content removed for compaction]"
                    ),
                }
            )
        else:
            result.append(msg)
    return result


def _build_compaction_prompt(messages: list[dict[str, Any]]) -> str:
    parts = ["Please summarize this conversation:\n"]
    for msg in messages:
        role = "User" if msg.get("role") == "user" else "Assistant"
        content = msg.get("content", "")
        if isinstance(content, str):
            parts.append(f"{role}: {content[:5000]}")
        elif isinstance(content, list):
            texts: list[str] = []
            for block in content:
                if isinstance(block, dict):
                    if block.get("type") == "text":
                        texts.append(str(block.get("text", ""))[:3000])
                    elif block.get("type") == "tool_use":
                        texts.append(f"[Tool: {block.get('name', '')}]")
                    elif block.get("type") == "tool_result":
                        c = block.get("content", "[tool result]")
                        if isinstance(c, str):
                            texts.append(f"[Tool Result: {c[:1000]}]")
                        else:
                            texts.append("[Tool Result]")
            if texts:
                parts.append(f"{role}: {chr(10).join(texts)}")
    return "\n\n".join(parts)


def micro_compact_messages(
    messages: list[dict[str, Any]],
    max_tool_result_chars: int = 50000,
) -> list[dict[str, Any]]:
    """Truncate large tool results to fit within token budgets."""
    result = []
    for msg in messages:
        content = msg.get("content")
        if not isinstance(content, list):
            result.append(msg)
            continue

        new_content = []
        for block in content:
            if (
                isinstance(block, dict)
                and block.get("type") == "tool_result"
                and isinstance(block.get("content"), str)
                and len(block["content"]) > max_tool_result_chars
            ):
                half = max_tool_result_chars // 2
                truncated = (
                    block["content"][:half]
                    + "\n...(truncated)...\n"
                    + block["content"][-half:]
                )
                new_content.append({**block, "content": truncated})
            else:
                new_content.append(block)
        result.append({**msg, "content": new_content})
    return result
