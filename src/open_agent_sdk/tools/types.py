"""
Tool interface and helper utilities.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel

from open_agent_sdk.types import (
    ToolContext,
    ToolDefinition,
    ToolInputSchema,
    ToolResult,
)


class ToolCallResult(BaseModel):
    """Typed return value for tool call functions that need to signal errors."""

    data: str
    is_error: bool = False


def define_tool(
    *,
    name: str,
    description: str,
    input_schema: dict[str, Any] | type[BaseModel],
    call: Any,  # async callable(input_model_or_dict, context) -> str | ToolCallResult
    is_read_only: bool = False,
    is_concurrency_safe: bool = False,
    prompt: str | None = None,
) -> ToolDefinition:
    """Helper to create a tool definition with sensible defaults.

    ``input_schema`` can be either:
    - A ``dict[str, Any]`` with ``properties`` / ``required`` keys (legacy style).
    - A ``type[BaseModel]`` subclass; the JSON schema is auto-generated and the
      raw dict from the LLM is validated into that model before calling ``call``.
    """

    if isinstance(input_schema, type) and issubclass(input_schema, BaseModel):
        raw_schema = input_schema.model_json_schema()
        InputModel: type[BaseModel] | None = input_schema
    else:
        raw_schema = input_schema
        InputModel = None

    schema = ToolInputSchema(
        type="object",
        properties=raw_schema.get("properties", {}),
        required=raw_schema.get("required", []),
    )

    async def wrapped_call(input_data: Any, context: ToolContext) -> ToolResult:
        try:
            validated = (
                InputModel.model_validate(input_data)
                if InputModel is not None
                else input_data
            )
            result = await call(validated, context)
            if isinstance(result, str):
                return ToolResult(content=result)
            if isinstance(result, ToolCallResult):
                return ToolResult(
                    content=result.data,
                    is_error=result.is_error,
                )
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
