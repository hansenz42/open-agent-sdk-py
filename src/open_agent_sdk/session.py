"""
Session Storage & Management.

Persists conversation transcripts to disk for resumption.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _get_sessions_dir() -> str:
    home = os.environ.get("HOME") or os.environ.get("USERPROFILE") or "/tmp"
    return os.path.join(home, ".open-agent-sdk", "sessions")


def _get_session_path(session_id: str) -> str:
    return os.path.join(_get_sessions_dir(), session_id)


async def save_session(
    session_id: str,
    messages: list[dict[str, Any]],
    metadata: dict[str, Any] | None = None,
) -> None:
    """Save session to disk."""
    meta = metadata or {}
    session_dir = _get_session_path(session_id)
    Path(session_dir).mkdir(parents=True, exist_ok=True)

    data = {
        "metadata": {
            "id": session_id,
            "cwd": meta.get("cwd", os.getcwd()),
            "model": meta.get("model", "claude-sonnet-4-6"),
            "createdAt": meta.get("createdAt", datetime.now(timezone.utc).isoformat()),
            "updatedAt": datetime.now(timezone.utc).isoformat(),
            "messageCount": len(messages),
            "summary": meta.get("summary"),
        },
        "messages": messages,
    }

    transcript = os.path.join(session_dir, "transcript.json")
    with open(transcript, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


async def load_session(session_id: str) -> dict[str, Any] | None:
    """Load session from disk."""
    try:
        transcript = os.path.join(_get_session_path(session_id), "transcript.json")
        with open(transcript, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return None


async def list_sessions() -> list[dict[str, Any]]:
    """List all sessions."""
    sessions_dir = _get_sessions_dir()
    try:
        entries = os.listdir(sessions_dir)
    except FileNotFoundError:
        return []

    sessions: list[dict[str, Any]] = []
    for entry in entries:
        data = await load_session(entry)
        if data and "metadata" in data:
            sessions.append(data["metadata"])

    sessions.sort(key=lambda s: s.get("updatedAt", ""), reverse=True)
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
        data.get("messages", []),
        {
            **data.get("metadata", {}),
            "id": fork_id,
            "createdAt": datetime.now(timezone.utc).isoformat(),
            "summary": f"Forked from session {source_session_id}",
        },
    )
    return fork_id
