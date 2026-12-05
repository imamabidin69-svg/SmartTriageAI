# Catatan Perubahan Tahap 8: Tanda Vital Langsung dari Perangkat

Dokumen ini menjelaskan kenapa SmartTriage AI sekarang bisa menerima tanda vital langsung dari perangkat di
samping bed, bagaimana cara kerjanya, apa yang berubah di sistem, dan batasan yang masih ada.

## 1. Latar belakang

Setelah presentasi UTS, dosen memberi saran supaya sistem disambungkan langsung ke alat medis, sehingga datanya
real time dan perawat tidak perlu memotret layar alat.

Menyambungkan ke monitor ICU sungguhan butuh gateway dari vendor (biasanya lewat standar HL7 atau FHIR), izin
IT rumah sakit, dan akses ke jaringan internal rumah sakit. Itu di luar jangkauan proyek mahasiswa. Karena itu
tahap ini dikerjakan dengan **simulator**, yaitu program yang berperilaku seperti alat sungguhan. Simulator
mengirim data lewat jalur API yang sama dengan yang nanti dipakai alat fisik (rencananya ESP32-CAM, dibahas di
pertemuan berikutnya), jadi backend tidak perlu diubah lagi saat alatnya datang.

## 2. Alur

```
Simulator / alat (1 per bed)  --HTTP + kunci perangkat-->  Backend Flask
                                                             1. cek kunci dan pasangan bed
                                                             2. buang nilai mustahil (sensor lepas, artefak)
                                                             3. simpan pengukuran mentah
                                                             4. ringkas median 5 menit terakhir
                                                             5. hitung penilaian sementara (NEWS2 + model)
                                                                          |
          Papan prioritas di aplikasi (dimuat ulang tiap 15 detik) <-------+
          Form Observasi: tombol "Ambil dari perangkat"
          Hasil Penilaian: tren 60 menit
```

## 3. Keputusan desain

1. **Data perangkat tidak otomatis menjadi observasi resmi.** Perangkat tidak bisa mengukur kesadaran (AVPU)
   dan oksigen tambahan, padahal keduanya bagian dari NEWS2. Sistem menghitung **penilaian sementara** dari
   median data 5 menit terakhir, dengan kesadaran, oksigen, hasil lab, dan tanda vital yang tidak diukur alat
   diambil dari observasi perawat yang terakhir.
2. **Bila penilaian sementara lebih tinggi dari observasi terakhir**, pasien naik di papan prioritas memakai
   level sementara itu, kartunya diberi penanda "Perangkat: Kritis (NEWS2 13), perlu observasi", dan muncul
   peringatan "Memburuk menurut perangkat". Perawat lalu membuka Form Observasi, menekan **Ambil dari
   perangkat**, memeriksa AVPU dan oksigen, lalu menyimpan. Aturan persetujuan dokter tetap sama seperti sebelumnya
   (penilaian awal dan setiap kenaikan level).
3. **Median, bukan nilai terakhir.** Satu nilai aneh (misalnya pasien bergerak) tidak langsung mengubah level.
   Konsekuensinya, perburukan baru terlihat setelah sekitar setengah jendela (kira-kira 2,5 menit). Untuk ICU,
   yang interval observasinya 15 sampai 120 menit, keterlambatan ini masih wajar.
4. **Nilai mustahil dibuang sebelum disimpan.** Contohnya saturasi di bawah 50%, nadi di bawah 20, atau
   diastolik yang tidak lebih rendah dari sistolik. Alasannya dicatat di kolom `alasan`.
5. **Tanpa WebSocket.** Papan di aplikasi sudah memuat ulang setiap 15 detik, jadi perubahan dari perangkat
   langsung terlihat tanpa menambah komponen baru di server.
6. **Kunci API per perangkat.** Kunci dibuat server dan hanya ditampilkan sekali di web admin. Yang disimpan
   hanya awalan dan hash SHA-256-nya. Satu perangkat hanya bisa mengirim data untuk bed pasangannya, dibatasi
   120 kiriman per menit, dan bisa dinonaktifkan atau dibuat ulang kuncinya kapan saja.
7. **Satu bed hanya untuk satu perangkat aktif**, dijaga indeks unik di basis data.
8. **Data mentah disimpan 7 hari**, lalu dihapus dengan `flask bersihkan-pengukuran`.

## 4. Kesesuaian dengan SKPL

- **FR-04 (pembacaan alat) diperluas.** Sebelumnya angka hanya bisa dibaca dari foto layar alat. Sekarang ada
  dua jalur: foto (tetap ada, untuk alat yang tidak punya koneksi data) dan kiriman langsung dari perangkat.
- **FR-07 (daftar tunggu dan peringatan)** mendapat dua jenis peringatan baru: perburukan menurut perangkat dan
  perangkat terputus.
- **PDM bertambah dari delapan menjadi sepuluh tabel**: `perangkat` dan `pengukuran_perangkat`. Delapan tabel
  lama tidak diubah strukturnya; hanya nilai ENUM yang bertambah (`sumber_tanda_vital` mendapat `perangkat`,
  `aksi_audit` mendapat lima aksi perangkat).

## 5. Ringkasan perubahan teknis

### Basis data (migrasi `0003_perangkat`, bisa diturunkan kembali ke 0002)

| Tabel | Isi |
|---|---|
| `perangkat` | nama, jenis (simulator, esp32, lainnya), nomor bed pasangan, awalan dan hash kunci, status aktif, waktu terakhir terlihat |
| `pengukuran_perangkat` | waktu ukur, enam tanda vital (boleh kosong), status diterima/ditolak, alasan |

### Endpoint baru

| Endpoint | Pemakai | Keterangan |
|---|---|---|
| `POST /api/v1/perangkat/pengukuran` | perangkat (header `X-Kunci-Perangkat`) | 1-60 pengukuran per kiriman |
| `GET /api/v1/kunjungan/{id}/tanda-vital-perangkat` | perawat, dokter | median 5 menit, penilaian sementara, tren 60 menit |
| `GET/POST /api/v1/admin/perangkat`, `PATCH /api/v1/admin/perangkat/{id}` | admin | kelola perangkat, semua perubahan masuk log audit |

`GET /daftar-tunggu` mendapat field `perangkat` dan `penilaian_perangkat`. `POST /kunjungan/{id}/triase`
menerima `kolom_perangkat`, yaitu kolom tanda vital yang diambil dari perangkat dan tidak diubah perawat, supaya
sumber tanda vital tercatat (`perangkat`, atau `campuran` bila sebagian diketik).

### Simulator (`backend/simulator/`)

Hanya memakai pustaka bawaan Python. Skenario yang tersedia:

| Skenario | Isi |
|---|---|
| `stabil` | tanda vital normal dengan sedikit derau |
| `memburuk` | menuju sepsis dalam 2 jam: nadi dan suhu naik, napas cepat, tekanan darah dan saturasi turun |
| `syok` | tekanan darah turun cepat dalam 30 menit, nadi melonjak |
| `hipoksia` | saturasi turun ke 86% dalam 40 menit |
| `pulih` | kebalikan `memburuk` |
| `artefak` | stabil, tetapi sesekali muncul nilai mustahil untuk menguji penyaring |

Opsi lain: `--percepat` (kelipatan waktu skenario), `--kolom` (misalnya oksimeter hanya `nadi,saturasi`),
`--physionet` (memutar ulang satu pasien PhysioNet 2019), dan `--semua-bed` dengan `--skenario-bed`.

### Aplikasi Android dan web admin

- Papan prioritas: penanda status perangkat dan penanda perburukan menurut perangkat.
- Form Observasi: tombol **Ambil dari perangkat**; kolom yang terisi diberi keterangan "dari perangkat".
- Hasil Penilaian: kartu perangkat dengan grafik tren nadi, SpO2, dan sistolik 60 menit terakhir.
- Web admin: halaman **Perangkat** untuk menambah, memasangkan ke bed, menonaktifkan, dan membuat ulang kunci.

## 6. Cara mencoba

```powershell
cd backend
python -m flask db upgrade
python -m flask seed-demo --dengan-pasien
python -m flask seed-perangkat          # 8 simulator untuk ICU-1..ICU-8, kunci ditulis ke simulator/perangkat-demo.json
python -m flask run --debug --host 0.0.0.0
```

Di terminal lain:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python -m simulator --semua-bed --skenario-bed ICU-4=memburuk,ICU-7=syok --percepat 60
```

Dengan `--percepat 60`, satu menit nyata sama dengan satu jam skenario. Sekitar 2 menit kemudian pasien di ICU-4
(Dewi Lestari, observasi terakhir Rendah) naik ke kelompok Tinggi, lalu sekitar menit ke-3 ke kelompok Kritis,
dan muncul peringatan "Memburuk menurut perangkat". Hentikan simulator dengan Ctrl+C; setelah 2 menit, perangkat
ditandai terputus.

## 7. Batasan

- Data dari simulator bukan data pasien sungguhan. Pola skenarionya dibuat agar mirip kasus klinis, tetapi angkanya
  fiktif.
- Perburukan baru terlihat sekitar 2,5 menit setelah dimulai karena memakai median 5 menit.
- Penilaian sementara memakai kesadaran dan oksigen dari observasi terakhir. Bila kesadaran pasien berubah, itu
  baru tercatat setelah perawat mengobservasi.
- Integrasi ke monitor rumah sakit (HL7/FHIR lewat gateway vendor) belum dikerjakan.
- Rencana ESP32-CAM: kamera kecil yang memotret layar monitor secara berkala lalu mengirim fotonya ke backend
  untuk dibaca model YOLO, atau membaca sensor (nadi, SpO2, suhu) dan mengirim angkanya ke endpoint yang sama
  dengan simulator. Keduanya akan dibahas setelah ada keputusan dari dosen.
