"""
GlobTool - File pattern matching.
"""

from __future__ import annotations

import asyncio
import os

from open_agent_sdk.tools.types import define_tool


async def _glob_call(input_data: dict, context) -> str:
    pattern = input_data.get("pattern", "")
    search_dir = input_data.get("path", "") or context.cwd
    if not os.path.isabs(search_dir):
        search_dir = os.path.join(context.cwd, search_dir)

    try:
        from pathlib import Path

        p = Path(search_dir)
        matches = []
        for entry in p.glob(pattern):
            matches.append(str(entry.relative_to(p)))
            if len(matches) >= 500:
                break

        if not matches:
            return f'No files matching pattern "{pattern}" in {search_dir}'
        return "\n".join(sorted(matches))

    except Exception:
        # Fallback: use bash
        try:
            cmd = f"cd {search_dir!r} && ls -1d {pattern} 2>/dev/null | head -500"
            proc = await asyncio.create_subprocess_exec(
                "bash",
                "-c",
                cmd,
                cwd=search_dir,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=30)
            result = stdout.decode("utf-8", errors="replace").strip()
            if not result:
                return f'No files matching pattern "{pattern}" in {search_dir}'
            return result
        except Exception:
            return f'Error searching for files with pattern "{pattern}"'


GlobTool = define_tool(
    name="Glob",
    description=(
        "Find files matching a glob pattern. Returns matching file paths. "
        'Supports patterns like "**/*.ts", "src/**/*.js".'
    ),
    input_schema={
        "properties": {
            "pattern": {
                "type": "string",
                "description": "The glob pattern to match files against",
            },
            "path": {
                "type": "string",
                "description": "The directory to search in (defaults to cwd)",
            },
        },
        "required": ["pattern"],
    },
    is_read_only=True,
    is_concurrency_safe=True,
    call=_glob_call,
)
