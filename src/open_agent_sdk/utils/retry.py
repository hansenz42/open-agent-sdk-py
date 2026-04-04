"""
Retry Logic with Exponential Backoff.

Handles API retries for rate limits, overloaded servers,
and transient failures.
"""

from __future__ import annotations

import asyncio
import random
from dataclasses import dataclass, field
from collections.abc import Awaitable, Callable
from typing import Any, TypeVar

T = TypeVar("T")


@dataclass
class RetryConfig:
    max_retries: int = 3
    base_delay_ms: int = 2000
    max_delay_ms: int = 30000
    retryable_status_codes: list[int] = field(
        default_factory=lambda: [429, 500, 502, 503, 529]
    )


DEFAULT_RETRY_CONFIG = RetryConfig()


def is_retryable_error(err: Any, config: RetryConfig = DEFAULT_RETRY_CONFIG) -> bool:
    """Check if an error is retryable."""
    status = getattr(err, "status_code", None) or getattr(err, "status", None)
    if status and status in config.retryable_status_codes:
        return True

    # Network errors
    if isinstance(err, (ConnectionError, TimeoutError, OSError)):
        return True

    # API overloaded
    body = getattr(err, "body", None)
    return bool(isinstance(body, dict) and body.get("type") == "overloaded_error")


def get_retry_delay(attempt: int, config: RetryConfig = DEFAULT_RETRY_CONFIG) -> float:
    """Calculate delay for exponential backoff (in seconds)."""
    delay_ms = config.base_delay_ms * (2**attempt)
    jitter_ms = delay_ms * 0.25 * (random.random() * 2 - 1)
    return min(delay_ms + jitter_ms, config.max_delay_ms) / 1000.0


async def with_retry(
    fn: Callable[[], Awaitable[T]],
    config: RetryConfig = DEFAULT_RETRY_CONFIG,
) -> T:
    """Execute an async function with retries."""
    last_error: Exception | None = None

    for attempt in range(config.max_retries + 1):
        try:
            return await fn()
        except Exception as err:
            last_error = err

            if not is_retryable_error(err, config):
                raise

            if attempt == config.max_retries:
                raise

            delay = get_retry_delay(attempt, config)
            await asyncio.sleep(delay)

    raise last_error  # type: ignore[misc]


def is_prompt_too_long_error(err: Any) -> bool:
    """Check if an error is a 'prompt too long' error."""
    status = getattr(err, "status_code", None) or getattr(err, "status", None)
    if status == 400:
        message = str(getattr(err, "message", "")) or str(err)
        return (
            "prompt is too long" in message
            or "max_tokens" in message
            or "context length" in message
        )
    return False


def is_auth_error(err: Any) -> bool:
    status = getattr(err, "status_code", None) or getattr(err, "status", None)
    return bool(status in (401, 403))


def is_rate_limit_error(err: Any) -> bool:
    status = getattr(err, "status_code", None) or getattr(err, "status", None)
    return status == 429


def format_api_error(err: Any) -> str:
    if is_auth_error(err):
        return "Authentication failed. Check your CODEANY_API_KEY."
    if is_rate_limit_error(err):
        return "Rate limit exceeded. Please retry after a short wait."
    status = getattr(err, "status_code", None) or getattr(err, "status", None)
    if status == 529:
        return "API overloaded. Please retry later."
    if is_prompt_too_long_error(err):
        return "Prompt too long. Auto-compacting conversation..."
    return f"API error: {err}"
