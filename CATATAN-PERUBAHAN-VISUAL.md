# Catatan Perubahan Tahap 9: Tampilan yang Lebih Hidup

Dokumen ini menjelaskan gambar, ikon, dan ilustrasi yang ditambahkan ke SmartTriage AI, alasan di balik
pilihannya, sumber dan lisensinya, serta perubahan kecil di backend yang ikut dibutuhkan.

## 1. Latar belakang

Saat sistem dicoba, tampilannya terasa datar: hampir semua layar hanya berisi teks, kotak, dan tombol. Kami ingin
aplikasi terasa lebih hidup, tetapi tetap cocok untuk ICU. Perawat membuka papan prioritas berkali-kali dalam satu
shift, jadi hiasan besar di layar kerja justru memperlambat. Karena itu gambar dibagi menjadi dua jenis:

- **Di layar kerja** (papan prioritas, form observasi, hasil penilaian, rekap), gambar harus membawa informasi:
  ikon tanda vital, bentuk level, denah bed, dan penanda perangkat yang terhubung.
- **Di layar yang tidak mendesak** (halaman masuk, papan kosong, tidak ada peringatan, koneksi terputus, halaman
  tidak ditemukan, Eir untuk keluarga), boleh ada ilustrasi, satu per layar.

Usulan visualnya sudah disetujui lebih dulu dalam bentuk mockup (`Usulan-Visual-SmartTriage-AI.pdf`).

## 2. Prinsip

1. **Gambar yang membawa informasi di layar klinis.** Bukan hiasan besar, supaya perawat tetap cepat membaca.
2. **Ilustrasi hanya di momen yang tidak mendesak.** Saat ICU penuh, ilustrasi tidak muncul sama sekali.
3. **Warna tidak bekerja sendirian.** Sebelumnya semua level memakai kotak kecil yang sama dan hanya berbeda warna.
   Sekarang setiap level punya bentuk sendiri: segi delapan (Kritis), segitiga (Tinggi), belah ketupat (Sedang),
   lingkaran centang (Rendah), dan lingkaran putus-putus (belum dinilai). Teks level tetap ada di sebelahnya. Ini
   mengikuti WCAG 1.4.1 (warna bukan satu-satunya penanda).
4. **Gerak secukupnya.** Satu-satunya animasi adalah garis detak kecil untuk perangkat yang terhubung. Garis itu
   berhenti bergerak bila HP diatur untuk mengurangi animasi, dan status koneksinya tetap ditulis dengan teks.
5. **Hangat untuk keluarga, tenang untuk tenaga medis.** Warna koral hanya dipakai di halaman Eir. Layar perawat,
   dokter, dan admin tetap memakai biru tua dan biru dari logo.

## 3. Sumber gambar dan lisensi

| Jenis | Sumber | Lisensi | Dipakai di |
|---|---|---|---|
| Ikon medis | [Healthicons](https://healthicons.org), versi *outline* | CC0, bebas dipakai dan diubah tanpa mencantumkan sumber | mobile `assets/ikon/`, web `src/components/ui/ikon-medis.tsx` |
| Ilustrasi | Digambar sendiri sebagai SVG dari bentuk sederhana dan ikon Healthicons | milik proyek | mobile `assets/ilustrasi/`, web `src/assets/ilustrasi/` |
| Ikon umum (menu, tombol, panah) | Material Icons di Flutter dan Phosphor Icons di web, sudah ada sejak sebelumnya | tidak berubah | seluruh aplikasi |

Ikon Healthicons yang dipakai:

| Nama berkas | Ikon asli | Arti |
|---|---|---|
| `nadi` | `symbols/heart-cardiogram` | nadi |
| `saturasi` | `devices/pulse-oximeter` | SpO₂ |
| `tekanan_darah` | `devices/blood-pressure_monitor` | tekanan darah |
| `suhu` | `devices/thermometer` | suhu |
| `laju_napas` | `body/lungs` | laju napas |
| `oksigen` | `devices/oxygen-tank` | oksigen tambahan |
| `ventilator` | `devices/ventilator-alt` | ventilator |
| `vasopresor` | `devices/infusion-pump` | vasopresor |
| `bed` | `devices/inpatient` | bed di denah ICU |
| `perangkat` | `specialties/critical-care` | perangkat di samping bed |
| `dokter`, `penilaian`, `observasi`, `pemindaian` (web) | `people/doctor`, `symbols/clinical-f`, `devices/observation`, `symbols/cardiogram-e` | kotak angka Rekap dan halaman masuk admin |

Sumber yang sudah dicek tetapi tidak dipakai:

- **unDraw**: gratis tanpa atribusi, tetapi gayanya sangat umum dan dipakai banyak situs.
- **Open Peeps**: CC0, tetapi gaya gambar tangannya tidak cocok dengan ikon medis.
- **Storyset**: versi gratisnya wajib mencantumkan atribusi.
- **LottieFiles**: tidak diperlukan, karena garis detak cukup digambar dengan kode.

Ilustrasi dibuat sendiri supaya gayanya seragam, tidak ada urusan lisensi, dan ukurannya kecil (sekitar 1 sampai
2 KB per gambar, ilustrasi halaman masuk sekitar 12 KB). Berkasnya SVG biasa, jadi bisa diubah dengan Inkscape,
Figma, atau editor teks. Gayanya: bentuk datar, garis navy 3 px, latar gumpalan biru muda, dan aksen mint dari logo.

## 4. Perubahan

### Backend: angka tanda vital terakhir di papan prioritas

`GET /api/v1/daftar-tunggu` mendapat field baru `tanda_vital_terakhir` untuk setiap pasien:

```json
{
  "sumber": "perangkat",
  "waktu": "2026-11-24T03:42:10Z",
  "td_sistolik": null, "td_diastolik": null,
  "nadi": 134, "laju_napas": null, "suhu": 39.3, "saturasi": 91.0
}
```

Aturannya:

1. Bila ada data perangkat dalam 5 menit terakhir, nilainya median data itu (sama dengan penilaian sementara di
   Tahap 8) dan `sumber` berisi `perangkat`. Kolom yang tidak diukur perangkat bernilai `null`, **tidak diisi dari
   observasi**, supaya semua angka di satu kartu berasal dari satu sumber dan satu waktu.
2. Bila tidak ada data perangkat, nilainya dari observasi perawat yang terakhir dan `sumber` berisi `observasi`.
3. Bila pasien belum pernah diobservasi dan tidak ada data perangkat, field ini `null`.

Median perangkat sudah dihitung untuk penilaian sementara, jadi field ini tidak menambah query ke basis data. Tidak
ada perubahan tabel maupun migrasi.

### Aplikasi Android

- **Bentuk level** menggantikan kotak kecil di lencana level, ringkasan jumlah per level, dan denah.
- **Papan prioritas**:
  - Denah ICU: bed ICU-1 sampai ICU-8 selalu tampil, bed lain yang terisi ditambahkan di belakang. Setiap bed
    menampilkan bentuk level, ikon bed berwarna level, titik hijau untuk perangkat terhubung (lingkaran oranye bila
    terputus), dan garis merah bila data perangkat menunjukkan perburukan. Mengetuk bed membuka pasiennya, sama
    seperti mengetuk kartunya. Bed kosong tidak bisa diketuk.
  - Angka tanda vital terakhir dalam chip berikon di setiap kartu. Angka dari perangkat diberi keterangan
    "perangkat" dan jamnya.
  - Penanda "Perangkat: Kritis (NEWS2 13), perlu observasi" sekarang berupa kotak merah.
  - Perangkat terhubung ditandai garis detak yang bergerak pelan.
  - Papan kosong menampilkan ilustrasi, penjelasan singkat, dan tombol **Pasien Masuk** (khusus perawat).
- **Form observasi**: ikon di depan setiap kolom tanda vital, kartu perangkat dengan ikon monitor dan garis detak,
  serta ikon untuk oksigen tambahan, ventilator, dan vasopresor.
- **Hasil penilaian**: ikon kecil di setiap kotak tanda vital.
- **Halaman masuk**: ilustrasi pembuka di atas form.
- **Ilustrasi kecil** di lembar peringatan yang kosong, pencarian riwayat yang tidak menemukan pasien, dan saat
  server tidak bisa dihubungi.
- Dependensi baru: `flutter_svg` 2.4.0 (versi dikunci), untuk menampilkan berkas SVG.

### Web admin dan Eir

- **Masuk admin**: dua kolom di layar lebar, dengan ilustrasi dan tiga kalimat tentang cara kerja sistem. Di layar
  sempit tetap satu kolom berisi form saja.
- **Rekap**: ikon di empat kotak angka, serta bentuk level dan batang jumlah penilaian di tabel per level. Batang
  hanya hiasan; jumlahnya tetap ditulis sebagai angka.
- **Lencana level** di Rekap dan Log Audit memakai bentuk level.
- **Eir**: avatar Eir berwarna koral di kepala halaman dan ilustrasi keluarga di atas sapaan. Teks penjelasan,
  catatan "Saya bukan dokter", pilihan pengisi, dan persetujuan tidak diubah. Saat percakapan selesai ditambah
  ilustrasi "tersimpan", dan tautan yang tidak lengkap diberi ilustrasi kecil.
- **Halaman Perangkat yang kosong**, **halaman tidak ditemukan**, dan **sesi yang gagal diperiksa karena server
  tidak bisa dihubungi** diberi ilustrasi.

### Sisa teks IGD yang diganti

| Berkas | Sebelum | Sesudah |
|---|---|---|
| `mobile/lib/halaman/login.dart` | Instalasi Gawat Darurat | Unit Perawatan Intensif |
| `web/src/halaman/Login.tsx` | Instalasi Gawat Darurat | Unit Perawatan Intensif |
| `web/index.html` | web admin IGD dan halaman Eir untuk pasien zona hijau | web admin ICU dan halaman Eir untuk keluarga pasien ICU |
| `web/vite.config.ts` (deskripsi PWA) | Web admin IGD ... kelola staf, pengaturan triase, rekap, dan log audit | Web admin ICU ... kelola staf, perangkat, pengaturan, rekap, dan log audit |
| `mobile/pubspec.yaml` | untuk perawat dan dokter IGD | untuk perawat dan dokter ICU |
| `backend/app/services/auth_service.py` (pesan galat) | Hubungi admin IGD. | Hubungi admin ICU. |
| Komentar di `backend/app/models/pengguna.py`, `models/sesi_eir.py`, `routes/eir.py`, `ai/eir/__init__.py`, `utils/waktu.py` | staf IGD, pasien zona hijau | staf ICU, keluarga pasien ICU |

Yang sengaja tidak diubah:

- Pilihan asal ruangan "IGD" saat pasien masuk ICU. Ini memang nama ruangan asal pasien.
- Kata "IGD" di panduan Eir, data uji, migrasi lama, dan catatan perubahan ICU, karena isinya memang membahas
  riwayat pasien atau sejarah perubahan dari IGD ke ICU.
- `README.md` di root repo masih menulis "triase pasien untuk IGD dan Puskesmas". Berkas itu milik prototipe
  Next.js lama, jadi tidak disentuh tanpa izin.

## 5. Aksesibilitas

- Ikon dan ilustrasi dilewati pembaca layar karena maknanya sudah ada di teks di sebelahnya.
- Denah ICU dibacakan per bed, misalnya "Bed ICU-2, Budi Santoso, Tinggi, memburuk menurut perangkat, perangkat
  terputus", atau "Bed ICU-6 kosong".
- Baris angka tanda vital dibacakan utuh, misalnya "Tanda vital dari perangkat pukul 10.42, nadi 134, saturasi 91
  persen, suhu 39,3 derajat".
- Garis detak memakai hijau yang lebih gelap dari mint logo (kontras 3,4:1 terhadap putih) dan diam bila animasi
  dikurangi.

## 6. Cara mencoba

```powershell
cd mobile
flutter pub get        # sekali saja, karena ada dependensi baru flutter_svg
flutter run --dart-define=API_BASE_URL=http://192.168.1.10:5000
```

Supaya angka dari perangkat dan garis detak terlihat, jalankan simulator Tahap 8 di terminal lain:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python -m simulator --semua-bed --skenario-bed ICU-4=memburuk --percepat 60
```

Untuk web, jalankan `npm run dev` di folder `web` lalu buka `/login`, `/rekap`, `/perangkat`, dan `/eir`.

## 7. Batasan

- Angka tanda vital di kartu adalah angka terakhir, bukan tren. Grafik tren 60 menit tetap ada di halaman Hasil
  Penilaian.
- Chip tidak diberi warna normal atau tidak normal. Penilaian tetap lewat NEWS2 dan model, supaya aturan klinis
  tidak tersebar di aplikasi.
- Denah memakai bed standar ICU-1 sampai ICU-8 (sesuai data simulasi). Bila nanti jumlah bed berubah, cukup ubah
  `jumlahBedIcu` di `mobile/lib/konfigurasi.dart`.
- Ilustrasi masih versi pertama. Bila dosen atau calon pengguna punya masukan, berkas SVG-nya bisa diubah langsung.
