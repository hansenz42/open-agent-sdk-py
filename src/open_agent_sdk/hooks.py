"""
Hook System.

Lifecycle hooks for intercepting agent behavior.
"""

from __future__ import annotations

import asyncio
import subprocess
from dataclasses import dataclass, field
from collections.abc import Awaitable, Callable
from typing import Any

from pydantic import BaseModel


class PermissionUpdate(BaseModel):
    mode: str


class Notification(BaseModel):
    type: str = "info"
    message: str


HOOK_EVENTS = (
    "PreToolUse",
    "PostToolUse",
    "PostToolUseFailure",
    "SessionStart",
    "SessionEnd",
    "Stop",
    "SubagentStart",
    "SubagentStop",
    "UserPromptSubmit",
    "PermissionRequest",
    "PermissionDenied",
    "TaskCreated",
    "TaskCompleted",
    "ConfigChange",
    "CwdChanged",
    "FileChanged",
    "Notification",
    "PreCompact",
    "PostCompact",
    "TeammateIdle",
)

HookEvent = str  # one of HOOK_EVENTS


@dataclass
class HookInput:
    event: str
    tool_name: str | None = None
    tool_input: Any = None
    tool_output: Any = None
    tool_use_id: str | None = None
    session_id: str | None = None
    cwd: str | None = None
    error: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass
class HookOutput:
    message: str | None = None
    permission_update: PermissionUpdate | None = None
    block: bool = False
    notification: Notification | None = None


@dataclass
class HookDefinition:
    command: str | None = None
    handler: Callable[[HookInput], Awaitable[HookOutput | None]] | None = None
    matcher: str | None = None
    timeout: int = 30000


class HookRegistry:
    """Hook registry for managing and executing hooks."""

    def __init__(self) -> None:
        self._hooks: dict[str, list[HookDefinition]] = {}

    def register_from_config(self, config: dict[str, list[dict[str, Any]]]) -> None:
        for event, definitions in config.items():
            if event not in HOOK_EVENTS:
                continue
            existing = self._hooks.get(event, [])
            for defn in definitions:
                existing.append(
                    HookDefinition(
                        command=defn.get("command"),
                        matcher=defn.get("matcher"),
                        timeout=defn.get("timeout", 30000),
                    )
                )
            self._hooks[event] = existing

    def register(self, event: str, definition: HookDefinition) -> None:
        existing = self._hooks.get(event, [])
        existing.append(definition)
        self._hooks[event] = existing

    async def execute(self, event: str, hook_input: HookInput) -> list[HookOutput]:
        definitions = self._hooks.get(event, [])
        results: list[HookOutput] = []

        for defn in definitions:
            # Check matcher for tool-specific hooks
            if defn.matcher and hook_input.tool_name:
                import re

                if not re.search(defn.matcher, hook_input.tool_name):
                    continue

            if defn.handler:
                try:
                    output = await asyncio.wait_for(
                        defn.handler(hook_input),
                        timeout=defn.timeout / 1000,
                    )
                    if output:
                        results.append(output)
                except asyncio.TimeoutError:
                    results.append(HookOutput(message=f"Hook timed out for {event}"))
                except Exception as e:
                    results.append(HookOutput(message=f"Hook error: {e}"))

            elif defn.command:
                try:
                    proc = subprocess.run(
                        defn.command,
                        shell=True,
                        capture_output=True,
                        text=True,
                        timeout=defn.timeout / 1000,
                    )
                    if proc.stdout.strip():
                        results.append(HookOutput(message=proc.stdout.strip()))
                except subprocess.TimeoutExpired:
                    results.append(
                        HookOutput(message=f"Hook command timed out for {event}")
                    )
                except Exception as e:
                    results.append(HookOutput(message=f"Hook command error: {e}"))

        return results
