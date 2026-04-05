"""
Skill Tool.

Allows the model to invoke registered skills by name.
"""

from __future__ import annotations

import json
from typing import Any

from open_agent_sdk.skills.registry import get_all_skills, get_skill
from open_agent_sdk.skills.types import SkillResult
from open_agent_sdk.tools.types import ToolResult as ToolResultType


def _build_skill_list() -> str:
    """Build enumeration of available skills for the tool description."""
    skills = get_all_skills()
    if not skills:
        return "No skills are currently registered."
    lines: list[str] = []
    for s in skills:
        aliases = f" (aliases: {', '.join(s.aliases)})" if s.aliases else ""
        lines.append(f"- {s.name}{aliases}: {s.description}")
    return "\n".join(lines)


async def handle_skill_tool(
    input_data: dict[str, Any], context: Any = None
) -> ToolResultType:
    """Handle skill tool invocation."""
    skill_name = input_data.get("skill_name", "")
    args = input_data.get("args", "")

    skill = get_skill(skill_name)
    if not skill:
        all_names = [s.name for s in get_all_skills()]
        return ToolResultType(
            content=json.dumps(
                {
                    "success": False,
                    "error": f"Unknown skill: '{skill_name}'. Available: {', '.join(all_names)}",
                }
            ),
            is_error=True,
        )

    try:
        blocks = await skill.get_prompt(args, context)

        # For inline skills, the prompt is injected into the conversation
        text_parts: list[str] = []
        for block in blocks:
            if isinstance(block, dict) and block.get("type") == "text":
                text_parts.append(block.get("text", ""))

        combined = "\n\n".join(text_parts)
        result = SkillResult(
            success=True,
            skill_name=skill.name,
            status="inline" if skill.context == "inline" else "forked",
            allowed_tools=(
                [t for t in skill.allowed_tools] if skill.allowed_tools else None
            ),
            model=skill.model,
            result=combined,
        )

        return ToolResultType(
            content=json.dumps(
                {
                    "success": result.success,
                    "skill": result.skill_name,
                    "status": result.status,
                    "instructions": result.result,
                    "allowed_tools": result.allowed_tools,
                    "model": result.model,
                }
            ),
        )
    except Exception as exc:
        return ToolResultType(
            content=json.dumps(
                {"success": False, "error": f"Skill execution failed: {exc}"}
            ),
            is_error=True,
        )


def get_skill_tool():
    """Lazy factory to build the SkillTool definition (avoids import-time issues)."""
    from open_agent_sdk.types import ToolDefinition, ToolInputSchema

    return ToolDefinition(
        name="Skill",
        description=(
            "Invoke a registered skill by name. Skills are reusable prompt templates "
            "that extend your capabilities.\n\n"
            "Available skills:\n" + _build_skill_list()
        ),
        input_schema=ToolInputSchema(
            properties={
                "skill_name": {
                    "type": "string",
                    "description": "The name of the skill to invoke.",
                },
                "args": {
                    "type": "string",
                    "description": "Arguments to pass to the skill (free-form text).",
                    "default": "",
                },
            },
            required=["skill_name"],
        ),
        call=handle_skill_tool,
    )
