"""Ringkasan data perangkat dan penilaian sementara untuk papan prioritas ICU (Tahap 8).

Data perangkat tidak menjadi observasi resmi. Median 5 menit terakhir dipakai untuk menghitung NEWS2 dan peluang
memburuk sementara. Kesadaran, oksigen tambahan, hasil lab, dan tanda vital yang tidak diukur perangkat diambil
dari observasi perawat yang terakhir. Bila levelnya lebih tinggi dari observasi terakhir, pasien naik di papan dan
perawat diminta mengobservasi ulang; persetujuan dokter tetap mengikuti observasi resmi.
"""

import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from flask import current_app
from sqlalchemy import func, select

from app.ai.klasifikasi import URUTAN_LEVEL, DataObservasi, RuleBasedClassifier, level_tertinggi, peluang_banyak
from app.ai.registry import ModelPerburukan, model_registry
from app.extensions import db
from app.models import Kunjungan, Pasien, PengukuranPerangkat, Perangkat, Triase
from app.models.enums import RiskLevel, StatusPengukuran
from app.services.konfigurasi_service import NilaiKonfigurasi
from app.services.perangkat_service import KOLOM_PENGUKURAN, perangkat_aktif_per_bed, status_koneksi
from app.utils.waktu import usia_pasien

KOLOM_DESIMAL = ("suhu", "saturasi")
KOLOM_LAB = ("laktat", "kreatinin", "trombosit", "leukosit", "bilirubin")


def _bulatkan(kolom: str, nilai: float | None) -> int | Decimal | None:
    """Median dari PostgreSQL berupa float; dikembalikan ke bentuk kolom aslinya."""
    if nilai is None:
        return None
    angka = Decimal(str(nilai))
    if kolom in KOLOM_DESIMAL:
        return angka.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    return int(angka.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _median_per_kolom() -> list:
    return [
        func.percentile_cont(0.5).within_group(getattr(PengukuranPerangkat, kolom)).label(kolom)
        for kolom in KOLOM_PENGUKURAN
    ]


@dataclass(frozen=True)
class RingkasanPerangkat:
    nilai: dict[str, int | Decimal | None]
    waktu_awal: datetime
    waktu_akhir: datetime
    jumlah: int


@dataclass(frozen=True)
class TitikTren:
    waktu: datetime
    nilai: dict[str, int | Decimal | None]


@dataclass(frozen=True)
class PenilaianSementara:
    skor_news2: int
    risk_level: RiskLevel
    peluang: float | None
    lebih_tinggi: bool
    waktu_data: datetime
    kolom_dari_observasi: tuple[str, ...]


@dataclass(frozen=True)
class EntriPenilaian:
    kunjungan: Kunjungan
    pasien: Pasien
    triase_terakhir: Triase | None


class PenilaiPerangkat:
    def __init__(
        self,
        konfigurasi: NilaiKonfigurasi,
        model: ModelPerburukan | None,
        jendela_menit: int,
        jendela_tren_menit: int,
        batas_terputus_detik: int,
    ) -> None:
        self.konfigurasi = konfigurasi
        self.model = model
        self.jendela_menit = jendela_menit
        self.jendela_tren_menit = jendela_tren_menit
        self.batas_terputus_detik = batas_terputus_detik

    @classmethod
    def dari_app(cls, konfigurasi: NilaiKonfigurasi) -> "PenilaiPerangkat":
        config = current_app.config
        return cls(
            konfigurasi,
            model_registry().model_perburukan,
            int(config["JENDELA_RINGKASAN_MENIT"]),
            int(config["JENDELA_TREN_MENIT"]),
            int(config["BATAS_PERANGKAT_TERPUTUS_DETIK"]),
        )

    # ------------------------------------------------------------ data perangkat

    def status_koneksi(self, perangkat: Perangkat, sekarang: datetime) -> str:
        return status_koneksi(perangkat.terakhir_terlihat, sekarang, self.batas_terputus_detik)

    @staticmethod
    def perangkat_per_bed(nomor_bed: list[str]) -> dict[str, Perangkat]:
        return perangkat_aktif_per_bed(nomor_bed)

    def ringkas(self, id_kunjungan: list[uuid.UUID], sekarang: datetime) -> dict[uuid.UUID, RingkasanPerangkat]:
        """Median setiap tanda vital dalam jendela ringkasan, per kunjungan."""
        if not id_kunjungan:
            return {}
        baris = db.session.execute(
            select(
                PengukuranPerangkat.id_kunjungan,
                *_median_per_kolom(),
                func.min(PengukuranPerangkat.waktu_ukur).label("awal"),
                func.max(PengukuranPerangkat.waktu_ukur).label("akhir"),
                func.count().label("jumlah"),
            )
            .where(
                PengukuranPerangkat.id_kunjungan.in_(id_kunjungan),
                PengukuranPerangkat.status == StatusPengukuran.DITERIMA,
                PengukuranPerangkat.waktu_ukur >= sekarang - timedelta(minutes=self.jendela_menit),
            )
            .group_by(PengukuranPerangkat.id_kunjungan)
        ).all()
        return {
            b.id_kunjungan: RingkasanPerangkat(
                nilai={kolom: _bulatkan(kolom, getattr(b, kolom)) for kolom in KOLOM_PENGUKURAN},
                waktu_awal=b.awal,
                waktu_akhir=b.akhir,
                jumlah=b.jumlah,
            )
            for b in baris
        }

    def tren(self, id_kunjungan: uuid.UUID, sekarang: datetime) -> list[TitikTren]:
        """Median per menit selama jendela tren, dari menit yang terlama."""
        menit = func.date_trunc("minute", PengukuranPerangkat.waktu_ukur).label("menit")
        baris = db.session.execute(
            select(menit, *_median_per_kolom())
            .where(
                PengukuranPerangkat.id_kunjungan == id_kunjungan,
                PengukuranPerangkat.status == StatusPengukuran.DITERIMA,
                PengukuranPerangkat.waktu_ukur >= sekarang - timedelta(minutes=self.jendela_tren_menit),
            )
            .group_by(menit)
            .order_by(menit)
        ).all()
        return [
            TitikTren(waktu=b.menit, nilai={kolom: _bulatkan(kolom, getattr(b, kolom)) for kolom in KOLOM_PENGUKURAN})
            for b in baris
        ]

    # ------------------------------------------------------------ penilaian sementara

    def nilai(
        self, entri: list[EntriPenilaian], ringkasan: dict[uuid.UUID, RingkasanPerangkat], hari: date
    ) -> dict[uuid.UUID, PenilaianSementara]:
        """NEWS2 dan peluang memburuk dari data perangkat untuk pasien yang punya ringkasan dan observasi.

        Pasien yang belum pernah diobservasi perawat tidak dinilai, karena kesadaran dan oksigen tambahan belum
        diketahui. Semua pasien dinilai model dalam satu panggilan.

        Level minimal untuk vasopresor dan ventilator sengaja tidak dipakai di sini. Perangkat tidak mengukur
        keduanya, jadi level itu akan memicu "memburuk menurut perangkat" padahal tanda vitalnya tidak berubah.
        """
        siap = [
            (e, ringkasan[e.kunjungan.id_kunjungan])
            for e in entri
            if e.triase_terakhir is not None and e.kunjungan.id_kunjungan in ringkasan
        ]
        if not siap:
            return {}
        data = []
        dari_observasi = []
        for e, r in siap:
            observasi, kolom_lama = self._data_observasi(e, r, hari)
            data.append(observasi)
            dari_observasi.append(kolom_lama)
        news2 = RuleBasedClassifier(self.konfigurasi.ambang_news2)
        peluang = peluang_banyak(self.model, data)
        hasil = {}
        for (e, r), observasi, kolom_lama, p in zip(siap, data, dari_observasi, peluang, strict=True):
            skor = news2.klasifikasi(observasi)
            level = skor.level
            if p is not None and self.model is not None:
                level = level_tertinggi(level, self.model.level(p))
            lebih_tinggi = URUTAN_LEVEL.index(level) > URUTAN_LEVEL.index(e.triase_terakhir.risk_level)
            hasil[e.kunjungan.id_kunjungan] = PenilaianSementara(
                skor_news2=skor.skor,
                risk_level=level,
                peluang=None if p is None else round(p, 4),
                lebih_tinggi=lebih_tinggi,
                waktu_data=r.waktu_akhir,
                kolom_dari_observasi=kolom_lama,
            )
        return hasil

    @staticmethod
    def _data_observasi(e: EntriPenilaian, r: RingkasanPerangkat, hari: date) -> tuple[DataObservasi, tuple[str, ...]]:
        triase = e.triase_terakhir
        vital = {}
        kolom_lama = []
        for kolom in KOLOM_PENGUKURAN:
            nilai = r.nilai[kolom]
            if nilai is None:
                nilai = getattr(triase, kolom)
                kolom_lama.append(kolom)
            vital[kolom] = nilai
        observasi = DataObservasi(
            usia=usia_pasien(e.pasien.tanggal_lahir, e.pasien.perkiraan_usia, hari),
            jenis_kelamin=e.pasien.jenis_kelamin,
            tingkat_kesadaran=triase.tingkat_kesadaran,
            oksigen_tambahan=triase.oksigen_tambahan,
            **vital,
            **{kolom: getattr(triase, kolom) for kolom in KOLOM_LAB},
        )
        return observasi, tuple(kolom_lama)
