"""
Example 13: Hooks System

Demonstrates lifecycle hooks that observe and can control engine behavior.
Hook events: SessionStart, PreToolUse, PostToolUse, Stop, SessionEnd, etc.

Run: python examples/13_hooks.py
"""

import asyncio
import json
import os
from open_agent_sdk import create_agent, HookRegistry, HookInput, HookOutput
from open_agent_sdk.hooks import HookDefinition


async def main():
    print("--- Example 13: Hooks System ---\n")

    hooks = HookRegistry()

    async def on_session_start(inp: HookInput) -> HookOutput:
        print(f"[Hook:SessionStart] session={inp.session_id}")
        return HookOutput()

    async def on_pre_tool_use(inp: HookInput) -> HookOutput:
        print(f"[Hook:PreToolUse] tool={inp.tool_name}")
        # Uncomment to block a specific tool:
        # if inp.tool_name == "Bash":
        #     return HookOutput(deny=True, reason="Bash is disabled")
        return HookOutput()

    async def on_post_tool_use(inp: HookInput) -> HookOutput:
        print(f"[Hook:PostToolUse] tool={inp.tool_name}")
        return HookOutput()

    async def on_stop(inp: HookInput) -> HookOutput:
        print("[Hook:Stop] agent loop finished")
        return HookOutput()

    async def on_session_end(inp: HookInput) -> HookOutput:
        print("[Hook:SessionEnd]")
        return HookOutput()

    hooks.register("SessionStart", HookDefinition(handler=on_session_start))
    hooks.register("PreToolUse", HookDefinition(handler=on_pre_tool_use))
    hooks.register("PostToolUse", HookDefinition(handler=on_post_tool_use))
    hooks.register("Stop", HookDefinition(handler=on_stop))
    hooks.register("SessionEnd", HookDefinition(handler=on_session_end))

    agent = create_agent(
        model=os.environ.get("CODEANY_MODEL", "claude-sonnet-4-6"),
        max_turns=5,
        hook_registry=hooks,
    )

    async for event in agent.query("List the Python files in the src/ directory."):
        if event.get("type") == "assistant":
            for block in event.get("message", {}).get("content", []):
                if block.get("type") == "tool_use":
                    print(
                        f"[Tool] {block['name']}({json.dumps(block.get('input', {}))[:80]})"
                    )
                if block.get("type") == "text" and block.get("text", "").strip():
                    print(f"\nAssistant: {block['text']}")

        if event.get("type") == "result":
            usage = event.get("usage", {})
            print(f"\n--- Result: {event.get('subtype')} ---")
            print(
                f"Tokens: {usage.get('input_tokens', 0)} in / {usage.get('output_tokens', 0)} out"
            )


if __name__ == "__main__":
    asyncio.run(main())
