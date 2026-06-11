"""FastAPI application that proxies NewsAPI queries and logs them to MongoDB."""

import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI, HTTPException, Query
from pymongo import DESCENDING
from pymongo.errors import PyMongoError

from .db import mongo
from .news_client import NewsAPIError, fetch_news

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("newsproxy")


@asynccontextmanager
async def lifespan(_: FastAPI):
    await mongo.connect()
    try:
        yield
    finally:
        await mongo.close()


app = FastAPI(title="News API Proxy", version="1.0.0", lifespan=lifespan)


@app.get("/health", tags=["ops"])
async def health() -> dict:
    """Liveness probe: process is up and serving."""
    return {"status": "ok"}


@app.get("/ready", tags=["ops"])
async def ready() -> dict:
    """Readiness probe: dependencies (MongoDB) are reachable."""
    try:
        await mongo.ping()
    except (PyMongoError, RuntimeError) as exc:
        raise HTTPException(status_code=503, detail=f"MongoDB unavailable: {exc}")
    return {"status": "ready"}


@app.get("/news", tags=["news"])
async def news(
    q: str = Query(..., min_length=1, description="Text search query"),
    page_size: int = Query(20, ge=1, le=100),
    page: int = Query(1, ge=1),
) -> dict:
    """Proxy a search to NewsAPI and persist the query/response to history."""
    try:
        result = await fetch_news(q, page_size=page_size, page=page)
    except NewsAPIError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)

    record = {
        "query": q,
        "params": {"page_size": page_size, "page": page},
        "total_results": result.get("totalResults"),
        "articles_count": len(result.get("articles", [])),
        "response": result,
        "created_at": datetime.now(timezone.utc),
    }
    try:
        await mongo.history.insert_one(dict(record))
    except PyMongoError as exc:
        # Don't fail the proxied request just because history logging failed.
        logger.warning("Failed to persist history: %s", exc)

    return result


@app.get("/history", tags=["news"])
async def history(
    n: int = Query(None, ge=1, le=100, description="Number of latest records"),
) -> dict:
    """Return the ``n`` most recent query/response records from MongoDB."""
    from .config import get_settings

    limit = n or get_settings().history_default
    try:
        cursor = (
            mongo.history.find({}, {"_id": 0})
            .sort("created_at", DESCENDING)
            .limit(limit)
        )
        items = await cursor.to_list(length=limit)
    except (PyMongoError, RuntimeError) as exc:
        raise HTTPException(status_code=503, detail=f"MongoDB unavailable: {exc}")

    return {"count": len(items), "items": items}


@app.post("/internal/reconnect", tags=["ops"])
async def reconnect() -> dict:
    """Reconnect to MongoDB using freshly read credentials.

    Invoked by the credential-rotation CronJob after it rotates the secret so
    the app picks up the new password without a restart.
    """
    try:
        await mongo.reconnect()
    except PyMongoError as exc:
        raise HTTPException(status_code=503, detail=f"Reconnect failed: {exc}")
    return {"status": "reconnected"}
