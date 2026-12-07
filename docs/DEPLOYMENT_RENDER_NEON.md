# Deploy backend RAMEIN! ke Render + Neon (free-tier untuk demo)

Dokumen ini menyiapkan API FastAPI untuk demo dan pengujian awal. Free tier bukan konfigurasi produksi untuk menerima transaksi nyata.

## Arsitektur

- Frontend: Vercel, https://mai-ecommerce-murex.vercel.app/
- Backend: Render Web Service dari Dockerfile `backend/Dockerfile`
- Database: Neon PostgreSQL Free
- Source of truth: branch GitHub `feature/password-reset-flow`; Codespaces tetap dipakai untuk pengembangan.

## 1. Buat database Neon

1. Buat akun/proyek PostgreSQL di https://neon.com/.
2. Pilih region terdekat yang tersedia (misalnya Singapore bila tersedia).
3. Buat database untuk RAMEIN dan salin connection string pooled dari dashboard Neon.
4. Pastikan connection string memakai driver SQLAlchemy psycopg v3. Ubah awalan `postgresql://` menjadi `postgresql+psycopg://`; pertahankan hostname, kredensial, nama database, dan parameter SSL dari Neon.
5. Simpan connection string secara rahasia. Jangan masukkan ke GitHub, chat, atau file frontend.

Neon Free memiliki kuota dan dapat scale-to-zero. Periksa kuota dan backup sebelum menggunakan data penting.

## 2. Deploy Blueprint Render

1. Buka https://dashboard.render.com/ dan hubungkan akun GitHub yang memiliki akses ke `denyariyazi80-sudo/mai-ecommerce`.
2. Pilih **New → Blueprint**.
3. Pilih repository `mai-ecommerce` dan branch `feature/password-reset-flow` (file `render.yaml` berada di branch ini).
4. Render membaca `render.yaml` dan menyiapkan service `mai-ecommerce-api`.
5. Saat diminta, isi `DATABASE_URL` dengan connection string Neon yang sudah memakai awalan `postgresql+psycopg://`.
6. Pilih plan Free untuk demo. Render membuat secret JWT dan Fernet dari konfigurasi Blueprint.
7. Jalankan deploy dan tunggu status Live. Catat URL publik service, misalnya `https://mai-ecommerce-api.onrender.com` (gunakan URL yang benar-benar diberikan dashboard, jangan menebak).

## 3. Verifikasi backend

Ganti `<BACKEND_URL>` dengan URL persis dari Render:

- `<BACKEND_URL>/health` harus mengembalikan status proses `ok`.
- `<BACKEND_URL>/ready` harus mengembalikan `ready` dan database `connected`.
- `<BACKEND_URL>/api/v1/docs` harus menampilkan dokumentasi FastAPI.

Jika `/ready` gagal, periksa log Render dan format `DATABASE_URL`. Jangan lanjut menghubungkan frontend sebelum readiness berhasil.

## 4. Hubungkan frontend Vercel

Setelah backend sehat:
1. Buka Vercel Project MAI E-Commerce → Settings → Environment Variables.
2. Tambahkan `VITE_API_BASE_URL` dengan nilai URL Render persis, tanpa slash di akhir.
3. Terapkan untuk Production (dan Preview bila diperlukan).
4. Redeploy frontend agar nilai Vite masuk ke bundle.
5. Coba katalog publik, registrasi, dan login username.

CORS backend sudah disiapkan untuk origin frontend Vercel `https://mai-ecommerce-murex.vercel.app`. Jika domain frontend berubah, perbarui `CORS_ORIGINS` di Render.

## Batas penting Free tier

- Render Free Web Service akan sleep setelah 15 menit tanpa trafik dan perlu cold start saat ada request berikutnya.
- Filesystem Render Free bersifat ephemeral. Endpoint upload gambar saat ini menyimpan file lokal di `backend/media`; gambar yang diunggah bisa hilang saat service restart, sleep, atau redeploy.
- Karena itu konfigurasi ini hanya untuk demo teknis. Sebelum onboarding klien atau transaksi nyata, pindahkan upload gambar ke object storage persisten (misalnya S3-compatible/Cloudflare R2), siapkan backup dan monitoring, dan pilih compute/database dengan ketahanan yang sesuai.
- Jangan gunakan Neon/Render Free sebagai satu-satunya penyimpanan data transaksi produksi tanpa strategi backup, batas kuota, dan rencana pemulihan.

## Keamanan

- Jangan pernah commit `.env`, database URL, password, JWT secret, Fernet key, atau kredensial Midtrans.
- Midtrans tetap sandbox/non-production sampai kredensial dan webhook diverifikasi.
- Jangan buat akun admin melalui registrasi publik. Gunakan prosedur bootstrap admin yang terdokumentasi setelah deployment dan hanya melalui akses server yang aman.
