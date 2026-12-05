"""Papan prioritas ICU dan penanda observasi terlambat (FR-07, Desain 2.7 dan Gambar 2.19-2.21).

Daftar berisi semua pasien yang belum keluar ICU, diurutkan menurut siapa yang harus ditangani lebih dulu.
Penanda dihitung saat request dibaca, jadi tidak ada penjadwal maupun pekerjaan latar. Penanda "Ringkasan Eir
siap" (mockup SKPL Gambar 7.1, keputusan M4) juga dihitung di sini, begitu pula status perangkat di samping bed
dan penilaian sementara dari datanya (Tahap 8), serta angka tanda vital terakhir untuk kartu papan (Tahap 9).
"""

from dataclasses import dataclass, replace
from datetime import datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import aliased

from app.extensions import db
from app.models import Kunjungan, Pasien, Perangkat, SesiEir, Triase
from app.models.enums import RiskLevel, StatusKunjungan, StatusSesiEir, StatusValidasi
from app.services.konfigurasi_service import NilaiKonfigurasi
from app.services.penilaian_perangkat_service import (
    EntriPenilaian,
    PenilaianSementara,
    PenilaiPerangkat,
    RingkasanPerangkat,
)
from app.services.perangkat_service import KOLOM_PENGUKURAN
from app.utils.waktu import WIB, usia_pasien

URUTAN_LEVEL = {RiskLevel.RENDAH: 0, RiskLevel.SEDANG: 1, RiskLevel.TINGGI: 2, RiskLevel.KRITIS: 3}
STATUS_BELUM_DIVALIDASI = (StatusValidasi.MENUNGGU, StatusValidasi.MENUNGGU_REVIEW_DOKTER)
# Pasien yang masih di ICU: dirawat (menunggu) atau sedang menjalani tindakan/operasi (ditangani).
STATUS_DI_ICU = (StatusKunjungan.MENUNGGU, StatusKunjungan.DITANGANI)


@dataclass(frozen=True)
class TandaVitalTerakhir:
    """Angka tanda vital terbaru untuk kartu papan, dari perangkat atau dari observasi perawat."""

    sumber: str
    waktu: datetime
    nilai: dict[str, int | Decimal | None]


@dataclass(frozen=True)
class ItemDaftarTunggu:
    kunjungan: Kunjungan
    pasien: Pasien
    triase_terakhir: Triase | None
    usia: int | None
    lama_menunggu: int
    batas_tunggu: int | None
    status_tanda: str
    ringkasan_eir_siap: bool = False
    perangkat: Perangkat | None = None
    status_koneksi: str | None = None
    penilaian_perangkat: PenilaianSementara | None = None
    ringkasan_perangkat: RingkasanPerangkat | None = None

    @property
    def tanda_vital_terakhir(self) -> TandaVitalTerakhir | None:
        """Median perangkat 5 menit terakhir bila ada, kalau tidak angka observasi perawat yang terakhir.

        Data perangkat tidak dicampur dengan observasi: kolom yang tidak diukur perangkat tetap null, supaya
        semua angka di kartu berasal dari satu sumber dan satu waktu.
        """
        ringkasan = self.ringkasan_perangkat
        if ringkasan is not None:
            return TandaVitalTerakhir("perangkat", ringkasan.waktu_akhir, dict(ringkasan.nilai))
        triase = self.triase_terakhir
        if triase is None:
            return None
        return TandaVitalTerakhir(
            "observasi", triase.waktu_triase, {kolom: getattr(triase, kolom) for kolom in KOLOM_PENGUKURAN}
        )

    @property
    def perangkat_naik(self) -> bool:
        """Data perangkat menunjukkan level lebih tinggi dari observasi terakhir."""
        return self.penilaian_perangkat is not None and self.penilaian_perangkat.lebih_tinggi

    @property
    def menunggu_validasi(self) -> bool:
        return self.triase_terakhir is not None and self.triase_terakhir.status_validasi in STATUS_BELUM_DIVALIDASI

    @property
    def review_diajukan(self) -> bool:
        return (
            self.triase_terakhir is not None
            and self.triase_terakhir.status_validasi == StatusValidasi.MENUNGGU_REVIEW_DOKTER
        )


def sesi_eir_terakhir_per_kunjungan():
    """Satu sesi Eir terbaru untuk setiap kunjungan, dengan urutan yang sama seperti GET /ringkasan-eir."""
    return (
        select(SesiEir)
        .distinct(SesiEir.id_kunjungan)
        .order_by(SesiEir.id_kunjungan, SesiEir.waktu_persetujuan.desc(), SesiEir.id_sesi.desc())
        .subquery()
    )


def ringkasan_eir_siap(sesi: SesiEir | None, triase: Triase | None) -> bool:
    """Sesi terakhir selesai dengan ringkasan dan belum ada triase sesudahnya. Setelah perawat melakukan triase
    ulang, ringkasan itu dianggap sudah dipakai sehingga penandanya hilang."""
    if sesi is None or sesi.status != StatusSesiEir.SELESAI or not sesi.ringkasan or sesi.waktu_selesai is None:
        return False
    return triase is None or sesi.waktu_selesai > triase.waktu_triase


def triase_terakhir_per_kunjungan():
    """Satu triase terbaru untuk setiap kunjungan (DISTINCT ON, memakai idx_triase_kunjungan)."""
    return (
        select(Triase)
        .distinct(Triase.id_kunjungan)
        .order_by(Triase.id_kunjungan, Triase.waktu_triase.desc(), Triase.id_triase.desc())
        .subquery()
    )


class DaftarTungguService:
    def __init__(self, konfigurasi: NilaiKonfigurasi, penilai: PenilaiPerangkat | None = None) -> None:
        self.konfigurasi = konfigurasi
        self.penilai = penilai

    def susun(self, sekarang: datetime) -> list[ItemDaftarTunggu]:
        terakhir = aliased(Triase, triase_terakhir_per_kunjungan())
        sesi_terakhir = aliased(SesiEir, sesi_eir_terakhir_per_kunjungan())
        baris = db.session.execute(
            select(Kunjungan, Pasien, terakhir, sesi_terakhir)
            .join(Pasien, Pasien.id_pasien == Kunjungan.id_pasien)
            .outerjoin(terakhir, terakhir.id_kunjungan == Kunjungan.id_kunjungan)
            .outerjoin(sesi_terakhir, sesi_terakhir.id_kunjungan == Kunjungan.id_kunjungan)
            .where(Kunjungan.status.in_(STATUS_DI_ICU))
        ).all()
        hari = sekarang.astimezone(WIB).date()
        items = [
            self._item(kunjungan, pasien, triase, sekarang, hari, ringkasan_eir_siap(sesi, triase))
            for kunjungan, pasien, triase, sesi in baris
        ]
        return sorted(self._data_perangkat(items, sekarang, hari), key=self._kunci_urut)

    def _data_perangkat(self, items: list[ItemDaftarTunggu], sekarang: datetime, hari) -> list[ItemDaftarTunggu]:
        if not items:
            return items
        penilai = self.penilai or PenilaiPerangkat.dari_app(self.konfigurasi)
        perangkat = penilai.perangkat_per_bed([i.kunjungan.nomor_bed for i in items if i.kunjungan.nomor_bed])
        ringkasan = penilai.ringkas([i.kunjungan.id_kunjungan for i in items], sekarang)
        penilaian = penilai.nilai(
            [EntriPenilaian(i.kunjungan, i.pasien, i.triase_terakhir) for i in items], ringkasan, hari
        )
        hasil = []
        for item in items:
            alat = perangkat.get(item.kunjungan.nomor_bed) if item.kunjungan.nomor_bed else None
            hasil.append(
                replace(
                    item,
                    perangkat=alat,
                    status_koneksi=None if alat is None else penilai.status_koneksi(alat, sekarang),
                    penilaian_perangkat=penilaian.get(item.kunjungan.id_kunjungan),
                    ringkasan_perangkat=ringkasan.get(item.kunjungan.id_kunjungan),
                )
            )
        return hasil

    def _item(
        self,
        kunjungan: Kunjungan,
        pasien: Pasien,
        triase: Triase | None,
        sekarang: datetime,
        hari,
        eir_siap: bool = False,
    ):
        acuan = kunjungan.waktu_datang if triase is None else triase.waktu_triase
        lama = max(0, int((sekarang - acuan).total_seconds() // 60))
        batas = None if triase is None else self.konfigurasi.batas_tunggu(triase.risk_level)
        if triase is None:
            tanda = "belum_dinilai"
        elif self.observasi_terlambat(lama, batas):
            tanda = "observasi_terlambat"
        else:
            tanda = "normal"
        return ItemDaftarTunggu(
            kunjungan=kunjungan,
            pasien=pasien,
            triase_terakhir=triase,
            usia=usia_pasien(pasien.tanggal_lahir, pasien.perkiraan_usia, hari),
            lama_menunggu=lama,
            batas_tunggu=batas,
            status_tanda=tanda,
            ringkasan_eir_siap=eir_siap,
        )

    @staticmethod
    def observasi_terlambat(lama: int, interval: int | None) -> bool:
        """Observasi terakhir sudah lebih lama dari interval observasi untuk level pasien ini."""
        return interval is not None and lama > interval

    @staticmethod
    def _kunci_urut(item: ItemDaftarTunggu) -> tuple:
        """Urutan prioritas penanganan di ICU.

        1. Pasien yang sedang menjalani tindakan atau operasi ditaruh paling bawah karena sudah ditangani.
        2. Level: Kritis, lalu pasien yang belum dinilai (harus segera dinilai), lalu Tinggi, Sedang, Rendah.
           Bila data perangkat menunjukkan level yang lebih tinggi, level itu yang dipakai untuk mengurutkan.
        3. Di level yang sama: yang menunggu persetujuan dokter, yang memburuk menurut perangkat, lalu yang
           observasinya terlambat.
        4. Lalu peluang perburukan dan skor NEWS2 yang lebih tinggi, lalu yang paling lama sejak observasi.
        """
        triase = item.triase_terakhir
        if triase is None:
            peringkat_level = 1
        else:
            level = item.penilaian_perangkat.risk_level if item.perangkat_naik else triase.risk_level
            peringkat_level = {RiskLevel.KRITIS: 0, RiskLevel.TINGGI: 2, RiskLevel.SEDANG: 3, RiskLevel.RENDAH: 4}[
                level
            ]
        peluang = float(triase.peluang_perburukan) if triase is not None and triase.peluang_perburukan else 0.0
        skor = triase.skor_news2 if triase is not None else 0
        return (
            item.kunjungan.status == StatusKunjungan.DITANGANI,
            peringkat_level,
            not item.menunggu_validasi,
            not item.perangkat_naik,
            item.status_tanda != "observasi_terlambat",
            -peluang,
            -skor,
            -item.lama_menunggu,
            item.kunjungan.waktu_datang,
            str(item.kunjungan.id_kunjungan),
        )
