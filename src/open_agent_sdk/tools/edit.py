"""
FileEditTool - Precise string replacement in files.
"""

from __future__ import annotations

import os
from pathlib import Path

from open_agent_sdk.tools.types import define_tool


async def _edit_call(input_data: dict, context) -> str | dict:
    file_path = input_data.get("file_path", "")
    old_string = input_data.get("old_string", "")
    new_string = input_data.get("new_string", "")
    replace_all = input_data.get("replace_all", False)

    if not os.path.isabs(file_path):
        file_path = os.path.join(context.cwd, file_path)

    if old_string == new_string:
        return {
            "data": "Error: old_string and new_string are identical",
            "is_error": True,
        }

    try:
        p = Path(file_path)
        content = p.read_text(encoding="utf-8")

        if old_string not in content:
            return {
                "data": (
                    f"Error: old_string not found in {file_path}. "
                    "Make sure it matches exactly including whitespace."
                ),
                "is_error": True,
            }

        if not replace_all:
            count = content.count(old_string)
            if count > 1:
                return {
                    "data": (
                        f"Error: old_string appears {count} times in the file. "
                        "Provide more context to make it unique, or set replace_all: true."
                    ),
                    "is_error": True,
                }
            content = content.replace(old_string, new_string, 1)
        else:
            content = content.replace(old_string, new_string)

        p.write_text(content, encoding="utf-8")
        return f"File edited: {file_path}"

    except FileNotFoundError:
        return {"data": f"Error: File not found: {file_path}", "is_error": True}
    except Exception as e:
        return {"data": f"Error editing file: {e}", "is_error": True}


FileEditTool = define_tool(
    name="Edit",
    description=(
        "Perform exact string replacements in files. "
        "The old_string must match exactly (including whitespace and indentation). "
        "Use replace_all to change every occurrence."
    ),
    input_schema={
        "properties": {
            "file_path": {
                "type": "string",
                "description": "The absolute path to the file to modify",
            },
            "old_string": {
                "type": "string",
                "description": "The exact text to find and replace",
            },
            "new_string": {
                "type": "string",
                "description": "The replacement text",
            },
            "replace_all": {
                "type": "boolean",
                "description": "Replace all occurrences (default false)",
            },
        },
        "required": ["file_path", "old_string", "new_string"],
    },
    is_read_only=False,
    is_concurrency_safe=False,
    call=_edit_call,
)
