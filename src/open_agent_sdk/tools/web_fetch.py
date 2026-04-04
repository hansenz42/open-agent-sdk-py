"""
WebFetchTool - Fetch web content.
"""

from __future__ import annotations

import re
from typing import Any

from pydantic import BaseModel, Field

from open_agent_sdk.tools.types import ToolCallResult, define_tool


class WebFetchInput(BaseModel):
    url: str = Field(description="The URL to fetch content from")
    headers: dict[str, str] = Field(
        default_factory=dict, description="Optional HTTP headers"
    )


async def _web_fetch_call(input_data: WebFetchInput, context) -> str | ToolCallResult:
    url = input_data.url
    headers = input_data.headers

    try:
        import httpx

        async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
            response = await client.get(
                url,
                headers={
                    "User-Agent": "Mozilla/5.0 (compatible; AgentSDK/1.0)",
                    **headers,
                },
            )

            if response.status_code >= 400:
                return ToolCallResult(
                    data=f"HTTP {response.status_code}: {response.reason_phrase}",
                    is_error=True,
                )

            content_type = response.headers.get("content-type", "")
            text = response.text

            # Strip HTML tags for readability
            if "text/html" in content_type:
                text = re.sub(
                    r"<script[^>]*>[\s\S]*?</script>", "", text, flags=re.IGNORECASE
                )
                text = re.sub(
                    r"<style[^>]*>[\s\S]*?</style>", "", text, flags=re.IGNORECASE
                )
                text = re.sub(r"<[^>]+>", " ", text)
                text = re.sub(r"\s+", " ", text).strip()

            # Truncate very large responses
            if len(text) > 100000:
                text = text[:100000] + "\n...(truncated)"

            return text or "(empty response)"

    except ImportError:
        return ToolCallResult(
            data="Error: httpx is required for WebFetch. Install with: pip install httpx",
            is_error=True,
        )
    except Exception as e:
        return ToolCallResult(data=f"Error fetching {url}: {e}", is_error=True)


WebFetchTool = define_tool(
    name="WebFetch",
    description=(
        "Fetch content from a URL and return it as text. "
        "Supports HTML pages, JSON APIs, and plain text. Strips HTML tags for readability."
    ),
    input_schema=WebFetchInput,
    is_read_only=True,
    is_concurrency_safe=True,
    call=_web_fetch_call,
)
