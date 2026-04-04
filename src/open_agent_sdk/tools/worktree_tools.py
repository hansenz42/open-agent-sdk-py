"""
Git Worktree Tools

EnterWorktree - Create and enter a new git worktree branch.
ExitWorktree - Remove a worktree and optionally its branch.
"""

from __future__ import annotations

import os
import subprocess
import uuid

from open_agent_sdk.tools.types import define_tool

_active_worktrees: dict[str, dict] = {}


def get_active_worktrees() -> dict[str, dict]:
    return dict(_active_worktrees)


def clear_active_worktrees() -> None:
    _active_worktrees.clear()


def _run_git(args: list[str], cwd: str) -> tuple[int, str, str]:
    """Run a git command, return (returncode, stdout, stderr)."""
    result = subprocess.run(
        args,
        cwd=cwd,
        capture_output=True,
        text=True,
    )
    return result.returncode, result.stdout.strip(), result.stderr.strip()


async def _enter_worktree_call(input_data: dict, context) -> str:
    cwd = getattr(context, "cwd", None) or os.getcwd()
    branch_name: str | None = input_data.get("branch_name") or None
    worktree_path: str | None = input_data.get("worktree_path") or None

    # Verify this is a git repository
    rc, _stdout2, stderr = _run_git(["git", "rev-parse", "--git-dir"], cwd)
    if rc != 0:
        return f"Not a git repository: {cwd}"

    # Auto-generate branch name if not provided
    from datetime import datetime

    if not branch_name:
        ts = datetime.now().strftime("%Y%m%d-%H%M%S")
        branch_name = f"worktree-{ts}"

    # Auto-generate worktree path if not provided
    if not worktree_path:
        worktree_path = os.path.join(os.path.dirname(cwd), f".worktree-{branch_name}")

    # Create the branch (ignore error if already exists)
    _run_git(["git", "branch", branch_name], cwd)

    # Create the worktree
    rc, _stdout, stderr = _run_git(
        ["git", "worktree", "add", worktree_path, branch_name], cwd
    )
    if rc != 0:
        return f"Failed to create worktree: {stderr}"

    # Register the active worktree
    worktree_id = str(uuid.uuid4())
    _active_worktrees[worktree_id] = {
        "id": worktree_id,
        "path": worktree_path,
        "branch": branch_name,
        "origin_cwd": cwd,
    }

    return (
        f"Worktree created (id={worktree_id}):\n"
        f"  path: {worktree_path}\n"
        f"  branch: {branch_name}\n"
        f"Change to this directory to work in the worktree."
    )


async def _exit_worktree_call(input_data: dict, context) -> str:
    worktree_id: str = input_data.get("id", "")
    action: str = input_data.get("action", "remove")

    if worktree_id not in _active_worktrees:
        return f"Worktree not found: {worktree_id}"

    entry = _active_worktrees[worktree_id]
    worktree_path = entry["path"]
    branch_name = entry["branch"]
    origin_cwd = entry["origin_cwd"]

    if action == "remove":
        rc, _stdout, stderr = _run_git(
            ["git", "worktree", "remove", "--force", worktree_path], origin_cwd
        )
        if rc != 0:
            return f"Failed to remove worktree: {stderr}"

        # Try to delete the branch (ignore failure)
        _run_git(["git", "branch", "-D", branch_name], origin_cwd)

    del _active_worktrees[worktree_id]
    return (
        f"Worktree {worktree_id} exited "
        f"({'removed' if action == 'remove' else 'kept'})."
    )


EnterWorktreeTool = define_tool(
    name="EnterWorktree",
    description=(
        "Create a new git worktree on a separate branch for isolated development. "
        "Returns a worktree ID to use with ExitWorktree when done."
    ),
    input_schema={
        "properties": {
            "branch_name": {
                "type": "string",
                "description": "Branch name for the worktree (auto-generated if omitted)",
            },
            "worktree_path": {
                "type": "string",
                "description": "Filesystem path for the worktree (auto-generated if omitted)",
            },
        },
    },
    is_read_only=False,
    is_concurrency_safe=False,
    call=_enter_worktree_call,
)

ExitWorktreeTool = define_tool(
    name="ExitWorktree",
    description=(
        "Remove a git worktree (and optionally its branch) when done with isolated work."
    ),
    input_schema={
        "properties": {
            "id": {
                "type": "string",
                "description": "Worktree ID returned by EnterWorktree",
            },
            "action": {
                "type": "string",
                "enum": ["keep", "remove"],
                "description": "Whether to remove the worktree and branch (default: remove)",
            },
        },
        "required": ["id"],
    },
    is_read_only=False,
    is_concurrency_safe=False,
    call=_exit_worktree_call,
)
