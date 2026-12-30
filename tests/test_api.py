import httpx
import pytest

from .conftest import fixture

SEARCH = "/v1/outlets?lat=-6.1754&lng=106.8272"


def test_search(make_client, source):
    response = make_client().get(SEARCH)
    assert response.status_code == 200
    assert response.json()["meta"] == {
        "count": 3,
        "lat": -6.1754,
        "lng": 106.8272,
        "radius_km": 5,
    }
    assert response.json()["data"][1]["queue_minutes"] == 1
    assert response.headers["cache-control"] == "no-store"
    sent = source.requests[0]
    assert sent.url.path == "/home/search"
    assert sent.url.params["pos"] == "-6.1754000,106.8272000"


def test_tiny_coordinate_is_sent_without_exponent(make_client, source):
    make_client().get("/v1/outlets?lat=0.0000001&lng=106")
    assert source.requests[0].url.params["pos"] == "0.0000001,106.0000000"


@pytest.mark.parametrize(
    "query",
    [
        "",
        "lat=-6",
        "lng=106",
        "lat=abc&lng=106",
        "lat=91&lng=106",
        "lat=-6&lng=181",
        "lat=nan&lng=106",
        "lat=-6&lng=inf",
    ],
)
def test_invalid_coordinates_never_reach_the_source(make_client, source, query):
    response = make_client().get(f"/v1/outlets?{query}")
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_PARAMETER"
    assert source.requests == []


def test_detail(make_client, source):
    response = make_client().get("/v1/outlets/101")
    assert response.status_code == 200
    assert len(response.json()["data"]["photos"]) == 2
    assert source.requests[0].url.params["id"] == "101"


@pytest.mark.parametrize("outlet_id", ["abc", "0", "-1", "99999999999"])
def test_invalid_id(make_client, source, outlet_id):
    assert make_client().get(f"/v1/outlets/{outlet_id}").status_code == 400
    assert source.requests == []


def test_unknown_id(make_client, source):
    source.body = fixture("detail_missing.html")
    response = make_client().get("/v1/outlets/999")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


@pytest.mark.parametrize(
    ("error", "status", "code"),
    [
        (httpx.ConnectError("x"), 502, "UPSTREAM_ERROR"),
        (httpx.ReadTimeout("x"), 504, "UPSTREAM_TIMEOUT"),
    ],
)
def test_source_unreachable(make_client, source, error, status, code):
    source.error = error
    response = make_client().get(SEARCH)
    assert (response.status_code, response.json()["error"]["code"]) == (status, code)


@pytest.mark.parametrize("status", [302, 404, 500])
def test_source_error_status(make_client, source, status):
    source.status = status
    response = make_client().get(SEARCH)
    assert (response.status_code, response.json()["error"]["code"]) == (502, "UPSTREAM_ERROR")


def test_unknown_route_and_method(make_client):
    client = make_client()
    assert client.get("/nope").json()["error"]["code"] == "ROUTE_NOT_FOUND"
    assert client.post("/v1/outlets/1").json()["error"]["code"] == "METHOD_NOT_ALLOWED"


def test_public_pages(make_client):
    client = make_client()
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/").json()["docs"] == "/docs"
    schema = client.get("/openapi.json").json()
    assert "422" not in schema["paths"]["/v1/outlets"]["get"]["responses"]
