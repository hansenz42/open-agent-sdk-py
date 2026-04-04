"""
Example 11: Custom Tools with define_tool() + create_sdk_mcp_server()

Shows the define_tool() helper and in-process MCP server creation.
This is an alternative to passing tools directly — bundle them as an
MCP server and connect via mcp_servers.

Run: python examples/11_custom_mcp_tools.py
"""

import asyncio
import json
import os
from open_agent_sdk import create_agent
from open_agent_sdk.sdk_mcp_server import create_sdk_mcp_server
from open_agent_sdk.types import (
    SDKAssistantMessage,
    SDKResultMessage,
    TextContentBlock,
    ToolUseContentBlock,
)
from open_agent_sdk.tools.types import define_tool

# --- Tool definitions ---

_TEMPS: dict[str, int] = {
    "tokyo": 22,
    "london": 14,
    "paris": 16,
    "new york": 18,
    "beijing": 25,
}

_CONVERSIONS: dict = {
    "km": {"miles": lambda v: v * 0.621371, "m": lambda v: v * 1000},
    "miles": {"km": lambda v: v * 1.60934, "m": lambda v: v * 1609.34},
    "kg": {"lbs": lambda v: v * 2.20462, "g": lambda v: v * 1000},
    "lbs": {"kg": lambda v: v * 0.453592, "g": lambda v: v * 453.592},
}


async def _get_temperature(input_data: dict, ctx) -> str:
    city = input_data.get("city", "unknown")
    unit = input_data.get("unit", "celsius")
    temp_c = _TEMPS.get(city.lower(), 20)
    if unit == "fahrenheit":
        temp = temp_c * 9 / 5 + 32
        symbol = "\u00b0F"
    else:
        temp = temp_c
        symbol = "\u00b0C"
    return f"Temperature in {city}: {temp}{symbol}"


async def _convert_units(input_data: dict, ctx) -> str:
    value = float(input_data.get("value", 0))
    from_unit = input_data.get("from_unit", "")
    to_unit = input_data.get("to_unit", "")
    fn = _CONVERSIONS.get(from_unit, {}).get(to_unit)
    if not fn:
        return f"Cannot convert from {from_unit} to {to_unit}"
    return f"{value} {from_unit} = {fn(value):.4f} {to_unit}"


get_temperature = define_tool(
    name="get_temperature",
    description="Get the current temperature at a location",
    input_schema={
        "properties": {
            "city": {"type": "string", "description": "City name"},
            "unit": {
                "type": "string",
                "enum": ["celsius", "fahrenheit"],
                "description": "Temperature unit (default: celsius)",
            },
        },
        "required": ["city"],
    },
    is_read_only=True,
    call=_get_temperature,
)

convert_units = define_tool(
    name="convert_units",
    description="Convert between measurement units (km, miles, m, kg, lbs, g)",
    input_schema={
        "properties": {
            "value": {"type": "number", "description": "Value to convert"},
            "from_unit": {"type": "string", "description": "Source unit"},
            "to_unit": {"type": "string", "description": "Target unit"},
        },
        "required": ["value", "from_unit", "to_unit"],
    },
    is_read_only=True,
    call=_convert_units,
)

# Bundle tools into an in-process MCP server
utility_server = create_sdk_mcp_server(
    name="utilities",
    tools=[get_temperature, convert_units],
)


async def main():
    print(
        "--- Example 11: Custom MCP Tools (define_tool + create_sdk_mcp_server) ---\n"
    )

    agent = create_agent(
        model=os.environ.get("CODEANY_MODEL", "claude-sonnet-4-6"),
        max_turns=10,
        mcp_servers={"utilities": utility_server},
    )

    async for event in agent.query(
        "What is the temperature in Tokyo and Paris (in Fahrenheit)? "
        "Also convert 100 km to miles. Be brief."
    ):
        if isinstance(event, SDKAssistantMessage):
            for block in event.message.content:
                if isinstance(block, ToolUseContentBlock):
                    print(f"[{block.name}] {json.dumps(block.input)}")
                if isinstance(block, TextContentBlock) and block.text.strip():
                    print(f"\n{block.text}")

        if isinstance(event, SDKResultMessage):
            cost = event.total_cost_usd
            print(f"\nDone: ${cost:.4f}")
            if event.is_error:
                print(f"Error: {event.error}")


if __name__ == "__main__":
    asyncio.run(main())
