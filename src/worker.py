"""Entry point for Cloudflare Workers. The other deployments do not use this file."""

import httpx
from workers import WorkerEntrypoint, asgi
from workers import fetch as workers_fetch

from app.config import ENV_NAMES
from app.factory import create_app


class FetchTransport(httpx.AsyncBaseTransport):
    """Sends httpx requests through fetch(): Python's own TLS does not work on Workers."""

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        try:
            response = await workers_fetch(
                str(request.url),
                method=request.method,
                headers=dict(request.headers),
                redirect="manual",
            )
            text = await response.text()
        except Exception as exc:
            raise httpx.ConnectError(str(exc), request=request) from None
        return httpx.Response(response.status, text=text, request=request)


_app = None


class Default(WorkerEntrypoint):
    async def fetch(self, request):
        global _app
        if _app is None:
            # Variables and secrets live on self.env, not in os.environ. Built on the
            # first request, so they are never frozen into the startup snapshot.
            env = {
                name: str(value)
                for name in ENV_NAMES
                if (value := getattr(self.env, name, None)) is not None
            }
            _app = create_app(env=env, transport=FetchTransport(), ip_header="cf-connecting-ip")
        return await asgi.fetch(_app, request, self.env)
