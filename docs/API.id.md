# Referensi API

[English](API.md) | **Bahasa Indonesia**

Semua respons berbentuk JSON dan disertai `Cache-Control: no-store`. Server yang sedang berjalan juga menyediakan referensi ini secara interaktif di `/docs`, dan dalam format OpenAPI di `/openapi.json`.

## Autentikasi

Dengan `AUTH_MODE=key` (bawaan), kirim key lewat header `X-API-Key` pada setiap permintaan `/v1`. Alamat `/`, `/health`, `/docs`, dan `/openapi.json` tidak pernah memerlukan key.

## GET /v1/outlets

Outlet dalam radius 5 km, diurutkan dari yang terdekat.

| Parameter | Wajib | Rentang |
|---|---|---|
| `lat` | ya | -90 sampai 90 |
| `lng` | ya | -180 sampai 180 |

```bash
curl "https://api-anda.example.com/v1/outlets?lat=-6.1754&lng=106.8272" \
  -H "X-API-Key: KEY_ANDA"
```

Isi tiap item di `data`:

| Field | Tipe | Keterangan |
|---|---|---|
| `id` | number | Dipakai pada `/v1/outlets/{id}` |
| `name` | string | Nama outlet |
| `distance_km` | number | Jarak garis lurus dari koordinat Anda |
| `queue_minutes` | number atau null | Lihat [nilai antrian](#nilai-antrian) |
| `queue_text` | string atau null | Teks asli dari sumber |
| `lat`, `lng` | number atau null | Koordinat outlet |
| `maps_url` | string atau null | Tautan Google Maps |

`meta` berisi `count`, `lat` dan `lng` yang Anda kirim, serta `radius_km`.

Tidak ada outlet di sekitar bukan galat: balasannya `200` dengan `"data": []`.

### Nilai antrian

| Tampilan di sumber | `queue_minutes` | `queue_text` |
|---|---|---|
| `-` atau kosong | `null` | `null` |
| `1 menit` | `1` | `"1 menit"` |
| Teks lain | `null` | teks tersebut |

Sumber tidak menjelaskan arti `-`. Bisa berarti tidak ada antrian, bisa juga outlet sedang tutup.

## GET /v1/outlets/{id}

```bash
curl "https://api-anda.example.com/v1/outlets/101" -H "X-API-Key: KEY_ANDA"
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

`photos` bisa kosong. Tautan foto mengarah ke server gambar milik sumber. Halaman detail tidak memuat antrian maupun jarak, jadi keduanya hanya ada di hasil pencarian.

## GET /health

`200 {"status": "ok"}` bila siap, atau `503` beserta sebabnya bila konfigurasi salah. Endpoint ini tidak memanggil situs sumber.

## Rate limit

Respons yang berhasil maupun yang dibatasi menyertakan:

| Header | Arti |
|---|---|
| `X-RateLimit-Limit` | Jumlah permintaan yang diizinkan per jendela waktu |
| `X-RateLimit-Remaining` | Sisa jatah |
| `X-RateLimit-Reset` | Detik sampai jendela waktu berakhir |
| `Retry-After` | Hanya pada `429` |

Setiap API key punya hitungan sendiri. Pada mode publik, hitungan dipisah per alamat IP (per blok /64 untuk IPv6).

## Galat

```json
{ "error": { "code": "UPSTREAM_TIMEOUT", "message": "The source site did not respond in time." } }
```

Isi `message` berbahasa Inggris. Gunakan `code` untuk menangani galat di program Anda.

| Status | Kode | Arti |
|---|---|---|
| 400 | `INVALID_PARAMETER` | Parameter tidak ada atau di luar rentang |
| 401 | `INVALID_API_KEY` | Key tidak ada atau salah |
| 403 | `IP_NOT_ALLOWED` | Pemanggil tidak ada di `ALLOWED_IPS` |
| 404 | `NOT_FOUND` | Tidak ada outlet dengan ID ini |
| 404 | `ROUTE_NOT_FOUND` | Alamat tidak ada |
| 405 | `METHOD_NOT_ALLOWED` | Hanya `GET` yang didukung |
| 429 | `RATE_LIMITED` | Permintaan terlalu banyak |
| 500 | `INTERNAL_ERROR` | Ada bug di API |
| 502 | `UPSTREAM_ERROR` | Situs sumber galat atau tidak bisa dihubungi |
| 502 | `UPSTREAM_CHANGED` | HTML situs sumber tidak dikenali |
| 503 | `CONFIG_ERROR` | Konfigurasi server salah |
| 504 | `UPSTREAM_TIMEOUT` | Situs sumber terlalu lama merespons |

## Memanggil dari browser

Isi `CORS_ORIGINS` dengan alamat situs Anda, misalnya `https://example.com`. Permintaan preflight tidak memerlukan key dan tidak mengurangi jatah. Ingat, key yang ditaruh di kode browser bisa dilihat siapa saja.
