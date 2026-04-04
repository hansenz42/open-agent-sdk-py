"""
FileEditTool - Precise string replacement in files.
"""

from __future__ import annotations

import os
from pathlib import Path

from pydantic import BaseModel, Field

from open_agent_sdk.tools.types import ToolCallResult, define_tool


class EditInput(BaseModel):
    file_path: str = Field(description="The absolute path to the file to modify")
    old_string: str = Field(description="The exact text to find and replace")
    new_string: str = Field(description="The replacement text")
    replace_all: bool = Field(
        default=False, description="Replace all occurrences (default false)"
    )


async def _edit_call(input_data: EditInput, context) -> str | ToolCallResult:
    file_path = input_data.file_path
    old_string = input_data.old_string
    new_string = input_data.new_string
    replace_all = input_data.replace_all

    if not os.path.isabs(file_path):
        file_path = os.path.join(context.cwd, file_path)

    if old_string == new_string:
        return ToolCallResult(
            data="Error: old_string and new_string are identical",
            is_error=True,
        )

    try:
        p = Path(file_path)
        content = p.read_text(encoding="utf-8")

        if old_string not in content:
            return ToolCallResult(
                data=(
                    f"Error: old_string not found in {file_path}. "
                    "Make sure it matches exactly including whitespace."
                ),
                is_error=True,
            )

        if not replace_all:
            count = content.count(old_string)
            if count > 1:
                return ToolCallResult(
                    data=(
                        f"Error: old_string appears {count} times in the file. "
                        "Provide more context to make it unique, or set replace_all: true."
                    ),
                    is_error=True,
                )
            content = content.replace(old_string, new_string, 1)
        else:
            content = content.replace(old_string, new_string)

        p.write_text(content, encoding="utf-8")
        return f"File edited: {file_path}"

    except FileNotFoundError:
        return ToolCallResult(data=f"Error: File not found: {file_path}", is_error=True)
    except Exception as e:
        return ToolCallResult(data=f"Error editing file: {e}", is_error=True)


FileEditTool = define_tool(
    name="Edit",
    description=(
        "Perform exact string replacements in files. "
        "The old_string must match exactly (including whitespace and indentation). "
        "Use replace_all to change every occurrence."
    ),
    input_schema=EditInput,
    is_read_only=False,
    is_concurrency_safe=False,
    call=_edit_call,
)
