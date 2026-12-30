# Installation guide

**English** | [Bahasa Indonesia](INSTALLATION.id.md)

- [Create an API key](#create-an-api-key)
- [Vercel](#vercel)
- [VPS with Docker](#vps-with-docker)
- [VPS without Docker](#vps-without-docker)
- [Cloudflare Workers](#cloudflare-workers)
- [Reverse proxy and HTTPS](#reverse-proxy-and-https)
- [Privacy and logs](#privacy-and-logs)
- [Troubleshooting](#troubleshooting)

To try it on your own computer, see the [quick start](../README.md#quick-start).

## Create an API key

Each key needs at least 32 random characters:

```bash
openssl rand -hex 32
python -c "import secrets; print(secrets.token_hex(32))"
```

Give it a name and write it as `name:key`. Separate several with commas:

```
API_KEYS=web:FIRST_KEY,mobile:SECOND_KEY
```

To revoke a key, remove its entry and restart or redeploy. The others keep working. For a public API with no keys, set `AUTH_MODE=public` instead.

## Vercel

1. Fork or push this repository to your GitHub account.
2. Import it at [vercel.com/new](https://vercel.com/new). The FastAPI preset is set in `vercel.json`.
3. Under **Environment Variables**, add `API_KEYS` (mark it as Sensitive), or `AUTH_MODE` = `public`.
4. Click **Deploy**, then open `/health` on your production domain.

Good to know:

- The region is Singapore (`sin1`), set in `vercel.json`.
- Changes to environment variables apply only after you **redeploy**.
- Preview addresses may ask for a Vercel login. Use the production domain.
- The rate limit is approximate, because several instances may each keep their own count. For a strict limit, add a rule in the Vercel Firewall.
- The Hobby plan is for non-commercial use.

## VPS with Docker

```bash
git clone https://github.com/gigihpakeh/kedainescafe.git
cd kedainescafe
cp .env.example .env
nano .env                      # set API_KEYS
docker compose up -d --build
curl http://127.0.0.1:8000/health
```

The API listens on the server only. To open it to the internet, add a [reverse proxy](#reverse-proxy-and-https).

| Task | Command |
|---|---|
| Read logs | `docker compose logs -f` |
| Apply changes to `.env` | `docker compose up -d` |
| Update | `git pull && docker compose up -d --build` |
| Stop | `docker compose down` |

Do not add replicas or workers, as each would count the rate limit on its own.

## VPS without Docker

Needs systemd and Python 3.12 or newer (`python3 --version`). On Debian or Ubuntu, install `python3-venv` and `git` first.

```bash
sudo git clone https://github.com/gigihpakeh/kedainescafe.git /opt/kedainescafe
cd /opt/kedainescafe
sudo python3 -m venv .venv
sudo .venv/bin/pip install -r requirements.txt
sudo cp .env.example .env
sudo chmod 600 .env
sudo nano .env                 # set API_KEYS

sudo cp deploy/kedainescafe.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now kedainescafe
curl http://127.0.0.1:8000/health
```

In `.env`, never add a comment at the end of a line: systemd reads it as part of the value.

| Task | Command |
|---|---|
| Read logs | `journalctl -u kedainescafe -f` |
| Apply changes to `.env` | `sudo systemctl restart kedainescafe` |
| Update | `sudo git pull && sudo .venv/bin/pip install -r requirements.txt && sudo systemctl restart kedainescafe` |

## Cloudflare Workers

Uses [Python Workers](https://developers.cloudflare.com/workers/languages/python/). Install [uv](https://docs.astral.sh/uv/) and a current [Node.js](https://nodejs.org) LTS, then:

```bash
git clone https://github.com/gigihpakeh/kedainescafe.git
cd kedainescafe
uv run pywrangler login
uv run pywrangler deploy
uv run pywrangler secret put API_KEYS     # paste name:key when asked
```

Until `API_KEYS` is set, data requests answer `503 CONFIG_ERROR`, so nothing is open by accident. Check `https://kedainescafe-api.YOUR-SUBDOMAIN.workers.dev/health`.

Set other options as variables in the dashboard (**Workers & Pages**, your Worker, **Settings**), or add them to `wrangler.jsonc`:

```jsonc
"vars": { "AUTH_MODE": "public", "RATE_LIMIT": "60" }
```

To run it locally, put the variables in a `.dev.vars` file (same format as `.env`, ignored by git), then:

```bash
uv run pywrangler dev
```

Good to know:

- **Check the CPU limit after your first deploy.** The Free plan allows [10 ms of CPU per request](https://developers.cloudflare.com/workers/platform/limits/), which Python with FastAPI may exceed. If requests fail with error 1102, you need the Paid plan or another platform. This has not been measured on Cloudflare's network.
- The rate limit is approximate, because each instance keeps its own count. For a strict limit, use a Cloudflare rate limiting rule.
- The caller's IP comes from `CF-Connecting-IP`, so `TRUST_PROXY` is ignored.

## Reverse proxy and HTTPS

For Docker and systemd installs. Without HTTPS, API keys travel in clear text. Point a domain at the server and use one of these.

Caddy (HTTPS is automatic):

```
api.example.com {
    reverse_proxy 127.0.0.1:8000
}
```

Nginx (add a certificate separately, for example with Certbot):

```nginx
location / {
    proxy_pass http://127.0.0.1:8000;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_read_timeout 30s;    # keep it longer than UPSTREAM_TIMEOUT
    access_log off;            # URLs contain the caller's coordinates
}
```

Then set this in `.env` and restart:

```
TRUST_PROXY=true
```

Without it, every caller appears to come from the proxy, so the IP allowlist and the public rate limit do not work properly. Never enable it if the API can be reached without the proxy, because callers could then fake their IP. With two proxy layers, such as Cloudflare in front of Nginx, the address read is Cloudflare's unless Nginx is set to restore the real one.

## Privacy and logs

Request URLs contain the caller's latitude and longitude.

- The application's own log lines record the path and key name, never the query string.
- Docker and systemd installs turn off the Uvicorn access log.
- Vercel, Cloudflare and most reverse proxies may still record full URLs. Review their log settings if this matters to you.
- The coordinates are sent to the source site to run the search.

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `503 CONFIG_ERROR` | Read the message at `/health`, fix the variable, then restart or redeploy |
| `401 INVALID_API_KEY` | Send the key only, without `name:` |
| `403 IP_NOT_ALLOWED` | Check `ALLOWED_IPS`, and `TRUST_PROXY` behind a reverse proxy |
| CORS error in the browser | Add your site to `CORS_ORIGINS` |
| `504 UPSTREAM_TIMEOUT` | The source site is slow. Try again or raise `UPSTREAM_TIMEOUT` |
| `502 UPSTREAM_ERROR` | Open the source site in a browser. If it works there, it may be refusing your server |
| `502 UPSTREAM_CHANGED` | The source site changed its layout. Update, or report it in Issues |
