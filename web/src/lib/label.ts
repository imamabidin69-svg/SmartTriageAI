import type { AksiAudit, JenisPerangkat, Peran, Perangkat, RiskLevel } from "@/api/tipe";

export const LABEL_PERAN: Record<Peran, string> = {
  perawat: "Perawat",
  dokter: "Dokter",
  admin: "Admin",
};

export const LABEL_LEVEL: Record<RiskLevel, string> = {
  rendah: "Rendah",
  sedang: "Sedang",
  tinggi: "Tinggi",
  kritis: "Kritis",
};

export const URUTAN_LEVEL: RiskLevel[] = ["kritis", "tinggi", "sedang", "rendah"];

export const LABEL_AKSI: Record<AksiAudit, string> = {
  setujui: "Menyetujui prioritas",
  koreksi: "Mengoreksi level",
  ajukan_review: "Mengajukan review",
  ubah_konfigurasi: "Mengubah pengaturan",
  tambah_staf: "Menambah staf",
  ubah_staf: "Mengubah data staf",
  nonaktifkan_staf: "Menonaktifkan staf",
  aktifkan_staf: "Mengaktifkan staf",
  atur_ulang_password: "Mengatur ulang password",
  registrasi_kunjungan: "Mencatat pasien masuk ICU",
  tambah_perangkat: "Menambah perangkat",
  ubah_perangkat: "Mengubah data perangkat",
  nonaktifkan_perangkat: "Menonaktifkan perangkat",
  aktifkan_perangkat: "Mengaktifkan perangkat",
  buat_ulang_kunci_perangkat: "Membuat ulang kunci perangkat",
};

export const LABEL_JENIS_PERANGKAT: Record<JenisPerangkat, string> = {
  simulator: "Simulator",
  esp32: "ESP32",
  lainnya: "Lainnya",
};

export const LABEL_KONEKSI: Record<Perangkat["status_koneksi"], string> = {
  terhubung: "Terhubung",
  terputus: "Terputus",
  belum_pernah: "Belum pernah mengirim",
};
