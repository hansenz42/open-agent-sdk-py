"""
Team Management Tools

TeamCreate, TeamDelete - Multi-agent team coordination.
Manages team composition and inter-agent messaging.
"""

from __future__ import annotations

from datetime import datetime, timezone

from open_agent_sdk.tools.types import define_tool

_team_store: dict[str, dict] = {}
_team_counter = 0


def get_all_teams() -> list[dict]:
    return list(_team_store.values())


def get_team(team_id: str) -> dict | None:
    return _team_store.get(team_id)


def clear_teams() -> None:
    global _team_counter
    _team_store.clear()
    _team_counter = 0


async def _team_create_call(input_data: dict, context) -> str:
    global _team_counter

    _team_counter += 1
    team_id = f"team_{_team_counter}"
    members = input_data.get("members") or []
    team = {
        "id": team_id,
        "name": input_data.get("name", ""),
        "members": members,
        "leader_id": "self",
        "task_description": input_data.get("task_description"),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "status": "active",
    }
    _team_store[team_id] = team
    return f'Team created: {team_id} "{team["name"]}" with {len(members)} members'


async def _team_delete_call(input_data: dict, context) -> str:
    team_id = input_data.get("id", "")
    team = _team_store.get(team_id)
    if not team:
        return f"Team not found: {team_id}"
    del _team_store[team_id]
    return f'Team disbanded: {team["name"]}'


TeamCreateTool = define_tool(
    name="TeamCreate",
    description=(
        "Create a multi-agent team for coordinated work. "
        "Assigns a lead and manages member composition."
    ),
    input_schema={
        "properties": {
            "name": {"type": "string", "description": "Team name"},
            "members": {
                "type": "array",
                "items": {"type": "string"},
                "description": "List of agent/teammate names",
            },
            "task_description": {
                "type": "string",
                "description": "Description of the team's mission",
            },
        },
        "required": ["name"],
    },
    is_read_only=False,
    is_concurrency_safe=False,
    call=_team_create_call,
)

TeamDeleteTool = define_tool(
    name="TeamDelete",
    description="Disband a team and clean up resources.",
    input_schema={
        "properties": {
            "id": {"type": "string", "description": "Team ID to disband"},
        },
        "required": ["id"],
    },
    is_read_only=False,
    is_concurrency_safe=False,
    call=_team_delete_call,
)
