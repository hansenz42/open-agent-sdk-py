"""
Message Utilities.

Message normalization for API calls.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from open_agent_sdk.types import (
    ApiAssistantContent,
    ApiMessage,
    AssistantMessage,
    ContentBlock,
    TextContentBlock,
    TokenUsage,
    ToolResultContentBlock,
    ToolUseContentBlock,
    UserMessage,
)


def create_user_message(
    content: str | list[ContentBlock],
    msg_uuid: str | None = None,
) -> UserMessage:
    from open_agent_sdk.types import ConversationMessage

    return UserMessage(
        message=ConversationMessage(role="user", content=content),
        uuid=msg_uuid or str(uuid.uuid4()),
        timestamp=datetime.now(timezone.utc).isoformat(),
    )


def create_assistant_message(
    content: list[ContentBlock],
    usage: TokenUsage | None = None,
) -> AssistantMessage:
    return AssistantMessage(
        message=ApiAssistantContent(role="assistant", content=content),
        uuid=str(uuid.uuid4()),
        timestamp=datetime.now(timezone.utc).isoformat(),
        usage=usage,
    )


def normalize_messages_for_api(messages: list[ApiMessage]) -> list[ApiMessage]:
    """Normalize messages for the LLM API.

    Ensures alternating user/assistant messages and fixes tool result pairing.
    """
    normalized: list[ApiMessage] = []

    for msg in messages:
        same_role = (
            normalized and normalized[-1].role == msg.role and msg.role == "user"
        )
        if same_role:
            last = normalized[-1]
            lc: list[ContentBlock] = (
                [TextContentBlock(text=last.content)]
                if isinstance(last.content, str)
                else list(last.content)
            )
            nc: list[ContentBlock] = (
                [TextContentBlock(text=msg.content)]
                if isinstance(msg.content, str)
                else list(msg.content)
            )
            normalized[-1] = ApiMessage(role="user", content=lc + nc)
            continue
        normalized.append(msg)

    return _fix_tool_result_pairing(normalized)


def _fix_tool_result_pairing(messages: list[ApiMessage]) -> list[ApiMessage]:
    """Ensure every tool_result has a matching tool_use in the previous assistant message."""
    result: list[ApiMessage] = []

    for msg in messages:
        content = msg.content
        if msg.role != "user" or not isinstance(content, list):
            result.append(msg)
            continue

        # Check for orphaned tool_results
        tool_results = [b for b in content if isinstance(b, ToolResultContentBlock)]
        if not tool_results:
            result.append(msg)
            continue

        # Find the previous assistant message
        prev_assistant: ApiMessage | None = None
        for j in range(len(result) - 1, -1, -1):
            if result[j].role == "assistant":
                prev_assistant = result[j]
                break

        if prev_assistant is None:
            result.append(msg)
            continue

        prev_content = prev_assistant.content
        if not isinstance(prev_content, list):
            result.append(msg)
            continue

        tool_use_ids = {
            b.id for b in prev_content if isinstance(b, ToolUseContentBlock)
        }

        # Filter out orphaned tool_results
        filtered = [
            b
            for b in content
            if not isinstance(b, ToolResultContentBlock)
            or b.tool_use_id in tool_use_ids
        ]

        if filtered:
            result.append(ApiMessage(role="user", content=filtered))
        # else: skip empty message

    return result
