import re
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request, status

_ZERO_WIDTH_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff]")
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]+")


def sanitize_prompt_field(value: str | None, max_len: int = 200) -> str:
    """Strip zero-width/control chars and newlines from user profile strings entering prompts."""
    if not value:
        return ""
    cleaned = _ZERO_WIDTH_RE.sub("", str(value))
    cleaned = _CONTROL_CHARS_RE.sub(" ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[:max_len]


def get_client_ip(request: Request) -> str:
    """Extract client IP safely behind Vercel/reverse proxies."""
    forwarded = request.headers.get("x-forwarded-for", "").strip()
    if forwarded:
        return forwarded.split(",")[0].strip()
    real_ip = request.headers.get("x-real-ip", "").strip()
    if real_ip:
        return real_ip
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


class SlidingWindowRateLimiter:
    """Lightweight per-instance sliding-window rate limiter.

    Note: In serverless deployments, each warm instance tracks its own window.
    Pair with Vercel Firewall / Upstash Redis for global cross-instance limits.
    """

    def __init__(self, max_requests: int, window_seconds: int = 60, max_keys: int = 10_000):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.max_keys = max_keys
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._last_prune = time.monotonic()

    def _prune(self, now: float) -> None:
        cutoff = now - self.window_seconds
        expired_keys = [k for k, q in self._hits.items() if not q or q[-1] <= cutoff]
        for k in expired_keys:
            self._hits.pop(k, None)
        if len(self._hits) > self.max_keys:
            # Drop oldest keys to keep memory bounded
            overflow = len(self._hits) - self.max_keys
            for k in list(self._hits.keys())[:overflow]:
                self._hits.pop(k, None)
        self._last_prune = now

    def check(self, key: str) -> tuple[bool, int]:
        """Return (allowed, retry_after_seconds)."""
        now = time.monotonic()
        if now - self._last_prune >= self.window_seconds:
            self._prune(now)

        cutoff = now - self.window_seconds
        bucket = self._hits[key]
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()

        if len(bucket) >= self.max_requests:
            retry_after = max(1, int(self.window_seconds - (now - bucket[0])) + 1)
            return False, retry_after

        bucket.append(now)
        return True, 0

    def enforce(self, key: str, detail: str = "Too many requests. Please slow down.") -> None:
        allowed, retry_after = self.check(key)
        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=detail,
                headers={"Retry-After": str(retry_after)},
            )


eval_token_limiter = SlidingWindowRateLimiter(max_requests=20, window_seconds=60)
signup_limiter = SlidingWindowRateLimiter(max_requests=15, window_seconds=60)
login_limiter = SlidingWindowRateLimiter(max_requests=20, window_seconds=60)
chat_limiter = SlidingWindowRateLimiter(max_requests=30, window_seconds=60)
mcp_limiter = SlidingWindowRateLimiter(max_requests=120, window_seconds=60)
