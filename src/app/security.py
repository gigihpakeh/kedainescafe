"""IP allowlist, API key and rate limit."""

import hmac
import ipaddress
import logging
import math
import time
from collections.abc import Callable

from fastapi import Request, Response, Security
from fastapi.security import APIKeyHeader

from .config import Settings
from .errors import ApiError

logger = logging.getLogger("kedainescafe")

api_key_header = APIKeyHeader(
    name="X-API-Key", auto_error=False, description="Required when AUTH_MODE=key."
)

IPAddress = ipaddress.IPv4Address | ipaddress.IPv6Address


class RateLimiter:
    """Counts requests per identity in a fixed window, in this process's memory."""

    def __init__(self, limit: int, window: int, clock: Callable[[], float] = time.monotonic):
        self.limit = limit
        self.window = window
        self._clock = clock
        self._entries: dict[str, tuple[float, int]] = {}
        self._next_cleanup = 0.0

    def hit(self, identity: str) -> tuple[bool, int, int]:
        """Returns (allowed, remaining, seconds until the window ends)."""
        now = self._clock()
        if now >= self._next_cleanup:
            self._entries = {k: v for k, v in self._entries.items() if v[0] > now}
            self._next_cleanup = now + self.window

        end, count = self._entries.get(identity, (0.0, 0))
        if end <= now:
            end, count = now + self.window, 0
        allowed = count < self.limit
        if allowed:
            count += 1
        self._entries[identity] = (end, count)
        return allowed, self.limit - count, math.ceil(end - now)


def client_ip(request: Request, trust_proxy: bool, ip_header: str | None) -> IPAddress | None:
    """`ip_header` names a header set by the platform itself, which callers cannot forge."""
    raw = request.client.host if request.client else ""
    if ip_header:
        raw = request.headers.get(ip_header, "").strip() or raw
    elif trust_proxy:
        forwarded = ",".join(request.headers.getlist("x-forwarded-for"))
        raw = forwarded.rsplit(",", 1)[-1].strip() or raw
    try:
        address = ipaddress.ip_address(raw)
    except ValueError:
        return None
    return getattr(address, "ipv4_mapped", None) or address


def _public_identity(address: IPAddress | None) -> str:
    if address is None:
        return "ip:unknown"
    if address.version == 6:
        return f"ip:{ipaddress.ip_network((address, 64), strict=False)}"
    return f"ip:{address}"


def _key_name(settings: Settings, provided: str | None) -> str:
    match = None
    candidate = (provided or "").encode()
    for name, key in settings.api_keys.items():
        if hmac.compare_digest(candidate, key.encode()):
            match = name
    if match is None:
        raise ApiError(401, "INVALID_API_KEY", "The X-API-Key header is missing or wrong.")
    return match


async def guard(
    request: Request, response: Response, api_key: str | None = Security(api_key_header)
) -> None:
    """Runs before every data endpoint: IP allowlist, then API key, then rate limit."""
    state = request.app.state
    if state.config_error:
        raise ApiError(503, "CONFIG_ERROR", state.config_error)
    settings: Settings = state.settings
    limiter: RateLimiter = state.limiter

    address = client_ip(request, settings.trust_proxy, state.ip_header)
    if settings.allowed_ips and (
        address is None or not any(address in network for network in settings.allowed_ips)
    ):
        raise ApiError(403, "IP_NOT_ALLOWED", "This IP address is not allowed.")

    if settings.auth_mode == "key":
        name = _key_name(settings, api_key)
        identity = f"key:{name}"
        # Only the path is logged: the query string holds the caller's location.
        logger.info("%s %s key=%s", request.method, request.url.path, name)
    else:
        identity = _public_identity(address)

    if settings.rate_limit == 0:
        return
    allowed, remaining, reset = limiter.hit(identity)
    headers = {
        "X-RateLimit-Limit": str(settings.rate_limit),
        "X-RateLimit-Remaining": str(remaining),
        "X-RateLimit-Reset": str(reset),
    }
    if not allowed:
        raise ApiError(
            429,
            "RATE_LIMITED",
            f"Too many requests. Try again in {reset} seconds.",
            {**headers, "Retry-After": str(reset)},
        )
    response.headers.update(headers)
