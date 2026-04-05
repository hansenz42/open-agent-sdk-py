"""
Token Estimation & Cost Tracking.

Provides rough token estimation and model pricing.
"""

from __future__ import annotations

from typing import Any


def estimate_tokens(text: str) -> int:
    """Rough token estimation: ~4 chars per token."""
    return max(1, len(text) // 4)


def estimate_messages_tokens(messages: list[dict[str, Any]]) -> int:
    """Estimate tokens for a message array."""
    total = 0
    for msg in messages:
        content = msg.get("content", "")
        if isinstance(content, str):
            total += estimate_tokens(content)
        elif isinstance(content, list):
            for block in content:
                if isinstance(block, dict):
                    if "text" in block:
                        total += estimate_tokens(str(block["text"]))
                    elif "content" in block:
                        total += estimate_tokens(str(block["content"]))
                    else:
                        import json

                        total += estimate_tokens(json.dumps(block))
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
    # OpenAI models
    if "gpt-4o" in model:
        return 128_000
    if "gpt-4-turbo" in model:
        return 128_000
    if "gpt-4" in model:
        return 8_192
    if "gpt-3.5" in model:
        return 16_385
    if "o1" in model or "o3" in model or "o4" in model:
        return 200_000
    # DeepSeek models
    if "deepseek" in model:
        return 128_000
    # Qwen models
    if "qwen" in model:
        return 128_000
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
    # OpenAI models
    "gpt-4o": {"input": 2.5 / 1_000_000, "output": 10 / 1_000_000},
    "gpt-4o-mini": {"input": 0.15 / 1_000_000, "output": 0.6 / 1_000_000},
    "gpt-4-turbo": {"input": 10 / 1_000_000, "output": 30 / 1_000_000},
    "o1": {"input": 15 / 1_000_000, "output": 60 / 1_000_000},
    "o3": {"input": 10 / 1_000_000, "output": 40 / 1_000_000},
    "o4-mini": {"input": 1.1 / 1_000_000, "output": 4.4 / 1_000_000},
    # DeepSeek models
    "deepseek-chat": {"input": 0.27 / 1_000_000, "output": 1.1 / 1_000_000},
    "deepseek-reasoner": {"input": 0.55 / 1_000_000, "output": 2.19 / 1_000_000},
    # Qwen models
    "qwen-plus": {"input": 0.8 / 1_000_000, "output": 2 / 1_000_000},
    "qwen-turbo": {"input": 0.3 / 1_000_000, "output": 0.6 / 1_000_000},
}


def estimate_cost(model: str, usage: dict[str, int]) -> float:
    """Estimate cost from usage and model."""
    pricing = None
    for key, val in MODEL_PRICING.items():
        if key in model:
            pricing = val
            break
    if pricing is None:
        pricing = {"input": 3 / 1_000_000, "output": 15 / 1_000_000}

    return (
        usage.get("input_tokens", 0) * pricing["input"]
        + usage.get("output_tokens", 0) * pricing["output"]
    )
