"""Skenario tanda vital untuk simulator perangkat.

Setiap skenario berupa titik-titik kunci (menit sejak mulai, nilai tanda vital). Nilai di antara dua titik dihitung
secara linear, lalu diberi sedikit derau acak supaya terlihat seperti alat sungguhan. Setelah titik terakhir,
nilainya bertahan. Semua angka fiktif untuk demo, bukan data pasien.
"""

import csv
import random
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path

KOLOM = ("td_sistolik", "td_diastolik", "nadi", "laju_napas", "suhu", "saturasi")

NORMAL = {"td_sistolik": 122, "td_diastolik": 78, "nadi": 80, "laju_napas": 16, "suhu": 36.8, "saturasi": 98}

# Simpangan baku derau per tanda vital.
DERAU = {"td_sistolik": 3, "td_diastolik": 2, "nadi": 2, "laju_napas": 1, "suhu": 0.05, "saturasi": 0.6}

TITIK_SKENARIO: dict[str, list[tuple[float, dict[str, float]]]] = {
    "stabil": [(0, NORMAL)],
    # Perlahan menuju sepsis dalam dua jam: nadi dan suhu naik, napas cepat, tekanan darah dan saturasi turun.
    "memburuk": [
        (0, NORMAL),
        (60, {"td_sistolik": 105, "td_diastolik": 65, "nadi": 106, "laju_napas": 22, "suhu": 38.3, "saturasi": 95}),
        (120, {"td_sistolik": 86, "td_diastolik": 50, "nadi": 132, "laju_napas": 28, "suhu": 39.3, "saturasi": 91}),
    ],
    # Syok: tekanan darah turun cepat dalam 30 menit dan nadi melonjak.
    "syok": [
        (0, {**NORMAL, "td_sistolik": 112, "td_diastolik": 70, "nadi": 96}),
        (15, {**NORMAL, "td_sistolik": 92, "td_diastolik": 56, "nadi": 120, "laju_napas": 22}),
        (30, {**NORMAL, "td_sistolik": 74, "td_diastolik": 44, "nadi": 142, "laju_napas": 27, "saturasi": 93}),
    ],
    # Gagal napas: saturasi turun, napas makin cepat.
    "hipoksia": [
        (0, NORMAL),
        (20, {**NORMAL, "nadi": 100, "laju_napas": 23, "saturasi": 92}),
        (40, {**NORMAL, "nadi": 116, "laju_napas": 31, "saturasi": 86}),
    ],
    # Kebalikan memburuk: dari kondisi berat kembali normal dalam dua jam.
    "pulih": [
        (0, {"td_sistolik": 86, "td_diastolik": 50, "nadi": 132, "laju_napas": 28, "suhu": 39.3, "saturasi": 91}),
        (60, {"td_sistolik": 105, "td_diastolik": 65, "nadi": 106, "laju_napas": 22, "suhu": 38.3, "saturasi": 95}),
        (120, NORMAL),
    ],
    # Stabil, tetapi sesekali sensor lepas atau pasien bergerak sehingga muncul nilai mustahil.
    "artefak": [(0, NORMAL)],
}
SKENARIO = tuple(TITIK_SKENARIO)
PELUANG_ARTEFAK = 0.25
ARTEFAK = (
    {"saturasi": 0},
    {"nadi": 0},
    {"nadi": 245, "saturasi": 62},
    {"td_sistolik": 30, "td_diastolik": 90},
    {"laju_napas": 0},
)


def _interpolasi(titik: list[tuple[float, dict[str, float]]], menit: float) -> dict[str, float]:
    if menit <= titik[0][0]:
        return dict(titik[0][1])
    for (m0, v0), (m1, v1) in pairwise(titik):
        if m0 <= menit <= m1:
            t = (menit - m0) / (m1 - m0)
            return {k: v0[k] + (v1[k] - v0[k]) * t for k in KOLOM}
    return dict(titik[-1][1])


def _rapikan(nilai: dict[str, float]) -> dict[str, float | int]:
    hasil: dict[str, float | int] = {}
    for kolom in KOLOM:
        if kolom not in nilai:
            continue
        angka = nilai[kolom]
        if kolom == "suhu":
            hasil[kolom] = round(angka, 1)
        elif kolom == "saturasi":
            hasil[kolom] = round(min(angka, 100.0), 1)
        else:
            hasil[kolom] = max(0, round(angka))
    return hasil


@dataclass
class Skenario:
    nama: str
    acak: random.Random

    def __post_init__(self) -> None:
        if self.nama not in TITIK_SKENARIO:
            raise ValueError(f"Skenario {self.nama} tidak dikenal. Pilihan: {', '.join(SKENARIO)}.")

    def nilai(self, menit: float) -> dict[str, float | int]:
        dasar = _interpolasi(TITIK_SKENARIO[self.nama], menit)
        hasil = {k: v + self.acak.gauss(0, DERAU[k]) for k, v in dasar.items()}
        if self.nama == "artefak" and self.acak.random() < PELUANG_ARTEFAK:
            hasil.update(self.acak.choice(ARTEFAK))
        return _rapikan(hasil)


# ---------------------------------------------------------------- putar ulang data PhysioNet

KOLOM_PHYSIONET = {
    "nadi": "HR",
    "saturasi": "O2Sat",
    "suhu": "Temp",
    "td_sistolik": "SBP",
    "td_diastolik": "DBP",
    "laju_napas": "Resp",
}


class DataPhysionetTidakSesuaiError(ValueError):
    """Berkas .psv tidak berisi kolom tanda vital PhysioNet 2019."""


@dataclass
class PutarPhysionet:
    """Memutar ulang satu pasien PhysioNet 2019 (satu baris per jam). Nilai kosong diisi nilai terakhir."""

    baris: list[dict[str, float]]
    nama: str = "physionet"

    @classmethod
    def dari_berkas(cls, path: Path) -> "PutarPhysionet":
        with Path(path).open(encoding="utf-8", newline="") as berkas:
            pembaca = csv.DictReader(berkas, delimiter="|")
            kurang = [k for k in KOLOM_PHYSIONET.values() if k not in (pembaca.fieldnames or [])]
            if kurang:
                raise DataPhysionetTidakSesuaiError(f"Kolom {kurang} tidak ada di {path}.")
            terakhir: dict[str, float] = {}
            baris = []
            for mentah in pembaca:
                for kolom, nama in KOLOM_PHYSIONET.items():
                    isi = (mentah.get(nama) or "").strip()
                    if isi and isi.lower() != "nan":
                        terakhir[kolom] = float(isi)
                if terakhir:
                    baris.append(dict(terakhir))
        if not baris:
            raise DataPhysionetTidakSesuaiError(f"Tidak ada tanda vital di {path}.")
        return cls(baris)

    def nilai(self, menit: float) -> dict[str, float | int]:
        jam = min(int(menit // 60), len(self.baris) - 1)
        return _rapikan(self.baris[jam])
