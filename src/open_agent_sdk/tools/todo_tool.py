"""
TodoWriteTool - Session todo/checklist management

Manages a session-scoped todo list for tracking work items.
"""

from __future__ import annotations

from open_agent_sdk.tools.types import define_tool

_todo_list: list[dict] = []
_todo_counter = 0


def get_todos() -> list[dict]:
    """Get all todos."""
    return list(_todo_list)


def clear_todos() -> None:
    """Clear all todos."""
    global _todo_counter
    _todo_list.clear()
    _todo_counter = 0


async def _todo_call(input_data: dict, context) -> str:
    global _todo_counter

    action = input_data.get("action")

    if action == "add":
        text = input_data.get("text")
        if not text:
            return "text required"
        _todo_counter += 1
        item = {
            "id": _todo_counter,
            "text": text,
            "done": False,
            "priority": input_data.get("priority"),
        }
        _todo_list.append(item)
        return f'Todo added: #{item["id"]} "{item["text"]}"'

    elif action == "toggle":
        item_id = input_data.get("id")
        item = next((t for t in _todo_list if t["id"] == item_id), None)
        if not item:
            return f"Todo #{item_id} not found"
        item["done"] = not item["done"]
        state = "completed" if item["done"] else "reopened"
        return f'Todo #{item["id"]} {state}'

    elif action == "remove":
        item_id = input_data.get("id")
        idx = next((i for i, t in enumerate(_todo_list) if t["id"] == item_id), None)
        if idx is None:
            return f"Todo #{item_id} not found"
        _todo_list.pop(idx)
        return f"Todo #{item_id} removed"

    elif action == "list":
        if not _todo_list:
            return "No todos."
        lines = []
        for t in _todo_list:
            check = "[x]" if t["done"] else "[ ]"
            priority = f' ({t["priority"]})' if t.get("priority") else ""
            lines.append(f'{check} #{t["id"]} {t["text"]}{priority}')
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
    input_schema={
        "properties": {
            "action": {
                "type": "string",
                "enum": ["add", "toggle", "remove", "list", "clear"],
                "description": "Operation to perform",
            },
            "text": {
                "type": "string",
                "description": "Todo item text (for add)",
            },
            "id": {
                "type": "number",
                "description": "Todo item ID (for toggle/remove)",
            },
            "priority": {
                "type": "string",
                "enum": ["high", "medium", "low"],
                "description": "Priority level (for add)",
            },
        },
        "required": ["action"],
    },
    is_read_only=False,
    is_concurrency_safe=True,
    call=_todo_call,
)
