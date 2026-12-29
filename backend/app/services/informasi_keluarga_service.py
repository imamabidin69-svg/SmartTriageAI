"""Informasi dari keluarga lewat Eir yang harus tetap terlihat selama pasien dirawat (FR-08).

Peringatan Eir di GET /peringatan hilang setelah ada observasi baru, karena dianggap sudah dibaca. Alergi obat tidak
boleh ikut hilang, jadi informasinya juga dikirim bersama papan prioritas dan detail penilaian. Datanya dibaca dari
semua sesi Eir pasien, bukan hanya sesi terakhir.
"""

import uuid
from collections.abc import Iterable
from dataclasses import dataclass

from sqlalchemy import select

from app.extensions import db
from app.models import Kunjungan, SesiEir

# Label dari DetektorInformasiPenting yang tetap berlaku walaupun pasien masuk ICU lagi di lain waktu.
LABEL_ALERGI = ("Alergi obat", "Alergi makanan atau bahan lain")
# Isi ringkasan yang berarti topiknya tidak terjawab (lihat ATURAN_RINGKASAN di prompt Eir).
TIDAK_TERJAWAB = ("", "tidak disebutkan", "tidak tahu")


@dataclass(frozen=True)
class InformasiKeluarga:
    penting: tuple[str, ...]
    """Label yang ditandai Eir, misalnya "Alergi obat"."""
    alergi: tuple[str, ...]
    """Keterangan alergi dari ringkasan Eir, sesuai kata keluarga. Sesi terbaru lebih dulu."""
    ringkasan_tersedia: bool
    """Ada sesi Eir di masa rawat ini, jadi percakapannya bisa dibuka."""


def informasi_keluarga_pasien(kunjungan: Iterable[Kunjungan]) -> dict[uuid.UUID, InformasiKeluarga]:
    """Informasi keluarga per id_kunjungan. Pasien tanpa informasi apa pun tidak ada di hasilnya.

    Dari masa rawat sebelumnya hanya alergi yang ikut; kehamilan, obat, atau keinginan pasien bisa sudah berubah.
    """
    daftar = list(kunjungan)
    if not daftar:
        return {}
    baris = db.session.execute(
        select(
            SesiEir.id_kunjungan,
            Kunjungan.id_pasien,
            SesiEir.tanda_bahaya,
            SesiEir.ringkasan["alergi"].astext.label("alergi"),
        )
        .join(Kunjungan, Kunjungan.id_kunjungan == SesiEir.id_kunjungan)
        .where(Kunjungan.id_pasien.in_({k.id_pasien for k in daftar}))
        .order_by(SesiEir.waktu_persetujuan.desc(), SesiEir.id_sesi.desc())
    ).all()

    hasil = {}
    for k in daftar:
        penting: dict[str, None] = {}
        alergi: dict[str, None] = {}
        ada_sesi = False
        for b in baris:
            if b.id_pasien != k.id_pasien:
                continue
            masa_rawat_ini = b.id_kunjungan == k.id_kunjungan
            ada_sesi = ada_sesi or masa_rawat_ini
            for label in filter(None, (b.tanda_bahaya or "").split("; ")):
                if masa_rawat_ini or label in LABEL_ALERGI:
                    penting[label] = None
            keterangan = (b.alergi or "").strip()
            if keterangan.rstrip(".").lower() not in TIDAK_TERJAWAB:
                alergi[keterangan] = None
        if ada_sesi or penting or alergi:
            hasil[k.id_kunjungan] = InformasiKeluarga(tuple(penting), tuple(alergi), ada_sesi)
    return hasil
