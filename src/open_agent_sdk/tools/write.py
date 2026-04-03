"""
FileWriteTool - Write/create files.
"""

from __future__ import annotations

import os
from pathlib import Path

from open_agent_sdk.tools.types import define_tool


async def _write_call(input_data: dict, context) -> str | dict:
    file_path = input_data.get("file_path", "")
    content = input_data.get("content", "")

    if not os.path.isabs(file_path):
        file_path = os.path.join(context.cwd, file_path)

    try:
        p = Path(file_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")

        lines = content.count("\n") + 1
        byte_count = len(content.encode("utf-8"))
        return f"File written: {file_path} ({lines} lines, {byte_count} bytes)"
    except Exception as e:
        return {"data": f"Error writing file: {e}", "is_error": True}


FileWriteTool = define_tool(
    name="Write",
    description=(
        "Write content to a file. Creates the file if it does not exist, "
        "or overwrites if it does. Creates parent directories as needed."
    ),
    input_schema={
        "properties": {
            "file_path": {
                "type": "string",
                "description": "The absolute path to the file to write",
            },
            "content": {
                "type": "string",
                "description": "The content to write to the file",
            },
        },
        "required": ["file_path", "content"],
    },
    is_read_only=False,
    is_concurrency_safe=False,
    call=_write_call,
)
