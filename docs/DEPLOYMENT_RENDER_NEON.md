# Deploy backend RAMEIN ke Render + Neon dengan Cloudflare sebagai satu domain publik

Dokumen ini untuk pilot/demo. Frontend dan API akan terlihat oleh pengguna pada satu origin Cloudflare. FastAPI tetap berjalan sebagai service backend terpisah di Render; browser tidak mengakses URL Render secara langsung.

## Arsitektur

- Browser/public origin: `https://ramein.denyariyazi80.workers.dev`
- Frontend React/Vite: static assets pada Cloudflare Worker.
- API FastAPI: Render Web Service dari `backend/Dockerfile`.
- Database: Neon PostgreSQL.
- Reverse proxy: `worker/index.js` meneruskan `/api/*`, `/health`, `/ready`, dan `/media/*` ke Render.
- Source code: branch `main` pada repository ini.

## 1. Siapkan database Neon

1. Buat project PostgreSQL di Neon.
2. Pilih region terdekat yang tersedia.
3. Salin pooled connection string dari dashboard Neon.
4. Pastikan URL menggunakan SQLAlchemy psycopg v3: awalan `postgresql+psycopg://`.
5. Simpan URL sebagai secret; jangan commit ke GitHub atau masukkan ke variabel frontend.

Neon Free memiliki batas kuota, scale-to-zero, dan batas penyimpanan. Periksa dashboard dan dokumentasi resmi sebelum menyimpan data penting.

## 2. Deploy backend Render

1. Buka Render Dashboard, pilih New → Blueprint.
2. Hubungkan repository `denyariyazi80-sudo/mai-ecommerce`.
3. Pilih branch `main`; Render membaca `render.yaml`.
4. Isi `DATABASE_URL` dengan connection string Neon.
5. Deploy service dan tunggu status Live.
6. Catat URL HTTPS yang benar-benar diberikan Render. Jangan menebak nama service.

Uji langsung pada URL Render:
- `/health` harus mengembalikan HTTP 200.
- `/ready` harus mengembalikan HTTP 200 dan database connected.
- `/api/v1/docs` harus menampilkan Swagger.
- OpenAPI harus menampilkan `POST /api/v1/auth/login`.

Jangan sambungkan frontend sebelum ketiga endpoint kesehatan dan dokumentasi API dapat dibuka.

## 3. Hubungkan Cloudflare Worker

Pada Cloudflare, buka Worker `ramein` → Settings → Variables and Secrets. Tambahkan variable (bukan secret):

- Name: `BACKEND_ORIGIN`
- Value: URL HTTPS Render yang dicatat pada langkah 2, misalnya `https://nama-service.onrender.com`
- Masukkan origin saja: tanpa `/api`, tanpa path tambahan, tanpa trailing slash.

Simpan perubahan. Jangan mengisi `VITE_API_BASE_URL` dengan alamat Codespaces atau Render. Frontend sudah menggunakan relative URL sehingga semua request browser menuju domain RAMEIN yang sama.

## 4. Konfigurasi build Cloudflare

File `wrangler.jsonc` sudah mengatur:
- entrypoint Worker: `worker/index.js`
- asset frontend: `./dist`
- SPA fallback untuk route React
- route API, health, readiness, dan media diproses Worker dahulu

Gunakan build command `npm run build` dan deploy command `npx wrangler deploy`, dengan root directory repository. Pastikan proses deploy membaca `wrangler.jsonc` dari root.

## 5. Uji dari satu domain RAMEIN

Setelah Worker dideploy ulang dan `BACKEND_ORIGIN` terpasang, uji pada origin Cloudflare:
1. `GET /health`
2. `GET /ready`
3. `GET /api/v1`
4. `GET /api/v1/docs`
5. Registrasi akun buyer uji.
6. Login akun buyer uji.
7. `GET /api/v1/auth/me` dengan token hasil login.

Semua URL di atas harus menggunakan `https://ramein.denyariyazi80.workers.dev`, bukan URL Codespaces atau Render.

## Batas pilot gratis dan kesiapan produksi

- Render Free tidur setelah 15 menit tanpa trafik dan cold start dapat memakan waktu sekitar satu menit.
- Filesystem Render Free bersifat ephemeral. Kode upload gambar saat ini menyimpan gambar ke disk lokal; gambar dapat hilang saat restart, redeploy, atau spin-down.
- Sebelum seller mengunggah gambar, pindahkan media ke object storage persisten seperti Cloudflare R2 dan uji upload serta download setelah redeploy.
- Neon Free mempunyai batas compute, storage, dan network transfer serta scale-to-zero. Buat backup/export terjadwal sebelum menyimpan data bisnis penting.
- Jangan menerima pembayaran nyata sampai kredensial Midtrans, webhook, verifikasi signature, settlement, dan refund diuji.
- Free tier cocok untuk pilot teknis, bukan jaminan uptime dan durability produksi.
