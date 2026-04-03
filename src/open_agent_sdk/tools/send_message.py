"""
SendMessageTool - Inter-agent messaging

Supports plain text and structured protocol messages
between teammates in a multi-agent setup.
"""

from __future__ import annotations

from datetime import datetime, timezone

from open_agent_sdk.tools.types import define_tool

_mailboxes: dict[str, list[dict]] = {}


def read_mailbox(agent_name: str) -> list[dict]:
    """Read (and clear) messages from a mailbox."""
    messages = _mailboxes.get(agent_name, [])
    _mailboxes[agent_name] = []
    return messages


def write_to_mailbox(agent_name: str, message: dict) -> None:
    """Write a message to a mailbox."""
    if agent_name not in _mailboxes:
        _mailboxes[agent_name] = []
    _mailboxes[agent_name].append(message)


def clear_mailboxes() -> None:
    """Clear all mailboxes."""
    _mailboxes.clear()


async def _send_message_call(input_data: dict, context) -> str:
    to = input_data.get("to", "")
    content = input_data.get("content", "")
    msg_type = input_data.get("type", "text")

    message = {
        "from": "self",
        "to": to,
        "content": content,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "type": msg_type,
    }

    if to == "*":
        for name in list(_mailboxes.keys()):
            write_to_mailbox(name, {**message, "to": name})
        return "Message broadcast to all agents"

    write_to_mailbox(to, message)
    return f"Message sent to {to}"


SendMessageTool = define_tool(
    name="SendMessage",
    description=(
        "Send a message to another agent or teammate. "
        "Supports plain text and structured protocol messages."
    ),
    input_schema={
        "properties": {
            "to": {
                "type": "string",
                "description": 'Recipient agent name or ID. Use "*" for broadcast.',
            },
            "content": {"type": "string", "description": "Message content"},
            "type": {
                "type": "string",
                "enum": [
                    "text",
                    "shutdown_request",
                    "shutdown_response",
                    "plan_approval_response",
                ],
                "description": "Message type (default: text)",
            },
        },
        "required": ["to", "content"],
    },
    is_read_only=False,
    is_concurrency_safe=True,
    call=_send_message_call,
)
