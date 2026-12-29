"""Observasi pasien ICU dan penilaian prioritasnya (FR-03, FR-05, Desain 2.3 dan 2.5).

Penilaian awal dan setiap kenaikan level menunggu persetujuan dokter. Observasi yang levelnya sama atau
turun langsung berstatus tercatat, karena tidak mengubah urutan penanganan ke arah yang lebih mendesak.
"""

import uuid
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import select

from app.ai.klasifikasi import URUTAN_LEVEL, DataObservasi, buat_klasifikator
from app.ai.level_minimal import BATAS_UMUR_LAKTAT
from app.ai.penjelasan import format_angka
from app.ai.registry import ModelRegistry
from app.extensions import db
from app.models import Kunjungan, LogAudit, PemindaianAlat, Pengguna, Triase
from app.models.enums import AksiAudit, JenisTriase, RiskLevel, StatusKunjungan, StatusValidasi, SumberTandaVital
from app.services.konfigurasi_service import CacheKonfigurasi
from app.services.perangkat_service import perangkat_aktif_per_bed
from app.utils.errors import KonflikError, TidakDitemukanError, ValidasiGagalError
from app.utils.schemas import Peringatan, TandaVital, TriaseInput
from app.utils.waktu import WIB, hari_ini, sekarang, usia_pasien

KOLOM_TANDA_VITAL = ("td_sistolik", "td_diastolik", "nadi", "laju_napas", "suhu", "saturasi")
KOLOM_LAB = ("laktat", "kreatinin", "trombosit", "leukosit", "bilirubin")
# Data latih model (PhysioNet 2019) berasal dari pasien ICU dewasa.
USIA_MINIMAL_DATA_LATIH = 18


@dataclass(frozen=True)
class BatasVital:
    field: str
    label: str
    satuan: str
    salah_ketik_bawah: float
    salah_ketik_atas: float
    klinis_bawah: float | None
    klinis_atas: float | None


# Dua lapis (keputusan K4): batas "tidak lazim" dari prototipe (lib/vital-warnings.ts) untuk menangkap
# salah ketik, lalu ambang klinis. Batas bawah klinis dipakai dengan "<", batas atas dengan ">=".
BATAS_VITAL = (
    BatasVital("td_sistolik", "Tekanan darah sistolik", " mmHg", 40, 260, 90, 180),
    BatasVital("td_diastolik", "Tekanan darah diastolik", " mmHg", 20, 180, None, 120),
    BatasVital("nadi", "Nadi", " x/menit", 20, 250, 50, 130),
    BatasVital("laju_napas", "Laju napas", " x/menit", 5, 60, 10, 30),
    BatasVital("suhu", "Suhu tubuh", " °C", 30, 43, 35, 39),
    BatasVital("saturasi", "Saturasi oksigen", "%", 0, 100, 90, None),
)


def _nilai_json(nilai: int | Decimal) -> int | float:
    return float(nilai) if isinstance(nilai, Decimal) else nilai


class PeringatanVital:
    """Menandai nilai tanda vital yang mungkin tetapi tidak wajar, tanpa menolak request (Desain 2.3)."""

    @staticmethod
    def periksa(tv: TandaVital) -> list[Peringatan]:
        hasil: list[Peringatan] = []
        for batas in BATAS_VITAL:
            nilai = getattr(tv, batas.field)
            teks = f"{batas.label} {format_angka(nilai)}{batas.satuan}"
            path = f"tanda_vital.{batas.field}"
            if nilai < batas.salah_ketik_bawah or nilai > batas.salah_ketik_atas:
                hasil.append(Peringatan(field=path, pesan=f"{teks} tidak lazim. Pastikan tidak salah ketik."))
            elif batas.klinis_bawah is not None and nilai < batas.klinis_bawah:
                pesan = f"{teks} di bawah batas wajar (< {format_angka(batas.klinis_bawah)}{batas.satuan})."
                hasil.append(Peringatan(field=path, pesan=pesan))
            elif batas.klinis_atas is not None and nilai >= batas.klinis_atas:
                pesan = f"{teks} melewati batas wajar (≥ {format_angka(batas.klinis_atas)}{batas.satuan})."
                hasil.append(Peringatan(field=path, pesan=pesan))
        if tv.td_diastolik >= tv.td_sistolik:
            hasil.append(
                Peringatan(
                    field="tanda_vital.td_diastolik",
                    pesan=(
                        f"Tekanan darah diastolik ({tv.td_diastolik} mmHg) tidak lebih rendah dari sistolik "
                        f"({tv.td_sistolik} mmHg). Pastikan nilainya tidak tertukar."
                    ),
                )
            )
        return hasil

    @staticmethod
    def periksa_usia(usia: int | None) -> list[Peringatan]:
        if usia is not None and usia < USIA_MINIMAL_DATA_LATIH:
            return [
                Peringatan(
                    field=None,
                    pesan=(
                        f"Pasien berusia {usia} tahun. Model dilatih dengan data pasien ICU dewasa, "
                        "jadi periksa ulang penilaian ini secara klinis."
                    ),
                )
            ]
        return []


def tanda_vital_triase(triase: Triase) -> TandaVital:
    return TandaVital.model_construct(**{kolom: getattr(triase, kolom) for kolom in KOLOM_TANDA_VITAL})


def peringatan_triase(triase: Triase) -> list[Peringatan]:
    """Peringatan tidak disimpan di basis data, jadi dihitung ulang dari tanda vital yang tersimpan."""
    pasien = triase.kunjungan.pasien
    usia = usia_pasien(pasien.tanggal_lahir, pasien.perkiraan_usia, triase.waktu_triase.astimezone(WIB).date())
    return PeringatanVital.periksa(tanda_vital_triase(triase)) + PeringatanVital.periksa_usia(usia)


class TriaseService:
    def __init__(self, registry: ModelRegistry, cache: CacheKonfigurasi) -> None:
        self.registry = registry
        self.cache = cache

    def buat(self, id_kunjungan: uuid.UUID, data: TriaseInput, perawat: Pengguna) -> Triase:
        try:
            triase = self._buat(id_kunjungan, data, perawat)
            db.session.commit()
        except Exception:
            db.session.rollback()
            raise
        db.session.refresh(triase)
        return triase

    def _buat(self, id_kunjungan: uuid.UUID, data: TriaseInput, perawat: Pengguna) -> Triase:
        # Baris kunjungan dikunci supaya dua observasi yang dikirim bersamaan tidak sama-sama tercatat "awal".
        kunjungan = db.session.scalar(select(Kunjungan).where(Kunjungan.id_kunjungan == id_kunjungan).with_for_update())
        if kunjungan is None:
            raise TidakDitemukanError("Pasien ICU tidak ditemukan.")
        if kunjungan.status == StatusKunjungan.SELESAI:
            raise KonflikError("Pasien ini sudah keluar dari ICU, jadi observasi tidak bisa ditambahkan.")

        sebelumnya = self.observasi_terakhir(id_kunjungan)
        acuan = self.observasi_final_terakhir(id_kunjungan)
        pemindaian = self._ambil_pemindaian(data.id_pemindaian, perawat)
        self._periksa_perangkat(kunjungan, data.kolom_perangkat)

        pasien = kunjungan.pasien
        tv = data.tanda_vital
        observasi = DataObservasi(
            usia=usia_pasien(pasien.tanggal_lahir, pasien.perkiraan_usia, hari_ini()),
            jenis_kelamin=pasien.jenis_kelamin,
            tingkat_kesadaran=data.tingkat_kesadaran,
            oksigen_tambahan=data.oksigen_tambahan,
            ventilator=data.ventilator,
            vasopresor=data.vasopresor,
            laktat_sebelumnya=self.laktat_terakhir(id_kunjungan),
            **{kolom: getattr(tv, kolom) for kolom in KOLOM_TANDA_VITAL},
            **{kolom: getattr(data.lab, kolom) for kolom in KOLOM_LAB},
        )
        konfigurasi = self.cache.ambil()
        hasil = buat_klasifikator(self.registry.model_perburukan, konfigurasi.ambang_news2).klasifikasi(observasi)

        triase = Triase(
            id_kunjungan=id_kunjungan,
            jenis=JenisTriase.AWAL if sebelumnya is None else JenisTriase.ULANG,
            dibuat_oleh=perawat.id_pengguna,
            tingkat_kesadaran=data.tingkat_kesadaran,
            oksigen_tambahan=data.oksigen_tambahan,
            ventilator=data.ventilator,
            vasopresor=data.vasopresor,
            catatan=data.catatan,
            **{kolom: getattr(tv, kolom) for kolom in KOLOM_TANDA_VITAL},
            **{kolom: getattr(data.lab, kolom) for kolom in KOLOM_LAB},
            sumber_tanda_vital=self._sumber_tanda_vital(pemindaian, data.kolom_perangkat),
            skor_news2=hasil.news2.skor,
            peluang_perburukan=hasil.peluang,
            risk_level=hasil.risk_level,
            sumber_rekomendasi=hasil.sumber,
            penjelasan_ai=hasil.penjelasan_json(),
            status_validasi=self.status_awal(hasil.risk_level, acuan),
            # Diisi dari jam aplikasi, bukan now() basis data yang sama untuk seluruh transaksi, supaya urutan
            # observasi tetap jelas walau beberapa observasi dibuat dalam satu transaksi.
            waktu_triase=sekarang(),
        )
        db.session.add(triase)
        db.session.flush()
        self._konfirmasi_pemindaian(pemindaian, triase, tv)
        return triase

    @staticmethod
    def status_awal(level: RiskLevel, acuan: Triase | None) -> StatusValidasi:
        """Menunggu dokter bila belum ada level yang final atau level baru lebih tinggi dari level final terakhir.

        Acuannya level final (disetujui, dikoreksi, atau tercatat), bukan sekadar observasi sebelumnya, supaya
        kenaikan yang belum sempat disetujui tidak hilang ketika perawat mencatat observasi berikutnya.
        """
        if acuan is None or URUTAN_LEVEL.index(level) > URUTAN_LEVEL.index(acuan.risk_level):
            return StatusValidasi.MENUNGGU
        return StatusValidasi.TERCATAT

    @staticmethod
    def observasi_final_terakhir(id_kunjungan: uuid.UUID) -> Triase | None:
        return db.session.scalar(
            select(Triase)
            .where(Triase.id_kunjungan == id_kunjungan, Triase.status_validasi.in_(Triase.STATUS_FINAL))
            .order_by(Triase.waktu_triase.desc(), Triase.id_triase.desc())
            .limit(1)
        )

    @staticmethod
    def laktat_terakhir(id_kunjungan: uuid.UUID) -> Decimal | None:
        """Hasil laktat terbaru di masa rawat ini yang umurnya belum melewati BATAS_UMUR_LAKTAT."""
        return db.session.scalar(
            select(Triase.laktat)
            .where(
                Triase.id_kunjungan == id_kunjungan,
                Triase.laktat.is_not(None),
                Triase.waktu_triase >= sekarang() - BATAS_UMUR_LAKTAT,
            )
            .order_by(Triase.waktu_triase.desc(), Triase.id_triase.desc())
            .limit(1)
        )

    @staticmethod
    def observasi_terakhir(id_kunjungan: uuid.UUID, sebelum: Triase | None = None) -> Triase | None:
        """Observasi terbaru di satu masa rawat, atau yang tepat sebelum `sebelum` bila diisi."""
        kueri = select(Triase).where(Triase.id_kunjungan == id_kunjungan)
        if sebelum is not None:
            kueri = kueri.where(
                (Triase.waktu_triase < sebelum.waktu_triase)
                | ((Triase.waktu_triase == sebelum.waktu_triase) & (Triase.id_triase < sebelum.id_triase))
            )
        return db.session.scalar(kueri.order_by(Triase.waktu_triase.desc(), Triase.id_triase.desc()).limit(1))

    @staticmethod
    def _ambil_pemindaian(daftar_id: list[uuid.UUID], perawat: Pengguna) -> list[PemindaianAlat]:
        """Pemindaian harus milik perawat yang sama dan belum dipakai triase lain (keputusan K17)."""
        if not daftar_id:
            return []
        # Satu kueri dengan urutan tetap, supaya dua triase bersamaan selalu mengunci baris dalam urutan yang sama.
        terkunci = db.session.scalars(
            select(PemindaianAlat)
            .where(PemindaianAlat.id_pemindaian.in_(daftar_id))
            .order_by(PemindaianAlat.id_pemindaian)
            .with_for_update()
        ).all()
        per_id = {p.id_pemindaian: p for p in terkunci}
        hasil = []
        galat = []
        for i, id_pemindaian in enumerate(daftar_id):
            pemindaian = per_id.get(id_pemindaian)
            if pemindaian is None or pemindaian.dipindai_oleh != perawat.id_pengguna:
                galat.append({"field": f"id_pemindaian.{i}", "pesan": "Hasil pemindaian tidak ditemukan."})
            elif pemindaian.id_triase is not None:
                pesan = "Hasil pemindaian ini sudah dipakai triase lain."
                galat.append({"field": f"id_pemindaian.{i}", "pesan": pesan})
            else:
                hasil.append(pemindaian)
        if galat:
            raise ValidasiGagalError(galat)
        return hasil

    @staticmethod
    def _kolom_terbaca(pemindaian: PemindaianAlat) -> set[str]:
        return {kolom for kolom in pemindaian.nilai_terbaca if kolom in KOLOM_TANDA_VITAL}

    def _sumber_tanda_vital(
        self, pemindaian: list[PemindaianAlat], kolom_perangkat: list[str] | None = None
    ) -> SumberTandaVital:
        """Manual bila tidak ada kolom dari alat; pemindaian atau perangkat bila keenam kolom berasal dari satu
        sumber itu saja; selain itu campuran."""
        terbaca = set().union(*(self._kolom_terbaca(p) for p in pemindaian)) if pemindaian else set()
        dari_perangkat = set(kolom_perangkat or ())
        semua = set(KOLOM_TANDA_VITAL)
        if not pemindaian and not dari_perangkat:
            return SumberTandaVital.MANUAL
        if not dari_perangkat and terbaca >= semua:
            return SumberTandaVital.PEMINDAIAN
        if not pemindaian and dari_perangkat >= semua:
            return SumberTandaVital.PERANGKAT
        return SumberTandaVital.CAMPURAN

    @staticmethod
    def _periksa_perangkat(kunjungan: Kunjungan, kolom_perangkat: list[str]) -> None:
        """Kolom dari perangkat hanya boleh dikirim bila bed pasien terpasang perangkat aktif."""
        if not kolom_perangkat:
            return
        if kunjungan.nomor_bed is None or not perangkat_aktif_per_bed([kunjungan.nomor_bed]):
            pesan = "Bed pasien ini tidak terpasang perangkat aktif, jadi tanda vital harus diisi manual."
            raise ValidasiGagalError([{"field": "kolom_perangkat", "pesan": pesan}])

    def _konfirmasi_pemindaian(self, pemindaian: list[PemindaianAlat], triase: Triase, tv: TandaVital) -> None:
        # Nilai yang akhirnya dikirim perawat disimpan sebagai bahan evaluasi akurasi pembaca layar (FR-09).
        for p in pemindaian:
            p.nilai_dikonfirmasi = {kolom: _nilai_json(getattr(tv, kolom)) for kolom in sorted(self._kolom_terbaca(p))}
            p.id_triase = triase.id_triase

    @staticmethod
    def ambil(id_triase: uuid.UUID) -> Triase:
        triase = db.session.get(Triase, id_triase)
        if triase is None:
            raise TidakDitemukanError("Observasi tidak ditemukan.")
        return triase

    @staticmethod
    def catatan_validasi_terakhir(id_triase: uuid.UUID) -> str | None:
        return db.session.scalar(
            select(LogAudit.catatan)
            .where(LogAudit.id_triase == id_triase, LogAudit.aksi.in_((AksiAudit.KOREKSI, AksiAudit.AJUKAN_REVIEW)))
            .order_by(LogAudit.waktu.desc(), LogAudit.id_log.desc())
            .limit(1)
        )
