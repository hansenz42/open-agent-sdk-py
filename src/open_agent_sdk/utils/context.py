"""
System & User Context.

Builds context for the system prompt:
- Git status injection
- AGENT.md / project context discovery
- Working directory info
- Date injection
"""

from __future__ import annotations

import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path

_cached_git_status: str | None = None
_cached_git_status_cwd: str | None = None


def _git_exec(cmd: str, cwd: str, timeout: float = 5.0) -> str | None:
    try:
        result = subprocess.run(
            cmd,
            shell=True,
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        return result.stdout.strip() if result.returncode == 0 else None
    except (subprocess.TimeoutExpired, OSError):
        return None


def _detect_main_branch(cwd: str) -> str | None:
    branches = _git_exec("git branch -l main master", cwd, timeout=3.0)
    if branches is None:
        return None
    if "main" in branches:
        return "main"
    if "master" in branches:
        return "master"
    return None


async def get_git_status(cwd: str) -> str:
    """Get git status info for system prompt."""
    global _cached_git_status, _cached_git_status_cwd

    if _cached_git_status is not None and _cached_git_status_cwd == cwd:
        return _cached_git_status

    if not _git_exec("git rev-parse --git-dir", cwd):
        return ""

    parts: list[str] = []

    branch = _git_exec("git rev-parse --abbrev-ref HEAD", cwd)
    if branch:
        parts.append(f"Current branch: {branch}")

    main_branch = _detect_main_branch(cwd)
    if main_branch:
        parts.append(f"Main branch: {main_branch}")

    user = _git_exec("git config user.name", cwd, timeout=3.0)
    if user:
        parts.append(f"Git user: {user}")

    status = _git_exec("git status --short", cwd)
    if status:
        truncated = status[:2000] + "\n...(truncated)" if len(status) > 2000 else status
        parts.append(f"Status:\n{truncated}")

    has_head = _git_exec("git rev-parse HEAD", cwd)
    if has_head:
        log = _git_exec("git log --oneline -5 --no-decorate", cwd)
        if log:
            parts.append(f"Recent commits:\n{log}")

    _cached_git_status = "\n\n".join(parts)
    _cached_git_status_cwd = cwd
    return _cached_git_status


async def discover_project_context_files(cwd: str) -> list[str]:
    """Discover project context files (AGENT.md, CLAUDE.md)."""
    candidates = [
        os.path.join(cwd, "AGENT.md"),
        os.path.join(cwd, "CLAUDE.md"),
        os.path.join(cwd, ".claude", "CLAUDE.md"),
        os.path.join(cwd, "claude.md"),
    ]

    home = os.environ.get("HOME") or os.environ.get("USERPROFILE") or ""
    if home:
        candidates.append(os.path.join(home, ".claude", "CLAUDE.md"))

    found: list[str] = []
    for path in candidates:
        p = Path(path)
        if p.is_file():
            found.append(str(p))
    return found


async def read_project_context_content(cwd: str) -> str:
    """Read project context from discovered files."""
    files = await discover_project_context_files(cwd)
    if not files:
        return ""

    parts: list[str] = []
    for file in files:
        try:
            content = Path(file).read_text(encoding="utf-8").strip()
            if content:
                parts.append(f"# From {file}:\n{content}")
        except OSError:
            pass
    return "\n\n".join(parts)


async def get_system_context(cwd: str) -> str:
    """Get system context for the system prompt."""
    parts: list[str] = []
    git_status = await get_git_status(cwd)
    if git_status:
        parts.append(f"gitStatus: {git_status}")
    return "\n\n".join(parts)


async def get_user_context(cwd: str) -> str:
    """Get user context (AGENT.md, date, etc)."""
    parts: list[str] = []
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    parts.append(f"# currentDate\nToday's date is {today}.")

    project_ctx = await read_project_context_content(cwd)
    if project_ctx:
        parts.append(project_ctx)

    return "\n\n".join(parts)


def clear_context_cache() -> None:
    """Clear memoized context."""
    global _cached_git_status, _cached_git_status_cwd
    _cached_git_status = None
    _cached_git_status_cwd = None
