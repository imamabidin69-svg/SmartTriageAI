import { type FormEvent, useState } from "react";
import { unduhRekapCsv, useRekap } from "@/api/admin";
import { pesanError } from "@/api/klien";
import type { RiskLevel } from "@/api/tipe";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, JudulKartu } from "@/components/ui/card";
import { IkonMedis, type NamaIkonMedis } from "@/components/ui/ikon-medis";
import { Isian } from "@/components/ui/isian";
import { Memuat } from "@/components/ui/memuat";
import { RiskBadge } from "@/components/ui/risk-badge";
import { angka, persen, selisihHari, tanggal, tanggalWib } from "@/lib/format";
import { URUTAN_LEVEL } from "@/lib/label";
import { useNotifikasi } from "@/lib/notifikasi";

// Sama dengan batas RekapQuery di backend.
const RENTANG_MAKSIMUM_HARI = 366;

export function periksaRentang(dari: string, sampai: string): string | undefined {
  if (!dari || !sampai) return "Isi tanggal awal dan tanggal akhir.";
  if (dari > sampai) return "Tanggal awal tidak boleh melewati tanggal akhir.";
  if (selisihHari(dari, sampai) + 1 > RENTANG_MAKSIMUM_HARI) return "Rentang tanggal maksimal 366 hari.";
  return undefined;
}

interface PropsAngka {
  ikon: NamaIkonMedis;
  label: string;
  nilai: string;
  keterangan?: string;
}

/**
 * Satu angka ringkasan. Empat angka dijajarkan dalam satu kotak bersekat, bukan empat kartu terpisah. Tahap 9
 * menambah ikon medis di kiri supaya kotak mudah dibedakan sekilas.
 */
function Angka({ ikon, label, nilai, keterangan }: PropsAngka) {
  return (
    <div className="flex gap-3 px-5 py-4">
      <span className="flex size-11 shrink-0 items-center justify-center rounded-full bg-biru-muda text-biru">
        <IkonMedis nama={ikon} ukuran={26} />
      </span>
      <div>
        <p className="text-[15px] font-bold text-teks-2">{label}</p>
        <p className="mt-1.5 text-[32px] leading-tight font-bold text-teks">{nilai}</p>
        {keterangan ? <p className="mt-1 text-[13px] text-teks-3">{keterangan}</p> : null}
      </div>
    </div>
  );
}

const WARNA_BATANG: Record<RiskLevel, string> = {
  kritis: "bg-kritis",
  tinggi: "bg-tinggi",
  sedang: "bg-sedang",
  rendah: "bg-rendah",
};

export function HalamanRekap() {
  const [isian, setIsian] = useState({ dari: tanggalWib(-6), sampai: tanggalWib() });
  const [rentang, setRentang] = useState(isian);
  const [galat, setGalat] = useState<string>();
  const [mengunduh, setMengunduh] = useState(false);
  const rekap = useRekap(rentang.dari, rentang.sampai);
  const tampilkan = useNotifikasi((s) => s.tampilkan);

  function terapkan(event: FormEvent) {
    event.preventDefault();
    const pesan = periksaRentang(isian.dari, isian.sampai);
    setGalat(pesan);
    if (!pesan) setRentang(isian);
  }

  async function ekspor() {
    setMengunduh(true);
    try {
      await unduhRekapCsv(rentang.dari, rentang.sampai);
    } catch (e) {
      tampilkan(pesanError(e), "galat");
    } finally {
      setMengunduh(false);
    }
  }

  const data = rekap.data;
  // Batang per level diskalakan terhadap level dengan penilaian terbanyak.
  const terbanyak = data ? Math.max(0, ...URUTAN_LEVEL.map((level) => data.per_level[level] ?? 0)) : 0;

  return (
    <div>
      <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-[26px] font-bold text-teks">Rekap</h1>
          <p className="mt-1 text-[15px] text-teks-2">
            Ringkasan penilaian prioritas ICU, koreksi dokter, observasi ulang, dan akurasi pemindaian. Tanggal
            mengikuti WIB.
          </p>
        </div>
        <Button variant="outline" onClick={ekspor} disabled={mengunduh || !data}>
          {mengunduh ? "Mengunduh..." : "Ekspor CSV"}
        </Button>
      </div>

      <Card className="mb-6">
        <form onSubmit={terapkan} noValidate className="grid items-end gap-4 sm:grid-cols-[1fr_1fr_auto]">
          <Isian
            label="Dari tanggal"
            type="date"
            value={isian.dari}
            onChange={(e) => setIsian({ ...isian, dari: e.target.value })}
          />
          <Isian
            label="Sampai tanggal"
            type="date"
            value={isian.sampai}
            onChange={(e) => setIsian({ ...isian, sampai: e.target.value })}
          />
          <Button type="submit">Tampilkan rekap</Button>
        </form>
        {galat ? (
          <div className="mt-4">
            <Alert jenis="galat">{galat}</Alert>
          </div>
        ) : null}
      </Card>

      {rekap.isPending ? <Memuat /> : null}
      {rekap.isError ? <Alert jenis="galat">{pesanError(rekap.error)}</Alert> : null}
      {data ? (
        <div className="space-y-6">
          <p className="text-sm text-teks-2">
            Periode {tanggal(data.dari)} sampai {tanggal(data.sampai)}
          </p>
          <Card className="grid divide-y divide-garis-2 p-0 lg:grid-cols-4 lg:divide-x lg:divide-y-0">
            <Angka ikon="penilaian" label="Penilaian tercatat" nilai={angka(data.total_triase)} />
            <Angka
              ikon="dokter"
              label="Dikoreksi dokter"
              nilai={persen(data.persen_koreksi)}
              keterangan="Dari semua penilaian"
            />
            <Angka ikon="observasi" label="Observasi ulang" nilai={angka(data.triase_ulang)} />
            <Angka
              ikon="pemindaian"
              label="Akurasi pemindaian layar"
              nilai={persen(data.akurasi_pemindaian)}
              keterangan={data.akurasi_pemindaian === null ? "Belum ada pemindaian yang dikonfirmasi" : undefined}
            />
          </Card>
          <Card className="overflow-x-auto">
            <JudulKartu
              judul="Per level prioritas"
              keterangan="Rata-rata waktu dari masuk ICU sampai tindakan pertama, menurut level penilaian terakhir."
            />
            <table className="w-full min-w-[520px] text-left text-[15px]">
              <thead className="border-b border-garis text-sm text-teks-2">
                <tr>
                  <th scope="col" className="py-2 font-bold">
                    Level
                  </th>
                  <th scope="col" className="py-2 text-right font-bold">
                    Jumlah penilaian
                  </th>
                  <th scope="col" className="py-2 text-right font-bold">
                    Rata-rata sampai tindakan
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-garis-2">
                {URUTAN_LEVEL.map((level) => {
                  const tunggu = data.rata_tunggu_menit[level];
                  const jumlah = data.per_level[level] ?? 0;
                  return (
                    <tr key={level}>
                      <td className="py-3">
                        <RiskBadge level={level} />
                      </td>
                      <td className="py-3 text-teks">
                        {/* Batang hanya hiasan; jumlahnya tetap ditulis sebagai angka di sebelahnya. */}
                        <div className="flex items-center justify-end gap-3">
                          <span
                            aria-hidden
                            className="h-2.5 w-full max-w-[220px] overflow-hidden rounded-full bg-latar"
                          >
                            <span
                              className={`block h-full rounded-full ${WARNA_BATANG[level]}`}
                              data-batang={level}
                              style={{ width: `${terbanyak ? (jumlah / terbanyak) * 100 : 0}%` }}
                            />
                          </span>
                          <span className="w-12 shrink-0 text-right">{angka(jumlah)}</span>
                        </div>
                      </td>
                      <td className="py-3 text-right text-teks">
                        {tunggu === null || tunggu === undefined ? "-" : `${angka(tunggu, 1)} menit`}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </Card>
        </div>
      ) : null}
    </div>
  );
}
