"""Tests worker.py on CPython, with a stand-in for the Workers-only `workers` module."""

import asyncio
import importlib
import sys
import types

import httpx
import pytest


@pytest.fixture
def worker(monkeypatch):
    fake = types.ModuleType("workers")
    fake.WorkerEntrypoint = object
    fake.asgi = None
    fake.fetch = None
    monkeypatch.setitem(sys.modules, "workers", fake)
    monkeypatch.delitem(sys.modules, "worker", raising=False)
    yield importlib.import_module("worker")
    sys.modules.pop("worker", None)


def request() -> httpx.Request:
    return httpx.Request("GET", "https://example.com/page", headers={"Accept": "text/html"})


def test_transport(worker, monkeypatch):
    calls = []

    class Reply:
        status = 200

        async def text(self):
            return "<p>halo</p>"

    async def fetch(url, **options):
        calls.append((url, options))
        return Reply()

    monkeypatch.setattr(worker, "workers_fetch", fetch)
    response = asyncio.run(worker.FetchTransport().handle_async_request(request()))
    assert (response.status_code, response.text) == (200, "<p>halo</p>")
    url, options = calls[0]
    assert url == "https://example.com/page"
    assert options["redirect"] == "manual"
    assert options["headers"]["accept"] == "text/html"


def test_transport_failure(worker, monkeypatch):
    async def fetch(url, **options):
        raise RuntimeError("network down")

    monkeypatch.setattr(worker, "workers_fetch", fetch)
    with pytest.raises(httpx.ConnectError):
        asyncio.run(worker.FetchTransport().handle_async_request(request()))
