"""
Agent - High-level API.

Provides Agent class, create_agent(), and query() interfaces.

Usage:
    from open_agent_sdk import create_agent

    agent = create_agent(model="claude-sonnet-4-6")
    async for event in agent.query("Hello"):
        ...
"""

from __future__ import annotations

import os
import time
import traceback
import uuid
from collections.abc import AsyncGenerator
from typing import Any, cast

from open_agent_sdk.types import (
    AgentOptions,
    ApiMessage,
    Message,
    QueryEngineConfig,
    QueryResult,
    SDKAssistantMessage,
    SDKMessage,
    SDKResultMessage,
    TextContentBlock,
    TokenUsage,
    ToolDefinition,
    UserMessage,
    AssistantMessage,
    ConversationMessage,
)
from open_agent_sdk.engine import QueryEngine
from open_agent_sdk.tools import get_all_base_tools, filter_tools
from open_agent_sdk.tools.agent_tool import register_agents
from open_agent_sdk.session import SessionMetadata, save_session, load_session
from open_agent_sdk.sdk_mcp_server import is_sdk_server_config


class Agent:
    """High-level agent interface with multi-turn support."""

    def __init__(self, options: AgentOptions | None = None) -> None:
        self._cfg = options or AgentOptions()
        self._api_credentials = self._pick_credentials()
        self._model_id = (
            self._cfg.model or self._read_env("CODEANY_MODEL") or "claude-sonnet-4-6"
        )
        self._sid = self._cfg.session_id or str(uuid.uuid4())
        self._history: list[ApiMessage] = []
        self._message_log: list[Message] = []
        self._tool_pool: list[ToolDefinition] = self._build_tool_pool()
        self._setup_done = False

    def _pick_credentials(self) -> dict[str, str | None]:
        env_map = self._cfg.env or {}
        return {
            "key": (
                self._cfg.api_key
                or env_map.get("CODEANY_API_KEY")
                or env_map.get("CODEANY_AUTH_TOKEN")
                or self._read_env("CODEANY_API_KEY")
                or self._read_env("CODEANY_AUTH_TOKEN")
            ),
            "base_url": (
                self._cfg.base_url
                or env_map.get("CODEANY_BASE_URL")
                or self._read_env("CODEANY_BASE_URL")
            ),
        }

    @staticmethod
    def _read_env(key: str) -> str | None:
        val = os.environ.get(key)
        return val if val else None

    def _build_tool_pool(self) -> list[ToolDefinition]:
        raw = self._cfg.tools
        if raw is None:
            pool = get_all_base_tools()
        elif isinstance(raw, list) and raw and isinstance(raw[0], str):
            pool = filter_tools(get_all_base_tools(), cast(list[str], raw))
        elif isinstance(raw, list):
            pool = cast(list[ToolDefinition], raw)
        else:
            pool = get_all_base_tools()

        return filter_tools(pool, self._cfg.allowed_tools, self._cfg.disallowed_tools)

    async def _setup(self) -> None:
        if self._setup_done:
            return
        self._setup_done = True

        # Set env vars for anthropic SDK
        if self._api_credentials.get("key"):
            os.environ["ANTHROPIC_API_KEY"] = self._api_credentials["key"]  # type: ignore
        if self._api_credentials.get("base_url"):
            os.environ["ANTHROPIC_BASE_URL"] = self._api_credentials["base_url"]  # type: ignore

        # Register custom agent definitions
        if self._cfg.agents:
            register_agents(self._cfg.agents)

        # Connect MCP servers
        if self._cfg.mcp_servers:
            for name, config in self._cfg.mcp_servers.items():
                try:
                    if is_sdk_server_config(config):
                        self._tool_pool = [*self._tool_pool, *config.tools]
                    else:
                        from open_agent_sdk.mcp.client import connect_mcp_server

                        connection = await connect_mcp_server(name, config)
                        if connection.status == "connected" and connection.tools:
                            self._tool_pool = [*self._tool_pool, *connection.tools]
                except Exception as e:
                    print(f"[MCP] Failed to connect to '{name}': {e}")

        # Resume session
        if self._cfg.resume:
            session_data = await load_session(self._cfg.resume)
            if session_data:
                self._history = session_data.messages
                self._sid = self._cfg.resume

    async def query(
        self,
        prompt: str,
        **overrides: Any,
    ) -> AsyncGenerator[SDKMessage, None]:
        """Run a query with streaming events."""
        await self._setup()

        cwd = overrides.get("cwd") or self._cfg.cwd or os.getcwd()
        model = overrides.get("model") or self._cfg.model or self._model_id

        # Resolve tools with overrides
        tools = self._tool_pool
        if "allowed_tools" in overrides or "disallowed_tools" in overrides:
            tools = filter_tools(
                tools,
                overrides.get("allowed_tools"),
                overrides.get("disallowed_tools"),
            )
        if "tools" in overrides:
            ot = overrides["tools"]
            if isinstance(ot, list) and ot and isinstance(ot[0], str):
                tools = filter_tools(self._tool_pool, cast(list[str], ot))
            elif isinstance(ot, list):
                tools = cast(list[ToolDefinition], ot)

        # Build query engine config
        config = QueryEngineConfig(
            cwd=cwd,
            model=model,
            api_key=self._api_credentials.get("key"),
            base_url=self._api_credentials.get("base_url"),
            tools=tools,
            system_prompt=overrides.get("system_prompt") or self._cfg.system_prompt,
            append_system_prompt=overrides.get("append_system_prompt")
            or self._cfg.append_system_prompt,
            max_turns=overrides.get("max_turns", self._cfg.max_turns),
            max_budget_usd=overrides.get("max_budget_usd") or self._cfg.max_budget_usd,
            max_tokens=overrides.get("max_tokens", self._cfg.max_tokens),
            thinking=overrides.get("thinking") or self._cfg.thinking,
            include_partial_messages=overrides.get(
                "include_partial_messages", self._cfg.include_partial_messages
            ),
            agents=overrides.get("agents") or self._cfg.agents,
        )

        engine = QueryEngine(config)

        # Inject existing conversation history
        for msg in self._history:
            engine.messages.append(msg)

        # Run the engine
        try:
            async for event in engine.submit_message(prompt):
                yield event

                # Track assistant messages
                if isinstance(event, SDKAssistantMessage):
                    self._message_log.append(
                        AssistantMessage(
                            message=event.message,
                        )
                    )
        except Exception as exc:
            yield SDKResultMessage(
                subtype="error_during_execution",
                usage=TokenUsage(),
                num_turns=0,
                cost=0.0,
                is_error=True,
                error=str(exc),
                traceback=traceback.format_exc(),
            )

        # Persist conversation state for multi-turn
        self._history = engine.get_messages()

        # Track user message
        self._message_log.append(
            UserMessage(
                message=ConversationMessage(role="user", content=prompt),
            )
        )

        # Save session if configured
        if self._cfg.persist_session:
            await save_session(
                self._sid,
                self._history,
                SessionMetadata(id=self._sid, model=model, cwd=cwd),
            )

    async def prompt(
        self,
        text: str,
        **overrides: Any,
    ) -> QueryResult:
        """Send a prompt and collect the final answer."""
        t0 = time.monotonic()
        collected_text = ""
        collected_turns = 0
        collected_usage = TokenUsage()
        collected_error: str | None = None
        is_error = False

        async for ev in self.query(text, **overrides):
            if isinstance(ev, SDKAssistantMessage):
                fragments = [
                    block.text
                    for block in ev.message.content
                    if isinstance(block, TextContentBlock)
                ]
                if fragments:
                    collected_text = "".join(fragments)

            elif isinstance(ev, SDKResultMessage):
                collected_turns = ev.num_turns
                if ev.usage:
                    collected_usage = ev.usage
                if ev.is_error:
                    is_error = True
                    collected_error = ev.error

        duration_ms = round((time.monotonic() - t0) * 1000)

        return QueryResult(
            text=collected_text,
            usage=collected_usage,
            num_turns=collected_turns,
            duration_ms=duration_ms,
            messages=list(self._message_log),
            is_error=is_error,
            error=collected_error,
        )

    def get_messages(self) -> list[Message]:
        """Get conversation messages."""
        return list(self._message_log)

    def clear(self) -> None:
        """Reset conversation history."""
        self._history = []
        self._message_log = []

    async def set_model(self, model: str) -> None:
        self._model_id = model
        self._cfg.model = model

    @property
    def session_id(self) -> str:
        return self._sid


def create_agent(
    model: str | None = None,
    **kwargs: Any,
) -> Agent:
    """Create a new Agent instance.

    Usage:
        agent = create_agent(model="claude-sonnet-4-6", max_turns=10)
    """
    opts = AgentOptions(model=model, **kwargs)
    return Agent(opts)


async def query(
    prompt: str,
    model: str | None = None,
    **kwargs: Any,
) -> QueryResult:
    """One-shot query: create agent, send prompt, return result."""
    agent = create_agent(model=model, **kwargs)
    return await agent.prompt(prompt)
