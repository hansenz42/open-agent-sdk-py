"""
Session Storage & Management.

Persists conversation transcripts to disk for resumption.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

from pydantic import BaseModel, Field, TypeAdapter

from open_agent_sdk.types import ApiMessage


class SessionMetadata(BaseModel):
    id: str
    cwd: str = ""
    model: str = "claude-sonnet-4-6"
    createdAt: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    updatedAt: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    messageCount: int = 0
    summary: str | None = None


class SessionData(BaseModel):
    metadata: SessionMetadata
    messages: list[ApiMessage] = Field(default_factory=list)


_messages_adapter: TypeAdapter[list[ApiMessage]] = TypeAdapter(list[ApiMessage])


def _get_sessions_dir() -> str:
    home = os.environ.get("HOME") or os.environ.get("USERPROFILE") or "/tmp"
    return os.path.join(home, ".open-agent-sdk", "sessions")


def _get_session_path(session_id: str) -> str:
    return os.path.join(_get_sessions_dir(), session_id)


async def save_session(
    session_id: str,
    messages: list[ApiMessage],
    metadata: SessionMetadata | None = None,
) -> None:
    """Save session to disk."""
    meta = metadata or SessionMetadata(id=session_id)
    session_dir = _get_session_path(session_id)
    Path(session_dir).mkdir(parents=True, exist_ok=True)

    data = SessionData(
        metadata=SessionMetadata(
            id=session_id,
            cwd=meta.cwd or os.getcwd(),
            model=meta.model,
            createdAt=meta.createdAt,
            updatedAt=datetime.now(timezone.utc).isoformat(),
            messageCount=len(messages),
            summary=meta.summary,
        ),
        messages=messages,
    )

    transcript = os.path.join(session_dir, "transcript.json")
    with open(transcript, "w", encoding="utf-8") as f:
        json.dump(data.model_dump(mode="json"), f, indent=2, ensure_ascii=False)


async def load_session(session_id: str) -> SessionData | None:
    """Load session from disk."""
    try:
        transcript = os.path.join(_get_session_path(session_id), "transcript.json")
        with open(transcript, encoding="utf-8") as f:
            raw = json.load(f)
        return SessionData.model_validate(raw)
    except (FileNotFoundError, json.JSONDecodeError, Exception):
        return None


async def list_sessions() -> list[SessionMetadata]:
    """List all sessions."""
    sessions_dir = _get_sessions_dir()
    try:
        entries = os.listdir(sessions_dir)
    except FileNotFoundError:
        return []

    sessions: list[SessionMetadata] = []
    for entry in entries:
        data = await load_session(entry)
        if data is not None:
            sessions.append(data.metadata)

    sessions.sort(key=lambda s: s.updatedAt, reverse=True)
    return sessions


async def fork_session(
    source_session_id: str,
    new_session_id: str | None = None,
) -> str | None:
    """Fork a session (create a copy with a new ID)."""
    import uuid as _uuid

    data = await load_session(source_session_id)
    if data is None:
        return None

    fork_id = new_session_id or str(_uuid.uuid4())

    await save_session(
        fork_id,
        data.messages,
        SessionMetadata(
            id=fork_id,
            cwd=data.metadata.cwd,
            model=data.metadata.model,
            createdAt=datetime.now(timezone.utc).isoformat(),
            summary=f"Forked from session {source_session_id}",
        ),
    )
    return fork_id
