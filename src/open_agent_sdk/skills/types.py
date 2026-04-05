"""
Skill System Types.

Skills are reusable prompt templates that extend agent capabilities.
They can be invoked by the model via the Skill tool or by users.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable, Literal, Union


SkillContentBlock = Union[
    dict[str, Any],  # {"type": "text", "text": str} or {"type": "image", "source": ...}
]


@dataclass
class SkillDefinition:
    """Bundled skill definition."""

    name: str
    description: str
    get_prompt: Callable[[str, Any], Awaitable[list[SkillContentBlock]]]
    aliases: list[str] | None = None
    when_to_use: str | None = None
    argument_hint: str | None = None
    allowed_tools: list[str] | None = None
    model: str | None = None
    user_invocable: bool = True
    is_enabled: Callable[[], bool] | None = None
    hooks: dict[str, Any] | None = None
    context: Literal["inline", "fork"] = "inline"
    agent: str | None = None


@dataclass
class SkillResult:
    """Result of executing a skill."""

    success: bool
    skill_name: str
    status: Literal["inline", "forked"]
    allowed_tools: list[str] | None = None
    model: str | None = None
    result: str | None = None
    error: str | None = None
