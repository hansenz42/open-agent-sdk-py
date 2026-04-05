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
from typing import Any, AsyncGenerator

from open_agent_sdk.types import (
    QueryEngineConfig,
    ToolContext,
    ToolDefinition,
    ToolResult,
    TokenUsage,
)
from open_agent_sdk.providers.types import (
    CreateMessageParams,
    CreateMessageResponse,
    NormalizedMessageParam,
    NormalizedTool,
)
from open_agent_sdk.hooks import HookInput, HookOutput, HookRegistry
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

    # Skills listing
    try:
        from open_agent_sdk.skills.registry import format_skills_for_prompt
        from open_agent_sdk.utils.tokens import get_context_window_size

        skills_text = format_skills_for_prompt(get_context_window_size(config.model))
        if skills_text:
            parts.append("\n# Available Skills\n")
            parts.append(skills_text)
    except ImportError:
        pass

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
        self.provider = config.provider
        self.messages: list[dict[str, Any]] = []
        self.total_usage = TokenUsage()
        self.total_cost: float = 0.0
        self.turn_count: int = 0
        self.compact_state: AutoCompactState = create_auto_compact_state()
        self.session_id: str = config.session_id or str(uuid.uuid4())
        self.api_time_ms: float = 0.0
        self.hook_registry: HookRegistry | None = config.hook_registry

    async def submit_message(
        self,
        prompt: str | list[dict[str, Any]],
    ) -> AsyncGenerator[dict[str, Any], None]:
        """Submit a user message and run the agentic loop.

        Yields SDK message dicts as the agent works.
        """
        # Hook: SessionStart
        await self._execute_hooks("SessionStart")

        # Hook: UserPromptSubmit (can block)
        user_hook_results = await self._execute_hooks(
            "UserPromptSubmit", tool_input=prompt
        )
        if any(r.block for r in user_hook_results):
            yield {
                "type": "result",
                "subtype": "error_during_execution",
                "is_error": True,
                "usage": self.total_usage.model_dump(),
                "num_turns": 0,
                "cost": 0,
                "errors": ["Blocked by UserPromptSubmit hook"],
            }
            return

        # Add user message
        self.messages.append({"role": "user", "content": prompt})

        # Build tool definitions for API
        tools = [to_api_tool(t) for t in self.config.tools]

        # Build system prompt
        system_prompt = await build_system_prompt(self.config)

        # Emit init system message
        yield {
            "type": "system",
            "subtype": "init",
            "session_id": self.session_id,
            "tools": [t.name for t in self.config.tools],
            "model": self.config.model,
            "cwd": self.config.cwd,
            "mcp_servers": [],
            "permission_mode": "bypassPermissions",
        }

        # Agentic loop
        turns_remaining = self.config.max_turns
        budget_exceeded = False
        max_output_recovery_attempts = 0
        MAX_OUTPUT_RECOVERY = 3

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
                await self._execute_hooks("PreCompact")
                try:
                    compacted, _summary, new_state = await compact_conversation(
                        self.provider,
                        self.config.model,
                        self.messages,
                        self.compact_state,
                    )
                    self.messages = compacted
                    self.compact_state = new_state
                    await self._execute_hooks("PostCompact")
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
                response = await with_retry(
                    lambda: self._create_message(system_prompt, api_messages, tools)
                )
            except Exception as err:
                # Handle prompt-too-long by compacting
                if is_prompt_too_long_error(err) and not self.compact_state.compacted:
                    try:
                        compacted, _summary, new_state = await compact_conversation(
                            self.provider,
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

                yield {
                    "type": "result",
                    "subtype": "error_during_execution",
                    "usage": self.total_usage.model_dump(),
                    "num_turns": self.turn_count,
                    "cost": self.total_cost,
                    "is_error": True,
                    "error": str(err),
                    "traceback": traceback.format_exc(),
                }
                return

            # Track API timing
            self.api_time_ms += (time.monotonic() - api_start) * 1000

            # Track usage
            if response.usage:
                self.total_usage.input_tokens += response.usage.input_tokens
                self.total_usage.output_tokens += response.usage.output_tokens
                cache_create = response.usage.cache_creation_input_tokens or 0
                cache_read = response.usage.cache_read_input_tokens or 0
                self.total_usage.cache_creation_input_tokens += cache_create
                self.total_usage.cache_read_input_tokens += cache_read
                self.total_cost += estimate_cost(
                    self.config.model,
                    {
                        "input_tokens": response.usage.input_tokens,
                        "output_tokens": response.usage.output_tokens,
                    },
                )

            # Convert response content to dicts
            content_dicts = []
            for block in response.content:
                if block.type == "text":
                    content_dicts.append({"type": "text", "text": block.text})
                elif block.type == "tool_use":
                    content_dicts.append(
                        {
                            "type": "tool_use",
                            "id": block.id,
                            "name": block.name,
                            "input": block.input,
                        }
                    )

            # Add assistant message to conversation
            self.messages.append({"role": "assistant", "content": content_dicts})

            # Yield assistant message
            yield {
                "type": "assistant",
                "message": {
                    "role": "assistant",
                    "content": content_dicts,
                },
            }

            # Handle max_tokens recovery
            if (
                response.stop_reason == "max_tokens"
                and max_output_recovery_attempts < MAX_OUTPUT_RECOVERY
            ):
                max_output_recovery_attempts += 1
                self.messages.append(
                    {
                        "role": "user",
                        "content": "Please continue from where you left off.",
                    }
                )
                continue

            # Check for tool use blocks
            tool_use_blocks = [b for b in content_dicts if b.get("type") == "tool_use"]

            if not tool_use_blocks:
                break  # No tool calls - agent is done

            # Reset max_output recovery
            max_output_recovery_attempts = 0

            # Execute tools
            tool_results = await self._execute_tools(tool_use_blocks)

            # Yield tool results
            for result in tool_results:
                yield {
                    "type": "tool_result",
                    "result": {
                        "tool_use_id": result.tool_use_id,
                        "tool_name": (
                            result.content[:50]
                            if isinstance(result.content, str)
                            else ""
                        ),
                        "output": (
                            result.content
                            if isinstance(result.content, str)
                            else json.dumps(result.content)
                        ),
                    },
                }

            # Add tool results to conversation
            tool_result_blocks = []
            for r in tool_results:
                tool_result_blocks.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": r.tool_use_id,
                        "content": (
                            r.content
                            if isinstance(r.content, str)
                            else json.dumps(r.content)
                        ),
                        "is_error": r.is_error,
                    }
                )
            self.messages.append({"role": "user", "content": tool_result_blocks})

            if response.stop_reason == "end_turn":
                break

        # Hook: Stop (end of agentic loop)
        await self._execute_hooks("Stop")

        # Hook: SessionEnd
        await self._execute_hooks("SessionEnd")

        # Yield final result
        end_subtype = (
            "error_max_budget_usd"
            if budget_exceeded
            else "error_max_turns" if turns_remaining <= 0 else "success"
        )

        yield {
            "type": "result",
            "subtype": end_subtype,
            "session_id": self.session_id,
            "is_error": end_subtype != "success",
            "num_turns": self.turn_count,
            "total_cost_usd": self.total_cost,
            "duration_api_ms": round(self.api_time_ms),
            "usage": self.total_usage.model_dump(),
            "model_usage": {
                self.config.model: {
                    "input_tokens": self.total_usage.input_tokens,
                    "output_tokens": self.total_usage.output_tokens,
                }
            },
            "cost": self.total_cost,
        }

    async def _create_message(
        self,
        system_prompt: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> CreateMessageResponse:
        """Create a message via the LLM provider."""
        # Build normalized tool list
        normalized_tools: list[NormalizedTool] | None = None
        if tools:
            normalized_tools = [
                NormalizedTool(
                    name=t["name"],
                    description=t.get("description", ""),
                    input_schema=t.get("input_schema", {}),
                )
                for t in tools
            ]

        # Build normalized messages
        normalized_messages = [
            NormalizedMessageParam(
                role=m["role"],
                content=m["content"],
            )
            for m in messages
        ]

        thinking = None
        if (
            self.config.thinking
            and self.config.thinking.type == "enabled"
            and self.config.thinking.budget_tokens
        ):
            thinking = {
                "type": "enabled",
                "budget_tokens": self.config.thinking.budget_tokens,
            }

        params = CreateMessageParams(
            model=self.config.model,
            max_tokens=self.config.max_tokens,
            system=system_prompt,
            messages=normalized_messages,
            tools=normalized_tools,
            thinking=thinking,
        )

        return await self.provider.create_message(params)

    async def _execute_tools(
        self,
        tool_use_blocks: list[dict[str, Any]],
    ) -> list[ToolResult]:
        """Execute tool calls with concurrency control."""
        context = ToolContext(
            cwd=self.config.cwd,
            provider=self.provider,
            model=self.config.model,
            api_type=self.provider.api_type if self.provider else None,
        )
        tool_map = {t.name: t for t in self.config.tools}

        max_concurrency = int(os.environ.get("AGENT_SDK_MAX_TOOL_CONCURRENCY", "10"))

        # Partition: read-only (concurrent) vs mutation (serial)
        read_only: list[tuple[dict[str, Any], ToolDefinition | None]] = []
        mutations: list[tuple[dict[str, Any], ToolDefinition | None]] = []

        for block in tool_use_blocks:
            tool = tool_map.get(block.get("name", ""))
            if tool and tool.is_read_only():
                read_only.append((block, tool))
            else:
                mutations.append((block, tool))

        results: list[ToolResult] = []

        # Run read-only tools concurrently
        if read_only:
            sem = asyncio.Semaphore(max_concurrency)

            async def run_tool(blk: dict, t: ToolDefinition | None) -> ToolResult:
                async with sem:
                    return await self._call_single_tool(blk, t, context)

            ro_results = await asyncio.gather(
                *(run_tool(b, t) for b, t in read_only),
                return_exceptions=True,
            )
            for i, r in enumerate(ro_results):
                if isinstance(r, Exception):
                    block = read_only[i][0]
                    results.append(
                        ToolResult(
                            tool_use_id=block.get("id", ""),
                            content=f"Tool error: {r}",
                            is_error=True,
                        )
                    )
                else:
                    results.append(r)

        # Run mutation tools serially
        for block, tool in mutations:
            result = await self._call_single_tool(block, tool, context)
            results.append(result)

        return results

    async def _call_single_tool(
        self,
        block: dict[str, Any],
        tool: ToolDefinition | None,
        context: ToolContext,
    ) -> ToolResult:
        """Call a single tool with error handling."""
        tool_use_id = block.get("id", "")
        tool_name = block.get("name", "")
        tool_input = block.get("input", {})

        if tool is None:
            return ToolResult(
                tool_use_id=tool_use_id,
                content=f"Error: Unknown tool '{tool_name}'",
                is_error=True,
            )

        # Hook: PreToolUse (can block)
        pre_hook_results = await self._execute_hooks(
            "PreToolUse",
            tool_name=tool_name,
            tool_input=tool_input,
            tool_use_id=tool_use_id,
        )
        if any(r.block for r in pre_hook_results):
            msg = next(
                (r.message for r in pre_hook_results if r.message),
                "Blocked by PreToolUse hook",
            )
            return ToolResult(
                tool_use_id=tool_use_id,
                content=msg,
                is_error=True,
            )

        try:
            result = await tool.call(tool_input, context)
            result.tool_use_id = tool_use_id

            # Hook: PostToolUse
            await self._execute_hooks(
                "PostToolUse",
                tool_name=tool_name,
                tool_input=tool_input,
                tool_output=(
                    result.content
                    if isinstance(result.content, str)
                    else json.dumps(result.content)
                ),
                tool_use_id=tool_use_id,
            )

            return result
        except Exception as e:
            # Hook: PostToolUseFailure
            await self._execute_hooks(
                "PostToolUseFailure",
                tool_name=tool_name,
                tool_input=tool_input,
                tool_use_id=tool_use_id,
                error=str(e),
            )
            return ToolResult(
                tool_use_id=tool_use_id,
                content=f"Tool error: {e}",
                is_error=True,
            )

    async def _execute_hooks(
        self,
        event: str,
        **extra: Any,
    ) -> list[HookOutput]:
        """Execute hooks for a lifecycle event. Never throws."""
        if not self.hook_registry or not self.hook_registry.has_hooks(event):
            return []
        try:
            hook_input = HookInput(
                event=event,
                session_id=self.session_id,
                cwd=self.config.cwd,
                **extra,
            )
            return await self.hook_registry.execute(event, hook_input)
        except Exception:
            return []

    def get_messages(self) -> list[dict[str, Any]]:
        """Get the conversation messages."""
        return list(self.messages)
