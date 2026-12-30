# Kedai NESCAFÉ API

![Logo](https://maps.kedainescafe.com/assets/images/booth-nescafe.png)

[English](README.md) | **Bahasa Indonesia**

API JSON sederhana untuk mencari outlet Kedai NESCAFÉ di sekitar suatu lokasi, lengkap dengan jarak dan lama antrian. Data diambil langsung dari [maps.kedainescafe.com](https://maps.kedainescafe.com), tanpa cache.

> **Proyek tidak resmi.** Tidak berafiliasi dengan, tidak didukung, dan tidak disetujui oleh Nestlé, NESCAFÉ, maupun Kedai NESCAFÉ. Semua merek dagang dan data milik pemiliknya masing-masing. Syarat penggunaan situs sumber belum diperiksa, jadi periksalah sebelum memakai proyek ini, dan jaga jumlah permintaan tetap wajar.

## Fitur

- Outlet dalam radius 5 km dari suatu koordinat, diurutkan dari yang terdekat
- Lama antrian sebagai angka (`queue_minutes`) dan teks asli (`queue_text`)
- Detail outlet: alamat, foto, dan tautan Google Maps
- Bisa publik, atau privat dengan satu atau banyak API key
- Pengaturan rate limit, whitelist IP, dan CORS
- Bisa dijalankan di Vercel, Docker, VPS biasa, atau Cloudflare Workers
- Dokumentasi interaktif di `/docs`

## Mulai cepat

Memerlukan Python 3.12 atau lebih baru.

```bash
git clone https://github.com/gigihpakeh/kedainescafe.git
cd kedainescafe
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # isi API_KEYS, atau AUTH_MODE=public
uvicorn app.main:app --app-dir src --env-file .env --no-proxy-headers
```

Lalu buka <http://127.0.0.1:8000/docs>.

## Contoh pemakaian

```bash
curl "http://127.0.0.1:8000/v1/outlets?lat=-6.1754&lng=106.8272" \
  -H "X-API-Key: KEY_ANDA"
```

Data di bawah ini karangan, hanya untuk menunjukkan bentuk respons:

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

| Endpoint | Kegunaan |
|---|---|
| `GET /v1/outlets?lat=&lng=` | Mencari outlet di sekitar lokasi |
| `GET /v1/outlets/{id}` | Detail satu outlet |
| `GET /health` | Memeriksa apakah API siap |
| `GET /docs` | Dokumentasi interaktif |

Header `X-API-Key` hanya berisi key-nya, **tanpa** nama. Untuk `API_KEYS=web:abc...`, kirim `abc...`.

Semua field dan kode galat dijelaskan di [referensi API](docs/API.id.md).

## Pemasangan

| Platform | Panduan | Rate limit |
|---|---|---|
| Vercel | [Vercel](docs/INSTALLATION.id.md#vercel) | Perkiraan |
| VPS dengan Docker | [Docker](docs/INSTALLATION.id.md#vps-dengan-docker) | Akurat |
| VPS tanpa Docker | [systemd](docs/INSTALLATION.id.md#vps-tanpa-docker) | Akurat |
| Cloudflare Workers | [Workers](docs/INSTALLATION.id.md#cloudflare-workers) | Perkiraan |

## Konfigurasi

| Environment variable | Bawaan | Kegunaan |
|---|---|---|
| `AUTH_MODE` | `key` | `key` (privat) atau `public` |
| `API_KEYS` | kosong | `nama:key`, dipisah koma, tiap key minimal 32 karakter |
| `RATE_LIMIT` | `30` | Permintaan per jendela waktu, `0` = tanpa batas |
| `RATE_LIMIT_WINDOW` | `60` | Panjang jendela waktu dalam detik |
| `ALLOWED_IPS` | kosong | IP atau CIDR yang diizinkan, kosong = semua |
| `TRUST_PROXY` | `false` (di Vercel `true`) | Membaca IP pemanggil dari reverse proxy |
| `CORS_ORIGINS` | kosong | Situs yang boleh memanggil dari browser, `*` = semua |
| `UPSTREAM_TIMEOUT` | `20` | Batas waktu menunggu situs sumber dalam detik |

Bawaannya privat. Jika konfigurasi salah atau `API_KEYS` belum diisi, permintaan data ditolak dan `/health` menjelaskan sebabnya.

## Batasan

- **Radius tetap 5 km**, ditentukan oleh situs sumber.
- **Jarak dihitung garis lurus**, bukan jarak tempuh lewat jalan.
- **Format antrian baru diketahui sebagian.** Nilai seperti `1 menit` diubah menjadi angka. Format lain tetap disimpan di `queue_text` dengan `queue_minutes: null`. Antrian `null` belum tentu berarti tidak ada antrian.
- **Bergantung pada HTML situs sumber.** Jika tampilannya berubah, API membalas `UPSTREAM_CHANGED` sampai parser diperbarui.
- **Rate limit dihitung di memori**, per proses.
- **Key di kode browser bisa dilihat siapa saja.** Panggil API privat dari server Anda.

## Privasi

Koordinat yang Anda kirim diteruskan ke situs sumber. Aplikasi tidak mencatatnya di log, tetapi hosting atau reverse proxy Anda mungkin mencatat URL permintaan. Lihat [privasi dan log](docs/INSTALLATION.id.md#privasi-dan-log).

## Pengembangan

```bash
pip install -r requirements-dev.txt
pytest
ruff check .
ruff format --check .
```

Tes memakai HTML karangan dan tidak memanggil situs sumber. Struktur proyek dijelaskan di [catatan rancangan](docs/DESIGN.id.md).

## Lisensi

[MIT](LICENSE). Berlaku untuk kode, bukan untuk data dari situs sumber.
