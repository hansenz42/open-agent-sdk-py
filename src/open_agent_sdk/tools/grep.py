"""
GrepTool - Search file contents using regex.
"""

from __future__ import annotations

import asyncio
import os

from open_agent_sdk.tools.types import define_tool


async def _grep_call(input_data: dict, context) -> str:
    pattern = input_data.get("pattern", "")
    search_path = input_data.get("path", "") or context.cwd
    if not os.path.isabs(search_path):
        search_path = os.path.join(context.cwd, search_path)

    output_mode = input_data.get("output_mode", "files_with_matches")

    # Build rg command args
    args = ["rg"]

    if output_mode == "files_with_matches":
        args.append("--files-with-matches")
    elif output_mode == "count":
        args.append("--count")
    else:
        args.append("--line-number")

    if input_data.get("-i"):
        args.append("--ignore-case")
    if input_data.get("-A"):
        args.extend(["-A", str(input_data["-A"])])
    if input_data.get("-B"):
        args.extend(["-B", str(input_data["-B"])])

    ctx_lines = input_data.get("-C") or input_data.get("context")
    if ctx_lines:
        args.extend(["-C", str(ctx_lines)])
    if input_data.get("glob"):
        args.extend(["--glob", input_data["glob"]])
    if input_data.get("type"):
        args.extend(["--type", input_data["type"]])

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
            head_limit = input_data.get("head_limit", 250)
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
    input_schema={
        "properties": {
            "pattern": {
                "type": "string",
                "description": "The regex pattern to search for",
            },
            "path": {
                "type": "string",
                "description": "File or directory to search in (defaults to cwd)",
            },
            "glob": {
                "type": "string",
                "description": 'Glob pattern to filter files (e.g., "*.ts", "*.{js,jsx}")',
            },
            "type": {
                "type": "string",
                "description": 'File type filter (e.g., "ts", "py", "js")',
            },
            "output_mode": {
                "type": "string",
                "enum": ["content", "files_with_matches", "count"],
                "description": "Output mode (default: files_with_matches)",
            },
            "-i": {"type": "boolean", "description": "Case insensitive search"},
            "-A": {"type": "number", "description": "Lines after match"},
            "-B": {"type": "number", "description": "Lines before match"},
            "-C": {"type": "number", "description": "Context lines"},
            "context": {
                "type": "number",
                "description": "Context lines (alias for -C)",
            },
            "head_limit": {
                "type": "number",
                "description": "Limit output entries (default: 250)",
            },
        },
        "required": ["pattern"],
    },
    is_read_only=True,
    is_concurrency_safe=True,
    call=_grep_call,
)
