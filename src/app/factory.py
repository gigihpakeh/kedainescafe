"""Builds the FastAPI application."""

import logging
import sys
from collections.abc import Mapping
from typing import Annotated

import httpx
from fastapi import APIRouter, Depends, FastAPI, Path, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from . import VERSION, models
from .client import SourceClient
from .config import ConfigError, Settings, load_settings
from .errors import ApiError
from .parser import parse_detail, parse_search
from .security import RateLimiter, guard

# stdout, because Workers and some hosts label everything on stderr as an error.
logging.basicConfig(
    level=logging.INFO, format="%(levelname)s %(name)s: %(message)s", stream=sys.stdout
)
# httpx logs full URLs at INFO, which would record the caller's location.
logging.getLogger("httpx").setLevel(logging.WARNING)
logger = logging.getLogger("kedainescafe")

RADIUS_KM = 5
TITLE = "Kedai NESCAFE API"
DESCRIPTION = (
    "**Unofficial** wrapper around the outlet finder at maps.kedainescafe.com. "
    "Not affiliated with or endorsed by Nestle or NESCAFE. "
    "Every request reads live data from that site, with no cache."
)
ERRORS = {
    400: "Invalid parameter",
    401: "API key missing or wrong",
    403: "IP address not allowed",
    429: "Rate limit exceeded",
    502: "The source site failed or changed its layout",
    503: "The server is not configured correctly",
    504: "The source site took too long",
}


def _responses(*extra: tuple[int, str]) -> dict:
    return {
        status: {"model": models.Error, "description": text}
        for status, text in sorted([*ERRORS.items(), *extra])
    }


# Every handler and dependency is async: Cloudflare Workers cannot start threads.
router = APIRouter(prefix="/v1", dependencies=[Depends(guard)], tags=["Outlets"])


@router.get("/outlets", summary="Find outlets near a location", responses=_responses())
async def nearby_outlets(
    request: Request,
    lat: Annotated[
        float, Query(ge=-90, le=90, allow_inf_nan=False, description="Latitude", examples=[-6.1754])
    ],
    lng: Annotated[
        float,
        Query(ge=-180, le=180, allow_inf_nan=False, description="Longitude", examples=[106.8272]),
    ],
) -> models.OutletList:
    outlets = parse_search(await request.app.state.source.search(lat, lng))
    return models.OutletList(
        data=outlets,
        meta=models.SearchMeta(count=len(outlets), lat=lat, lng=lng, radius_km=RADIUS_KM),
    )


@router.get(
    "/outlets/{outlet_id}",
    summary="Outlet detail",
    responses=_responses((404, "Outlet not found")),
)
async def outlet_detail(
    request: Request,
    outlet_id: Annotated[int, Path(ge=1, le=2_147_483_647, examples=[1])],
) -> models.OutletResult:
    html = await request.app.state.source.detail(outlet_id)
    return models.OutletResult(data=parse_detail(html, outlet_id))


def _error(
    status: int, code: str, message: str, headers: dict[str, str] | None = None
) -> JSONResponse:
    return JSONResponse({"error": {"code": code, "message": message}}, status, headers)


async def _on_api_error(_: Request, exc: ApiError) -> JSONResponse:
    if exc.status >= 500:
        logger.error("%s: %s", exc.code, exc.message)
    return _error(exc.status, exc.code, exc.message, exc.headers)


async def _on_validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
    details = "; ".join(f"{item['loc'][-1]}: {item['msg']}" for item in exc.errors())
    return _error(400, "INVALID_PARAMETER", details)


async def _on_http_error(_: Request, exc: HTTPException) -> JSONResponse:
    codes = {
        404: ("ROUTE_NOT_FOUND", "This address does not exist. See /docs."),
        405: ("METHOD_NOT_ALLOWED", "This HTTP method is not supported."),
    }
    code, message = codes.get(exc.status_code, ("HTTP_ERROR", str(exc.detail)))
    return _error(exc.status_code, code, message, dict(exc.headers or {}))


async def _on_unexpected_error(_: Request, exc: Exception) -> JSONResponse:
    return _error(500, "INTERNAL_ERROR", "Something went wrong inside the API.")


def create_app(
    settings: Settings | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
    env: Mapping[str, str] | None = None,
    ip_header: str | None = None,
) -> FastAPI:
    """`env` replaces os.environ and `ip_header` the connection's address (used on Workers)."""
    config_error = None
    if settings is None:
        try:
            settings = load_settings(env)
        except ConfigError as exc:
            config_error = str(exc)
            settings = Settings()
            logger.error("Invalid configuration: %s", config_error)

    app = FastAPI(title=TITLE, version=VERSION, description=DESCRIPTION)
    app.state.settings = settings
    app.state.config_error = config_error
    app.state.ip_header = ip_header
    app.state.limiter = RateLimiter(settings.rate_limit, settings.rate_limit_window)
    app.state.source = SourceClient(settings.upstream_timeout, transport)

    app.add_exception_handler(ApiError, _on_api_error)
    app.add_exception_handler(RequestValidationError, _on_validation_error)
    app.add_exception_handler(HTTPException, _on_http_error)
    app.add_exception_handler(Exception, _on_unexpected_error)

    @app.middleware("http")
    async def disable_caching(request: Request, call_next):
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        return response

    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_methods=["GET"],
            allow_headers=["X-API-Key"],
            expose_headers=[
                "Retry-After",
                "X-RateLimit-Limit",
                "X-RateLimit-Remaining",
                "X-RateLimit-Reset",
            ],
        )

    @app.get("/", include_in_schema=False)
    async def index() -> dict[str, str]:
        return {"name": TITLE, "version": VERSION, "docs": "/docs", "health": "/health"}

    @app.get("/health", summary="Check that the API is ready", tags=["System"])
    async def health() -> JSONResponse:
        if config_error:
            return _error(503, "CONFIG_ERROR", config_error)
        return JSONResponse({"status": "ok"})

    app.include_router(router)

    def openapi() -> dict:
        if not app.openapi_schema:
            schema = get_openapi(
                title=app.title,
                version=app.version,
                description=app.description,
                routes=app.routes,
            )
            for path in schema["paths"].values():
                for operation in path.values():
                    operation["responses"].pop("422", None)
            app.openapi_schema = schema
        return app.openapi_schema

    app.openapi = openapi
    return app
