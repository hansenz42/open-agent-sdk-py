"""
BashTool - Execute shell commands.
"""

from __future__ import annotations

import asyncio

from pydantic import BaseModel, Field

from open_agent_sdk.tools.types import define_tool


class BashInput(BaseModel):
    command: str = Field(description="The bash command to execute")
    timeout: int | None = Field(
        default=None, description="Optional timeout in seconds (max 600, default 120)"
    )


async def _bash_call(input_data: BashInput, context) -> str:
    command = input_data.command
    timeout_s = min(input_data.timeout or 120, 600)

    try:
        proc = await asyncio.create_subprocess_exec(
            "bash",
            "-c",
            command,
            cwd=context.cwd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            stdout, stderr = await asyncio.wait_for(
                proc.communicate(), timeout=timeout_s
            )
        except asyncio.TimeoutError:
            proc.kill()
            await proc.communicate()
            return f"Command timed out after {timeout_s}s"

        output = ""
        if stdout:
            output += stdout.decode("utf-8", errors="replace")
        if stderr:
            output += ("\n" if output else "") + stderr.decode(
                "utf-8", errors="replace"
            )
        if proc.returncode and proc.returncode != 0:
            output += f"\nExit code: {proc.returncode}"

        # Truncate very large outputs
        if len(output) > 100000:
            output = output[:50000] + "\n...(truncated)...\n" + output[-50000:]

        return output or "(no output)"

    except Exception as e:
        return f"Error executing command: {e}"


BashTool = define_tool(
    name="Bash",
    description=(
        "Execute a bash command and return its output. "
        "Use for running shell commands, scripts, and system operations."
    ),
    input_schema=BashInput,
    is_read_only=False,
    is_concurrency_safe=False,
    call=_bash_call,
)
