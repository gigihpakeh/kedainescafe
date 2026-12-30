# Catatan rancangan

[English](DESIGN.md) | **Bahasa Indonesia**

## Tujuan

Menyediakan pencari outlet di `maps.kedainescafe.com` sebagai API JSON yang bisa dipasang siapa saja di platform pilihannya. Tanpa database, tanpa cache, tanpa unduhan massal.

## Perilaku situs sumber

Hasil pengamatan dari sejumlah kecil permintaan pada Desember 2026. Semuanya bisa berubah.

| Hal | Temuan |
|---|---|
| Pencarian | `GET /home/search?pos=lat,lng`, berupa halaman HTML |
| Radius | 5 km |
| Data | Tabel (No, Outlet, Jarak, Antrian) dan array JSON `mapData` berisi ID, jarak, dan koordinat |
| Jumlah baris | Terlihat 0 sampai 19, tampaknya tanpa batas |
| `pos` kosong atau salah format | HTTP 500, isi kosong |
| Detail | `GET /home/outlet_detail?id=`, berupa potongan HTML |
| ID tidak dikenal | HTTP 200 dengan semua isian kosong |
| Login | Tidak diperlukan |
| Waktu respons | Sekitar 1 sampai 2 detik |
| `robots.txt` | Tidak ada (404) |
| Syarat penggunaan | **Belum diperiksa** |

**Antrian:** semua nilai yang teramati adalah `-`, pada malam hari saat outlet kemungkinan sudah tutup. Format `N menit` berasal dari keterangan pemilik proyek dan belum pernah dibaca parser dari halaman asli.

## Parsing

- `mapData` memberi ID, jarak, dan koordinat. Tabel memberi nama sebagaimana ditampilkan serta antrian, yang tidak ada di `mapData`.
- Keduanya harus memuat ID yang sama dan judul kolom tabel harus cocok. Jika tidak, API membalas `UPSTREAM_CHANGED`. Halaman yang tidak dikenali tidak pernah dilaporkan sebagai "tidak ada outlet".
- Hanya memakai `html.parser` bawaan Python, sehingga tidak perlu parser terkompilasi di Workers.

## Struktur

```
src/app/       aplikasi
src/worker.py  titik masuk Cloudflare Workers
index.py       titik masuk Vercel
deploy/        unit systemd
tests/         tes dengan data karangan
```

Kode diletakkan di `src/` karena Wrangler mengunggah semua berkas Python yang sejajar dan di bawah berkas utama Worker. Dengan begitu tes dan virtual environment tidak ikut terunggah.

## Perbedaan antar platform

| Persoalan | Penanganan |
|---|---|
| TLS Python tidak berfungsi di Workers | `worker.py` memberi httpx transport yang memakai `fetch()` |
| Variabel Workers tidak ada di `os.environ` | Dibaca dari `self.env`, dan aplikasi dibuat saat permintaan pertama |
| Workers tidak bisa membuat thread | Semua handler dan dependency memakai `async` |
| IP pemanggil | `CF-Connecting-IP` di Workers, `X-Forwarded-For` di Vercel dan di belakang proxy tepercaya |

## Dependensi

`requirements.txt` mengunci versi untuk pemasangan Docker dan VPS. `pyproject.toml` hanya menulis rentang versi untuk Vercel dan Workers, yang menentukan versinya sendiri. Perbarui keduanya bila menambah dependensi.

## Kontrol akses

Privat secara bawaan. Key dibandingkan dalam waktu konstan dan tidak pernah dicatat. Setiap permintaan melewati whitelist IP, lalu pemeriksaan key, lalu rate limit. Hitungan disimpan di memori agar tidak perlu Redis, dengan konsekuensi hanya akurat pada satu proses.

## Dokumentasi

Setiap dokumen tersedia dalam dua bahasa: Inggris (`NAMA.md`) dan Indonesia (`NAMA.id.md`). Ubah keduanya sekaligus.
