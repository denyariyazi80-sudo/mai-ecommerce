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
- API moderasi pengajuan seller dan pemeriksaan NIB/legalitas.
- Dashboard ringkasan marketplace, order, transfer bank, COD, rekening seller, payout, kasus retur/sengketa, dan akuntansi.
- Moderasi iklan/slot, kampanye game/reward, affiliate, dan tiket bantuan pelanggan.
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

Panduan deployment Docker penuh: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md). Untuk satu domain publik Cloudflare dengan frontend React dan API FastAPI di belakang reverse proxy, lihat [docs/DEPLOYMENT_CLOUDFLARE_RENDER.md](docs/DEPLOYMENT_CLOUDFLARE_RENDER.md). Blueprint backend pilot Render + Neon: [docs/DEPLOYMENT_RENDER_NEON.md](docs/DEPLOYMENT_RENDER_NEON.md) dan [render.yaml](render.yaml). Free tier memiliki batas cold start, kuota, dan penyimpanan; jangan gunakan sebagai jaminan produksi transaksi.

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

Data rekening pencairan seller disimpan terenkripsi menggunakan Fernet. Set `BANK_ACCOUNT_ENCRYPTION_KEY` di environment backend dari secret manager; jangan commit key. API hanya mengembalikan nomor rekening tersamarkan. Seller hanya dapat mendaftarkan satu rekening; perubahan rekening terverifikasi harus melalui proses support agar tidak terjadi pengambilalihan payout. Status verifikasi admin adalah pemeriksaan operasional manual, bukan konfirmasi otomatis dari bank.\n\nFee policy menyediakan konfigurasi awal 1% (100 basis points), endpoint simulasi biaya, dan minimum penarikan Rp25.000 sebagai parameter kebijakan. Marketplace ledger mencatat pembagian gross, fee, dan seller net saat pembayaran diverifikasi; settlement ke rekening seller tetap mengikuti proses payout manual.\n\nLegal profile saat ini menyimpan nomor NIB, bentuk usaha, kode KBLI, dan alamat. Status `verified` adalah hasil pemeriksaan manual admin setelah pengecekan sumber resmi/OSS; aplikasi belum terhubung ke API OSS dan belum menyediakan unggah dokumen NIB. Jangan menandai data verified hanya berdasarkan format nomor.

## Status integrasi dan batas operasional

Fitur berikut sudah tersedia di source code dan memiliki API/frontend terkait:
- Pembayaran online Midtrans Snap untuk QRIS, transfer bank/virtual account, dan e-wallet; verifikasi notifikasi memakai signature, pencocokan nominal, dan transisi pembayaran idempoten.
- Konfirmasi transfer bank manual sebagai jalur alternatif ketika sesi gateway tidak tersedia; admin memeriksa bukti referensi secara manual.
- COD dengan alur laporan setoran kurir dan verifikasi admin.
- Refund dan retur/sengketa melalui alur permohonan serta review admin. Pengembalian dana ke provider tetap memerlukan tindakan/konfirmasi manual sesuai kanal pembayaran.
- Seller wallet, marketplace ledger, biaya marketplace, rekening payout terenkripsi, dan permintaan pencairan. Persetujuan payout belum berarti dana telah dikirim otomatis oleh bank/PJP.
- Affiliate product links, atribusi pesanan, perhitungan komisi, pembatalan/reversal, dan alur payout komisi.
- Poin buyer, voucher, misi, game, dan kampanye reward.
- Upload gambar produk JPEG/PNG/WebP maksimal 5 MB, penyimpanan media persisten melalui volume deployment, serta slot iklan dan moderasi campaign UMKM.
- Tiket bantuan pelanggan dan percakapan buyer/admin.

Integrasi eksternal dan pekerjaan operasional yang masih harus disiapkan sebelum transaksi publik:
- Kredensial merchant Midtrans, aktivasi kanal pembayaran, URL webhook publik HTTPS, pengujian sandbox end-to-end, dan rekonsiliasi settlement.
- Rekening resmi marketplace untuk transfer manual harus ditetapkan dan diinformasikan melalui prosedur operasional yang aman.
- Pengiriman masih manual: seller memasukkan nama kurir dan nomor resi. Belum ada integrasi API ongkir, booking, pickup, label, atau tracking otomatis.
- Payout bank masih manual; persetujuan di dashboard bukan bukti transfer telah dilakukan.
- Email OTP, verifikasi email/nomor telepon, WhatsApp transactional messaging, dan push notification belum tersedia.
- Rate limiting, refresh-token/session revocation, audit log menyeluruh, monitoring/alerting, backup dan uji restore, serta prosedur privasi/data-retention masih perlu dilengkapi.
- Deployment Docker menyediakan PostgreSQL dan volume media, tetapi belum membuat domain, TLS certificate, cloud server, DNS, atau backup otomatis. HTTPS reverse proxy dan infrastruktur harus disiapkan terpisah.
- PWA manifest/service worker tersedia; installability dan perilaku offline perlu diuji di perangkat/browser target. Aplikasi native Android/iOS belum tersedia.

**Kesimpulan kesiapan:** aplikasi dapat dijalankan untuk pengujian dan pilot operasional terbatas setelah database, admin awal, domain/HTTPS, dan konfigurasi server disiapkan. Jangan menerima transaksi publik/produksi sebelum sandbox Midtrans, webhook, migrasi PostgreSQL, alur COD/refund/payout, keamanan, backup/restore, dan end-to-end buyer–seller–admin diuji pada lingkungan deployment sebenarnya.

## Pemeriksaan CI

GitHub Actions memeriksa TypeScript/frontend build, migrasi dan API tests backend, validasi Docker Compose, serta build image Docker backend dan frontend. CI hijau bukan pengganti uji integrasi provider atau uji deployment.

## Prinsip produk

Mulai dari web responsif/PWA, validasi permintaan pembeli dan seller, lalu scale secara bertahap. Aplikasi native Android/iOS menjadi tahap berikutnya setelah unit economics dan operasi marketplace tervalidasi.

Repository: https://github.com/denyariyazi80-sudo/mai-ecommerce


## RAMEIN Business Network: Academy & B2B

- Public Academy catalog: `GET /api/v1/academy/courses`.
- Authenticated users can enroll in a paid class; enrollment stays `pending_payment` until a payment reference is submitted, then `pending_review` until an admin manually verifies payment and activates access.
- Admin can create courses and review/activate Academy enrollments. The initial curriculum is seeded by migration `0032_academy_b2b_hub`.
- B2B partner applications are restricted to active seller accounts with a manually verified NIB/legal profile. Applications require business type, product categories, capacity, MOQ and service area.
- Only admin-approved partners appear in the public B2B directory. This approval is an internal RAMEIN partner review, not a government certification or guarantee of supplier quality.
- Academy payment verification is manual in this foundation release; automated payment collection, course content delivery/LMS, attendance and certificates are not yet implemented.
- MAI consulting/legal services remain a separate service relationship and accounting stream; Academy membership is not a condition for legal verification or B2B eligibility.


## RAMEIN Logistics & Experience Review Center

The feature branch `feature/ramein-logistics-review-center` adds:
- Buyer shipment tracking and post-delivery product, seller, and courier experience reviews.
- Seller manual courier/resi capture.
- Admin shipment monitoring, courier provider enable/disable for manual recording, and seller/delivery review moderation.
- Alembic revision `0034_ramein_experience_logistics`.

Courier choices are manual-recording only until commercial approval, credentials, sandbox validation, and production activation are completed with each courier. No automatic shipping fee, API booking, label generation, pickup, webhook tracking, or review-point award is enabled by this foundation. See `docs/LOGISTICS_AND_EXPERIENCE_CENTER_IMPLEMENTATION.md` for rollout and safety boundaries.
