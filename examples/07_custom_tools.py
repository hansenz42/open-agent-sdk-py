"""
Example 7: Custom Tools

Shows how to define and use custom tools alongside built-in tools.

Run: python examples/07_custom_tools.py
"""

import asyncio
import json
import os
from open_agent_sdk import create_agent, get_all_base_tools
from open_agent_sdk.tools.types import define_tool
from open_agent_sdk.types import (
    SDKAssistantMessage,
    SDKResultMessage,
    TextContentBlock,
    ToolUseContentBlock,
)


weather_tool = define_tool(
    name="GetWeather",
    description="Get current weather for a city. Returns temperature and conditions.",
    input_schema={
        "properties": {
            "city": {
                "type": "string",
                "description": 'City name (e.g., "Tokyo", "London")',
            },
        },
        "required": ["city"],
    },
    is_read_only=True,
    is_concurrency_safe=True,
    call=lambda input_data, ctx: _get_weather(input_data),
)


async def _get_weather(input_data: dict) -> str:
    temps = {
        "tokyo": 22,
        "london": 14,
        "beijing": 25,
        "new york": 18,
        "paris": 16,
    }
    city = input_data.get("city", "unknown")
    temp = temps.get(city.lower(), 20)
    return f"Weather in {city}: {temp}°C, partly cloudy"


calculator_tool = define_tool(
    name="Calculator",
    description="Evaluate a mathematical expression. Use ** for exponentiation.",
    input_schema={
        "properties": {
            "expression": {
                "type": "string",
                "description": 'Math expression (e.g., "42 * 17 + 3", "2 ** 10")',
            },
        },
        "required": ["expression"],
    },
    is_read_only=True,
    is_concurrency_safe=True,
    call=lambda input_data, ctx: _calculate(input_data),
)


async def _calculate(input_data: dict) -> str:
    expr = input_data.get("expression", "0")
    # Only allow safe math operations
    import ast

    try:
        tree = ast.parse(expr, mode="eval")
        # Validate only contains safe nodes
        for node in ast.walk(tree):
            if not isinstance(
                node,
                (
                    ast.Expression,
                    ast.BinOp,
                    ast.UnaryOp,
                    ast.Constant,
                    ast.Add,
                    ast.Sub,
                    ast.Mult,
                    ast.Div,
                    ast.Pow,
                    ast.Mod,
                    ast.FloorDiv,
                    ast.USub,
                    ast.UAdd,
                ),
            ):
                return f"Error: Unsafe expression '{expr}'"
        result = eval(compile(tree, "<calc>", "eval"))  # noqa: S307
        return f"{expr} = {result}"
    except Exception as e:
        return f"Error: {e}"


async def main():
    print("--- Example 7: Custom Tools ---\n")

    builtin_tools = get_all_base_tools()
    all_tools = [*builtin_tools, weather_tool, calculator_tool]

    agent = create_agent(
        model=os.environ.get("CODEANY_MODEL", "claude-sonnet-4-6"),
        max_turns=10,
        tools=all_tools,
    )

    print(f"Loaded {len(all_tools)} tools ({len(builtin_tools)} built-in + 2 custom)\n")

    async for event in agent.query(
        "What is the weather in Tokyo and London? Also calculate 2**10 * 3. Be brief."
    ):
        if isinstance(event, SDKAssistantMessage):
            for block in event.message.content:
                if isinstance(block, ToolUseContentBlock):
                    print(f"[{block.name}] {json.dumps(block.input)}")
                if isinstance(block, TextContentBlock) and block.text.strip():
                    print(f"\n{block.text}")

        if isinstance(event, SDKResultMessage):
            print(f"\n--- {event.subtype} ---")
            if event.is_error:
                print(f"Error: {event.error}")


if __name__ == "__main__":
    asyncio.run(main())
