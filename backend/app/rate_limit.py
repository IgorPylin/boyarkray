"""In-memory rate limit. One API worker is assumed; not shared across processes."""

from __future__ import annotations

import threading
import time
from collections import defaultdict

from fastapi import HTTPException, Request

from app.config import get_settings

_lock = threading.Lock()
_hits: dict[str, list[float]] = defaultdict(list)


def client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip() or "unknown"
    if request.client:
        return request.client.host
    return "unknown"


def enforce_rate_limit(request: Request, bucket: str, limit: int, window_seconds: int) -> None:
    if get_settings().environment == "test":
        return
    now = time.monotonic()
    key = f"{bucket}:{client_ip(request)}"
    with _lock:
        recent = [stamp for stamp in _hits[key] if now - stamp < window_seconds]
        if len(recent) >= limit:
            _hits[key] = recent
            raise HTTPException(status_code=429, detail="Слишком много запросов, попробуйте позже")
        recent.append(now)
        _hits[key] = recent
