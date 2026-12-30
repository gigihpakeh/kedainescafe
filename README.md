# Kedai NESCAFÉ API

![Logo](https://maps.kedainescafe.com/assets/images/booth-nescafe.png)

**English** | [Bahasa Indonesia](README.id.md)

A small JSON API that finds Kedai NESCAFÉ outlets near a location, with distance and queue time. It reads live from [maps.kedainescafe.com](https://maps.kedainescafe.com), with no cache.

> **Unofficial project.** It is not affiliated with, endorsed by or supported by Nestlé, NESCAFÉ or Kedai NESCAFÉ. All trademarks and data belong to their owners. The source site's terms of use have not been reviewed, so check them before you use this, and keep your request volume low.

## Features

- Outlets within 5 km of a coordinate, nearest first
- Queue time as a number (`queue_minutes`) and as the original text (`queue_text`)
- Outlet detail: address, photos and a Google Maps link
- Public, or private with one or more API keys
- Rate limit, IP allowlist and CORS settings
- Runs on Vercel, Docker, a plain VPS or Cloudflare Workers
- Interactive documentation at `/docs`

## Quick start

Requires Python 3.12 or newer.

```bash
git clone https://github.com/gigihpakeh/kedainescafe.git
cd kedainescafe
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # set API_KEYS, or AUTH_MODE=public
uvicorn app.main:app --app-dir src --env-file .env --no-proxy-headers
```

Then open <http://127.0.0.1:8000/docs>.

## Usage

```bash
curl "http://127.0.0.1:8000/v1/outlets?lat=-6.1754&lng=106.8272" \
  -H "X-API-Key: YOUR_KEY"
```

The data below is invented to show the shape of a response:

```json
{
  "data": [
    {
      "id": 101,
      "name": "Contoh Satu",
      "distance_km": 0.35,
      "queue_minutes": 1,
      "queue_text": "1 menit",
      "lat": -6.176,
      "lng": 106.829,
      "maps_url": "https://www.google.com/maps/search/?api=1&query=-6.176,106.829"
    }
  ],
  "meta": { "count": 1, "lat": -6.1754, "lng": 106.8272, "radius_km": 5 }
}
```

| Endpoint | Purpose |
|---|---|
| `GET /v1/outlets?lat=&lng=` | Outlets near a location |
| `GET /v1/outlets/{id}` | Detail of one outlet |
| `GET /health` | Readiness check |
| `GET /docs` | Interactive documentation |

`X-API-Key` holds the key only, **without** its name. For `API_KEYS=web:abc...`, send `abc...`.

See the [API reference](docs/API.md) for every field and error code.

## Deploy

| Platform | Guide | Rate limit |
|---|---|---|
| Vercel | [Vercel](docs/INSTALLATION.md#vercel) | Approximate |
| VPS with Docker | [Docker](docs/INSTALLATION.md#vps-with-docker) | Exact |
| VPS without Docker | [systemd](docs/INSTALLATION.md#vps-without-docker) | Exact |
| Cloudflare Workers | [Workers](docs/INSTALLATION.md#cloudflare-workers) | Approximate |

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `AUTH_MODE` | `key` | `key` (private) or `public` |
| `API_KEYS` | empty | `name:key`, comma separated, each key at least 32 characters |
| `RATE_LIMIT` | `30` | Requests per window, `0` = unlimited |
| `RATE_LIMIT_WINDOW` | `60` | Window length in seconds |
| `ALLOWED_IPS` | empty | Allowed IP addresses or CIDR ranges, empty = all |
| `TRUST_PROXY` | `false` (`true` on Vercel) | Read the caller's IP from the reverse proxy |
| `CORS_ORIGINS` | empty | Websites allowed to call from a browser, `*` = any |
| `UPSTREAM_TIMEOUT` | `20` | Seconds to wait for the source site |

The default is private. If the configuration is wrong or `API_KEYS` is missing, data requests are refused and `/health` explains why.

## Limitations

- **The radius is fixed at 5 km** by the source site.
- **Distance is a straight line**, not the distance by road.
- **The queue format is only partly known.** Values such as `1 menit` become a number. Anything else keeps its text in `queue_text` and has `queue_minutes: null`. A `null` queue does not necessarily mean there is no queue.
- **It depends on the source site's HTML.** If the layout changes, the API replies `UPSTREAM_CHANGED` until the parser is updated.
- **The rate limit is counted in memory**, per process.
- **A key used in browser code is visible to anyone.** Call a private API from your server.

## Privacy

The coordinates you send are forwarded to the source site. The application does not log them, but your host or reverse proxy may log request URLs. See [privacy](docs/INSTALLATION.md#privacy-and-logs).

## Development

```bash
pip install -r requirements-dev.txt
pytest
ruff check .
ruff format --check .
```

Tests use invented HTML and never call the source site. See the [design notes](docs/DESIGN.md) for how the project is put together.

## License

[MIT](LICENSE). It covers the code, not the data from the source site.
