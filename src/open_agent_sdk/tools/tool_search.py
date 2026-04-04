"""
Tool Search

Allows the agent to search and load deferred tools at runtime.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from open_agent_sdk.tools.types import define_tool

_deferred_tools: list[Any] = []


def set_deferred_tools(tools: list[Any]) -> None:
    global _deferred_tools
    _deferred_tools = list(tools)


class ToolSearchInput(BaseModel):
    query: str = Field(
        description='Keywords to search, or "select:Name1,Name2" for exact name lookup'
    )
    max_results: int = Field(
        default=5, description="Maximum number of results to return"
    )


async def _tool_search_call(input_data: ToolSearchInput, context) -> str:
    query = input_data.query.strip()
    max_results = input_data.max_results

    if not query:
        return "No query provided."

    # Exact name selection mode: "select:Name1,Name2"
    if query.lower().startswith("select:"):
        names_str = query[len("select:") :].strip()
        names = [n.strip() for n in names_str.split(",") if n.strip()]
        matched = [t for t in _deferred_tools if t.name in names]
        if not matched:
            return f"No tools found with names: {', '.join(names)}"
        lines = [f"Found {len(matched)} tool(s):"]
        for t in matched:
            desc = (t.description or "")[:200]
            lines.append(f"- {t.name}: {desc}")
        return "\n".join(lines)

    # Keyword search across name + description
    keywords = query.lower().split()
    results = []
    for t in _deferred_tools:
        haystack = f"{t.name} {t.description or ''}".lower()
        if all(kw in haystack for kw in keywords):
            results.append(t)
        if len(results) >= max_results:
            break

    if not results:
        return f'No tools found matching "{query}".'

    lines = [f"Found {len(results)} tool(s):"]
    for t in results:
        desc = (t.description or "")[:200]
        lines.append(f"- {t.name}: {desc}")
    return "\n".join(lines)


ToolSearchTool = define_tool(
    name="ToolSearch",
    description=(
        "Search for available tools by keyword, or select specific tools by name. "
        'Use "select:Name1,Name2" to load specific tools, or enter keywords to search.'
    ),
    input_schema=ToolSearchInput,
    is_read_only=True,
    is_concurrency_safe=True,
    call=_tool_search_call,
)
