"""Turns the source site's HTML into data.

Only the standard library is used, so that the same code runs on Cloudflare Workers.
"""

import json
import logging
import math
import re
from collections.abc import Iterator
from html.parser import HTMLParser
from urllib.parse import parse_qs, urlsplit

from .errors import ApiError, upstream_changed

logger = logging.getLogger("kedainescafe")

SEARCH_HEADERS = ["No", "Outlet", "Jarak", "Antrian"]
_MAP_DATA = re.compile(r"\bmapData\s*=\s*")
_ROW_ID = re.compile(r"showOutletDetail\(\s*(\d+)\s*\)")
_QUEUE = re.compile(r"(\d+)\s*(?:menit|mnt|min|mins|minute|minutes)\.?", re.IGNORECASE)
_VOID_TAGS = frozenset("area base br col embed hr img input link meta source track wbr".split())


class _Node:
    def __init__(self, tag: str, attrs: dict[str, str]):
        self.tag = tag
        self.attrs = attrs
        self.children: list[_Node | str] = []

    def iter(self, tag: str) -> Iterator["_Node"]:
        for child in self.children:
            if isinstance(child, _Node):
                if child.tag == tag:
                    yield child
                yield from child.iter(tag)

    def has_class(self, *names: str) -> bool:
        return set(names) <= set(self.attrs.get("class", "").split())

    def text(self) -> str:
        parts = (c if isinstance(c, str) else c.text() for c in self.children)
        return " ".join(" ".join(parts).split())


class _TreeBuilder(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = _Node("", {})
        self._open = [self.root]

    def handle_starttag(self, tag, attrs):
        node = _Node(tag, {name: value or "" for name, value in attrs})
        self._open[-1].children.append(node)
        if tag not in _VOID_TAGS:
            self._open.append(node)

    def handle_startendtag(self, tag, attrs):
        self._open[-1].children.append(_Node(tag, {name: value or "" for name, value in attrs}))

    def handle_endtag(self, tag):
        for index in range(len(self._open) - 1, 0, -1):
            if self._open[index].tag == tag:
                del self._open[index:]
                return

    def handle_data(self, data):
        self._open[-1].children.append(data)


def _tree(html: str) -> _Node:
    builder = _TreeBuilder()
    builder.feed(html)
    builder.close()
    return builder.root


def _number(value: object) -> float | None:
    try:
        number = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _location(lat: object, lng: object) -> dict:
    latitude, longitude = _number(lat), _number(lng)
    if latitude is None or longitude is None or latitude == longitude == 0:
        return {"lat": None, "lng": None, "maps_url": None}
    return {
        "lat": latitude,
        "lng": longitude,
        "maps_url": f"https://www.google.com/maps/search/?api=1&query={latitude},{longitude}",
    }


def parse_queue(text: str) -> tuple[int | None, str | None]:
    """Returns (minutes, original text). Unknown formats keep the text and have no number."""
    text = " ".join(text.split())
    if text in ("", "-"):
        return None, None
    match = _QUEUE.fullmatch(text)
    if match is None:
        logger.warning("Unknown queue format: %r", text[:50])
        return None, text
    return int(match[1]), text


def _map_data(html: str) -> dict[int, dict]:
    match = _MAP_DATA.search(html)
    if match is None:
        raise upstream_changed("mapData is missing")
    try:
        items, _ = json.JSONDecoder().raw_decode(html, match.end())
        return {int(item["id"]): item for item in items}
    except (ValueError, TypeError, KeyError):
        raise upstream_changed("mapData cannot be read") from None


def parse_search(html: str) -> list[dict]:
    """Returns the outlets in the order the source lists them, nearest first."""
    points = _map_data(html)
    root = _tree(html)
    if [cell.text() for cell in root.iter("th")] != SEARCH_HEADERS:
        raise upstream_changed("the table columns are different")

    outlets = []
    for row in root.iter("tr"):
        match = _ROW_ID.search(row.attrs.get("onclick", ""))
        if match is None:
            continue
        outlet_id = int(match[1])
        cells = [cell.text() for cell in row.iter("td")]
        point = points.get(outlet_id)
        distance = _number(point.get("distance")) if point else None
        if len(cells) != len(SEARCH_HEADERS) or distance is None:
            raise upstream_changed("a table row does not match mapData")
        minutes, queue_text = parse_queue(cells[3])
        outlets.append(
            {
                "id": outlet_id,
                "name": cells[1],
                "distance_km": round(distance, 2),
                "queue_minutes": minutes,
                "queue_text": queue_text,
                **_location(point.get("lat"), point.get("lng")),
            }
        )
    if {outlet["id"] for outlet in outlets} != set(points):
        raise upstream_changed("the table and mapData list different outlets")
    return outlets


def parse_detail(html: str, outlet_id: int) -> dict:
    root = _tree(html)
    divs = list(root.iter("div"))
    title = next((d.text() for d in divs if d.has_class("fw-bold", "font-lg")), None)
    address = next((d.text() for d in divs if d.has_class("fst-italic")), None)
    link = next(
        (a.attrs["href"] for a in root.iter("a") if "google.com/maps" in a.attrs.get("href", "")),
        None,
    )
    if title is None or not title.startswith("Outlet") or address is None or link is None:
        raise upstream_changed("the outlet detail is incomplete")

    name = title.removeprefix("Outlet").strip()
    # For an unknown ID the source replies 200 with every field empty.
    if not name and not address:
        raise ApiError(404, "NOT_FOUND", "Outlet not found.")

    lat, _, lng = parse_qs(urlsplit(link).query).get("query", [""])[0].partition(",")
    photos = [img.attrs.get("src", "") for img in root.iter("img")]
    return {
        "id": outlet_id,
        "name": name,
        "address": address or None,
        "photos": [src for src in photos if src.startswith(("https://", "http://"))],
        **_location(lat, lng),
    }
