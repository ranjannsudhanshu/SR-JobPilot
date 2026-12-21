"""Process-local rate limiter. Use a shared Redis store for multi-instance production."""
from collections import defaultdict, deque
from time import monotonic

from fastapi import Request
from fastapi.responses import JSONResponse

_WINDOWS = {
    "/api/auth/login": (10, 60),
    "/api/auth/register": (5, 3600),
    "/api/auth/password-reset/request": (4, 3600),
    "/api/auth/resend-verification": (4, 3600),
    "/api/auth/verify-email": (10, 600),
}
_BUCKETS = defaultdict(deque)


async def rate_limit_middleware(request: Request, call_next):
    path = request.url.path
    policy = _WINDOWS.get(path)
    if policy and request.method == "POST":
        limit, window = policy
        forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
        client_ip = forwarded or (request.client.host if request.client else "unknown")
        key = (path, client_ip)
        now = monotonic()
        bucket = _BUCKETS[key]
        while bucket and now - bucket[0] >= window:
            bucket.popleft()
        if len(bucket) >= limit:
            retry_after = max(1, int(window - (now - bucket[0])))
            return JSONResponse(
                status_code=429,
                content={"detail": "Too many requests. Please wait before trying again."},
                headers={"Retry-After": str(retry_after)},
            )
        bucket.append(now)
        if len(_BUCKETS) > 10000:
            for old_key in list(_BUCKETS)[:2000]:
                if not _BUCKETS[old_key]:
                    _BUCKETS.pop(old_key, None)
    return await call_next(request)
