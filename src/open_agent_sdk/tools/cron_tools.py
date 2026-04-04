"""
Cron/Scheduling Tools

CronCreate, CronDelete, CronList - Schedule recurring tasks.
RemoteTrigger - Manage remote scheduled agent triggers.
"""

from __future__ import annotations

from datetime import datetime, timezone

from open_agent_sdk.tools.types import define_tool

_cron_store: dict[str, dict] = {}
_cron_counter = 0


def get_all_cron_jobs() -> list[dict]:
    return list(_cron_store.values())


def clear_cron_jobs() -> None:
    global _cron_counter
    _cron_store.clear()
    _cron_counter = 0


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


async def _cron_create_call(input_data: dict, context) -> str:
    global _cron_counter

    _cron_counter += 1
    job_id = f"cron_{_cron_counter}"
    job = {
        "id": job_id,
        "name": input_data.get("name", ""),
        "schedule": input_data.get("schedule", ""),
        "command": input_data.get("command", ""),
        "enabled": True,
        "created_at": _now(),
        "last_run_at": None,
        "next_run_at": None,
    }
    _cron_store[job_id] = job
    return f'Cron job created: {job_id} "{job["name"]}" schedule="{job["schedule"]}"'


async def _cron_delete_call(input_data: dict, context) -> str:
    job_id = input_data.get("id", "")
    if job_id not in _cron_store:
        return f"Cron job not found: {job_id}"
    del _cron_store[job_id]
    return f"Cron job deleted: {job_id}"


async def _cron_list_call(input_data: dict, context) -> str:
    jobs = get_all_cron_jobs()
    if not jobs:
        return "No cron jobs scheduled."
    lines = []
    for j in jobs:
        enabled = "\u2713" if j["enabled"] else "\u2717"
        cmd_preview = j["command"][:50]
        lines.append(
            f'[{j["id"]}] {enabled} "{j["name"]}" schedule="{j["schedule"]}"'
            f' command="{cmd_preview}"'
        )
    return "\n".join(lines)


async def _remote_trigger_call(input_data: dict, context) -> str:
    action = input_data.get("action", "")
    return (
        f"RemoteTrigger {action}: This feature requires a connected remote backend. "
        "In standalone SDK mode, use CronCreate/CronList/CronDelete for local scheduling."
    )


CronCreateTool = define_tool(
    name="CronCreate",
    description=(
        "Create a scheduled recurring task (cron job). "
        "Supports cron expressions for scheduling."
    ),
    input_schema={
        "properties": {
            "name": {"type": "string", "description": "Job name"},
            "schedule": {
                "type": "string",
                "description": 'Cron expression (e.g., "*/5 * * * *" for every 5 minutes)',
            },
            "command": {
                "type": "string",
                "description": "Command or prompt to execute",
            },
        },
        "required": ["name", "schedule", "command"],
    },
    is_read_only=False,
    is_concurrency_safe=True,
    call=_cron_create_call,
)

CronDeleteTool = define_tool(
    name="CronDelete",
    description="Delete a scheduled cron job.",
    input_schema={
        "properties": {
            "id": {"type": "string", "description": "Cron job ID to delete"},
        },
        "required": ["id"],
    },
    is_read_only=False,
    is_concurrency_safe=True,
    call=_cron_delete_call,
)

CronListTool = define_tool(
    name="CronList",
    description="List all scheduled cron jobs.",
    input_schema={"properties": {}},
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
    input_schema={
        "properties": {
            "action": {
                "type": "string",
                "enum": ["list", "get", "create", "update", "run"],
                "description": "Operation to perform",
            },
            "id": {
                "type": "string",
                "description": "Trigger ID (for get/update/run)",
            },
            "name": {
                "type": "string",
                "description": "Trigger name (for create)",
            },
            "schedule": {
                "type": "string",
                "description": "Cron schedule (for create/update)",
            },
            "prompt": {
                "type": "string",
                "description": "Agent prompt (for create/update)",
            },
        },
        "required": ["action"],
    },
    is_read_only=False,
    is_concurrency_safe=True,
    call=_remote_trigger_call,
)
