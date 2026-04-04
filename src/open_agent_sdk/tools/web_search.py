"""
WebSearchTool - Web search via DuckDuckGo HTML.
"""

from __future__ import annotations

import re

from pydantic import BaseModel, Field

from open_agent_sdk.tools.types import ToolCallResult, define_tool


class WebSearchInput(BaseModel):
    query: str = Field(description="The search query")
    num_results: int = Field(default=5, description="Number of results to return")


async def _web_search_call(input_data: WebSearchInput, context) -> str | ToolCallResult:
    query = input_data.query
    num_results = input_data.num_results

    try:
        import httpx
        from urllib.parse import quote_plus

        encoded = quote_plus(query)
        url = f"https://html.duckduckgo.com/html/?q={encoded}"

        async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
            response = await client.get(
                url,
                headers={"User-Agent": "Mozilla/5.0 (compatible; AgentSDK/1.0)"},
            )

            if response.status_code >= 400:
                return ToolCallResult(
                    data=f"Search failed: HTTP {response.status_code}",
                    is_error=True,
                )

            html = response.text

            # Parse search results
            link_pattern = re.compile(
                r'<a rel="nofollow" class="result__a" href="([^"]*)"[^>]*>([\s\S]*?)</a>',
                re.IGNORECASE,
            )
            snippet_pattern = re.compile(
                r'<a class="result__snippet"[^>]*>([\s\S]*?)</a>',
                re.IGNORECASE,
            )

            links = []
            for m in link_pattern.finditer(html):
                href = m.group(1)
                title = re.sub(r"<[^>]+>", "", m.group(2)).strip()
                if href and title and "duckduckgo.com" not in href:
                    links.append({"title": title, "url": href})

            snippets = []
            for m in snippet_pattern.finditer(html):
                snippets.append(re.sub(r"<[^>]+>", "", m.group(1)).strip())

            results = []
            for i in range(min(num_results, len(links))):
                link = links[i]
                entry = f"{i + 1}. {link['title']}\n   {link['url']}"
                if i < len(snippets) and snippets[i]:
                    entry += f"\n   {snippets[i]}"
                results.append(entry)

            return (
                "\n\n".join(results) if results else f'No results found for "{query}"'
            )

    except ImportError:
        return ToolCallResult(
            data="Error: httpx is required for WebSearch. Install with: pip install httpx",
            is_error=True,
        )
    except Exception as e:
        return ToolCallResult(data=f"Search error: {e}", is_error=True)


WebSearchTool = define_tool(
    name="WebSearch",
    description=(
        "Search the web for information. Returns search results with titles, URLs, and snippets."
    ),
    input_schema=WebSearchInput,
    is_read_only=True,
    is_concurrency_safe=True,
    call=_web_search_call,
)
