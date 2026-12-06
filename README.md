# RAMEIN! — Social Commerce Marketplace

RAMEIN! adalah marketplace multi-seller dan social-commerce milik MAI Solution Hub. Tagline: “Belanja Makin Seru, Semua Ikut Tumbuh.” Repository ini berisi frontend React/Vite dan backend FastAPI. Panduan identitas brand: docs/BRAND_GUIDELINES_RAMEIN.md.

## Account registration and seller onboarding

- Buyer registration collects name, email, mobile number, date of birth and gender preference. Buyer registration does not request NIB, KBLI or business legal details.
- Seller applicants provide legal business name, public store name, product categories, NIB, business entity type, KBLI and business address. A seller application remains pending until the NIB/legal profile has been manually reviewed and verified by an admin.
- Seller applicants can express interest in the curated RAMEIN Mall program, homepage product advertising, in-game/mission promotion and event activities (bazaar, flash sale, live shopping and seasonal campaigns).
- Promotion checkboxes are expressions of interest only, not paid ad bookings or guarantees of placement. Pricing, schedule and terms require a separate confirmation flow.
- Approved sellers can update RAMEIN Mall, homepage ads, game/mission promotion and event interests in Seller Center through `PUT /api/v1/seller/program-preferences`.
- Admin can review active seller program interests in Seller Center administration through `GET /api/v1/admin/seller-program-interests`.
- Phone OTP and email verification are not implemented yet; the interface does not claim these contacts are verified.
- Full field policy and current limitations: [Account registration and seller onboarding](docs/ACCOUNT_REGISTRATION_AND_SELLER_ONBOARDING.md).

## Fitur yang sudah ada di source code

### Buyer
- Registrasi, login, dan profil akun.
- Katalog produk aktif, pencarian, dan filter kategori.
- Keranjang belanja dan penghapusan item.
- Checkout yang membuat pesanan multi-seller dan mengurangi stok secara kondisional.
- Riwayat pesanan, rincian pengiriman per toko, dan riwayat perubahan status.
- Pembatalan pesanan yang masih pending dan belum dibayar; stok dipulihkan secara aman.
- Buku alamat buyer (tambah, ubah, hapus, dan alamat utama).

### Seller
- Pengajuan menjadi seller dengan data NIB 13 digit, bentuk usaha, KBLI, dan alamat kegiatan usaha.
- Pemeriksaan legalitas seller oleh admin; persetujuan seller ditolak sistem jika profil NIB belum berstatus verified.
- Pembuatan toko melalui API setelah akun disetujui.
- Dashboard seller: membuat draft produk, menerbitkan/mengarsipkan produk, melihat pesanan toko.
- Perubahan status pesanan dengan validasi transisi dan pemulihan stok ketika dibatalkan.

### Admin
- API moderasi pengajuan seller.
- Dashboard admin untuk menyetujui atau menolak pengajuan.
- Tidak ada registrasi admin publik. Admin pertama harus dibuat secara manual melalui prosedur bootstrap yang aman.

### Infrastruktur aplikasi
- FastAPI, SQLAlchemy, SQLite untuk pengembangan.
- Alembic database migration.
- JWT bearer authentication dan Argon2 password hashing.
- GitHub Actions untuk frontend build, backend tests, dan verifikasi migrasi.

## Menjalankan lokal

### Backend

```bash
cd backend
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
alembic upgrade head
uvicorn app.main:app --reload
```

API docs: http://127.0.0.1:8000/api/v1/docs

### Frontend

Buka terminal baru dari root repository:

```bash
npm install
cp .env.example .env
npm run dev
```

Frontend default berjalan di http://localhost:5173. Jika backend berada di host berbeda, isi `VITE_API_BASE_URL` pada file `.env` frontend, misalnya `http://127.0.0.1:8000`.

## Deployment Docker

Panduan deployment frontend, backend, PostgreSQL, HTTPS reverse proxy, secret, media persisten, dan bootstrap admin: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md). Contoh konfigurasi tersedia di `docker-compose.yml` dan `.env.deploy.example`.

## Membuat admin pertama

Jalankan setelah migrasi database. Gunakan environment variables di terminal server, jangan commit kredensial:

```bash
ADMIN_EMAIL=admin@example.com ADMIN_NAME="Marketplace Admin" ADMIN_PASSWORD="use-a-long-unique-password" python -m app.scripts.create_admin
```

Perintah hanya membuat admin pertama dan menolak jika akun admin sudah ada. Jangan menggunakan password contoh.

## Environment variables

Backend: lihat `backend/.env.example`. Atur `JWT_SECRET_KEY` dengan secret acak panjang, `DATABASE_URL` PostgreSQL untuk deployment, dan `CORS_ORIGINS` sesuai domain frontend.

Frontend: lihat `.env.example`. `VITE_API_BASE_URL` adalah URL publik backend tanpa akhiran slash. Jangan menaruh secret backend di variabel `VITE_*`, karena variabel tersebut masuk ke bundle browser.

## Endpoint utama

- `POST /api/v1/auth/register`, `POST /api/v1/auth/login`, `GET /api/v1/auth/me`
- `GET /api/v1/products`, `GET /api/v1/products/{slug}`
- `POST /api/v1/seller/applications`, `GET /api/v1/seller/applications/me`
- `PUT /api/v1/seller/legal-profile`, `GET /api/v1/seller/legal-profile`
- `GET /api/v1/admin/seller-legal-profiles`, `POST /api/v1/admin/seller-legal-profiles/{id}/verify`, `POST /api/v1/admin/seller-legal-profiles/{id}/reject`
- `GET /api/v1/fee-policy`, `POST /api/v1/fee-policy/preview`, `PUT /api/v1/admin/fee-policy`
- `POST /api/v1/seller/payout-bank-account`, `GET /api/v1/seller/payout-bank-account`
- `GET /api/v1/admin/payout-bank-accounts`, `POST /api/v1/admin/payout-bank-accounts/{id}/verify`, `POST /api/v1/admin/payout-bank-accounts/{id}/reject`
- `GET /api/v1/seller/wallet`, `GET /api/v1/seller/wallet/ledger`, `GET /api/v1/seller/payout-requests`, `POST /api/v1/seller/payout-requests`
- `GET /api/v1/admin/payout-requests`, `POST /api/v1/admin/payout-requests/{id}/approve`, `POST /api/v1/admin/payout-requests/{id}/reject`
- `POST /api/v1/seller/stores`, `GET /api/v1/stores/{slug}`
- `GET /api/v1/seller/products`, `POST /api/v1/seller/products`, `PATCH /api/v1/seller/products/{id}/status`
- `GET /api/v1/cart`, `POST /api/v1/cart/items`, `PATCH /api/v1/cart/items/{product_id}`, `DELETE /api/v1/cart/items/{product_id}`
- `POST /api/v1/checkout`, `GET /api/v1/orders`
- `GET /api/v1/seller/orders`, `PATCH /api/v1/seller/orders/{id}/status`
- `GET /api/v1/admin/seller-applications`, `POST /api/v1/admin/seller-applications/{id}/approve`, `POST /api/v1/admin/seller-applications/{id}/reject`

Data rekening pencairan seller disimpan terenkripsi menggunakan Fernet. Set `BANK_ACCOUNT_ENCRYPTION_KEY` di environment backend dari secret manager; jangan commit key. API hanya mengembalikan nomor rekening tersamarkan. Seller hanya dapat mendaftarkan satu rekening; perubahan rekening terverifikasi harus melalui proses support agar tidak terjadi pengambilalihan payout. Status verifikasi admin adalah pemeriksaan operasional manual, bukan konfirmasi otomatis dari bank.\n\nFee policy menyediakan konfigurasi awal 1% (100 basis points), endpoint simulasi biaya, dan minimum penarikan Rp25.000 sebagai parameter kebijakan. Fee belum dipotong dari transaksi karena payment settlement dan seller ledger belum tersedia.\n\nLegal profile saat ini menyimpan nomor NIB, bentuk usaha, kode KBLI, dan alamat. Status `verified` adalah hasil pemeriksaan manual admin setelah pengecekan sumber resmi/OSS; aplikasi belum terhubung ke API OSS dan belum menyediakan unggah dokumen NIB. Jangan menandai data verified hanya berdasarkan format nomor.

## Belum diaktifkan — jangan dianggap siap transaksi produksi

- Payment gateway QRIS, virtual account/transfer, e-wallet, refund, webhook signature verification, dan rekonsiliasi. Karena belum ada payment capture, saldo wallet seller dimulai dari nol dan belum dapat dikreditkan dari transaksi riil.
- COD: eligibility, batas nominal, fraud controls, settlement, dan retur.
- Ongkir real-time, booking kurir, label, pickup, dan tracking ekspedisi.
- Affiliate attribution, komisi, voucher, loyalty points, missions/games. Payout request dan ledger dasar tersedia, tetapi belum ada sumber kredit saldo otomatis atau integrasi disbursement bank/PJP.
- Upload media produk, email/WhatsApp notification, rate limiting, refresh-token/session management, audit log lengkap, observability, dan backup/restore.
- Native Android/iOS dan push notification belum tersedia. PWA web app-shell, manifest, ikon, dan service worker sudah disiapkan; perlu validasi installability lintas perangkat/browser sebelum dinyatakan siap rilis. Cache offline tidak mencakup API atau transaksi.

Checkout saat ini hanya membuat pesanan berstatus `unpaid`; tidak ada pembayaran uang sungguhan yang diproses. Status `shipped` saat ini adalah perubahan manual seller, bukan bukti pengiriman dari kurir.

## Sebelum deployment/produksi

1. Gunakan PostgreSQL, jalankan dan audit migrasi di salinan database.
2. Set secret JWT, CORS allowlist, HTTPS, secure headers, rate limits, dan backup.
3. Selesaikan integrasi payment/logistics provider dan uji webhook serta idempotency.
4. Uji keamanan authorization, race conditions, refund, COD, dan akses data lintas seller.
5. Tambahkan monitoring, alerting, audit trails, privacy/data-retention controls.
6. Jalankan end-to-end tests dengan sandbox payment/logistics provider.
7. Jangan deploy atau menerima pembayaran sungguhan sebelum semua pemeriksaan tersebut lulus.

## Prinsip produk

Mulai dari web responsif/PWA, validasi permintaan pembeli dan seller, lalu scale secara bertahap. Aplikasi native Android/iOS menjadi tahap berikutnya setelah unit economics dan operasi marketplace tervalidasi.

Repository: https://github.com/denyariyazi80-sudo/mai-ecommerce
