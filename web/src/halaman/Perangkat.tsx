import { Copy, Plus } from "@phosphor-icons/react";
import { type FormEvent, useState } from "react";
import { z } from "zod";
import { usePerangkat, useTambahPerangkat, useUbahPerangkat } from "@/api/admin";
import { ProblemError, pesanError } from "@/api/klien";
import type { JenisPerangkat, Perangkat, PerangkatPatch } from "@/api/tipe";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Dialog } from "@/components/ui/dialog";
import { Ilustrasi } from "@/components/ui/ilustrasi";
import { Isian, Pilihan } from "@/components/ui/isian";
import { Memuat } from "@/components/ui/memuat";
import { waktuWib } from "@/lib/format";
import { LABEL_JENIS_PERANGKAT, LABEL_KONEKSI } from "@/lib/label";
import { useNotifikasi } from "@/lib/notifikasi";
import { galatZod } from "@/lib/validasi";

const DAFTAR_JENIS: JenisPerangkat[] = ["simulator", "esp32", "lainnya"];

// Aturan sama dengan PerangkatRequest di backend; server tetap menjadi acuan akhir.
const skemaPerangkat = z.object({
  nama: z.string().trim().min(1, "Nama wajib diisi.").max(60, "Nama maksimal 60 karakter."),
  jenis: z.enum(["simulator", "esp32", "lainnya"], { message: "Pilih jenis perangkat." }),
  nomor_bed: z
    .string()
    .trim()
    .max(10, "Nomor bed maksimal 10 karakter.")
    .regex(/^([A-Za-z0-9][A-Za-z0-9 -]*)?$/, "Nomor bed hanya boleh berisi huruf, angka, spasi, dan tanda hubung."),
});

type IsianPerangkat = z.input<typeof skemaPerangkat>;
type HasilPerangkat = z.output<typeof skemaPerangkat>;

type Aksi =
  | { jenis: "tambah" }
  | { jenis: "ubah"; perangkat: Perangkat }
  | { jenis: "status"; perangkat: Perangkat }
  | { jenis: "kunci-ulang"; perangkat: Perangkat }
  | { jenis: "kunci"; perangkat: Perangkat; kunci: string };

interface FormPerangkatProps {
  awal: IsianPerangkat;
  label: string;
  menyimpan: boolean;
  galatServer?: ProblemError;
  onSimpan: (isi: HasilPerangkat) => void;
  onBatal: () => void;
}

function FormPerangkat({ awal, label, menyimpan, galatServer, onSimpan, onBatal }: FormPerangkatProps) {
  const [isian, setIsian] = useState<IsianPerangkat>(awal);
  const [galatField, setGalatField] = useState<Record<string, string>>({});
  const galat = { ...galatServer?.pesanField, ...galatField };

  function kirim(event: FormEvent) {
    event.preventDefault();
    const hasil = skemaPerangkat.safeParse(isian);
    if (!hasil.success) {
      setGalatField(galatZod(hasil.error));
      return;
    }
    setGalatField({});
    onSimpan(hasil.data);
  }

  return (
    <form onSubmit={kirim} noValidate className="space-y-4">
      {galatServer && !galatServer.errors.length ? <Alert jenis="galat">{pesanError(galatServer)}</Alert> : null}
      <Isian
        label="Nama"
        value={isian.nama}
        onChange={(e) => setIsian({ ...isian, nama: e.target.value })}
        galat={galat.nama}
      />
      <Pilihan
        label="Jenis"
        value={isian.jenis}
        onChange={(e) => setIsian({ ...isian, jenis: e.target.value as JenisPerangkat })}
        galat={galat.jenis}
      >
        {DAFTAR_JENIS.map((jenis) => (
          <option key={jenis} value={jenis}>
            {LABEL_JENIS_PERANGKAT[jenis]}
          </option>
        ))}
      </Pilihan>
      <Isian
        label="Nomor bed"
        value={isian.nomor_bed}
        onChange={(e) => setIsian({ ...isian, nomor_bed: e.target.value })}
        galat={galat.nomor_bed}
        placeholder="Misalnya ICU-3. Kosongkan bila belum dipasang."
      />
      <div className="flex justify-end gap-2 pt-2">
        <Button variant="outline" onClick={onBatal}>
          Batal
        </Button>
        <Button type="submit" disabled={menyimpan}>
          {menyimpan ? "Menyimpan..." : label}
        </Button>
      </div>
    </form>
  );
}

function KunciSekali({ perangkat, kunci, onTutup }: { perangkat: Perangkat; kunci: string; onTutup: () => void }) {
  const [tersalin, setTersalin] = useState(false);
  async function salin() {
    await navigator.clipboard.writeText(kunci);
    setTersalin(true);
  }
  return (
    <div className="space-y-4">
      <p className="text-sm text-teks">
        Masukkan kunci ini ke <strong>{perangkat.nama}</strong>. Perangkat mengirimnya di header X-Kunci-Perangkat.
      </p>
      <div className="flex items-center gap-2 rounded-md border border-garis bg-latar px-3 py-2">
        <code className="flex-1 break-all font-mono text-sm text-teks">{kunci}</code>
        <Button variant="outline" size="sm" onClick={salin}>
          <Copy size={16} aria-hidden /> {tersalin ? "Tersalin" : "Salin"}
        </Button>
      </div>
      <p className="text-sm text-teks-2">Untuk simulator, jalankan di folder backend:</p>
      <code className="block break-all rounded-md bg-latar px-3 py-2 font-mono text-[13px] text-teks">
        python -m simulator --kunci {kunci} --skenario memburuk
      </code>
      <Alert jenis="peringatan">Kunci ini hanya ditampilkan sekali dan tidak bisa dilihat lagi.</Alert>
      <div className="flex justify-end">
        <Button onClick={onTutup}>Sudah saya catat</Button>
      </div>
    </div>
  );
}

function StatusKoneksi({ perangkat }: { perangkat: Perangkat }) {
  const status = perangkat.status_koneksi;
  const warna =
    status === "terhubung" ? "bg-rendah" : status === "terputus" ? "bg-tinggi" : "border-[1.5px] border-belum";
  return (
    <div>
      <span className="inline-flex items-center gap-2 text-teks">
        <span aria-hidden className={`size-2 rounded-full ${warna}`} />
        {LABEL_KONEKSI[status]}
      </span>
      {perangkat.terakhir_terlihat ? (
        <p className="text-xs text-teks-3">Terakhir {waktuWib(perangkat.terakhir_terlihat)}</p>
      ) : null}
    </div>
  );
}

function perubahan(perangkat: Perangkat, isi: HasilPerangkat): PerangkatPatch {
  const patch: PerangkatPatch = {};
  const bed = isi.nomor_bed ? isi.nomor_bed.toUpperCase() : null;
  if (isi.nama !== perangkat.nama) patch.nama = isi.nama;
  if (isi.jenis !== perangkat.jenis) patch.jenis = isi.jenis;
  if (bed !== perangkat.nomor_bed) patch.nomor_bed = bed;
  return patch;
}

export function HalamanPerangkat() {
  const daftar = usePerangkat();
  const tambah = useTambahPerangkat();
  const ubah = useUbahPerangkat();
  const tampilkan = useNotifikasi((s) => s.tampilkan);
  const [aksi, setAksi] = useState<Aksi | null>(null);

  function tutup() {
    setAksi(null);
    tambah.reset();
    ubah.reset();
  }

  function simpanBaru(isi: HasilPerangkat) {
    tambah.mutate(
      { nama: isi.nama, jenis: isi.jenis, nomor_bed: isi.nomor_bed || null },
      {
        onSuccess: (hasil) => {
          tampilkan(`Perangkat ${hasil.perangkat.nama} didaftarkan.`);
          setAksi({ jenis: "kunci", perangkat: hasil.perangkat, kunci: hasil.kunci ?? "" });
        },
      },
    );
  }

  function simpanUbah(perangkat: Perangkat, isi: HasilPerangkat) {
    const patch = perubahan(perangkat, isi);
    if (!Object.keys(patch).length) {
      tutup();
      return;
    }
    ubah.mutate(
      { id: perangkat.id_perangkat, isi: patch },
      {
        onSuccess: () => {
          tampilkan(`Data ${perangkat.nama} diperbarui.`);
          tutup();
        },
      },
    );
  }

  function ubahStatus(perangkat: Perangkat) {
    ubah.mutate(
      { id: perangkat.id_perangkat, isi: { is_active: !perangkat.is_active } },
      {
        onSuccess: () => {
          tampilkan(
            perangkat.is_active
              ? `Perangkat ${perangkat.nama} dinonaktifkan.`
              : `Perangkat ${perangkat.nama} diaktifkan kembali.`,
          );
          tutup();
        },
      },
    );
  }

  function kunciUlang(perangkat: Perangkat) {
    ubah.mutate(
      { id: perangkat.id_perangkat, isi: { buat_ulang_kunci: true } },
      { onSuccess: (hasil) => setAksi({ jenis: "kunci", perangkat: hasil.perangkat, kunci: hasil.kunci ?? "" }) },
    );
  }

  const galatUbah = ubah.error instanceof ProblemError ? ubah.error : undefined;
  const items = daftar.data?.items ?? [];

  return (
    <div>
      <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-[26px] font-bold text-teks">Perangkat</h1>
          <p className="mt-1 text-[15px] text-teks-2">
            Alat atau simulator di samping bed yang mengirim tanda vital langsung. Satu bed untuk satu perangkat aktif.
          </p>
        </div>
        <Button onClick={() => setAksi({ jenis: "tambah" })}>
          <Plus size={18} aria-hidden /> Tambah perangkat
        </Button>
      </div>

      <Card className="overflow-x-auto p-0">
        {daftar.isPending ? <Memuat /> : null}
        {daftar.isError ? (
          <div className="p-5">
            <Alert jenis="galat">{pesanError(daftar.error)}</Alert>
          </div>
        ) : null}
        {daftar.data ? (
          items.length ? (
            <table className="w-full min-w-[760px] text-left text-[15px]">
              <thead className="border-b border-garis bg-[#f7f8fa] text-sm text-teks-2">
                <tr>
                  <th scope="col" className="px-4 py-3 font-bold">
                    Nama
                  </th>
                  <th scope="col" className="px-4 py-3 font-bold">
                    Jenis
                  </th>
                  <th scope="col" className="px-4 py-3 font-bold">
                    Bed
                  </th>
                  <th scope="col" className="px-4 py-3 font-bold">
                    Koneksi
                  </th>
                  <th scope="col" className="px-4 py-3 font-bold">
                    Status
                  </th>
                  <th scope="col" className="px-4 py-3 text-right font-bold">
                    Aksi
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-garis-2">
                {items.map((perangkat) => (
                  <tr key={perangkat.id_perangkat}>
                    <td className="px-4 py-3">
                      <p className="font-bold text-teks">{perangkat.nama}</p>
                      <p className="font-mono text-xs text-teks-3">stp_{perangkat.kunci_awalan}_...</p>
                    </td>
                    <td className="px-4 py-3 text-teks">{LABEL_JENIS_PERANGKAT[perangkat.jenis]}</td>
                    <td className="px-4 py-3 text-teks">{perangkat.nomor_bed ?? "Belum dipasang"}</td>
                    <td className="px-4 py-3">
                      <StatusKoneksi perangkat={perangkat} />
                    </td>
                    <td className={`px-4 py-3 ${perangkat.is_active ? "text-teks" : "text-teks-3"}`}>
                      {perangkat.is_active ? "Aktif" : "Nonaktif"}
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex justify-end gap-0.5">
                        <Button variant="ghost" size="sm" onClick={() => setAksi({ jenis: "ubah", perangkat })}>
                          Ubah
                        </Button>
                        <Button variant="ghost" size="sm" onClick={() => setAksi({ jenis: "kunci-ulang", perangkat })}>
                          Buat ulang kunci
                        </Button>
                        <Button variant="ghost" size="sm" onClick={() => setAksi({ jenis: "status", perangkat })}>
                          {perangkat.is_active ? "Nonaktifkan" : "Aktifkan"}
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <div className="flex flex-col items-center gap-3 p-8 text-center">
              <Ilustrasi nama="perangkat_terhubung" lebar={180} />
              <p className="max-w-md text-sm text-teks-2">
                Belum ada perangkat. Tambahkan perangkat, atau jalankan flask seed-perangkat untuk 8 simulator demo.
              </p>
            </div>
          )
        ) : null}
      </Card>

      <Dialog terbuka={aksi?.jenis === "tambah"} judul="Tambah perangkat" onTutup={tutup}>
        <FormPerangkat
          awal={{ nama: "", jenis: "simulator", nomor_bed: "" }}
          label="Tambah perangkat"
          menyimpan={tambah.isPending}
          galatServer={tambah.error instanceof ProblemError ? tambah.error : undefined}
          onSimpan={simpanBaru}
          onBatal={tutup}
        />
      </Dialog>

      <Dialog terbuka={aksi?.jenis === "ubah"} judul="Ubah perangkat" onTutup={tutup}>
        {aksi?.jenis === "ubah" ? (
          <FormPerangkat
            awal={{
              nama: aksi.perangkat.nama,
              jenis: aksi.perangkat.jenis,
              nomor_bed: aksi.perangkat.nomor_bed ?? "",
            }}
            label="Simpan perubahan"
            menyimpan={ubah.isPending}
            galatServer={galatUbah}
            onSimpan={(isi) => simpanUbah(aksi.perangkat, isi)}
            onBatal={tutup}
          />
        ) : null}
      </Dialog>

      <Dialog
        terbuka={aksi?.jenis === "status"}
        judul={aksi?.jenis === "status" && aksi.perangkat.is_active ? "Nonaktifkan perangkat" : "Aktifkan perangkat"}
        onTutup={tutup}
      >
        {aksi?.jenis === "status" ? (
          <div className="space-y-4">
            <p className="text-sm text-teks">
              {aksi.perangkat.is_active
                ? `Kiriman dari ${aksi.perangkat.nama} langsung ditolak setelah dinonaktifkan. Data yang sudah masuk tetap tersimpan.`
                : `${aksi.perangkat.nama} bisa mengirim data lagi dengan kunci yang terakhir dibuat.`}
            </p>
            {galatUbah ? <Alert jenis="galat">{pesanError(galatUbah)}</Alert> : null}
            <div className="flex justify-end gap-2">
              <Button variant="outline" onClick={tutup}>
                Batal
              </Button>
              <Button
                variant={aksi.perangkat.is_active ? "destructive" : "default"}
                disabled={ubah.isPending}
                onClick={() => ubahStatus(aksi.perangkat)}
              >
                {aksi.perangkat.is_active ? `Nonaktifkan ${aksi.perangkat.nama}` : `Aktifkan ${aksi.perangkat.nama}`}
              </Button>
            </div>
          </div>
        ) : null}
      </Dialog>

      <Dialog terbuka={aksi?.jenis === "kunci-ulang"} judul="Buat ulang kunci" onTutup={tutup}>
        {aksi?.jenis === "kunci-ulang" ? (
          <div className="space-y-4">
            <p className="text-sm text-teks">
              Kunci lama {aksi.perangkat.nama} langsung tidak berlaku. Perangkat harus diisi kunci baru agar bisa
              mengirim data lagi.
            </p>
            {galatUbah ? <Alert jenis="galat">{pesanError(galatUbah)}</Alert> : null}
            <div className="flex justify-end gap-2">
              <Button variant="outline" onClick={tutup}>
                Batal
              </Button>
              <Button disabled={ubah.isPending} onClick={() => kunciUlang(aksi.perangkat)}>
                Buat ulang kunci {aksi.perangkat.nama}
              </Button>
            </div>
          </div>
        ) : null}
      </Dialog>

      <Dialog terbuka={aksi?.jenis === "kunci"} judul="Kunci perangkat" onTutup={tutup}>
        {aksi?.jenis === "kunci" ? <KunciSekali perangkat={aksi.perangkat} kunci={aksi.kunci} onTutup={tutup} /> : null}
      </Dialog>
    </div>
  );
}
