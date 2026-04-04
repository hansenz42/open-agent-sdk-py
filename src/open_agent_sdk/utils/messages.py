"""
Message Utilities.

Message normalization for API calls.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from open_agent_sdk.types import AssistantMessage, TokenUsage, UserMessage


def create_user_message(
    content: str | list[dict[str, Any]],
    msg_uuid: str | None = None,
) -> UserMessage:
    from open_agent_sdk.types import ConversationMessage

    return UserMessage(
        message=ConversationMessage(role="user", content=content),
        uuid=msg_uuid or str(uuid.uuid4()),
        timestamp=datetime.now(timezone.utc).isoformat(),
    )


def create_assistant_message(
    content: list[dict[str, Any]],
    usage: TokenUsage | None = None,
) -> AssistantMessage:
    return AssistantMessage(
        message={"role": "assistant", "content": content},
        uuid=str(uuid.uuid4()),
        timestamp=datetime.now(timezone.utc).isoformat(),
        usage=usage,
    )


def normalize_messages_for_api(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Normalize messages for the LLM API.

    Ensures alternating user/assistant messages and fixes tool result pairing.
    """
    normalized: list[dict[str, Any]] = []

    for msg in messages:
        same_role = (
            normalized
            and normalized[-1].get("role") == msg.get("role")
            and msg.get("role") == "user"
        )
        if same_role:
            last = normalized[-1]
            last_content = last.get("content", "")
            new_content = msg.get("content", "")
            if isinstance(last_content, str):
                last_content = [{"type": "text", "text": last_content}]
            if isinstance(new_content, str):
                new_content = [{"type": "text", "text": new_content}]
            normalized[-1] = {"role": "user", "content": last_content + new_content}
            continue
        normalized.append({**msg})

    return _fix_tool_result_pairing(normalized)


def _fix_tool_result_pairing(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Ensure every tool_result has a matching tool_use in the previous assistant message."""
    result: list[dict[str, Any]] = []

    for _i, msg in enumerate(messages):
        content = msg.get("content")
        if msg.get("role") != "user" or not isinstance(content, list):
            result.append(msg)
            continue

        # Check for orphaned tool_results
        tool_results = [
            b for b in content if isinstance(b, dict) and b.get("type") == "tool_result"
        ]
        if not tool_results:
            result.append(msg)
            continue

        # Find the previous assistant message
        prev_assistant = None
        for j in range(len(result) - 1, -1, -1):
            if result[j].get("role") == "assistant":
                prev_assistant = result[j]
                break

        if prev_assistant is None:
            result.append(msg)
            continue

        prev_content = prev_assistant.get("content", [])
        if not isinstance(prev_content, list):
            result.append(msg)
            continue

        tool_use_ids = {
            b.get("id")
            for b in prev_content
            if isinstance(b, dict) and b.get("type") == "tool_use"
        }

        # Filter out orphaned tool_results
        filtered = [
            b
            for b in content
            if not (isinstance(b, dict) and b.get("type") == "tool_result")
            or (isinstance(b, dict) and b.get("tool_use_id") in tool_use_ids)
        ]

        if filtered:
            result.append({**msg, "content": filtered})
        # else: skip empty message

    return result
