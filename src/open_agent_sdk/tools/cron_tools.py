"""
Cron/Scheduling Tools

CronCreate, CronDelete, CronList - Schedule recurring tasks.
RemoteTrigger - Manage remote scheduled agent triggers.
"""

from __future__ import annotations

from datetime import datetime, timezone

from pydantic import BaseModel, Field

from open_agent_sdk.tools.types import define_tool


class CronRecord(BaseModel):
    id: str
    name: str
    schedule: str
    command: str
    enabled: bool = True
    created_at: str = ""
    last_run_at: str | None = None
    next_run_at: str | None = None


_cron_store: dict[str, CronRecord] = {}
_cron_counter = 0


def get_all_cron_jobs() -> list[CronRecord]:
    return list(_cron_store.values())


def clear_cron_jobs() -> None:
    global _cron_counter
    _cron_store.clear()
    _cron_counter = 0


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class CronCreateInput(BaseModel):
    name: str = Field(description="Job name")
    schedule: str = Field(
        description='Cron expression (e.g. "*/5 * * * *" for every 5 minutes)'
    )
    command: str = Field(description="Command or prompt to execute")


class CronDeleteInput(BaseModel):
    id: str = Field(description="Cron job ID to delete")


class CronListInput(BaseModel):
    pass


class RemoteTriggerInput(BaseModel):
    action: str = Field(
        description="Operation to perform: list, get, create, update, run"
    )
    id: str | None = Field(default=None, description="Trigger ID (for get/update/run)")
    name: str | None = Field(default=None, description="Trigger name (for create)")
    schedule: str | None = Field(
        default=None, description="Cron schedule (for create/update)"
    )
    prompt: str | None = Field(
        default=None, description="Agent prompt (for create/update)"
    )


async def _cron_create_call(input_data: CronCreateInput, context) -> str:
    global _cron_counter

    _cron_counter += 1
    job_id = f"cron_{_cron_counter}"
    job = CronRecord(
        id=job_id,
        name=input_data.name,
        schedule=input_data.schedule,
        command=input_data.command,
        created_at=_now(),
    )
    _cron_store[job_id] = job
    return f'Cron job created: {job_id} "{job.name}" schedule="{job.schedule}"'


async def _cron_delete_call(input_data: CronDeleteInput, context) -> str:
    if input_data.id not in _cron_store:
        return f"Cron job not found: {input_data.id}"
    del _cron_store[input_data.id]
    return f"Cron job deleted: {input_data.id}"


async def _cron_list_call(input_data: CronListInput, context) -> str:
    jobs = get_all_cron_jobs()
    if not jobs:
        return "No cron jobs scheduled."
    lines = []
    for j in jobs:
        enabled = "\u2713" if j.enabled else "\u2717"
        cmd_preview = j.command[:50]
        lines.append(
            f'[{j.id}] {enabled} "{j.name}" schedule="{j.schedule}"'
            f' command="{cmd_preview}"'
        )
    return "\n".join(lines)


async def _remote_trigger_call(input_data: RemoteTriggerInput, context) -> str:
    return (
        f"RemoteTrigger {input_data.action}: This feature requires a connected remote backend. "
        "In standalone SDK mode, use CronCreate/CronList/CronDelete for local scheduling."
    )


CronCreateTool = define_tool(
    name="CronCreate",
    description=(
        "Create a scheduled recurring task (cron job). "
        "Supports cron expressions for scheduling."
    ),
    input_schema=CronCreateInput,
    is_read_only=False,
    is_concurrency_safe=True,
    call=_cron_create_call,
)

CronDeleteTool = define_tool(
    name="CronDelete",
    description="Delete a scheduled cron job.",
    input_schema=CronDeleteInput,
    is_read_only=False,
    is_concurrency_safe=True,
    call=_cron_delete_call,
)

CronListTool = define_tool(
    name="CronList",
    description="List all scheduled cron jobs.",
    input_schema=CronListInput,
    is_read_only=True,
    is_concurrency_safe=True,
    call=_cron_list_call,
)

RemoteTriggerTool = define_tool(
    name="RemoteTrigger",
    description=(
        "Manage remote scheduled agent triggers. "
        "Supports list, get, create, update, and run operations."
    ),
    input_schema=RemoteTriggerInput,
    is_read_only=False,
    is_concurrency_safe=True,
    call=_remote_trigger_call,
)
