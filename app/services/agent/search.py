from functools import lru_cache

from tavily import AsyncTavilyClient

from app.core.config import get_settings


@lru_cache
def get_client() -> AsyncTavilyClient:
    return AsyncTavilyClient(api_key=get_settings().tavily_api_key)


async def web_search(*, query: str) -> str:
    """Answer a general medical/health question via Tavily web search.

    Kept as a thin, isolated wrapper so tests can monkeypatch this function instead of
    hitting the real Tavily API (mirrors gemini_client.generate_structured).
    """
    client = get_client()
    result = await client.search(query, search_depth="advanced", include_answer="advanced", max_results=3)

    answer = result.get("answer")
    if answer:
        return answer

    snippets = [r["content"] for r in result.get("results", [])[:3] if r.get("content")]
    return "\n".join(snippets) if snippets else "No web search results found for this query."
