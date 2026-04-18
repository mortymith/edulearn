"""
Rate limiting dependency for FastAPI.
Injects X-RateLimit-* headers into responses.
"""
import time
from collections import defaultdict
from fastapi import Request
from app.core.settings import settings

# Thread-safe in-memory sliding window counter
# 🔍 In production, replace with Redis/Valkey for distributed consistency
_rate_limit_store: defaultdict[str, list[float]] = defaultdict(list)


async def get_rate_limit_headers(
    request: Request,
    limit: int = 100,
    period: int = 60
) -> dict[str, str]:
    """
    FastAPI dependency that calculates rate limits and returns headers.
    Automatically applied to endpoints requiring rate limiting.
    
    Args:
        request: FastAPI Request object (auto-injected)
        limit: Max requests allowed in the window
        period: Window duration in seconds
    """
    client_ip = request.client.host if request.client else "127.0.0.1"
    now = time.time()
    window_start = now - period

    # Prune expired timestamps from the sliding window
    _rate_limit_store[client_ip] = [
        ts for ts in _rate_limit_store[client_ip] if ts > window_start
    ]

    current_count = len(_rate_limit_store[client_ip])
    if current_count < limit:
        _rate_limit_store[client_ip].append(now)
        remaining = limit - current_count - 1
    else:
        remaining = 0

    # Reset timestamp marks the end of the current rate limit window
    reset_timestamp = int(window_start + period)

    return {
        "X-RateLimit-Limit": str(limit),
        "X-RateLimit-Remaining": str(max(0, remaining)),
        "X-RateLimit-Reset": str(reset_timestamp),
    }