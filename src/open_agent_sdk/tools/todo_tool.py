"""
TodoWriteTool - Session todo/checklist management

Manages a session-scoped todo list for tracking work items.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from open_agent_sdk.tools.types import define_tool


class TodoItem(BaseModel):
    id: int
    text: str
    done: bool = False
    priority: str | None = None


_todo_list: list[TodoItem] = []
_todo_counter = 0


def get_todos() -> list[TodoItem]:
    """Get all todos."""
    return list(_todo_list)


def clear_todos() -> None:
    """Clear all todos."""
    global _todo_counter
    _todo_list.clear()
    _todo_counter = 0


class TodoInput(BaseModel):
    action: str = Field(
        description="Operation to perform: add, toggle, remove, list, clear"
    )
    text: str | None = Field(default=None, description="Todo item text (for add)")
    id: int | None = Field(default=None, description="Todo item ID (for toggle/remove)")
    priority: str | None = Field(
        default=None, description="Priority level: high, medium, low (for add)"
    )


async def _todo_call(input_data: TodoInput, context) -> str:
    global _todo_counter

    action = input_data.action

    if action == "add":
        text = input_data.text
        if not text:
            return "text required"
        _todo_counter += 1
        item = TodoItem(
            id=_todo_counter, text=text, done=False, priority=input_data.priority
        )
        _todo_list.append(item)
        return f'Todo added: #{item.id} "{item.text}"'

    elif action == "toggle":
        item_id = input_data.id
        item = next((t for t in _todo_list if t.id == item_id), None)
        if not item:
            return f"Todo #{item_id} not found"
        item.done = not item.done
        state = "completed" if item.done else "reopened"
        return f"Todo #{item.id} {state}"

    elif action == "remove":
        item_id = input_data.id
        idx = next((i for i, t in enumerate(_todo_list) if t.id == item_id), None)
        if idx is None:
            return f"Todo #{item_id} not found"
        _todo_list.pop(idx)
        return f"Todo #{item_id} removed"

    elif action == "list":
        if not _todo_list:
            return "No todos."
        lines = []
        for t in _todo_list:
            check = "[x]" if t.done else "[ ]"
            priority = f" ({t.priority})" if t.priority else ""
            lines.append(f"{check} #{t.id} {t.text}{priority}")
        return "\n".join(lines)

    elif action == "clear":
        _todo_list.clear()
        return "All todos cleared."

    return f"Unknown action: {action}"


TodoWriteTool = define_tool(
    name="TodoWrite",
    description=(
        "Manage a session todo/checklist. "
        "Supports add, toggle, remove, and list operations."
    ),
    input_schema=TodoInput,
    is_read_only=False,
    is_concurrency_safe=True,
    call=_todo_call,
)
