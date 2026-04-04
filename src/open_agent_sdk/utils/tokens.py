"""
Token Estimation & Cost Tracking.

Provides rough token estimation and model pricing.
"""

from __future__ import annotations

import json

from open_agent_sdk.types import ApiMessage, TextContentBlock, TokenUsage


def estimate_tokens(text: str) -> int:
    """Rough token estimation: ~4 chars per token."""
    return max(1, len(text) // 4)


def estimate_messages_tokens(messages: list[ApiMessage]) -> int:
    """Estimate tokens for a list of ApiMessage objects."""
    total = 0
    for msg in messages:
        content = msg.content
        if isinstance(content, str):
            total += estimate_tokens(content)
        elif isinstance(content, list):
            for block in content:
                if isinstance(block, TextContentBlock):
                    total += estimate_tokens(block.text)
                else:
                    total += estimate_tokens(json.dumps(block.model_dump(mode="json")))
        else:
            total += estimate_tokens(str(content))
    return total


def get_context_window_size(model: str) -> int:
    """Get the context window size for a model."""
    if "opus-4" in model and "1m" in model:
        return 1_000_000
    if "opus-4" in model:
        return 200_000
    if "sonnet-4" in model:
        return 200_000
    if "haiku-4" in model:
        return 200_000
    if "claude-3" in model:
        return 200_000
    return 200_000


AUTOCOMPACT_BUFFER_TOKENS = 13_000


def get_auto_compact_threshold(model: str) -> int:
    """Get the auto-compact threshold for a model."""
    return get_context_window_size(model) - AUTOCOMPACT_BUFFER_TOKENS


# Model pricing (USD per token)
MODEL_PRICING: dict[str, dict[str, float]] = {
    "claude-opus-4-6": {"input": 15 / 1_000_000, "output": 75 / 1_000_000},
    "claude-opus-4-5": {"input": 15 / 1_000_000, "output": 75 / 1_000_000},
    "claude-sonnet-4-6": {"input": 3 / 1_000_000, "output": 15 / 1_000_000},
    "claude-sonnet-4-5": {"input": 3 / 1_000_000, "output": 15 / 1_000_000},
    "claude-haiku-4-5": {"input": 0.8 / 1_000_000, "output": 4 / 1_000_000},
    "claude-3-5-sonnet": {"input": 3 / 1_000_000, "output": 15 / 1_000_000},
    "claude-3-5-haiku": {"input": 0.8 / 1_000_000, "output": 4 / 1_000_000},
    "claude-3-opus": {"input": 15 / 1_000_000, "output": 75 / 1_000_000},
}


def estimate_cost(model: str, usage: TokenUsage | dict[str, int]) -> float:
    """Estimate cost from usage and model."""
    pricing = None
    for key, val in MODEL_PRICING.items():
        if key in model:
            pricing = val
            break
    if pricing is None:
        pricing = {"input": 3 / 1_000_000, "output": 15 / 1_000_000}

    if isinstance(usage, TokenUsage):
        inp = usage.input_tokens
        out = usage.output_tokens
    else:
        inp = usage.get("input_tokens", 0)
        out = usage.get("output_tokens", 0)

    return inp * pricing["input"] + out * pricing["output"]
