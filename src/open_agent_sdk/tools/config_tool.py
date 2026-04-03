"""
ConfigTool - Dynamic configuration management

Get/set global configuration and session settings.
"""

from __future__ import annotations

import json
from typing import Any

from open_agent_sdk.tools.types import define_tool

# In-memory config store
_config_store: dict[str, Any] = {}


def get_config(key: str) -> Any:
    """Get a config value."""
    return _config_store.get(key)


def set_config(key: str, value: Any) -> None:
    """Set a config value."""
    _config_store[key] = value


def clear_config() -> None:
    """Clear all config."""
    _config_store.clear()


async def _config_call(input_data: dict, context) -> str:
    action = input_data.get("action")
    key = input_data.get("key")
    value = input_data.get("value")

    if action == "get":
        if not key:
            return "key required for get"
        if key in _config_store:
            return json.dumps(_config_store[key])
        return f'Config key "{key}" not found'

    elif action == "set":
        if not key:
            return "key required for set"
        _config_store[key] = value
        return f"Config set: {key} = {json.dumps(value)}"

    elif action == "list":
        if not _config_store:
            return "No config values set."
        lines = [f"{k} = {json.dumps(v)}" for k, v in _config_store.items()]
        return "\n".join(lines)

    return f"Unknown action: {action}"


ConfigTool = define_tool(
    name="Config",
    description="Get or set configuration values. Supports session-scoped settings.",
    input_schema={
        "properties": {
            "action": {
                "type": "string",
                "enum": ["get", "set", "list"],
                "description": "Operation to perform",
            },
            "key": {"type": "string", "description": "Config key"},
            "value": {"description": "Config value (for set)"},
        },
        "required": ["action"],
    },
    is_read_only=False,
    is_concurrency_safe=True,
    call=_config_call,
)
