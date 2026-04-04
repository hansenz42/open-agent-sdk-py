"""
QueryEngine - Core agentic loop.

Manages the full conversation lifecycle:
1. Take user prompt
2. Build system prompt with context
3. Call LLM API with tools
4. Execute tool calls (concurrent read-only, serial mutations)
5. Send results back, repeat until done
6. Auto-compact when context exceeds threshold
7. Retry with exponential backoff on transient errors
"""

from __future__ import annotations

import asyncio
import json
import os
import time
import traceback
import uuid
from collections.abc import AsyncGenerator
from typing import Any, cast

import anthropic

from open_agent_sdk.types import (
    ApiAssistantContent,
    ApiMessage,
    ContentBlock,
    McpServerInfo,
    QueryEngineConfig,
    SDKAssistantMessage,
    SDKMessage,
    SDKResultMessage,
    SDKSystemMessage,
    SDKToolResultMessage,
    TextContentBlock,
    ToolCallOutput,
    ToolContext,
    ToolDefinition,
    ToolResult,
    ToolResultContentBlock,
    ToolUseContentBlock,
    TokenUsage,
)
from open_agent_sdk.tools.types import to_api_tool
from open_agent_sdk.utils.tokens import estimate_cost
from open_agent_sdk.utils.compact import (
    AutoCompactState,
    compact_conversation,
    create_auto_compact_state,
    micro_compact_messages,
    should_auto_compact,
)
from open_agent_sdk.utils.retry import is_prompt_too_long_error, with_retry
from open_agent_sdk.utils.context import get_system_context, get_user_context
from open_agent_sdk.utils.messages import normalize_messages_for_api


async def build_system_prompt(config: QueryEngineConfig) -> str:
    """Build system prompt from config and context."""
    if config.system_prompt:
        base = config.system_prompt
        if config.append_system_prompt:
            return base + "\n\n" + config.append_system_prompt
        return base

    parts: list[str] = []

    parts.append(
        "You are an AI assistant with access to tools. Use the tools provided to "
        "help the user accomplish their tasks.\n"
        "You should use tools when they would help you complete the task more "
        "accurately or efficiently."
    )

    # List available tools
    parts.append("\n# Available Tools\n")
    for tool in config.tools:
        parts.append(f"- **{tool.name}**: {tool.description}")

    # Agent definitions
    if config.agents:
        parts.append("\n# Available Subagents\n")
        for name, defn in config.agents.items():
            parts.append(f"- **{name}**: {defn.description}")

    # System context (git status, etc.)
    try:
        sys_ctx = await get_system_context(config.cwd)
        if sys_ctx:
            parts.append("\n# Environment\n")
            parts.append(sys_ctx)
    except Exception:
        pass

    # User context (AGENT.md, date)
    try:
        user_ctx = await get_user_context(config.cwd)
        if user_ctx:
            parts.append("\n# Project Context\n")
            parts.append(user_ctx)
    except Exception:
        pass

    parts.append(f"\n# Working Directory\n{config.cwd}")

    if config.append_system_prompt:
        parts.append("\n" + config.append_system_prompt)

    return "\n".join(parts)


class QueryEngine:
    """Core engine that runs the agentic loop."""

    def __init__(self, config: QueryEngineConfig) -> None:
        self.config = config
        self.client = anthropic.AsyncAnthropic(
            api_key=config.api_key,
            base_url=config.base_url,
        )
        self.messages: list[ApiMessage] = []
        self.total_usage = TokenUsage()
        self.total_cost: float = 0.0
        self.turn_count: int = 0
        self.compact_state: AutoCompactState = create_auto_compact_state()
        self.session_id: str = str(uuid.uuid4())
        self.api_time_ms: float = 0.0

    async def submit_message(
        self,
        prompt: str | list[ContentBlock],
    ) -> AsyncGenerator[SDKMessage, None]:
        """Submit a user message and run the agentic loop.

        Yields SDKMessage objects as the agent works.
        """
        # Add user message
        self.messages.append(ApiMessage(role="user", content=prompt))

        # Build tool definitions for API
        tools = [to_api_tool(t) for t in self.config.tools]

        # Build system prompt
        system_prompt = await build_system_prompt(self.config)

        # Emit init system message
        yield SDKSystemMessage(
            subtype="init",
            session_id=self.session_id,
            tools=[t.name for t in self.config.tools],
            model=self.config.model,
            cwd=self.config.cwd,
            mcp_servers=[],
            permission_mode="bypassPermissions",
        )

        # Agentic loop
        turns_remaining = self.config.max_turns
        budget_exceeded = False
        max_output_recovery_attempts = 0
        max_output_recovery = 3

        while turns_remaining > 0:
            # Check budget
            if (
                self.config.max_budget_usd
                and self.total_cost >= self.config.max_budget_usd
            ):
                budget_exceeded = True
                break

            # Auto-compact if context is too large
            if should_auto_compact(
                self.messages, self.config.model, self.compact_state
            ):
                try:
                    compacted, _summary, new_state = await compact_conversation(
                        self.client,
                        self.config.model,
                        self.messages,
                        self.compact_state,
                    )
                    self.messages = compacted
                    self.compact_state = new_state
                except Exception:
                    pass

            # Micro-compact: truncate large tool results
            api_messages = micro_compact_messages(
                normalize_messages_for_api(self.messages)
            )

            self.turn_count += 1
            turns_remaining -= 1

            # Make API call with retry
            api_start = time.monotonic()
            try:
                _api_messages = api_messages
                response = await with_retry(
                    lambda m=_api_messages: self._create_message(
                        system_prompt, m, tools
                    )
                )
            except Exception as err:
                # Handle prompt-too-long by compacting
                if is_prompt_too_long_error(err) and not self.compact_state.compacted:
                    try:
                        compacted, _summary, new_state = await compact_conversation(
                            self.client,
                            self.config.model,
                            self.messages,
                            self.compact_state,
                        )
                        self.messages = compacted
                        self.compact_state = new_state
                        turns_remaining += 1
                        self.turn_count -= 1
                        continue
                    except Exception:
                        pass

                yield SDKResultMessage(
                    subtype="error_during_execution",
                    usage=self.total_usage,
                    num_turns=self.turn_count,
                    cost=self.total_cost,
                    is_error=True,
                    error=str(err),
                    traceback=traceback.format_exc(),
                )
                return

            # Track API timing
            self.api_time_ms += (time.monotonic() - api_start) * 1000

            # Track usage
            if response.usage:
                self.total_usage.input_tokens += response.usage.input_tokens
                self.total_usage.output_tokens += response.usage.output_tokens
                cache_create = (
                    getattr(response.usage, "cache_creation_input_tokens", 0) or 0
                )
                cache_read = getattr(response.usage, "cache_read_input_tokens", 0) or 0
                self.total_usage.cache_creation_input_tokens += cache_create
                self.total_usage.cache_read_input_tokens += cache_read
                self.total_cost += estimate_cost(
                    self.config.model,
                    {
                        "input_tokens": response.usage.input_tokens,
                        "output_tokens": response.usage.output_tokens,
                    },
                )

            # Convert response content to typed content blocks
            content_blocks: list[ContentBlock] = []
            for block in response.content:
                if block.type == "text":
                    content_blocks.append(TextContentBlock(text=block.text))
                elif block.type == "tool_use":
                    content_blocks.append(
                        ToolUseContentBlock(
                            id=block.id,
                            name=block.name,
                            input=block.input,
                        )
                    )

            # Add assistant message to conversation
            self.messages.append(ApiMessage(role="assistant", content=content_blocks))

            # Yield assistant message
            yield SDKAssistantMessage(
                session_id=self.session_id,
                message=ApiAssistantContent(role="assistant", content=content_blocks),
            )

            # Handle max_tokens recovery
            if (
                response.stop_reason == "max_tokens"
                and max_output_recovery_attempts < max_output_recovery
            ):
                max_output_recovery_attempts += 1
                self.messages.append(
                    ApiMessage(
                        role="user",
                        content="Please continue from where you left off.",
                    )
                )
                continue

            # Check for tool use blocks
            tool_use_blocks = [
                b for b in content_blocks if isinstance(b, ToolUseContentBlock)
            ]

            if not tool_use_blocks:
                break  # No tool calls - agent is done

            # Reset max_output recovery
            max_output_recovery_attempts = 0

            # Execute tools
            tool_results = await self._execute_tools(tool_use_blocks)

            # Yield tool results and add them to the conversation
            tool_result_blocks: list[ContentBlock] = []
            for result in tool_results:
                name_hint = next(
                    (b.name for b in tool_use_blocks if b.id == result.tool_use_id), ""
                )
                output_str = (
                    result.content
                    if isinstance(result.content, str)
                    else (
                        json.dumps([b.model_dump(mode="json") for b in result.content])
                        if isinstance(result.content, list)
                        else ""
                    )
                )
                yield SDKToolResultMessage(
                    result=ToolCallOutput(
                        tool_use_id=result.tool_use_id,
                        tool_name=name_hint,
                        output=output_str,
                    )
                )
                tool_result_blocks.append(
                    ToolResultContentBlock(
                        tool_use_id=result.tool_use_id,
                        content=output_str,
                        is_error=result.is_error,
                    )
                )
            self.messages.append(ApiMessage(role="user", content=tool_result_blocks))

            if response.stop_reason == "end_turn":
                break

        # Yield final result
        end_subtype = (
            "error_max_budget_usd"
            if budget_exceeded
            else "error_max_turns" if turns_remaining <= 0 else "success"
        )

        yield SDKResultMessage(
            subtype=end_subtype,
            session_id=self.session_id,
            is_error=end_subtype != "success",
            num_turns=self.turn_count,
            total_cost_usd=self.total_cost,
            duration_api_ms=round(self.api_time_ms),
            usage=self.total_usage,
            model_usage={
                self.config.model: TokenUsage(
                    input_tokens=self.total_usage.input_tokens,
                    output_tokens=self.total_usage.output_tokens,
                )
            },
            cost=self.total_cost,
        )

    async def _create_message(
        self,
        system_prompt: str,
        messages: list[ApiMessage],
        tools: list[dict[str, Any]],
    ) -> Any:
        """Create a message via the Anthropic API."""
        params: dict[str, Any] = {
            "model": self.config.model,
            "max_tokens": self.config.max_tokens,
            "system": system_prompt,
            "messages": [m.model_dump(mode="json") for m in messages],
        }

        if tools:
            params["tools"] = tools

        if (
            self.config.thinking
            and self.config.thinking.type == "enabled"
            and self.config.thinking.budget_tokens
        ):
            params["thinking"] = {
                "type": "enabled",
                "budget_tokens": self.config.thinking.budget_tokens,
            }

        return await self.client.messages.create(**params)

    async def _execute_tools(
        self,
        tool_use_blocks: list[ToolUseContentBlock],
    ) -> list[ToolResult]:
        """Execute tool calls with concurrency control."""
        context = ToolContext(cwd=self.config.cwd)
        tool_map = {t.name: t for t in self.config.tools}

        max_concurrency = int(os.environ.get("AGENT_SDK_MAX_TOOL_CONCURRENCY", "10"))

        # Partition: read-only (concurrent) vs mutation (serial)
        read_only: list[tuple[ToolUseContentBlock, ToolDefinition | None]] = []
        mutations: list[tuple[ToolUseContentBlock, ToolDefinition | None]] = []

        for block in tool_use_blocks:
            tool = tool_map.get(block.name)
            if tool and tool.is_read_only():
                read_only.append((block, tool))
            else:
                mutations.append((block, tool))

        results: list[ToolResult] = []

        # Run read-only tools concurrently
        if read_only:
            sem = asyncio.Semaphore(max_concurrency)

            async def run_tool(
                blk: ToolUseContentBlock, t: ToolDefinition | None
            ) -> ToolResult:
                async with sem:
                    return await self._call_single_tool(blk, t, context)

            ro_results = await asyncio.gather(
                *(run_tool(b, t) for b, t in read_only),
                return_exceptions=True,
            )
            for i, r in enumerate(ro_results):
                if isinstance(r, BaseException):
                    block = read_only[i][0]
                    results.append(
                        ToolResult(
                            tool_use_id=block.id,
                            content=f"Tool error: {r}",
                            is_error=True,
                        )
                    )
                else:
                    results.append(cast(ToolResult, r))

        # Run mutation tools serially
        for block, tool in mutations:
            result = await self._call_single_tool(block, tool, context)
            results.append(result)

        return results

    async def _call_single_tool(
        self,
        block: ToolUseContentBlock,
        tool: ToolDefinition | None,
        context: ToolContext,
    ) -> ToolResult:
        """Call a single tool with error handling."""
        tool_use_id = block.id
        tool_name = block.name
        tool_input = block.input

        if tool is None:
            return ToolResult(
                tool_use_id=tool_use_id,
                content=f"Error: Unknown tool '{tool_name}'",
                is_error=True,
            )

        try:
            result = await tool.call(tool_input, context)
            result.tool_use_id = tool_use_id
            return result
        except Exception as e:
            return ToolResult(
                tool_use_id=tool_use_id,
                content=f"Tool error: {e}",
                is_error=True,
            )

    def get_messages(self) -> list[ApiMessage]:
        """Get the conversation messages."""
        return list(self.messages)
