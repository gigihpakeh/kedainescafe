# Panduan pemasangan

[English](INSTALLATION.md) | **Bahasa Indonesia**

- [Membuat API key](#membuat-api-key)
- [Vercel](#vercel)
- [VPS dengan Docker](#vps-dengan-docker)
- [VPS tanpa Docker](#vps-tanpa-docker)
- [Cloudflare Workers](#cloudflare-workers)
- [Reverse proxy dan HTTPS](#reverse-proxy-dan-https)
- [Privasi dan log](#privasi-dan-log)
- [Pemecahan masalah](#pemecahan-masalah)

Untuk mencoba di komputer sendiri, lihat [mulai cepat](../README.id.md#mulai-cepat).

## Membuat API key

Setiap key minimal 32 karakter acak:

```bash
openssl rand -hex 32
python -c "import secrets; print(secrets.token_hex(32))"
```

Beri nama, lalu tulis sebagai `nama:key`. Pisahkan dengan koma bila lebih dari satu:

```
API_KEYS=web:KEY_PERTAMA,mobile:KEY_KEDUA
```

Untuk mencabut satu key, hapus bagiannya lalu jalankan ulang atau deploy ulang. Key lain tetap berlaku. Untuk API publik tanpa key, isi `AUTH_MODE=public`.

## Vercel

1. Fork atau push repositori ini ke akun GitHub Anda.
2. Impor di [vercel.com/new](https://vercel.com/new). Preset FastAPI sudah ditetapkan di `vercel.json`.
3. Di bagian **Environment Variables**, tambahkan `API_KEYS` (tandai sebagai Sensitive), atau `AUTH_MODE` = `public`.
4. Klik **Deploy**, lalu buka `/health` pada domain produksi.

Yang perlu diketahui:

- Region Singapura (`sin1`) ditetapkan di `vercel.json`.
- Perubahan environment variable baru berlaku setelah **deploy ulang**.
- Alamat preview bisa meminta login Vercel. Gunakan domain produksi.
- Rate limit hanya perkiraan, karena beberapa instance bisa menghitung sendiri-sendiri. Untuk batas yang tegas, tambahkan aturan di Vercel Firewall.
- Paket Hobby ditujukan untuk pemakaian nonkomersial.

## VPS dengan Docker

```bash
git clone https://github.com/gigihpakeh/kedainescafe.git
cd kedainescafe
cp .env.example .env
nano .env                      # isi API_KEYS
docker compose up -d --build
curl http://127.0.0.1:8000/health
```

API hanya bisa diakses dari server itu sendiri. Untuk membukanya ke internet, pasang [reverse proxy](#reverse-proxy-dan-https).

| Keperluan | Perintah |
|---|---|
| Melihat log | `docker compose logs -f` |
| Menerapkan perubahan `.env` | `docker compose up -d` |
| Memperbarui versi | `git pull && docker compose up -d --build` |
| Menghentikan | `docker compose down` |

Jangan menambah replika atau worker, karena masing-masing akan menghitung rate limit sendiri.

## VPS tanpa Docker

Memerlukan systemd dan Python 3.12 atau lebih baru (`python3 --version`). Di Debian atau Ubuntu, pasang `python3-venv` dan `git` terlebih dahulu.

```bash
sudo git clone https://github.com/gigihpakeh/kedainescafe.git /opt/kedainescafe
cd /opt/kedainescafe
sudo python3 -m venv .venv
sudo .venv/bin/pip install -r requirements.txt
sudo cp .env.example .env
sudo chmod 600 .env
sudo nano .env                 # isi API_KEYS

sudo cp deploy/kedainescafe.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now kedainescafe
curl http://127.0.0.1:8000/health
```

Di `.env`, jangan menaruh komentar di ujung baris: systemd membacanya sebagai bagian dari nilai.

| Keperluan | Perintah |
|---|---|
| Melihat log | `journalctl -u kedainescafe -f` |
| Menerapkan perubahan `.env` | `sudo systemctl restart kedainescafe` |
| Memperbarui versi | `sudo git pull && sudo .venv/bin/pip install -r requirements.txt && sudo systemctl restart kedainescafe` |

## Cloudflare Workers

Memakai [Python Workers](https://developers.cloudflare.com/workers/languages/python/). Pasang [uv](https://docs.astral.sh/uv/) dan [Node.js](https://nodejs.org) LTS terbaru, lalu:

```bash
git clone https://github.com/gigihpakeh/kedainescafe.git
cd kedainescafe
uv run pywrangler login
uv run pywrangler deploy
uv run pywrangler secret put API_KEYS     # tempel nama:key saat diminta
```

Selama `API_KEYS` belum diisi, permintaan data dibalas `503 CONFIG_ERROR`, jadi API tidak terbuka tanpa sengaja. Periksa `https://kedainescafe-api.SUBDOMAIN-ANDA.workers.dev/health`.

Pengaturan lain bisa diisi sebagai variable di dashboard (**Workers & Pages**, pilih Worker, **Settings**), atau ditambahkan ke `wrangler.jsonc`:

```jsonc
"vars": { "AUTH_MODE": "public", "RATE_LIMIT": "60" }
```

Untuk menjalankannya di komputer sendiri, tulis variabel di berkas `.dev.vars` (formatnya sama dengan `.env`, diabaikan git), lalu:

```bash
uv run pywrangler dev
```

Yang perlu diketahui:

- **Periksa batas CPU setelah deploy pertama.** Paket Free hanya memberi [10 ms CPU per permintaan](https://developers.cloudflare.com/workers/platform/limits/), yang bisa terlampaui oleh Python dengan FastAPI. Jika permintaan gagal dengan galat 1102, Anda perlu paket Paid atau platform lain. Hal ini belum diukur di jaringan Cloudflare.
- Rate limit hanya perkiraan, karena setiap instance menghitung sendiri. Untuk batas yang tegas, pakai aturan rate limiting Cloudflare.
- IP pemanggil dibaca dari `CF-Connecting-IP`, sehingga `TRUST_PROXY` diabaikan.

## Reverse proxy dan HTTPS

Untuk pemasangan Docker dan systemd. Tanpa HTTPS, API key terkirim dalam bentuk terbaca. Arahkan domain ke server, lalu pakai salah satu konfigurasi berikut.

Caddy (HTTPS otomatis):

```
api.example.com {
    reverse_proxy 127.0.0.1:8000
}
```

Nginx (sertifikat diurus terpisah, misalnya dengan Certbot):

```nginx
location / {
    proxy_pass http://127.0.0.1:8000;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_read_timeout 30s;    # harus lebih lama dari UPSTREAM_TIMEOUT
    access_log off;            # URL memuat koordinat pemanggil
}
```

Kemudian ubah `.env` dan jalankan ulang:

```
TRUST_PROXY=true
```

Tanpa ini, semua pemanggil terlihat berasal dari proxy, sehingga whitelist IP dan rate limit mode publik tidak bekerja semestinya. Jangan aktifkan bila API bisa diakses tanpa melewati proxy, karena pemanggil dapat memalsukan IP-nya. Bila ada dua lapis proxy, misalnya Cloudflare di depan Nginx, IP yang terbaca adalah milik Cloudflare, kecuali Nginx diatur untuk memulihkan IP asli.

## Privasi dan log

URL permintaan memuat lintang dan bujur pemanggil.

- Log dari aplikasi hanya mencatat path dan nama key, tidak pernah query string.
- Pemasangan Docker dan systemd mematikan access log Uvicorn.
- Vercel, Cloudflare, dan sebagian besar reverse proxy mungkin tetap mencatat URL lengkap. Periksa pengaturan log mereka bila ini penting bagi Anda.
- Koordinat dikirim ke situs sumber untuk menjalankan pencarian.

## Pemecahan masalah

| Gejala | Penyebab dan solusi |
|---|---|
| `503 CONFIG_ERROR` | Baca pesannya di `/health`, perbaiki variabelnya, lalu jalankan ulang atau deploy ulang |
| `401 INVALID_API_KEY` | Kirim hanya key-nya, tanpa `nama:` |
| `403 IP_NOT_ALLOWED` | Periksa `ALLOWED_IPS`, dan `TRUST_PROXY` bila memakai reverse proxy |
| Galat CORS di browser | Tambahkan alamat situs Anda ke `CORS_ORIGINS` |
| `504 UPSTREAM_TIMEOUT` | Situs sumber lambat. Coba lagi atau naikkan `UPSTREAM_TIMEOUT` |
| `502 UPSTREAM_ERROR` | Buka situs sumber di browser. Bila normal di sana, mungkin server Anda ditolak |
| `502 UPSTREAM_CHANGED` | Tampilan situs sumber berubah. Perbarui versi, atau laporkan lewat Issues |
