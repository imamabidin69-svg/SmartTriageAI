"""Simulator perangkat di samping bed SmartTriage AI.

Berperilaku seperti alat sungguhan: setiap beberapa detik mengirim tanda vital ke POST /api/v1/perangkat/pengukuran
dengan kunci perangkatnya. Kunci didapat dari halaman Perangkat di web admin, atau dari flask seed-perangkat yang
menulis kunci 8 perangkat simulator ke simulator/perangkat-demo.json.

Contoh:
    python -m simulator --semua-bed --skenario-bed ICU-3=memburuk,ICU-5=syok --percepat 30
    python -m simulator --kunci stp_xxxxxxxx_... --skenario hipoksia --interval 5
"""

import argparse
import json
import random
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol

from simulator.pengirim import KirimGagalError, PengirimHttp
from simulator.skenario import KOLOM, SKENARIO, PutarPhysionet, Skenario

BERKAS_KUNCI_BAWAAN = Path(__file__).resolve().parent / "perangkat-demo.json"
LABEL = {
    "td_sistolik": "TD",
    "nadi": "Nadi",
    "laju_napas": "Napas",
    "suhu": "Suhu",
    "saturasi": "SpO2",
}


class Pengirim(Protocol):
    def kirim(self, pengukuran: list[dict[str, Any]]) -> dict[str, Any]: ...


class SumberNilai(Protocol):
    nama: str

    def nilai(self, menit: float) -> dict[str, float | int]: ...


@dataclass
class PerangkatSimulasi:
    label: str
    pengirim: Pengirim
    sumber: SumberNilai
    kolom: tuple[str, ...] = KOLOM
    terkirim: int = field(default=0)

    def pengukuran(self, menit: float, waktu: datetime) -> dict[str, Any]:
        nilai = {k: v for k, v in self.sumber.nilai(menit).items() if k in self.kolom}
        return {"waktu_ukur": waktu.isoformat(), **nilai}


def ringkas_nilai(pengukuran: dict[str, Any]) -> str:
    bagian = []
    if "td_sistolik" in pengukuran or "td_diastolik" in pengukuran:
        bagian.append(f"TD {pengukuran.get('td_sistolik', '-')}/{pengukuran.get('td_diastolik', '-')}")
    for kolom in ("nadi", "laju_napas", "suhu", "saturasi"):
        if kolom in pengukuran:
            bagian.append(f"{LABEL[kolom]} {pengukuran[kolom]}")
    return ", ".join(bagian)


def kirim_satu_putaran(
    daftar: list[PerangkatSimulasi], menit: float, waktu: datetime, cetak: Callable[[str], None]
) -> int:
    """Mengirim satu pengukuran untuk setiap perangkat. Mengembalikan jumlah kiriman yang berhasil."""
    berhasil = 0
    jam = waktu.astimezone().strftime("%H:%M:%S")
    for perangkat in daftar:
        data = perangkat.pengukuran(menit, waktu)
        awal = f"[{jam}] {perangkat.label} {perangkat.sumber.nama} menit {menit:.1f}: {ringkas_nilai(data)}"
        try:
            hasil = perangkat.pengirim.kirim([data])
        except KirimGagalError as galat:
            cetak(f"{awal} -> GAGAL: {galat}")
            continue
        berhasil += 1
        perangkat.terkirim += 1
        if hasil.get("diterima"):
            status = "diterima"
        elif hasil.get("ditolak"):
            status = "ditolak (nilai tidak masuk akal)"
        else:
            status = f"diabaikan ({hasil.get('pesan') or 'bed kosong'})"
        cetak(f"{awal} -> {status}")
    return berhasil


def jalankan(
    daftar: list[PerangkatSimulasi],
    interval: float,
    percepat: float,
    durasi_menit: float | None = None,
    sekali: bool = False,
    jam: Callable[[], float] = time.monotonic,
    tidur: Callable[[float], None] = time.sleep,
    sekarang: Callable[[], datetime] = lambda: datetime.now(UTC),
    cetak: Callable[[str], None] = print,
) -> int:
    """Mengirim terus sampai durasi skenario habis, --sekali, atau Ctrl+C. Mengembalikan jumlah putaran."""
    mulai = jam()
    putaran = 0
    try:
        while True:
            menit = (jam() - mulai) * percepat / 60
            if durasi_menit is not None and menit > durasi_menit:
                break
            kirim_satu_putaran(daftar, menit, sekarang(), cetak)
            putaran += 1
            if sekali:
                break
            tidur(interval)
    except KeyboardInterrupt:
        cetak("Simulator dihentikan.")
    return putaran


# ---------------------------------------------------------------- argumen baris perintah


def argumen(daftar: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="python -m simulator", description="Simulator perangkat tanda vital untuk SmartTriage AI."
    )
    parser.add_argument("--server", default="http://127.0.0.1:5000", help="Alamat backend Flask.")
    sumber_kunci = parser.add_mutually_exclusive_group()
    sumber_kunci.add_argument("--kunci", help="Kunci satu perangkat dari halaman Perangkat di web admin.")
    sumber_kunci.add_argument(
        "--berkas-kunci",
        type=Path,
        default=None,
        help="Berkas JSON dari flask seed-perangkat. Bawaan: simulator/perangkat-demo.json.",
    )
    pilih_bed = parser.add_mutually_exclusive_group()
    pilih_bed.add_argument("--bed", help="Pakai satu perangkat dari berkas kunci, misalnya ICU-3.")
    pilih_bed.add_argument("--semua-bed", action="store_true", help="Jalankan semua perangkat di berkas kunci.")
    parser.add_argument("--skenario", choices=SKENARIO, default="stabil", help="Skenario untuk semua perangkat.")
    parser.add_argument(
        "--skenario-bed",
        default="",
        help="Skenario per bed, misalnya ICU-3=memburuk,ICU-5=syok. Bed lain memakai --skenario.",
    )
    parser.add_argument("--physionet", type=Path, help="Putar ulang satu berkas pasien PhysioNet 2019 (.psv).")
    parser.add_argument("--interval", type=float, default=5.0, help="Jeda antarkiriman dalam detik (bawaan 5).")
    parser.add_argument(
        "--percepat",
        type=float,
        default=1.0,
        help="Kelipatan waktu skenario. 30 berarti satu jam skenario diputar dalam 2 menit.",
    )
    parser.add_argument("--durasi", type=float, default=None, help="Berhenti setelah sekian menit waktu skenario.")
    parser.add_argument(
        "--kolom",
        default=",".join(KOLOM),
        help="Tanda vital yang diukur alat, dipisah koma. Contoh oksimeter: nadi,saturasi.",
    )
    parser.add_argument("--seed", type=int, default=None, help="Seed derau acak supaya hasilnya bisa diulang.")
    parser.add_argument("--sekali", action="store_true", help="Kirim satu putaran lalu berhenti.")
    hasil = parser.parse_args(daftar)
    if hasil.interval <= 0 or hasil.percepat <= 0:
        parser.error("--interval dan --percepat harus lebih dari 0.")
    kolom = tuple(k.strip() for k in hasil.kolom.split(",") if k.strip())
    salah = [k for k in kolom if k not in KOLOM]
    if not kolom or salah:
        parser.error(f"--kolom hanya boleh berisi {', '.join(KOLOM)}.")
    hasil.kolom = kolom
    try:
        hasil.skenario_bed = _skenario_per_bed(hasil.skenario_bed)
    except ValueError as galat:
        parser.error(str(galat))
    return hasil


def _skenario_per_bed(teks: str) -> dict[str, str]:
    hasil = {}
    for bagian in filter(None, (b.strip() for b in teks.split(","))):
        bed, _, nama = bagian.partition("=")
        if not nama or nama.strip() not in SKENARIO:
            raise ValueError(
                f"--skenario-bed '{bagian}' tidak valid. Contoh: ICU-3=memburuk. Pilihan: {', '.join(SKENARIO)}."
            )
        hasil[bed.strip().upper()] = nama.strip()
    return hasil


def baca_berkas_kunci(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        raise FileNotFoundError(
            f"Berkas kunci {path} tidak ada. Jalankan flask seed-perangkat di folder backend, atau pakai --kunci."
        )
    return list(json.loads(path.read_text(encoding="utf-8"))["perangkat"])


def susun_perangkat(
    a: argparse.Namespace, buat_pengirim: Callable[[str, str], Pengirim] = PengirimHttp
) -> list[PerangkatSimulasi]:
    acak = random.Random(a.seed)  # noqa: S311 (derau simulasi, bukan keamanan)

    def sumber(bed: str | None) -> SumberNilai:
        if a.physionet is not None:
            return PutarPhysionet.dari_berkas(a.physionet)
        nama = a.skenario_bed.get(bed or "", a.skenario)
        return Skenario(nama, random.Random(acak.random()))  # noqa: S311

    if a.kunci:
        return [PerangkatSimulasi("perangkat", buat_pengirim(a.server, a.kunci), sumber(None), a.kolom)]
    daftar = baca_berkas_kunci(a.berkas_kunci or BERKAS_KUNCI_BAWAAN)
    if a.bed:
        daftar = [p for p in daftar if p["nomor_bed"] == a.bed.upper()]
        if not daftar:
            raise ValueError(f"Bed {a.bed} tidak ada di berkas kunci.")
    elif not a.semua_bed:
        raise ValueError("Pilih --bed ICU-x, --semua-bed, atau isi --kunci.")
    return [
        PerangkatSimulasi(p["nomor_bed"], buat_pengirim(a.server, p["kunci"]), sumber(p["nomor_bed"]), a.kolom)
        for p in daftar
    ]


def utama(daftar: list[str] | None = None, cetak: Callable[[str], None] = print, **opsi_jalankan: Any) -> int:
    a = argumen(daftar)
    try:
        perangkat = susun_perangkat(a, opsi_jalankan.pop("buat_pengirim", PengirimHttp))
    except (FileNotFoundError, ValueError, KeyError) as galat:
        cetak(f"Simulator tidak bisa dimulai: {galat}")
        return 2
    nama = ", ".join(f"{p.label} ({p.sumber.nama})" for p in perangkat)
    cetak(
        f"Simulator berjalan untuk {nama}. Kirim tiap {a.interval:g} detik, percepat {a.percepat:g}x. "
        "Tekan Ctrl+C untuk berhenti."
    )
    jalankan(perangkat, a.interval, a.percepat, a.durasi, a.sekali, cetak=cetak, **opsi_jalankan)
    return 0
