"""
AgentTool - Spawn subagents for parallel/delegated work.
"""

from __future__ import annotations

import os

from open_agent_sdk.types import (
    AgentDefinition,
    ToolContext,
    ToolDefinition,
    ToolInputSchema,
    ToolResult,
)

# Store for registered agent definitions
_registered_agents: dict[str, AgentDefinition] = {}

# Built-in agents
BUILTIN_AGENTS: dict[str, AgentDefinition] = {
    "Explore": AgentDefinition(
        description="Fast agent for exploring codebases.",
        prompt=(
            "You are a codebase exploration agent. Search through files and code "
            "to answer questions. Be thorough but efficient. Use Glob to find files, "
            "Grep to search content, and Read to examine files."
        ),
        tools=["Read", "Glob", "Grep", "Bash"],
    ),
    "Plan": AgentDefinition(
        description="Software architect agent for designing implementation plans.",
        prompt=(
            "You are a software architect. Design implementation plans for the given task. "
            "Identify critical files, consider trade-offs, and provide step-by-step plans."
        ),
        tools=["Read", "Glob", "Grep", "Bash"],
    ),
}


def register_agents(agents: dict[str, AgentDefinition]) -> None:
    global _registered_agents
    _registered_agents = {**_registered_agents, **agents}


def clear_agents() -> None:
    global _registered_agents
    _registered_agents = {}


async def _agent_call(input_data: dict, context: ToolContext) -> ToolResult:
    from open_agent_sdk.engine import QueryEngine
    from open_agent_sdk.tools import filter_tools, get_all_base_tools
    from open_agent_sdk.types import QueryEngineConfig

    agent_type = input_data.get("subagent_type", "general-purpose")
    prompt = input_data.get("prompt", "")

    # Find agent definition
    agent_def = _registered_agents.get(agent_type) or BUILTIN_AGENTS.get(agent_type)

    # Determine tools
    tools = get_all_base_tools()
    if agent_def and agent_def.tools:
        tools = filter_tools(tools, agent_def.tools)

    # Remove AgentTool from subagent to prevent infinite recursion
    tools = [t for t in tools if t.name != "Agent"]

    system_prompt = (
        agent_def.prompt
        if agent_def
        else "You are a helpful assistant. Complete the given task using the available tools."
    )

    config = QueryEngineConfig(
        cwd=context.cwd,
        model=input_data.get("model")
        or context.model
        or os.environ.get("CODEANY_MODEL", "claude-sonnet-4-6"),
        provider=context.provider,
        tools=tools,
        system_prompt=system_prompt,
        max_turns=agent_def.max_turns if agent_def and agent_def.max_turns else 10,
        max_tokens=16384,
    )

    engine = QueryEngine(config)

    result_text = ""
    tool_calls: list[str] = []

    try:
        async for event in engine.submit_message(prompt):
            if isinstance(event, dict):
                if event.get("type") == "assistant":
                    msg = event.get("message", {})
                    for block in msg.get("content", []):
                        if isinstance(block, dict):
                            if block.get("type") == "text" and block.get("text"):
                                result_text = block["text"]
                            if block.get("type") == "tool_use" and block.get("name"):
                                tool_calls.append(block["name"])
    except Exception as e:
        return ToolResult(content=f"Subagent error: {e}", is_error=True)

    output = result_text or "(Subagent completed with no text output)"
    if tool_calls:
        output += f"\n[Tools used: {', '.join(tool_calls)}]"

    return ToolResult(content=output)


# Build the tool definition
AgentTool = ToolDefinition(
    name="Agent",
    description=(
        "Launch a subagent to handle complex, multi-step tasks autonomously. "
        "Subagents have their own context and can run specialized tool sets."
    ),
    input_schema=ToolInputSchema(
        properties={
            "prompt": {
                "type": "string",
                "description": "The task for the agent to perform",
            },
            "description": {
                "type": "string",
                "description": "A short (3-5 word) description of the task",
            },
            "subagent_type": {
                "type": "string",
                "description": 'The type of agent to use (e.g., "Explore", "Plan")',
            },
            "model": {
                "type": "string",
                "description": "Optional model override for this agent",
            },
        },
        required=["prompt", "description"],
    ),
    call=_agent_call,
)
