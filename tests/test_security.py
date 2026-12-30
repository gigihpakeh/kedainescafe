import ipaddress

from fastapi.testclient import TestClient

from app.factory import create_app

SEARCH = "/v1/outlets?lat=-6.1754&lng=106.8272"
KEY_A, KEY_B = "a" * 32, "b" * 32
KEYS = {"auth_mode": "key", "api_keys": {"web": KEY_A, "mobile": KEY_B}}


def test_api_key(make_client, source):
    client = make_client(**KEYS)
    for headers in ({}, {"X-API-Key": "wrong"}, {"X-API-Key": f"web:{KEY_A}"}):
        response = client.get(SEARCH, headers=headers)
        assert response.status_code == 401
    assert source.requests == []
    assert client.get(SEARCH, headers={"X-API-Key": KEY_B}).status_code == 200
    assert client.get("/health").status_code == 200


def test_key_is_not_logged(make_client, caplog):
    with caplog.at_level("INFO"):
        make_client(**KEYS).get(SEARCH, headers={"X-API-Key": KEY_A})
    assert "key=web" in caplog.text
    assert KEY_A not in caplog.text
    assert "106.8272" not in caplog.text


def test_rate_limit_is_separate_per_key(make_client):
    client = make_client(**KEYS, rate_limit=2)
    statuses = [client.get(SEARCH, headers={"X-API-Key": KEY_A}).status_code for _ in range(3)]
    assert statuses == [200, 200, 429]
    assert client.get(SEARCH, headers={"X-API-Key": KEY_B}).status_code == 200


def test_allowed_ips(make_client):
    networks = (ipaddress.ip_network("203.0.113.0/24"),)
    assert make_client(allowed_ips=networks).get(SEARCH).status_code == 200
    response = make_client(ip="198.51.100.1", allowed_ips=networks).get(SEARCH)
    assert response.json()["error"]["code"] == "IP_NOT_ALLOWED"


def test_forwarded_header_only_trusted_on_request(make_client):
    networks = (ipaddress.ip_network("198.51.100.7/32"),)
    headers = {"X-Forwarded-For": "198.51.100.7"}
    assert make_client(allowed_ips=networks).get(SEARCH, headers=headers).status_code == 403
    client = make_client(allowed_ips=networks, trust_proxy=True)
    assert client.get(SEARCH, headers=headers).status_code == 200


def test_platform_ip_header_wins_over_forwarded_header(make_client):
    networks = (ipaddress.ip_network("198.51.100.7/32"),)
    client = make_client(allowed_ips=networks, trust_proxy=True, ip_header="cf-connecting-ip")
    real = {"CF-Connecting-IP": "198.51.100.7"}
    spoofed = {"CF-Connecting-IP": "192.0.2.1", "X-Forwarded-For": "198.51.100.7"}
    assert client.get(SEARCH, headers=real).status_code == 200
    assert client.get(SEARCH, headers=spoofed).status_code == 403


def test_cors(make_client):
    client = make_client(**KEYS, cors_origins=("https://example.com",))
    response = client.options(
        SEARCH,
        headers={"Origin": "https://example.com", "Access-Control-Request-Method": "GET"},
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "https://example.com"


def test_config_error_blocks_data(monkeypatch):
    client = TestClient(create_app(env={}))
    assert client.get("/health").status_code == 503
    assert client.get(SEARCH).json()["error"]["code"] == "CONFIG_ERROR"
