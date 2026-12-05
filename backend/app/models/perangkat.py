import uuid
from datetime import datetime
from decimal import Decimal

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db
from app.models.enums import JENIS_PERANGKAT, STATUS_PENGUKURAN, JenisPerangkat, StatusPengukuran


class Perangkat(db.Model):
    """Alat atau simulator yang mengirim tanda vital langsung dari samping bed (Tahap 8).

    Perangkat dipasangkan ke nomor bed, bukan ke pasien, sehingga data otomatis masuk ke pasien yang sedang
    menempati bed itu. Kunci API hanya disimpan hash-nya; awalan kunci dipakai untuk mencari barisnya.
    """

    __tablename__ = "perangkat"
    __table_args__ = (
        # Satu bed hanya boleh dipasangi satu perangkat aktif, supaya data dua alat tidak tercampur.
        sa.Index(
            "uq_perangkat_bed_aktif",
            "nomor_bed",
            unique=True,
            postgresql_where=sa.text("is_active AND nomor_bed IS NOT NULL"),
        ),
        sa.CheckConstraint("char_length(btrim(nama)) BETWEEN 1 AND 60", name="ck_perangkat_nama"),
    )

    id_perangkat: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")
    )
    nama: Mapped[str] = mapped_column(sa.String(60))
    jenis: Mapped[JenisPerangkat] = mapped_column(JENIS_PERANGKAT)
    nomor_bed: Mapped[str | None] = mapped_column(sa.String(10))
    kunci_awalan: Mapped[str] = mapped_column(sa.String(12), unique=True)
    kunci_hash: Mapped[str] = mapped_column(sa.String(64))
    is_active: Mapped[bool] = mapped_column(sa.Boolean, server_default=sa.true())
    dibuat_oleh: Mapped[uuid.UUID] = mapped_column(sa.ForeignKey("pengguna.id_pengguna"))
    dibuat_pada: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), server_default=sa.func.now())
    terakhir_terlihat: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))

    pembuat = relationship("Pengguna")
    pengukuran = relationship("PengukuranPerangkat", back_populates="perangkat")


class PengukuranPerangkat(db.Model):
    """Satu pengukuran mentah dari perangkat. Disimpan sementara (bawaan 7 hari) untuk ringkasan dan tren.

    Nilai yang tidak masuk akal (misalnya saturasi 0 karena sensor lepas) tidak disimpan: kolomnya dikosongkan
    dan alasannya dicatat. Bila semua nilai dalam satu pengukuran ditolak, statusnya ditolak.
    """

    __tablename__ = "pengukuran_perangkat"
    __table_args__ = (
        sa.Index("idx_pengukuran_kunjungan_waktu", "id_kunjungan", sa.text("waktu_ukur DESC")),
        sa.Index("idx_pengukuran_waktu", "waktu_ukur"),
        sa.CheckConstraint("td_sistolik BETWEEN 0 AND 320", name="ck_pengukuran_td_sistolik"),
        sa.CheckConstraint("td_diastolik BETWEEN 0 AND 200", name="ck_pengukuran_td_diastolik"),
        sa.CheckConstraint("nadi BETWEEN 0 AND 300", name="ck_pengukuran_nadi"),
        sa.CheckConstraint("laju_napas BETWEEN 0 AND 80", name="ck_pengukuran_laju_napas"),
        sa.CheckConstraint("suhu BETWEEN 20 AND 45", name="ck_pengukuran_suhu"),
        sa.CheckConstraint("saturasi BETWEEN 0 AND 100", name="ck_pengukuran_saturasi"),
        sa.CheckConstraint(
            "status = 'ditolak' OR num_nonnulls(td_sistolik, td_diastolik, nadi, laju_napas, suhu, saturasi) > 0",
            name="ck_pengukuran_ada_nilai",
        ),
    )

    id_pengukuran: Mapped[int] = mapped_column(sa.BigInteger, sa.Identity(always=True), primary_key=True)
    id_perangkat: Mapped[uuid.UUID] = mapped_column(sa.ForeignKey("perangkat.id_perangkat"))
    id_kunjungan: Mapped[uuid.UUID] = mapped_column(sa.ForeignKey("kunjungan.id_kunjungan"))
    waktu_ukur: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True))
    waktu_terima: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), server_default=sa.func.now())
    td_sistolik: Mapped[int | None] = mapped_column(sa.SmallInteger)
    td_diastolik: Mapped[int | None] = mapped_column(sa.SmallInteger)
    nadi: Mapped[int | None] = mapped_column(sa.SmallInteger)
    laju_napas: Mapped[int | None] = mapped_column(sa.SmallInteger)
    suhu: Mapped[Decimal | None] = mapped_column(sa.Numeric(3, 1))
    saturasi: Mapped[Decimal | None] = mapped_column(sa.Numeric(4, 1))
    status: Mapped[StatusPengukuran] = mapped_column(STATUS_PENGUKURAN)
    alasan: Mapped[str | None] = mapped_column(sa.String(300))

    perangkat = relationship("Perangkat", back_populates="pengukuran")
    kunjungan = relationship("Kunjungan")
