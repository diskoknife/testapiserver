"""Thin async client for the upstream NewsAPI (https://newsapi.org/)."""

import httpx

from .config import get_settings


class NewsAPIError(Exception):
    """Raised when the upstream NewsAPI call fails."""

    def __init__(self, status_code: int, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.message = message


async def fetch_news(query: str, page_size: int = 20, page: int = 1) -> dict:
    """Proxy a text search to NewsAPI and return the parsed JSON response."""
    settings = get_settings()
    if not settings.news_api_key:
        raise NewsAPIError(503, "NEWS_API_KEY is not configured")

    params = {
        "q": query,
        "pageSize": page_size,
        "page": page,
        "apiKey": settings.news_api_key,
    }

    try:
        async with httpx.AsyncClient(timeout=settings.request_timeout) as client:
            response = await client.get(settings.news_api_url, params=params)
    except httpx.RequestError as exc:
        raise NewsAPIError(502, f"Failed to reach NewsAPI: {exc}") from exc

    if response.status_code != httpx.codes.OK:
        raise NewsAPIError(
            response.status_code,
            f"NewsAPI returned {response.status_code}: {response.text}",
        )

    return response.json()
