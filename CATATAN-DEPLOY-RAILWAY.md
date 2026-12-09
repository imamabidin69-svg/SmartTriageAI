# Catatan Deploy ke Railway

Dokumen ini menjelaskan cara menjalankan SmartTriage AI (Flask + web React + PostgreSQL) di Railway: isi image
Docker, cara mengujinya di laptop, dan langkah di dashboard Railway. Prototipe Next.js lama di root repo tidak
ikut di-deploy.

## 1. Gambaran

Satu proyek Railway berisi:

| Service | Isi |
|---|---|
| `Postgres` | PostgreSQL bawaan Railway |
| `app` | Image dari `deploy/Dockerfile`. Web React di-build, lalu Flask + Gunicorn menyajikan API (`/api/v1/...`) dan web dari origin yang sama |
| `pembersih` | Image yang sama, dijalankan sebagai cron harian `flask --app run bersihkan-pengukuran` |

## 2. Isi image

- `deploy/Dockerfile` memakai dua tahap:
  1. `node:22.23.5-bookworm-slim` menjalankan `npm ci` dan `npm run build` di folder `web/`.
  2. `python:3.12.16-slim-bookworm` memasang `backend/requirements.txt`, lalu menyalin `backend/` ke `/app/backend` dan
     hasil build web ke `/app/web/dist`. Susunan ini sama dengan repo, jadi `WEB_DIST_PATH` tidak perlu diisi.
- Aplikasi berjalan sebagai user `smarttriage` (bukan root).
- Perintah jalan bawaan: `gunicorn --bind 0.0.0.0:$PORT --workers 1 --threads 8 --timeout 60 run:app`. Bila `PORT`
  kosong, dipakai 8000. Satu worker karena pembatas percobaan login disimpan di memori proses.
- `deploy/Dockerfile.dockerignore` membuang `.env`, `perangkat-demo.json`, `.venv`, `node_modules`, tes, dan semua
  folder yang tidak dipakai (`mobile/`, `ml-service/`, prototipe). Rahasia tidak pernah masuk ke image.
- Ukuran image sekitar 930 MB, sebagian besar dari scikit-learn, pandas, shap, dan onnxruntime.

Railway sudah tidak menerima `railway.json` untuk service baru (formatnya didukung sampai 1 Januari 2027 untuk
service lama). Karena itu pengaturan service diisi lewat dashboard (bagian 4), dan perintah jalan diambil dari
`CMD` di Dockerfile.

## 3. Uji di laptop sebelum ke Railway

Jalankan dari root repo dengan Docker Desktop menyala dan PostgreSQL dari docker compose hidup
(`docker compose up -d db` di folder `backend`).

```powershell
cd D:\Kuliah\S3\S3\SmartTriageAI
docker build -f deploy/Dockerfile -t smarttriage:lokal .
```

Buat basis data uji yang masih kosong supaya migrasi teruji dari awal:

```powershell
cd backend
docker compose exec db psql -U smarttriage_owner -d smarttriage -c "CREATE DATABASE smarttriage_deploy"
cd ..
```

Buat berkas `deploy.env` **di luar repo** (misalnya `D:\Kuliah\S3\S3\catatan\deploy.env`). Isinya:

```
APP_ENV=production
SECRET_KEY=<sama dengan backend\.env>
JWT_SECRET_KEY=<sama dengan backend\.env>
DATABASE_URL=postgresql+psycopg://smarttriage_app:<DB_APP_PASSWORD>@host.docker.internal:5432/smarttriage_deploy
DATABASE_URL_MIGRASI=postgresql+psycopg://smarttriage_owner:<DB_OWNER_PASSWORD>@host.docker.internal:5432/smarttriage_deploy
JUMLAH_PROXY=0
SEED_PASSWORD_ADMIN=<sama dengan backend\.env>
SEED_PASSWORD_PERAWAT=<sama dengan backend\.env>
SEED_PASSWORD_DOKTER=<sama dengan backend\.env>
```

Lalu:

```powershell
$envUji = "D:\Kuliah\S3\S3\catatan\deploy.env"
docker run --rm --env-file $envUji smarttriage:lokal flask --app run db upgrade
docker run --rm --env-file $envUji smarttriage:lokal flask --app run seed-demo --dengan-pasien
docker run -d --name smarttriage-uji --env-file $envUji -e PORT=8080 -p 8080:8080 smarttriage:lokal
Invoke-RestMethod http://127.0.0.1:8080/api/v1/health
```

Yang diharapkan:
- migrasi 0001 sampai 0003 berjalan;
- health membalas 200 dengan status `degraded` (Groq memang kosong di uji lokal);
- http://localhost:8080/login menampilkan web admin dan http://localhost:8080/eir terbuka;
- aplikasi Android di emulator bisa login dengan `flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8080`.

Selesai menguji:

```powershell
docker rm -f smarttriage-uji
cd backend
docker compose exec db psql -U smarttriage_owner -d smarttriage -c "DROP DATABASE smarttriage_deploy WITH (FORCE)"
```

## 4. Langkah di Railway

Semua langkah ini dikerjakan pemilik proyek di dashboard Railway. Nilai rahasia **jangan ditulis di repo atau chat**.

1. Buat proyek baru, lalu tambahkan **PostgreSQL**.
2. Buat role aplikasi di basis data Railway lewat tab Query atau `psql`. Nama database bawaan Railway biasanya
   `railway`. Migrasi `0001` gagal bila role ini belum ada.
   ```sql
   CREATE ROLE smarttriage_app LOGIN PASSWORD '<password-kuat>';
   GRANT CONNECT ON DATABASE railway TO smarttriage_app;
   GRANT USAGE ON SCHEMA public TO smarttriage_app;
   ```
   Hak akses ke tabel diberikan oleh migrasi, termasuk larangan mengubah dan menghapus `log_audit`.
3. Tambahkan service baru dari repo GitHub, branch `main`, lalu beri nama `app`.
4. Di **Settings** service `app`:
   - **Pre-deploy command**: `flask --app run db upgrade`. Bila migrasi gagal, deploy dihentikan dan versi lama tetap jalan.
   - **Healthcheck path**: `/api/v1/health`.
   - **Start command** dibiarkan kosong supaya memakai `CMD` dari Dockerfile.
5. Di **Variables** service `app`:

   | Variabel | Isi |
   |---|---|
   | `RAILWAY_DOCKERFILE_PATH` | `deploy/Dockerfile` |
   | `APP_ENV` | `production` |
   | `SECRET_KEY`, `JWT_SECRET_KEY` | acak, minimal 32 karakter, dan keduanya harus berbeda. Buat dengan `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
   | `DATABASE_URL_MIGRASI` | variabel referensi ke `DATABASE_URL` milik service Postgres (role pemilik) |
   | `DATABASE_URL` | URL dengan user `smarttriage_app` dan host jaringan privat Railway (`postgres.railway.internal`) |
   | `JUMLAH_PROXY` | `1` |
   | `GROQ_API_KEY` | kunci Groq untuk Eir. Tanpa kunci ini Eir membalas 503 dan health berstatus `degraded` |
   | `SEED_PASSWORD_ADMIN`, `SEED_PASSWORD_PERAWAT`, `SEED_PASSWORD_DOKTER` | hanya untuk seed akun demo, boleh dihapus setelahnya |

   Awalan `postgres://` atau `postgresql://` dari Railway otomatis diubah aplikasi ke `postgresql+psycopg://`.
6. Deploy. Setelah health check hijau, jalankan sekali `flask --app run seed-demo` (tambah `--dengan-pasien` untuk
   data demo) dari shell service `app`.
7. Di **Settings > Networking**, buat domain publik (`*.up.railway.app`).
8. Build APK rilis yang memanggil domain itu:
   ```powershell
   cd D:\Kuliah\S3\S3\SmartTriageAI\mobile
   flutter build apk --release --dart-define=API_BASE_URL=https://<domain-railway>
   ```
9. Simulator perangkat bisa diarahkan ke produksi dengan `--server https://<domain-railway>`, memakai kunci dari
   halaman Perangkat di web admin.
10. Setelah semuanya jalan, putuskan proyek Vercel dari GitHub (Vercel > Project > Settings > Git > Disconnect) atau
    hapus proyeknya, lalu ganti tautan di bagian About repo GitHub.

Di proyek yang sedang berjalan, service `app` bernama `SmartTriageAI`.

### Service `pembersih`

Pengukuran mentah perangkat hanya perlu disimpan 7 hari. Service ini sudah dibuat dan membersihkannya otomatis:

1. Buat **Empty Service** dulu, beri nama `pembersih`, lalu terapkan. Repo baru disambungkan setelah variabel dan
   pengaturan diisi, supaya build pertama langsung memakai Dockerfile, bukan Railpack.
2. Variables: `RAILWAY_DOCKERFILE_PATH=deploy/Dockerfile`, `APP_ENV=production`, lalu tiga variabel referensi supaya
   rahasia tidak ditulis dua kali: `DATABASE_URL=${{SmartTriageAI.DATABASE_URL}}`,
   `SECRET_KEY=${{SmartTriageAI.SECRET_KEY}}`, dan `JWT_SECRET_KEY=${{SmartTriageAI.JWT_SECRET_KEY}}`. Role
   `smarttriage_app` sudah punya hak hapus di tabel pengukuran, jadi `DATABASE_URL_MIGRASI` tidak perlu.
3. Settings: **Start command** `flask --app run bersihkan-pengukuran`, **Cron schedule** `0 19 * * *` (jadwal Railway
   memakai UTC, jadi ini pukul 02.00 WIB). Health check dikosongkan dan domain publik tidak dibuat.
4. Sambungkan repo, branch `main`, lalu deploy. Tab **Cron Runs** punya tombol **Run now** untuk mencoba; lognya
   berakhir dengan baris `... pengukuran yang lebih lama dari 7 hari dihapus.` Peringatan `GROQ_API_KEY kosong` di
   log ini wajar karena pembersih tidak memakai Eir.

## 5. Yang perlu diperhatikan

- **Biaya.** Paket Hobby $5 per bulan sudah termasuk pemakaian $5. RAM ditagih sekitar $10 per GB per bulan, dan
  aplikasi ini memuat model Random Forest dan ONNX ke memori. Pantau pemakaian memori di tab Metrics, dan pasang
  batas pengeluaran di halaman Usage workspace (batas keras minimal $10). Cek lagi harga terbaru di situs Railway.
- **Backup basis data.** Aktifkan fitur backup Railway bila tersedia di paket yang dipakai.
- **Satu worker.** Pembatas percobaan login disimpan di memori proses, jadi jangan menambah worker atau replika
  sebelum ada Redis.
- **Cookie `Secure`.** Web admin hanya bisa dipakai lewat https. Domain Railway sudah https.
- **Tautan QR Eir** dibuat dari alamat request, jadi `JUMLAH_PROXY=1` wajib supaya skema https terbaca benar.
