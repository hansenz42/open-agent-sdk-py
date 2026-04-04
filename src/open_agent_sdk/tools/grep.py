"""
GrepTool - Search file contents using regex.
"""

from __future__ import annotations

import asyncio
import os
from typing import Any

from pydantic import BaseModel, Field

from open_agent_sdk.tools.types import define_tool


class GrepInput(BaseModel):
    pattern: str = Field(description="The regex pattern to search for")
    path: str | None = Field(
        default=None, description="File or directory to search in (defaults to cwd)"
    )
    glob: str | None = Field(default=None, description="Glob pattern to filter files")
    type: str | None = Field(
        default=None, description="File type filter (e.g. ts, py, js)"
    )
    output_mode: str = Field(
        default="files_with_matches",
        description="Output mode: content, files_with_matches, count",
    )
    case_insensitive: bool = Field(
        default=False, alias="-i", description="Case insensitive search"
    )
    lines_after: int | None = Field(
        default=None, alias="-A", description="Lines after match"
    )
    lines_before: int | None = Field(
        default=None, alias="-B", description="Lines before match"
    )
    context_lines: int | None = Field(
        default=None, alias="-C", description="Context lines"
    )
    context: int | None = Field(
        default=None, description="Context lines (alias for -C)"
    )
    head_limit: int = Field(default=250, description="Limit output entries")

    model_config = {"populate_by_name": True}


async def _grep_call(input_data: GrepInput, context) -> str:
    pattern = input_data.pattern
    search_path = input_data.path or context.cwd
    if not os.path.isabs(search_path):
        search_path = os.path.join(context.cwd, search_path)

    output_mode = input_data.output_mode

    # Build rg command args
    args = ["rg"]

    if output_mode == "files_with_matches":
        args.append("--files-with-matches")
    elif output_mode == "count":
        args.append("--count")
    else:
        args.append("--line-number")

    if input_data.case_insensitive:
        args.append("--ignore-case")
    if input_data.lines_after:
        args.extend(["-A", str(input_data.lines_after)])
    if input_data.lines_before:
        args.extend(["-B", str(input_data.lines_before)])

    ctx_lines = input_data.context_lines or input_data.context
    if ctx_lines:
        args.extend(["-C", str(ctx_lines)])
    if input_data.glob:
        args.extend(["--glob", input_data.glob])
    if input_data.type:
        args.extend(["--type", input_data.type])

    args.extend(["--", pattern, search_path])

    try:
        proc = await asyncio.create_subprocess_exec(
            *args,
            cwd=context.cwd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, _stderr = await asyncio.wait_for(proc.communicate(), timeout=30)
        result = stdout.decode("utf-8", errors="replace").strip()

        if result:
            # Limit output
            head_limit = input_data.head_limit
            lines = result.split("\n")
            if len(lines) > head_limit:
                result = (
                    "\n".join(lines[:head_limit])
                    + f"\n...(showing {head_limit} of {len(lines)} results)"
                )
            return result

        # Fallback to grep if rg failed
        if proc.returncode != 0:
            return await _grep_fallback(pattern, search_path, output_mode, context)

        return f'No matches found for "{pattern}"'

    except FileNotFoundError:
        # rg not available, fall back to grep
        return await _grep_fallback(pattern, search_path, output_mode, context)
    except Exception as e:
        return f"Search error: {e}"


async def _grep_fallback(
    pattern: str, search_path: str, output_mode: str, context
) -> str:
    """Fallback to grep when ripgrep is not available."""
    grep_args = ["grep", "-r"]
    if output_mode == "files_with_matches":
        grep_args.append("-l")
    elif output_mode == "count":
        grep_args.append("-c")
    else:
        grep_args.append("-n")

    grep_args.extend(["--", pattern, search_path])

    try:
        proc = await asyncio.create_subprocess_exec(
            *grep_args,
            cwd=context.cwd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=30)
        result = stdout.decode("utf-8", errors="replace").strip()
        return result or f'No matches found for "{pattern}"'
    except Exception as e:
        return f"Search error: {e}"


GrepTool = define_tool(
    name="Grep",
    description=(
        "Search file contents using regex patterns. "
        "Uses ripgrep (rg) if available, falls back to grep. "
        "Supports file type filtering and context lines."
    ),
    input_schema=GrepInput,
    is_read_only=True,
    is_concurrency_safe=True,
    call=_grep_call,
)
