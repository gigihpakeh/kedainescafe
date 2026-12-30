# Design notes

**English** | [Bahasa Indonesia](DESIGN.id.md)

## Goal

Offer the outlet finder at `maps.kedainescafe.com` as a JSON API that anyone can deploy on the platform they prefer. No database, no cache, no bulk download.

## Source site behaviour

Observed with a small number of requests in December 2026. Any of it may change.

| Item | Finding |
|---|---|
| Search | `GET /home/search?pos=lat,lng`, an HTML page |
| Radius | 5 km |
| Data | A table (No, Outlet, Jarak, Antrian) and a `mapData` JSON array with ID, distance and coordinates |
| Row count | 0 to 19 seen, with no apparent cap |
| Missing or malformed `pos` | HTTP 500, empty body |
| Detail | `GET /home/outlet_detail?id=`, an HTML fragment |
| Unknown ID | HTTP 200 with every field empty |
| Login | Not needed |
| Response time | About 1 to 2 seconds |
| `robots.txt` | None (404) |
| Terms of use | **Not reviewed** |

**Queue:** every value observed was `-`, at night when outlets were probably closed. The `N menit` format comes from the project owner and has not been seen by the parser on a live page.

## Parsing

- `mapData` supplies ID, distance and coordinates. The table supplies the name as displayed and the queue, which `mapData` lacks.
- The two must list the same IDs and the table headers must match. Otherwise the API returns `UPSTREAM_CHANGED`. An unrecognized page is never reported as "no outlets".
- Only the standard library's `html.parser` is used, so no compiled parser is needed on Workers.

## Layout

```
src/app/       the application
src/worker.py  Cloudflare Workers entry point
index.py       Vercel entry point
deploy/        systemd unit
tests/         tests with invented fixtures
```

Code lives under `src/` because Wrangler uploads every Python file beside and below the Worker's main file. This keeps tests and virtual environments out of the upload.

## Platform differences

| Matter | Handling |
|---|---|
| Python TLS does not work on Workers | `worker.py` passes httpx a transport that uses `fetch()` |
| Workers variables are not in `os.environ` | Read from `self.env`, and the app is built on the first request |
| Workers cannot start threads | Every handler and dependency is `async` |
| Caller's IP | `CF-Connecting-IP` on Workers, `X-Forwarded-For` on Vercel and behind a trusted proxy |

## Dependencies

`requirements.txt` pins versions for Docker and VPS installs. `pyproject.toml` lists ranges for Vercel and Workers, which resolve their own versions. Keep the two in step when adding a dependency.

## Access control

Private by default. Keys are compared in constant time and never logged. Requests pass the IP allowlist, then the key check, then the rate limit. Counts are kept in memory to avoid needing Redis, at the cost of being exact only with a single process.

## Documentation

Every document exists in English (`NAME.md`) and Indonesian (`NAME.id.md`). Change both together.
