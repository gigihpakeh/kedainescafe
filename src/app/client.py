"""Fetches pages from the source site."""

import asyncio

import httpx

from . import VERSION
from .errors import ApiError

BASE_URL = "https://maps.kedainescafe.com"


class SourceClient:
    def __init__(self, timeout: float, transport: httpx.AsyncBaseTransport | None = None):
        self._timeout = timeout
        self._transport = transport

    async def _get(self, path: str, params: dict[str, str]) -> str:
        try:
            # httpx limits each phase separately; asyncio.timeout limits the total.
            async with (
                asyncio.timeout(self._timeout),
                httpx.AsyncClient(
                    base_url=BASE_URL,
                    timeout=self._timeout,
                    transport=self._transport,
                    headers={"User-Agent": f"kedainescafe-api/{VERSION}", "Accept": "text/html"},
                ) as http,
            ):
                response = await http.get(path, params=params)
        except (TimeoutError, httpx.TimeoutException):
            raise ApiError(
                504, "UPSTREAM_TIMEOUT", "The source site did not respond in time."
            ) from None
        except httpx.HTTPError:
            raise ApiError(502, "UPSTREAM_ERROR", "Could not reach the source site.") from None
        if response.status_code != 200:
            raise ApiError(
                502, "UPSTREAM_ERROR", f"The source site replied with HTTP {response.status_code}."
            )
        return response.text

    async def search(self, lat: float, lng: float) -> str:
        # Fixed-point, because very small floats would otherwise be sent as 1e-07.
        return await self._get("/home/search", {"pos": f"{lat:.7f},{lng:.7f}"})

    async def detail(self, outlet_id: int) -> str:
        return await self._get("/home/outlet_detail", {"id": str(outlet_id)})
