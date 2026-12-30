import pytest

from app.errors import ApiError
from app.parser import parse_detail, parse_queue, parse_search

from .conftest import fixture


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("-", (None, None)),
        ("", (None, None)),
        ("1 menit", (1, "1 menit")),
        ("  15   Menit ", (15, "15 Menit")),
        ("0 menit", (0, "0 menit")),
        ("1 jam", (None, "1 jam")),
        ("< 1 menit", (None, "< 1 menit")),
    ],
)
def test_queue(text, expected):
    assert parse_queue(text) == expected


def test_search():
    outlets = parse_search(fixture("search.html"))
    assert [o["id"] for o in outlets] == [101, 102, 103]
    assert outlets[0] == {
        "id": 101,
        "name": "Contoh Satu",
        "distance_km": 0.35,
        "queue_minutes": None,
        "queue_text": None,
        "lat": -6.176,
        "lng": 106.829,
        "maps_url": "https://www.google.com/maps/search/?api=1&query=-6.176,106.829",
    }
    assert outlets[1]["name"] == "Contoh & Dua"
    assert outlets[1]["queue_minutes"] == 1
    assert outlets[2]["queue_minutes"] == 12
    assert (outlets[2]["lat"], outlets[2]["maps_url"]) == (None, None)


def test_search_without_outlets():
    assert parse_search(fixture("search_empty.html")) == []


@pytest.mark.parametrize(
    "change",
    [
        lambda html: "<html><body>Under maintenance</body></html>",
        lambda html: html.replace("Antrian</th>", "Status</th>"),
        lambda html: html.replace("const mapData", "const points"),
        lambda html: html.replace("showOutletDetail(102)", "openOutlet(102)"),
        lambda html: html.replace("const mapData = [{", "const mapData = [oops{"),
        lambda html: html.replace('"distance":1.19999999999999995559,', ""),
    ],
)
def test_search_layout_change_is_not_an_empty_result(change):
    with pytest.raises(ApiError) as error:
        parse_search(change(fixture("search.html")))
    assert error.value.code == "UPSTREAM_CHANGED"


def test_detail():
    assert parse_detail(fixture("detail.html"), 101) == {
        "id": 101,
        "name": "Contoh Satu",
        "address": "Jl. Contoh No. 1, Jakarta Pusat 10110",
        "photos": ["https://example.com/photos/1.jpeg", "https://example.com/photos/2.jpeg"],
        "lat": -6.176,
        "lng": 106.829,
        "maps_url": "https://www.google.com/maps/search/?api=1&query=-6.176,106.829",
    }


def test_detail_unknown_id():
    with pytest.raises(ApiError) as error:
        parse_detail(fixture("detail_missing.html"), 999)
    assert error.value.status == 404


def test_detail_layout_change():
    with pytest.raises(ApiError) as error:
        parse_detail("<html><body>Error</body></html>", 101)
    assert error.value.code == "UPSTREAM_CHANGED"
