"""
Task Management Tools

TaskCreate, TaskList, TaskUpdate, TaskGet, TaskStop, TaskOutput

Provides in-memory task tracking for agent coordination.
Tasks persist across turns within a session.
"""

from __future__ import annotations

from datetime import datetime, timezone

from pydantic import BaseModel, Field

from open_agent_sdk.tools.types import define_tool


class TaskRecord(BaseModel):
    id: str
    subject: str
    description: str | None = None
    status: str = "pending"
    owner: str | None = None
    created_at: str = ""
    updated_at: str = ""
    output: str | None = None


_task_store: dict[str, TaskRecord] = {}
_task_counter = 0

_VALID_STATUS = {"pending", "in_progress", "completed", "failed", "cancelled"}


def get_all_tasks() -> list[TaskRecord]:
    return list(_task_store.values())


def get_task(task_id: str) -> TaskRecord | None:
    return _task_store.get(task_id)


def clear_tasks() -> None:
    global _task_counter
    _task_store.clear()
    _task_counter = 0


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class TaskCreateInput(BaseModel):
    subject: str = Field(description="Short task title")
    description: str | None = Field(
        default=None, description="Detailed task description"
    )
    owner: str | None = Field(default=None, description="Task owner/assignee")
    status: str = Field(
        default="pending", description="Initial status: pending or in_progress"
    )


class TaskListInput(BaseModel):
    status: str | None = Field(default=None, description="Filter by status")
    owner: str | None = Field(default=None, description="Filter by owner")


class TaskUpdateInput(BaseModel):
    id: str = Field(description="Task ID")
    status: str | None = Field(default=None, description="New status")
    description: str | None = Field(default=None, description="Updated description")
    owner: str | None = Field(default=None, description="New owner")
    output: str | None = Field(default=None, description="Task output/result")


class TaskGetInput(BaseModel):
    id: str = Field(description="Task ID")


class TaskStopInput(BaseModel):
    id: str = Field(description="Task ID to stop")
    reason: str | None = Field(default=None, description="Reason for stopping")


class TaskOutputInput(BaseModel):
    id: str = Field(description="Task ID")


async def _task_create_call(input_data: TaskCreateInput, context) -> str:
    global _task_counter

    _task_counter += 1
    task_id = f"task_{_task_counter}"
    now = _now()
    task = TaskRecord(
        id=task_id,
        subject=input_data.subject,
        description=input_data.description,
        status=input_data.status or "pending",
        owner=input_data.owner,
        created_at=now,
        updated_at=now,
    )
    _task_store[task_id] = task
    return f'Task created: {task_id} - "{task.subject}" ({task.status})'


async def _task_list_call(input_data: TaskListInput, context) -> str:
    tasks = list(_task_store.values())

    if input_data.status:
        tasks = [t for t in tasks if t.status == input_data.status]
    if input_data.owner:
        tasks = [t for t in tasks if t.owner == input_data.owner]

    if not tasks:
        return "No tasks found."

    lines = []
    for t in tasks:
        owner_str = f" (owner: {t.owner})" if t.owner else ""
        lines.append(f"[{t.id}] {t.status.upper()} - {t.subject}{owner_str}")
    return "\n".join(lines)


async def _task_update_call(input_data: TaskUpdateInput, context) -> str:
    task = _task_store.get(input_data.id)
    if not task:
        return f"Task not found: {input_data.id}"

    if input_data.status:
        task.status = input_data.status
    if input_data.description:
        task.description = input_data.description
    if input_data.owner:
        task.owner = input_data.owner
    if input_data.output:
        task.output = input_data.output
    task.updated_at = _now()

    return f'Task updated: {task.id} - {task.status} - "{task.subject}"'


async def _task_get_call(input_data: TaskGetInput, context) -> str:
    task = _task_store.get(input_data.id)
    if not task:
        return f"Task not found: {input_data.id}"
    return task.model_dump_json(indent=2)


async def _task_stop_call(input_data: TaskStopInput, context) -> str:
    task = _task_store.get(input_data.id)
    if not task:
        return f"Task not found: {input_data.id}"

    task.status = "cancelled"
    task.updated_at = _now()
    if input_data.reason:
        task.output = f"Stopped: {input_data.reason}"

    return f"Task stopped: {task.id}"


async def _task_output_call(input_data: TaskOutputInput, context) -> str:
    task = _task_store.get(input_data.id)
    if not task:
        return f"Task not found: {input_data.id}"
    return task.output or "(no output yet)"


TaskCreateTool = define_tool(
    name="TaskCreate",
    description=(
        "Create a new task for tracking work progress. "
        "Tasks help organize multi-step operations."
    ),
    input_schema=TaskCreateInput,
    is_read_only=False,
    is_concurrency_safe=True,
    call=_task_create_call,
)

TaskListTool = define_tool(
    name="TaskList",
    description="List all tasks with their status, ownership, and dependencies.",
    input_schema=TaskListInput,
    is_read_only=True,
    is_concurrency_safe=True,
    call=_task_list_call,
)

TaskUpdateTool = define_tool(
    name="TaskUpdate",
    description="Update a task's status, description, or other properties.",
    input_schema=TaskUpdateInput,
    is_read_only=False,
    is_concurrency_safe=True,
    call=_task_update_call,
)

TaskGetTool = define_tool(
    name="TaskGet",
    description="Get full details of a specific task.",
    input_schema=TaskGetInput,
    is_read_only=True,
    is_concurrency_safe=True,
    call=_task_get_call,
)

TaskStopTool = define_tool(
    name="TaskStop",
    description="Stop/cancel a running task.",
    input_schema=TaskStopInput,
    is_read_only=False,
    is_concurrency_safe=True,
    call=_task_stop_call,
)

TaskOutputTool = define_tool(
    name="TaskOutput",
    description="Get the output/result of a task.",
    input_schema=TaskOutputInput,
    is_read_only=True,
    is_concurrency_safe=True,
    call=_task_output_call,
)
