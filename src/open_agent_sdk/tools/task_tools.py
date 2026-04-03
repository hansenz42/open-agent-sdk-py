"""
Task Management Tools

TaskCreate, TaskList, TaskUpdate, TaskGet, TaskStop, TaskOutput

Provides in-memory task tracking for agent coordination.
Tasks persist across turns within a session.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone

from open_agent_sdk.tools.types import define_tool

_task_store: dict[str, dict] = {}
_task_counter = 0

_VALID_STATUS = {"pending", "in_progress", "completed", "failed", "cancelled"}


def get_all_tasks() -> list[dict]:
    return list(_task_store.values())


def get_task(task_id: str) -> dict | None:
    return _task_store.get(task_id)


def clear_tasks() -> None:
    global _task_counter
    _task_store.clear()
    _task_counter = 0


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


async def _task_create_call(input_data: dict, context) -> str:
    global _task_counter

    _task_counter += 1
    task_id = f"task_{_task_counter}"
    task = {
        "id": task_id,
        "subject": input_data.get("subject", ""),
        "description": input_data.get("description"),
        "status": input_data.get("status") or "pending",
        "owner": input_data.get("owner"),
        "created_at": _now(),
        "updated_at": _now(),
        "output": None,
    }
    _task_store[task_id] = task
    return f'Task created: {task_id} - "{task["subject"]}" ({task["status"]})'


async def _task_list_call(input_data: dict, context) -> str:
    tasks = list(_task_store.values())

    status_filter = input_data.get("status")
    owner_filter = input_data.get("owner")

    if status_filter:
        tasks = [t for t in tasks if t["status"] == status_filter]
    if owner_filter:
        tasks = [t for t in tasks if t.get("owner") == owner_filter]

    if not tasks:
        return "No tasks found."

    lines = []
    for t in tasks:
        owner_str = f' (owner: {t["owner"]})' if t.get("owner") else ""
        lines.append(f'[{t["id"]}] {t["status"].upper()} - {t["subject"]}{owner_str}')
    return "\n".join(lines)


async def _task_update_call(input_data: dict, context) -> str:
    task_id = input_data.get("id", "")
    task = _task_store.get(task_id)
    if not task:
        return f"Task not found: {task_id}"

    if "status" in input_data and input_data["status"]:
        task["status"] = input_data["status"]
    if "description" in input_data and input_data["description"]:
        task["description"] = input_data["description"]
    if "owner" in input_data and input_data["owner"]:
        task["owner"] = input_data["owner"]
    if "output" in input_data and input_data["output"]:
        task["output"] = input_data["output"]
    task["updated_at"] = _now()

    return f'Task updated: {task["id"]} - {task["status"]} - "{task["subject"]}"'


async def _task_get_call(input_data: dict, context) -> str:
    task_id = input_data.get("id", "")
    task = _task_store.get(task_id)
    if not task:
        return f"Task not found: {task_id}"
    return json.dumps(task, indent=2)


async def _task_stop_call(input_data: dict, context) -> str:
    task_id = input_data.get("id", "")
    task = _task_store.get(task_id)
    if not task:
        return f"Task not found: {task_id}"

    task["status"] = "cancelled"
    task["updated_at"] = _now()
    reason = input_data.get("reason")
    if reason:
        task["output"] = f"Stopped: {reason}"

    return f'Task stopped: {task["id"]}'


async def _task_output_call(input_data: dict, context) -> str:
    task_id = input_data.get("id", "")
    task = _task_store.get(task_id)
    if not task:
        return f"Task not found: {task_id}"
    return task.get("output") or "(no output yet)"


TaskCreateTool = define_tool(
    name="TaskCreate",
    description=(
        "Create a new task for tracking work progress. "
        "Tasks help organize multi-step operations."
    ),
    input_schema={
        "properties": {
            "subject": {"type": "string", "description": "Short task title"},
            "description": {
                "type": "string",
                "description": "Detailed task description",
            },
            "owner": {"type": "string", "description": "Task owner/assignee"},
            "status": {
                "type": "string",
                "enum": ["pending", "in_progress"],
                "description": "Initial status",
            },
        },
        "required": ["subject"],
    },
    is_read_only=False,
    is_concurrency_safe=True,
    call=_task_create_call,
)

TaskListTool = define_tool(
    name="TaskList",
    description="List all tasks with their status, ownership, and dependencies.",
    input_schema={
        "properties": {
            "status": {"type": "string", "description": "Filter by status"},
            "owner": {"type": "string", "description": "Filter by owner"},
        },
    },
    is_read_only=True,
    is_concurrency_safe=True,
    call=_task_list_call,
)

TaskUpdateTool = define_tool(
    name="TaskUpdate",
    description="Update a task's status, description, or other properties.",
    input_schema={
        "properties": {
            "id": {"type": "string", "description": "Task ID"},
            "status": {
                "type": "string",
                "enum": ["pending", "in_progress", "completed", "failed", "cancelled"],
            },
            "description": {
                "type": "string",
                "description": "Updated description",
            },
            "owner": {"type": "string", "description": "New owner"},
            "output": {"type": "string", "description": "Task output/result"},
        },
        "required": ["id"],
    },
    is_read_only=False,
    is_concurrency_safe=True,
    call=_task_update_call,
)

TaskGetTool = define_tool(
    name="TaskGet",
    description="Get full details of a specific task.",
    input_schema={
        "properties": {
            "id": {"type": "string", "description": "Task ID"},
        },
        "required": ["id"],
    },
    is_read_only=True,
    is_concurrency_safe=True,
    call=_task_get_call,
)

TaskStopTool = define_tool(
    name="TaskStop",
    description="Stop/cancel a running task.",
    input_schema={
        "properties": {
            "id": {"type": "string", "description": "Task ID to stop"},
            "reason": {"type": "string", "description": "Reason for stopping"},
        },
        "required": ["id"],
    },
    is_read_only=False,
    is_concurrency_safe=True,
    call=_task_stop_call,
)

TaskOutputTool = define_tool(
    name="TaskOutput",
    description="Get the output/result of a task.",
    input_schema={
        "properties": {
            "id": {"type": "string", "description": "Task ID"},
        },
        "required": ["id"],
    },
    is_read_only=True,
    is_concurrency_safe=True,
    call=_task_output_call,
)
