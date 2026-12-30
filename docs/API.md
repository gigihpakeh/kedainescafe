# API reference

**English** | [Bahasa Indonesia](API.id.md)

All responses are JSON and carry `Cache-Control: no-store`. A running server also serves this reference interactively at `/docs`, and as OpenAPI at `/openapi.json`.

## Authentication

With `AUTH_MODE=key` (the default), send the key in the `X-API-Key` header on every `/v1` request. `/`, `/health`, `/docs` and `/openapi.json` never need a key.

## GET /v1/outlets

Outlets within 5 km, nearest first.

| Parameter | Required | Range |
|---|---|---|
| `lat` | yes | -90 to 90 |
| `lng` | yes | -180 to 180 |

```bash
curl "https://your-api.example.com/v1/outlets?lat=-6.1754&lng=106.8272" \
  -H "X-API-Key: YOUR_KEY"
```

Each item in `data`:

| Field | Type | Notes |
|---|---|---|
| `id` | number | Use it with `/v1/outlets/{id}` |
| `name` | string | |
| `distance_km` | number | Straight line from your coordinate |
| `queue_minutes` | number or null | See [queue values](#queue-values) |
| `queue_text` | string or null | The source's own text, in Indonesian |
| `lat`, `lng` | number or null | |
| `maps_url` | string or null | Google Maps link |

`meta` holds `count`, the `lat` and `lng` you sent, and `radius_km`.

No outlet nearby is not an error: the reply is `200` with `"data": []`.

### Queue values

| Source shows | `queue_minutes` | `queue_text` |
|---|---|---|
| `-` or nothing | `null` | `null` |
| `1 menit` | `1` | `"1 menit"` |
| Any other text | `null` | the text |

The source does not say what `-` means. It may be no queue, or a closed outlet.

## GET /v1/outlets/{id}

```bash
curl "https://your-api.example.com/v1/outlets/101" -H "X-API-Key: YOUR_KEY"
```

```json
{
  "data": {
    "id": 101,
    "name": "Contoh Satu",
    "address": "Jl. Contoh No. 1, Jakarta Pusat 10110",
    "photos": ["https://example.com/photos/1.jpeg"],
    "lat": -6.176,
    "lng": 106.829,
    "maps_url": "https://www.google.com/maps/search/?api=1&query=-6.176,106.829"
  }
}
```

`photos` may be empty. Photo links point to the source's own image server. The detail page has no queue or distance, so those appear only in the search.

## GET /health

`200 {"status": "ok"}` when ready, `503` with the reason when the configuration is wrong. It does not call the source site.

## Rate limit

Successful and limited responses include:

| Header | Meaning |
|---|---|
| `X-RateLimit-Limit` | Requests allowed per window |
| `X-RateLimit-Remaining` | Requests left |
| `X-RateLimit-Reset` | Seconds until the window ends |
| `Retry-After` | Only with `429` |

Each API key has its own count. In public mode, the count is per IP address (per /64 block for IPv6).

## Errors

```json
{ "error": { "code": "UPSTREAM_TIMEOUT", "message": "The source site did not respond in time." } }
```

| Status | Code | Meaning |
|---|---|---|
| 400 | `INVALID_PARAMETER` | A parameter is missing or out of range |
| 401 | `INVALID_API_KEY` | Key missing or wrong |
| 403 | `IP_NOT_ALLOWED` | Caller is not in `ALLOWED_IPS` |
| 404 | `NOT_FOUND` | No outlet has this ID |
| 404 | `ROUTE_NOT_FOUND` | No such address |
| 405 | `METHOD_NOT_ALLOWED` | Only `GET` is supported |
| 429 | `RATE_LIMITED` | Too many requests |
| 500 | `INTERNAL_ERROR` | A bug in the API |
| 502 | `UPSTREAM_ERROR` | The source site failed or cannot be reached |
| 502 | `UPSTREAM_CHANGED` | The source site's HTML is not recognized |
| 503 | `CONFIG_ERROR` | The server is misconfigured |
| 504 | `UPSTREAM_TIMEOUT` | The source site took too long |

## Calling from a browser

Set `CORS_ORIGINS` to your site's address, for example `https://example.com`. Preflight requests need no key and do not count against the limit. Remember that a key placed in browser code is public.
