"""Tanda vital langsung dari perangkat di samping bed (Tahap 8).

- perangkat: alat atau simulator yang dipasangkan ke nomor bed, dengan kunci API yang hanya disimpan hash-nya.
- pengukuran_perangkat: pengukuran mentah per perangkat untuk ringkasan 5 menit dan tren 60 menit.
- sumber_tanda_vital: nilai baru "perangkat".
- aksi_audit: tambah, ubah, aktifkan, nonaktifkan, dan buat ulang kunci perangkat.

Revision ID: 0003
Revises: 0002
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

JENIS_PERANGKAT = ("simulator", "esp32", "lainnya")
STATUS_PENGUKURAN = ("diterima", "ditolak")
AKSI_PERANGKAT = (
    "tambah_perangkat",
    "ubah_perangkat",
    "nonaktifkan_perangkat",
    "aktifkan_perangkat",
    "buat_ulang_kunci_perangkat",
)
SUMBER_TANDA_VITAL_LAMA = ("manual", "pemindaian", "campuran")
AKSI_AUDIT_LAMA = (
    "setujui",
    "koreksi",
    "ajukan_review",
    "ubah_konfigurasi",
    "tambah_staf",
    "ubah_staf",
    "nonaktifkan_staf",
    "aktifkan_staf",
    "atur_ulang_password",
    "registrasi_kunjungan",
)
CHECK_PENGUKURAN = {
    "ck_pengukuran_td_sistolik": "td_sistolik BETWEEN 0 AND 320",
    "ck_pengukuran_td_diastolik": "td_diastolik BETWEEN 0 AND 200",
    "ck_pengukuran_nadi": "nadi BETWEEN 0 AND 300",
    "ck_pengukuran_laju_napas": "laju_napas BETWEEN 0 AND 80",
    "ck_pengukuran_suhu": "suhu BETWEEN 20 AND 45",
    "ck_pengukuran_saturasi": "saturasi BETWEEN 0 AND 100",
    "ck_pengukuran_ada_nilai": (
        "status = 'ditolak' OR num_nonnulls(td_sistolik, td_diastolik, nadi, laju_napas, suhu, saturasi) > 0"
    ),
}


def upgrade():
    # ADD VALUE boleh di dalam transaksi (PostgreSQL 12+) selama nilainya tidak dipakai di transaksi yang sama.
    op.execute("ALTER TYPE sumber_tanda_vital ADD VALUE IF NOT EXISTS 'perangkat'")
    for aksi in AKSI_PERANGKAT:
        op.execute(f"ALTER TYPE aksi_audit ADD VALUE IF NOT EXISTS '{aksi}'")

    jenis = postgresql.ENUM(*JENIS_PERANGKAT, name="jenis_perangkat", create_type=False)
    status = postgresql.ENUM(*STATUS_PENGUKURAN, name="status_pengukuran", create_type=False)
    jenis.create(op.get_bind(), checkfirst=True)
    status.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "perangkat",
        sa.Column("id_perangkat", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("nama", sa.String(length=60), nullable=False),
        sa.Column("jenis", jenis, nullable=False),
        sa.Column("nomor_bed", sa.String(length=10), nullable=True),
        sa.Column("kunci_awalan", sa.String(length=12), nullable=False),
        sa.Column("kunci_hash", sa.String(length=64), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("dibuat_oleh", sa.Uuid(), nullable=False),
        sa.Column("dibuat_pada", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("terakhir_terlihat", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("char_length(btrim(nama)) BETWEEN 1 AND 60", name="ck_perangkat_nama"),
        sa.ForeignKeyConstraint(["dibuat_oleh"], ["pengguna.id_pengguna"], name="fk_perangkat_dibuat_oleh_pengguna"),
        sa.PrimaryKeyConstraint("id_perangkat", name="pk_perangkat"),
        sa.UniqueConstraint("kunci_awalan", name="uq_perangkat_kunci_awalan"),
    )
    op.create_index(
        "uq_perangkat_bed_aktif",
        "perangkat",
        ["nomor_bed"],
        unique=True,
        postgresql_where=sa.text("is_active AND nomor_bed IS NOT NULL"),
    )

    op.create_table(
        "pengukuran_perangkat",
        sa.Column("id_pengukuran", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("id_perangkat", sa.Uuid(), nullable=False),
        sa.Column("id_kunjungan", sa.Uuid(), nullable=False),
        sa.Column("waktu_ukur", sa.DateTime(timezone=True), nullable=False),
        sa.Column("waktu_terima", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("td_sistolik", sa.SmallInteger(), nullable=True),
        sa.Column("td_diastolik", sa.SmallInteger(), nullable=True),
        sa.Column("nadi", sa.SmallInteger(), nullable=True),
        sa.Column("laju_napas", sa.SmallInteger(), nullable=True),
        sa.Column("suhu", sa.Numeric(precision=3, scale=1), nullable=True),
        sa.Column("saturasi", sa.Numeric(precision=4, scale=1), nullable=True),
        sa.Column("status", status, nullable=False),
        sa.Column("alasan", sa.String(length=300), nullable=True),
        *[sa.CheckConstraint(syarat, name=nama) for nama, syarat in CHECK_PENGUKURAN.items()],
        sa.ForeignKeyConstraint(
            ["id_perangkat"], ["perangkat.id_perangkat"], name="fk_pengukuran_perangkat_id_perangkat_perangkat"
        ),
        sa.ForeignKeyConstraint(
            ["id_kunjungan"], ["kunjungan.id_kunjungan"], name="fk_pengukuran_perangkat_id_kunjungan_kunjungan"
        ),
        sa.PrimaryKeyConstraint("id_pengukuran", name="pk_pengukuran_perangkat"),
    )
    op.create_index(
        "idx_pengukuran_kunjungan_waktu", "pengukuran_perangkat", ["id_kunjungan", sa.text("waktu_ukur DESC")]
    )
    op.create_index("idx_pengukuran_waktu", "pengukuran_perangkat", ["waktu_ukur"])


def _buat_ulang_enum(nama: str, nilai_lama: tuple[str, ...], tabel: str, kolom: str) -> None:
    """PostgreSQL tidak bisa menghapus satu nilai ENUM, jadi tipenya dibuat ulang tanpa nilai baru."""
    op.execute(f"ALTER TYPE {nama} RENAME TO {nama}_lama")
    postgresql.ENUM(*nilai_lama, name=nama).create(op.get_bind())
    op.execute(f"ALTER TABLE {tabel} ALTER COLUMN {kolom} TYPE {nama} USING {kolom}::text::{nama}")
    op.execute(f"DROP TYPE {nama}_lama")


def downgrade():
    op.drop_index("idx_pengukuran_waktu", table_name="pengukuran_perangkat")
    op.drop_index("idx_pengukuran_kunjungan_waktu", table_name="pengukuran_perangkat")
    op.drop_table("pengukuran_perangkat")
    op.drop_index(
        "uq_perangkat_bed_aktif",
        table_name="perangkat",
        postgresql_where=sa.text("is_active AND nomor_bed IS NOT NULL"),
    )
    op.drop_table("perangkat")
    op.execute("DROP TYPE IF EXISTS status_pengukuran")
    op.execute("DROP TYPE IF EXISTS jenis_perangkat")

    # Observasi yang tanda vitalnya dari perangkat dicatat sebagai campuran, yang paling dekat artinya.
    op.execute("UPDATE triase SET sumber_tanda_vital = 'campuran' WHERE sumber_tanda_vital = 'perangkat'")
    _buat_ulang_enum("sumber_tanda_vital", SUMBER_TANDA_VITAL_LAMA, "triase", "sumber_tanda_vital")

    # Log audit perangkat tidak bisa dihapus (append-only), jadi aksinya diturunkan menjadi ubah_konfigurasi
    # dengan catatan yang tetap utuh. Migrasi berjalan sebagai role pemilik, bukan role aplikasi.
    daftar = ", ".join(f"'{a}'" for a in AKSI_PERANGKAT)
    op.execute(f"UPDATE log_audit SET aksi = 'ubah_konfigurasi' WHERE aksi IN ({daftar})")
    # CHECK ck_alasan membandingkan aksi dengan nilai ENUM, jadi dilepas dulu lalu dipasang lagi.
    op.drop_constraint("ck_alasan", "log_audit", type_="check")
    _buat_ulang_enum("aksi_audit", AKSI_AUDIT_LAMA, "log_audit", "aksi")
    op.create_check_constraint(
        "ck_alasan",
        "log_audit",
        "aksi NOT IN ('koreksi', 'ajukan_review') OR coalesce(char_length(btrim(catatan)), 0) >= 5",
    )
