"""
Team Management Tools

TeamCreate, TeamDelete - Multi-agent team coordination.
Manages team composition and inter-agent messaging.
"""

from __future__ import annotations

from datetime import datetime, timezone

from pydantic import BaseModel, Field

from open_agent_sdk.tools.types import define_tool


class TeamRecord(BaseModel):
    id: str
    name: str
    members: list[str] = []
    leader_id: str = "self"
    task_description: str | None = None
    created_at: str = ""
    status: str = "active"


_team_store: dict[str, TeamRecord] = {}
_team_counter = 0


def get_all_teams() -> list[TeamRecord]:
    return list(_team_store.values())


def get_team(team_id: str) -> TeamRecord | None:
    return _team_store.get(team_id)


def clear_teams() -> None:
    global _team_counter
    _team_store.clear()
    _team_counter = 0


class TeamCreateInput(BaseModel):
    name: str = Field(description="Team name")
    members: list[str] = Field(
        default_factory=list, description="List of agent/teammate names"
    )
    task_description: str | None = Field(
        default=None, description="Description of the team's mission"
    )


class TeamDeleteInput(BaseModel):
    id: str = Field(description="Team ID to disband")


async def _team_create_call(input_data: TeamCreateInput, context) -> str:
    global _team_counter

    _team_counter += 1
    team_id = f"team_{_team_counter}"
    team = TeamRecord(
        id=team_id,
        name=input_data.name,
        members=input_data.members,
        task_description=input_data.task_description,
        created_at=datetime.now(timezone.utc).isoformat(),
    )
    _team_store[team_id] = team
    return f'Team created: {team_id} "{team.name}" with {len(team.members)} members'


async def _team_delete_call(input_data: TeamDeleteInput, context) -> str:
    team = _team_store.get(input_data.id)
    if not team:
        return f"Team not found: {input_data.id}"
    del _team_store[input_data.id]
    return f"Team disbanded: {team.name}"


TeamCreateTool = define_tool(
    name="TeamCreate",
    description=(
        "Create a multi-agent team for coordinated work. "
        "Assigns a lead and manages member composition."
    ),
    input_schema=TeamCreateInput,
    is_read_only=False,
    is_concurrency_safe=False,
    call=_team_create_call,
)

TeamDeleteTool = define_tool(
    name="TeamDelete",
    description="Disband a team and clean up resources.",
    input_schema=TeamDeleteInput,
    is_read_only=False,
    is_concurrency_safe=False,
    call=_team_delete_call,
)
