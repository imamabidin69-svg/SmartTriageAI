# SmartTriage AI

Sistem bantu prioritas pasien di Unit Perawatan Intensif (ICU). Perawat mencatat observasi tanda vital, sistem
menilai level prioritas (Kritis, Tinggi, Sedang, Rendah) beserta alasannya, lalu dokter menyetujui atau mengoreksi
penilaian itu. Papan prioritas menunjukkan pasien mana yang perlu ditangani lebih dulu. Keputusan akhir tetap di
tangan dokter.

Proyek Tugas Akhir mata kuliah Pemrograman Web, D3 Teknik Informatika Kab. Madiun, Sekolah Vokasi UNS — Imam Abidin
(V3925008).

**Live:** https://smarttriageai-production.up.railway.app
**Repo:** https://github.com/imamabidin69-svg/SmartTriageAI

> Lingkup awal di SKPL adalah triase IGD. Atas masukan dosen, fokusnya dipindah ke ICU tanpa menambah aktor atau
> tabel baru. Alasan dan pemetaan kebutuhannya ada di [`CATATAN-PERUBAHAN-ICU.md`](CATATAN-PERUBAHAN-ICU.md).

## Bagian sistem

| Folder | Isi | Pengguna |
|---|---|---|
| [`backend/`](backend/README.md) | REST API Flask (`/api/v1`), PostgreSQL, model AI, dan penyaji aplikasi web | semua aplikasi |
| [`web/`](web/README.md) | Web admin ICU (React, bisa dipasang sebagai PWA) dan halaman Eir | admin, keluarga pasien |
| [`mobile/`](mobile/README.md) | Aplikasi Android (Flutter) | perawat, dokter |
| [`deploy/`](CATATAN-DEPLOY-RAILWAY.md) | Dockerfile satu image untuk backend dan web | hosting Railway |

Ada empat jenis pengguna:

- **Perawat** (Android): pasien masuk ICU, observasi tanda vital, pindai layar alat, kode QR Eir untuk keluarga.
- **Dokter** (Android): menyetujui atau mengoreksi penilaian, mulai tindakan, dan mengeluarkan pasien dari ICU.
- **Admin ICU** (web): kelola staf, perangkat di samping bed, pengaturan penilaian, rekap dengan ekspor CSV, dan log
  audit.
- **Keluarga pasien** (web, tanpa akun): menjawab pertanyaan Eir tentang riwayat pasien lewat ketikan atau suara.

Wewenang tiap peran diperiksa di server. Akun perawat dan dokter ditolak di web, akun admin ditolak di Android.

## Cara kerja penilaian

- **Skor NEWS2** dihitung dari laju napas, saturasi, oksigen tambahan, tekanan sistolik, nadi, kesadaran, dan suhu.
  Ambang levelnya bisa diubah admin.
- **Model Random Forest** yang dilatih dengan data PhysioNet/CinC Challenge 2019 mengenali tanda awal sepsis dalam
  6 jam ke depan, beserta tiga faktor penjelas dari SHAP. AUROC pada 8.067 pasien uji: 0,736. Hasilnya ditampilkan
  sebagai level, bukan persen, karena angka keluaran model belum dikalibrasi.
- **Level minimal** berlaku untuk pasien yang memakai vasopresor atau ventilator, karena tanda vitalnya bisa tampak
  normal berkat obat atau alat itu. Aturannya masih draf dan perlu disepakati dengan dokter ICU.
- **Level akhir** diambil dari yang tertinggi di antara NEWS2, model, dan level minimal. Kalau berkas model tidak
  tersedia, sistem tetap berjalan tanpa model.
- **Persetujuan dokter** wajib untuk penilaian awal dan setiap kali level naik. Observasi yang levelnya tetap atau
  turun langsung tercatat. Semua keputusan masuk log audit yang tidak bisa diubah oleh aplikasi.
- **Perangkat di samping bed** bisa mengirim tanda vital langsung. Median 5 menit terakhir dipakai untuk penilaian
  sementara. Kalau hasilnya lebih buruk, pasien naik di papan prioritas dan perawat diminta mengobservasi ulang.
  Simulator perangkat ada di `backend/simulator/`.
- **Pembaca layar alat** (YOLO format ONNX) membaca angka dari foto tensimeter, oksimeter, dan termometer. Foto
  hanya diproses di memori lalu dibuang.
- **Eir** menggali riwayat pasien dari keluarga (kronologi, penyakit, obat rutin, alergi). Informasi penting
  seperti alergi obat atau pengencer darah ditandai dengan aturan tanpa LLM, lalu pertanyaan berikutnya disusun
  lewat Groq. Nama dan NIK dibuang dari teks sebelum dikirim, dan Eir dilarang memberi diagnosis atau saran obat.
  Alergi dan informasi penting itu tetap terlihat di kartu pasien selama pasien dirawat.

Rincian tiap bagian, termasuk daftar endpoint, ada di [`backend/README.md`](backend/README.md).

## Teknologi

- **Backend:** Python 3.12, Flask 3.1, flask-openapi3 (Pydantic), SQLAlchemy 2, Alembic, PostgreSQL 16,
  scikit-learn, SHAP, ONNX Runtime, Gunicorn.
- **Web:** React 19, TypeScript strict, Vite, React Router 7, TanStack Query 5, Zustand, Zod, Tailwind CSS 4,
  vite-plugin-pwa.
- **Mobile:** Flutter 3.50 (Dart 3.14), Riverpod, go_router, dio, klien API yang dibangkitkan dari OpenAPI.

Web dan API disajikan dari origin yang sama, jadi login web memakai cookie HttpOnly dengan token CSRF tanpa
pengaturan CORS. Aplikasi Android memakai token Bearer yang disimpan di `flutter_secure_storage`.

## Keamanan

- Password di-hash dengan scrypt. Login dibatasi 5 kali gagal dalam 15 menit per email dan per alamat IP.
- Access token berlaku 15 menit, refresh token 8 jam.
- Aplikasi memakai role basis data terpisah dari pemilik skema. Role aplikasi hanya bisa membaca dan menambah log
  audit, tidak bisa mengubah atau menghapusnya. Health check ikut memeriksa hal ini.
- Header CSP ketat (`script-src 'self'`, tanpa skrip inline) dan HSTS di produksi.
- Rahasia hanya ada di `.env` lokal atau variabel Railway, tidak pernah masuk repo. Contohnya ada di
  `backend/.env.example`.

## Menjalankan di laptop

Butuh Python 3.12, Node.js 22, Docker Desktop (untuk PostgreSQL), dan Flutter bila ingin menjalankan aplikasi
Android. Ringkasnya:

```powershell
cd backend
Copy-Item .env.example .env        # isi rahasia dan password akun demo
docker compose up -d db
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m flask db upgrade
python -m flask seed-demo --dengan-pasien
python -m flask run --debug        # http://127.0.0.1:5000/api/v1/health
```

Langkah lengkap untuk tiap bagian ada di README masing-masing folder. Kumpulan perintah PowerShell untuk Windows,
termasuk pemecahan masalah, ada di [`PERINTAH-TERMINAL.md`](PERINTAH-TERMINAL.md).

### Akun demo

`flask seed-demo` membuat tiga akun. Password diambil dari `.env`, jadi tidak ditulis di sini.

| Peran | Email | Dipakai di |
|---|---|---|
| Admin | admin@smarttriage.demo | web |
| Perawat | perawat@smarttriage.demo | Android |
| Dokter | dokter@smarttriage.demo | Android |

`--dengan-pasien` menambahkan delapan pasien ICU simulasi di bed ICU-1 sampai ICU-8 dengan nama fiktif.

## Deploy

Sistem berjalan di Railway sebagai satu image Docker (`deploy/Dockerfile`). Image ini membangun web dengan Node,
lalu menjalankan Flask dengan Gunicorn sebagai pengguna non-root. PostgreSQL memakai layanan Postgres Railway.
Migrasi dijalankan otomatis sebelum setiap deploy, dan Railway memeriksa `/api/v1/health` sebelum versi baru
dipakai. Langkah dan variabel yang perlu diisi ada di [`CATATAN-DEPLOY-RAILWAY.md`](CATATAN-DEPLOY-RAILWAY.md).

APK Android untuk server Railway dibuat dengan:

```powershell
cd mobile
flutter build apk --release --dart-define=API_BASE_URL=https://smarttriageai-production.up.railway.app
```

## Kualitas kode

CI GitHub Actions (`.github/workflows/ci.yml`) berjalan pada setiap push dan pull request:

- **backend:** Ruff dan pytest dengan PostgreSQL 16 sungguhan (coverage minimal 80%);
- **web:** Biome, pemeriksaan tipe TypeScript, Vitest (coverage minimal 80%), dan build;
- **mobile:** `flutter analyze` dan `flutter test`;
- **image:** build image Docker;
- **prototipe:** lint, tes, dan build prototipe Next.js lama;
- **SonarCloud:** analisis semua bagian dengan laporan coverage dari ketiga aplikasi.

Semua action dikunci ke commit SHA.

## Dokumen lain

| Berkas | Isi |
|---|---|
| [`CATATAN-PERUBAHAN-ICU.md`](CATATAN-PERUBAHAN-ICU.md) | Alasan pindah dari IGD ke ICU, pemetaan kebutuhan SKPL, dan batasan |
| [`CATATAN-PERUBAHAN-PERANGKAT.md`](CATATAN-PERUBAHAN-PERANGKAT.md) | Tanda vital langsung dari perangkat di samping bed |
| [`CATATAN-PERUBAHAN-VISUAL.md`](CATATAN-PERUBAHAN-VISUAL.md) | Panduan tampilan web dan mobile |
| [`CATATAN-DEPLOY-RAILWAY.md`](CATATAN-DEPLOY-RAILWAY.md) | Image Docker dan langkah hosting di Railway |
| [`PERINTAH-TERMINAL.md`](PERINTAH-TERMINAL.md) | Perintah PowerShell untuk semua bagian |
| [`backend/ai_training/README.md`](backend/ai_training/README.md) | Pelatihan dan evaluasi model perburukan, YOLO, dan Eir |

## Keterbatasan

- Semua data pasien adalah data simulasi. Jumlah bed (8) juga angka simulasi.
- Model perburukan memakai `SepsisLabel` PhysioNet sebagai pendekatan "akan memburuk", dan datanya berasal dari
  pasien dewasa di Amerika Serikat.
- Angka dari foto bedside monitor belum diisi otomatis karena tata letak layarnya berbeda antar merek.
- Panduan pertanyaan dan pola informasi penting Eir masih draf dan perlu ditinjau tenaga medis sebelum dipakai di
  ICU sungguhan.
- Setelah password diganti, token yang sudah terbit tetap berlaku sampai kedaluwarsa karena backend tidak menyimpan
  daftar token yang dicabut.

## Prototipe lama

Folder `app/`, `components/`, `hooks/`, `lib/`, dan `ml-service/` di root berisi prototipe Next.js versi IGD dan
Puskesmas. Prototipe ini disimpan sebagai acuan tampilan dan tidak dipakai sistem ICU. Datanya disimpan di memori
dan akun demonya tidak berlaku di backend Flask.
