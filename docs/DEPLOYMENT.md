# Deployment MAI E-Commerce

## Pilihan deployment

Repository menyediakan Docker Compose untuk frontend React/Vite, backend FastAPI, PostgreSQL, dan volume media produk. Compose menyiapkan HTTP pada port 8080; untuk penggunaan publik, tempatkan reverse proxy HTTPS (misalnya Caddy, Nginx host, atau load balancer cloud) di depannya. Jangan membuka layanan publik tanpa HTTPS.

## Persiapan host

- Server Linux dengan Docker Engine dan Docker Compose plugin.
- Domain/subdomain diarahkan ke server.
- Reverse proxy HTTPS di depan port 8080.
- Siapkan file .env di root repository dari .env.deploy.example; jangan commit file .env.

Buat secret:
```bash
openssl rand -hex 32
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```
Gunakan output pertama untuk JWT_SECRET_KEY, password acak kuat untuk POSTGRES_PASSWORD, dan output Fernet untuk BANK_ACCOUNT_ENCRYPTION_KEY. Isi PUBLIC_APP_URL dengan origin HTTPS persis, misalnya https://ramein.domainanda.id.

## Jalankan

```bash
cp .env.deploy.example .env
# edit .env, isi semua secret dan domain
docker compose up -d --build
docker compose ps
docker compose logs -f backend
```

Backend menjalankan alembic upgrade head sebelum Uvicorn. Periksa:
- https://domain-kamu/health
- https://domain-kamu/ready
- https://domain-kamu/api/v1/docs

## Buat admin pertama

Setelah backend sehat, jalankan satu kali:
```bash
docker compose exec backend sh -c 'ADMIN_EMAIL="admin@domain-kamu" ADMIN_NAME="Marketplace Admin" ADMIN_PASSWORD="PASSWORD-UNIK-PANJANG" python -m app.scripts.create_admin'
```
Ganti semua nilai contoh dengan data aman. Jangan bagikan password melalui chat atau commit ke repository.

## Catatan penting sebelum menerima transaksi nyata

- Midtrans belum otomatis aktif tanpa kredensial server/client valid dan konfigurasi dashboard/webhook provider. Mulai dari sandbox, uji notifikasi, lalu pindah production setelah verifikasi.
- Volume product_media persisten pada host ini. Backend membaca `MEDIA_DIR` bila disetel; arahkan ke mount volume persisten yang sama pada semua instance. Jika tidak disetel, file masuk ke `backend/media` (tidak cocok untuk filesystem ephemeral). Backup volume dan PostgreSQL terjadwal. Untuk multi-instance, gunakan object storage bersama.
- Gunakan SMTP/OTP, reset password, rate limiting, audit admin, monitoring, backup/restore drill, dan security review sebelum membuka registrasi publik secara luas.
- Domain HTTPS harus dikonfigurasi di reverse proxy. Compose tidak menerbitkan sertifikat TLS.
- /api/v1/docs adalah dokumentasi API, bukan status kesiapan produksi. Health memeriksa proses; readiness memeriksa koneksi database.
