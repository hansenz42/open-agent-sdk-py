"""
SendMessageTool - Inter-agent messaging

Supports plain text and structured protocol messages
between teammates in a multi-agent setup.
"""

from __future__ import annotations

from datetime import datetime, timezone

from pydantic import BaseModel, Field

from open_agent_sdk.tools.types import define_tool


class MailboxMessage(BaseModel):
    from_agent: str
    to: str
    content: str
    timestamp: str
    type: str = "text"


_mailboxes: dict[str, list[MailboxMessage]] = {}


def read_mailbox(agent_name: str) -> list[MailboxMessage]:
    """Read (and clear) messages from a mailbox."""
    messages = _mailboxes.get(agent_name, [])
    _mailboxes[agent_name] = []
    return messages


def write_to_mailbox(agent_name: str, message: MailboxMessage) -> None:
    """Write a message to a mailbox."""
    if agent_name not in _mailboxes:
        _mailboxes[agent_name] = []
    _mailboxes[agent_name].append(message)


def clear_mailboxes() -> None:
    """Clear all mailboxes."""
    _mailboxes.clear()


class SendMessageInput(BaseModel):
    to: str = Field(description='Recipient agent name or ID. Use "*" for broadcast.')
    content: str = Field(description="Message content")
    type: str = Field(
        default="text",
        description="Message type: text, shutdown_request, shutdown_response, plan_approval_response",
    )


async def _send_message_call(input_data: SendMessageInput, context) -> str:
    to = input_data.to
    content = input_data.content
    msg_type = input_data.type
    now = datetime.now(timezone.utc).isoformat()

    if to == "*":
        for name in list(_mailboxes.keys()):
            write_to_mailbox(
                name,
                MailboxMessage(
                    from_agent="self",
                    to=name,
                    content=content,
                    timestamp=now,
                    type=msg_type,
                ),
            )
        return "Message broadcast to all agents"

    write_to_mailbox(
        to,
        MailboxMessage(
            from_agent="self", to=to, content=content, timestamp=now, type=msg_type
        ),
    )
    return f"Message sent to {to}"


SendMessageTool = define_tool(
    name="SendMessage",
    description=(
        "Send a message to another agent or teammate. "
        "Supports plain text and structured protocol messages."
    ),
    input_schema=SendMessageInput,
    is_read_only=False,
    is_concurrency_safe=True,
    call=_send_message_call,
)
