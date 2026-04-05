"""
Tool Registry - All built-in tool definitions.
"""

from __future__ import annotations

from open_agent_sdk.types import ToolDefinition

# File I/O
from open_agent_sdk.tools.bash import BashTool
from open_agent_sdk.tools.read import FileReadTool
from open_agent_sdk.tools.write import FileWriteTool
from open_agent_sdk.tools.edit import FileEditTool
from open_agent_sdk.tools.glob_tool import GlobTool
from open_agent_sdk.tools.grep import GrepTool
from open_agent_sdk.tools.notebook_edit import NotebookEditTool

# Web
from open_agent_sdk.tools.web_fetch import WebFetchTool
from open_agent_sdk.tools.web_search import WebSearchTool

# Multi-agent
from open_agent_sdk.tools.agent_tool import AgentTool
from open_agent_sdk.tools.send_message import SendMessageTool
from open_agent_sdk.tools.team_tools import TeamCreateTool, TeamDeleteTool

# Task management
from open_agent_sdk.tools.task_tools import (
    TaskCreateTool,
    TaskListTool,
    TaskUpdateTool,
    TaskGetTool,
    TaskStopTool,
    TaskOutputTool,
)

# Git worktrees
from open_agent_sdk.tools.worktree_tools import EnterWorktreeTool, ExitWorktreeTool

# Planning
from open_agent_sdk.tools.plan_tools import EnterPlanModeTool, ExitPlanModeTool

# User interaction
from open_agent_sdk.tools.ask_user import AskUserQuestionTool

# Tool discovery
from open_agent_sdk.tools.tool_search import ToolSearchTool

# MCP resources
from open_agent_sdk.tools.mcp_resource_tools import (
    ListMcpResourcesTool,
    ReadMcpResourceTool,
)

# Scheduling
from open_agent_sdk.tools.cron_tools import (
    CronCreateTool,
    CronDeleteTool,
    CronListTool,
    RemoteTriggerTool,
)

# LSP
from open_agent_sdk.tools.lsp_tool import LSPTool

# Config & todos
from open_agent_sdk.tools.config_tool import ConfigTool
from open_agent_sdk.tools.todo_tool import TodoWriteTool

# Skills
from open_agent_sdk.tools.skill_tool import get_skill_tool

ALL_TOOLS: list[ToolDefinition] = [
    # File I/O
    BashTool,
    FileReadTool,
    FileWriteTool,
    FileEditTool,
    GlobTool,
    GrepTool,
    NotebookEditTool,
    # Web
    WebFetchTool,
    WebSearchTool,
    # Multi-agent
    AgentTool,
    SendMessageTool,
    TeamCreateTool,
    TeamDeleteTool,
    # Task management
    TaskCreateTool,
    TaskListTool,
    TaskUpdateTool,
    TaskGetTool,
    TaskStopTool,
    TaskOutputTool,
    # Git worktrees
    EnterWorktreeTool,
    ExitWorktreeTool,
    # Planning
    EnterPlanModeTool,
    ExitPlanModeTool,
    # User interaction
    AskUserQuestionTool,
    # Tool discovery
    ToolSearchTool,
    # MCP resources
    ListMcpResourcesTool,
    ReadMcpResourceTool,
    # Scheduling
    CronCreateTool,
    CronDeleteTool,
    CronListTool,
    RemoteTriggerTool,
    # LSP
    LSPTool,
    # Config & todos
    ConfigTool,
    TodoWriteTool,
]


def get_all_base_tools() -> list[ToolDefinition]:
    """Return all built-in tools, including the dynamically-built SkillTool."""
    return ALL_TOOLS + [get_skill_tool()]


def filter_tools(
    tools: list[ToolDefinition],
    allowed: list[str] | None = None,
    disallowed: list[str] | None = None,
) -> list[ToolDefinition]:
    """Filter tools by allowed/disallowed lists."""
    result = tools

    if allowed is not None:
        allowed_set = set(allowed)
        result = [t for t in result if t.name in allowed_set]

    if disallowed is not None:
        disallowed_set = set(disallowed)
        result = [t for t in result if t.name not in disallowed_set]

    return result


def assemble_tool_pool(
    base_tools: list[ToolDefinition],
    mcp_tools: list[ToolDefinition] | None = None,
    allowed: list[str] | None = None,
    disallowed: list[str] | None = None,
) -> list[ToolDefinition]:
    """
    Combine base tools and MCP tools, deduplicate by name (later overrides earlier),
    then apply allowed/disallowed filters.
    """
    combined = [*base_tools, *(mcp_tools or [])]
    by_name: dict[str, ToolDefinition] = {}
    for t in combined:
        by_name[t.name] = t
    return filter_tools(list(by_name.values()), allowed, disallowed)
