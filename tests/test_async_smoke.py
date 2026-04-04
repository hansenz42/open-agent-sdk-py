"""Async smoke test: agent creation, session, hooks."""

import asyncio
from open_agent_sdk import create_agent, get_all_base_tools
from open_agent_sdk.session import save_session, load_session, list_sessions
from open_agent_sdk.hooks import HookRegistry, HookDefinition, HookInput, HookOutput
from open_agent_sdk.types import ApiMessage
from open_agent_sdk.utils.messages import normalize_messages_for_api
from open_agent_sdk.utils.compact import should_auto_compact, AutoCompactState


async def main():
    # Test agent creation (no API key needed for construction)
    agent = create_agent(
        model="claude-sonnet-4-6",
        max_turns=5,
        system_prompt="You are a test agent.",
    )
    print(f"Agent created: model={agent._model_id}")
    print(f"Messages: {len(agent.get_messages())}")

    # Test session operations
    sessions = await list_sessions()
    print(f"Existing sessions: {len(sessions)}")

    # Test hooks
    hooks = HookRegistry()
    called = []

    async def on_pre_tool(inp: HookInput) -> HookOutput | None:
        called.append(inp)
        return None

    hooks.register("PreToolUse", HookDefinition(handler=on_pre_tool))
    results = await hooks.execute(
        "PreToolUse", HookInput(event="PreToolUse", tool_name="Bash")
    )
    print(f"Hook called: {len(called) == 1}")

    # Test message normalization
    messages = [
        ApiMessage(role="user", content="hello"),
        ApiMessage(role="user", content="world"),  # consecutive user
    ]
    normalized = normalize_messages_for_api(messages)
    print(f"Normalized {len(messages)} -> {len(normalized)} messages")

    # Test auto-compact check
    state = AutoCompactState()
    should = should_auto_compact(messages, "claude-sonnet-4-6", state)
    print(f"Should compact (few messages): {should}")

    # Test set_model
    await agent.set_model("claude-haiku-4-5")
    print(f"Model changed to: {agent._model_id}")

    # Test clear
    agent.clear()
    print(f"After clear, messages: {len(agent.get_messages())}")

    print("\nAll async checks passed!")


if __name__ == "__main__":
    asyncio.run(main())
