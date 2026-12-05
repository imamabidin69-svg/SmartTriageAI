// Ilustrasi buatan sendiri untuk Tahap 9, disimpan sebagai berkas SVG di src/assets/ilustrasi/. Gayanya sama dengan
// aplikasi mobile: bentuk datar, garis navy, latar biru muda, dan aksen mint dari logo (koral khusus halaman Eir).
import avatarEir from "@/assets/ilustrasi/avatar_eir.svg";
import eirKeluarga from "@/assets/ilustrasi/eir_keluarga.svg";
import koneksiPutus from "@/assets/ilustrasi/koneksi_putus.svg";
import masuk from "@/assets/ilustrasi/masuk.svg";
import perangkatTerhubung from "@/assets/ilustrasi/perangkat_terhubung.svg";
import tersimpan from "@/assets/ilustrasi/tersimpan.svg";
import tidakDitemukan from "@/assets/ilustrasi/tidak_ditemukan.svg";

const BERKAS = {
  masuk,
  eir_keluarga: eirKeluarga,
  tersimpan,
  perangkat_terhubung: perangkatTerhubung,
  tidak_ditemukan: tidakDitemukan,
  koneksi_putus: koneksiPutus,
  avatar_eir: avatarEir,
} as const;

export type NamaIlustrasi = keyof typeof BERKAS;

/** Lebar dan tinggi asli gambar, supaya ruangnya sudah disiapkan sebelum gambar selesai dimuat. */
const UKURAN: Record<NamaIlustrasi, [number, number]> = {
  masuk: [360, 230],
  eir_keluarga: [200, 160],
  tersimpan: [200, 160],
  perangkat_terhubung: [200, 160],
  tidak_ditemukan: [200, 160],
  koneksi_putus: [200, 160],
  avatar_eir: [40, 40],
};

interface Props {
  nama: NamaIlustrasi;
  lebar: number;
  className?: string;
}

/** Gambar hiasan: alt kosong supaya dilewati pembaca layar, karena maknanya sudah ada di teks sekitarnya. */
export function Ilustrasi({ nama, lebar, className }: Props) {
  const [w, h] = UKURAN[nama];
  return (
    <img
      src={BERKAS[nama]}
      alt=""
      width={lebar}
      height={Math.round((lebar * h) / w)}
      className={className}
      data-ilustrasi={nama}
    />
  );
}
