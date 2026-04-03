"""Quick smoke test: imports + tool listing."""

from open_agent_sdk import (
    Agent,
    create_agent,
    query,
    get_all_base_tools,
    filter_tools,
    define_tool,
    to_api_tool,
    create_sdk_mcp_server,
)
from open_agent_sdk.types import (
    ToolDefinition,
    ToolContext,
    ToolResult,
    AgentOptions,
    QueryResult,
    ConversationMessage,
    TokenUsage,
    ThinkingConfig,
    PermissionMode,
)
from open_agent_sdk.engine import QueryEngine
from open_agent_sdk.session import save_session, load_session, list_sessions
from open_agent_sdk.hooks import HookRegistry
from open_agent_sdk.utils.tokens import estimate_tokens, estimate_cost
from open_agent_sdk.utils.retry import with_retry
from open_agent_sdk.utils.compact import should_auto_compact
from open_agent_sdk.utils.context import get_git_status, discover_project_context_files
from open_agent_sdk.utils.messages import normalize_messages_for_api


def main():
    tools = get_all_base_tools()
    print(f"All imports OK. {len(tools)} built-in tools:")
    for t in tools:
        print(f"  - {t.name}")

    # Verify define_tool works
    custom = define_tool(
        name="TestTool",
        description="A test tool",
        input_schema={"properties": {"x": {"type": "string"}}, "required": ["x"]},
        call=lambda inp, ctx: "hello",
    )
    print(f"\nCustom tool created: {custom.name}")

    # Verify to_api_tool works
    api_tool = to_api_tool(custom)
    print(f"API tool: {api_tool}")

    # Verify token estimation
    tokens = estimate_tokens("Hello world, this is a test.")
    print(f"\nToken estimate for test string: {tokens}")

    print("\nAll checks passed!")


if __name__ == "__main__":
    main()
