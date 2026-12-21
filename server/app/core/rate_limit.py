"""Rate limiting with shared Redis counters when REDIS_URL is configured.

Without Redis, development uses process-local counters. Production multi-instance
deployments should configure REDIS_URL so limits are shared across API replicas.
"""
from collections import defaultdict, deque
from time import monotonic

from fastapi import Request
from fastapi.responses import JSONResponse

from app.core.config import settings

_WINDOWS = {
    "/api/auth/login": (10, 60),
    "/api/auth/register": (5, 3600),
    "/api/auth/password-reset/request": (4, 3600),
    "/api/auth/resend-verification": (4, 3600),
    "/api/auth/verify-email": (10, 600),
}
_BUCKETS = defaultdict(deque)
_REDIS = None
_REDIS_SCRIPT = "local n=redis.call('INCR',KEYS[1]); if n==1 then redis.call('EXPIRE',KEYS[1],ARGV[1]); end; return {n,redis.call('TTL',KEYS[1])}"


def _cleanup_local_buckets(now: float) -> None:
    """Drop expired per-IP buckets so one-off client addresses cannot grow memory forever."""
    for bucket_key, bucket in list(_BUCKETS.items()):
        policy = _WINDOWS.get(bucket_key[0])
        if not bucket or not policy or now - bucket[-1] >= policy[1]:
            _BUCKETS.pop(bucket_key, None)


async def rate_limit_middleware(request: Request, call_next):
    path = request.url.path
    policy = _WINDOWS.get(path)
    if policy and request.method == "POST":
        limit, window = policy
        client_ip = request.client.host if request.client else "unknown"
        key = f"srjp:ratelimit:{path}:{client_ip}"
        if settings.redis_url:
            global _REDIS
            try:
                if _REDIS is None:
                    from redis.asyncio import from_url
                    _REDIS = from_url(settings.redis_url, decode_responses=True, socket_connect_timeout=2, socket_timeout=2)
                count, ttl = await _REDIS.eval(_REDIS_SCRIPT, 1, key, window)
            except Exception:
                return JSONResponse(status_code=503, content={"detail": "Authentication protection is temporarily unavailable. Please retry shortly."})
            if int(count) > limit:
                return JSONResponse(status_code=429, content={"detail": "Too many requests. Please wait before trying again."}, headers={"Retry-After": str(max(1, int(ttl)))})
        else:
            bucket = _BUCKETS[(path, client_ip)]
            now = monotonic()
            while bucket and now - bucket[0] >= window:
                bucket.popleft()
            if len(bucket) >= limit:
                retry_after = max(1, int(window - (now - bucket[0])))
                return JSONResponse(status_code=429, content={"detail": "Too many requests. Please wait before trying again."}, headers={"Retry-After": str(retry_after)})
            bucket.append(now)
            if len(_BUCKETS) > 10000:
                _cleanup_local_buckets(now)
    return await call_next(request)
