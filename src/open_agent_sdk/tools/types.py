"""
Tool interface and helper utilities.
"""

from __future__ import annotations

from typing import Any

from open_agent_sdk.types import (
    ToolContext,
    ToolDefinition,
    ToolInputSchema,
    ToolResult,
)


def define_tool(
    *,
    name: str,
    description: str,
    input_schema: dict[str, Any],
    call: Any,  # async callable(input, context) -> str | dict
    is_read_only: bool = False,
    is_concurrency_safe: bool = False,
    prompt: str | None = None,
) -> ToolDefinition:
    """Helper to create a tool definition with sensible defaults."""

    schema = ToolInputSchema(
        type="object",
        properties=input_schema.get("properties", {}),
        required=input_schema.get("required", []),
    )

    async def wrapped_call(input_data: Any, context: ToolContext) -> ToolResult:
        try:
            result = await call(input_data, context)
            if isinstance(result, str):
                return ToolResult(content=result)
            if isinstance(result, dict):
                return ToolResult(
                    content=result.get("data", ""),
                    is_error=result.get("is_error", False),
                )
            return ToolResult(content=str(result))
        except Exception as e:
            return ToolResult(content=f"Error: {e}", is_error=True)

    async def prompt_fn(_ctx: ToolContext) -> str:
        return prompt or description

    return ToolDefinition(
        name=name,
        description=description,
        input_schema=schema,
        call=wrapped_call,
        is_read_only=lambda: is_read_only,
        is_concurrency_safe=lambda: is_concurrency_safe,
        is_enabled=lambda: True,
        prompt=prompt_fn,
    )


def to_api_tool(tool: ToolDefinition) -> dict[str, Any]:
    """Convert a ToolDefinition to API-compatible tool format."""
    return {
        "name": tool.name,
        "description": tool.description,
        "input_schema": {
            "type": "object",
            "properties": tool.input_schema.properties,
            "required": tool.input_schema.required,
        },
    }
