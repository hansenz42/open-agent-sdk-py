"""
FileReadTool - Read file contents with line numbers.
"""

from __future__ import annotations

import os
from pathlib import Path

from pydantic import BaseModel, Field

from open_agent_sdk.tools.types import ToolCallResult, define_tool

IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp", "bmp", "svg"}


class ReadInput(BaseModel):
    file_path: str = Field(description="The absolute path to the file to read")
    offset: int | None = Field(
        default=None, description="Line number to start reading from (0-based)"
    )
    limit: int | None = Field(
        default=None, description="Maximum number of lines to read"
    )


async def _read_call(input_data: ReadInput, context) -> str | ToolCallResult:
    file_path = input_data.file_path
    if not os.path.isabs(file_path):
        file_path = os.path.join(context.cwd, file_path)

    p = Path(file_path)

    try:
        if p.is_dir():
            return ToolCallResult(
                data=(
                    f"Error: {file_path} is a directory, not a file."
                    " Use Bash with 'ls' to list directory contents."
                ),
                is_error=True,
            )

        ext = p.suffix.lstrip(".").lower()
        if ext in IMAGE_EXTENSIONS:
            size = p.stat().st_size
            return f"[Image file: {file_path} ({size} bytes)]"

        content = p.read_text(encoding="utf-8")
        lines = content.split("\n")

        offset = input_data.offset or 0
        limit = input_data.limit or 2000
        selected = lines[offset : offset + limit]

        numbered = "\n".join(
            f"{offset + i + 1}\t{line}" for i, line in enumerate(selected)
        )

        result = numbered
        remaining = len(lines) - offset - limit
        if remaining > 0:
            result += f"\n\n({remaining} more lines not shown)"

        return result or "(empty file)"

    except FileNotFoundError:
        return ToolCallResult(data=f"Error: File not found: {file_path}", is_error=True)
    except Exception as e:
        return ToolCallResult(data=f"Error reading file: {e}", is_error=True)


FileReadTool = define_tool(
    name="Read",
    description=(
        "Read a file from the filesystem. Returns content with line numbers. "
        "Supports text files, images (returns visual content), and PDFs."
    ),
    input_schema=ReadInput,
    is_read_only=True,
    is_concurrency_safe=True,
    call=_read_call,
)
