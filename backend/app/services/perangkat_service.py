"""Perangkat di samping bed yang mengirim tanda vital langsung ke backend (Tahap 8).

Admin mendaftarkan perangkat dan memasangkannya ke nomor bed. Server membuat kunci API yang ditampilkan sekali;
yang disimpan hanya awalan dan hash SHA-256-nya. Perangkat mengirim pengukuran dengan header X-Kunci-Perangkat,
lalu pengukuran disaring dari nilai yang tidak masuk akal sebelum disimpan untuk pasien yang menempati bed itu.
"""

import hashlib
import hmac
import re
import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import Kunjungan, Pengguna, PengukuranPerangkat, Perangkat
from app.models.enums import AksiAudit, JenisPerangkat, StatusKunjungan, StatusPengukuran
from app.services.audit_logger import AuditLogger
from app.utils.errors import AplikasiError, KonflikError, TidakDitemukanError, Tipe
from app.utils.schemas import ItemPengukuran, PengukuranRequest, PerangkatPatch, PerangkatRequest

AWALAN_KUNCI = "stp"
POLA_KUNCI = re.compile(r"stp_([0-9a-f]{8})_[A-Za-z0-9_-]{32}")
KOLOM_PENGUKURAN = ("td_sistolik", "td_diastolik", "nadi", "laju_napas", "suhu", "saturasi")


@dataclass(frozen=True)
class RentangPerangkat:
    label: str
    bawah: float
    atas: float


# Nilai di luar rentang ini hampir pasti artefak (sensor lepas, pasien bergerak, kabel tercabut), bukan kondisi
# pasien, jadi tidak dipakai. Rentangnya sama dengan batas salah ketik di form observasi, kecuali saturasi di
# bawah 50% dan laju napas di bawah 4 yang hampir selalu berarti sensor tidak terpasang.
RENTANG_PERANGKAT = {
    "td_sistolik": RentangPerangkat("Sistolik", 40, 260),
    "td_diastolik": RentangPerangkat("Diastolik", 20, 180),
    "nadi": RentangPerangkat("Nadi", 20, 250),
    "laju_napas": RentangPerangkat("Laju napas", 4, 60),
    "suhu": RentangPerangkat("Suhu", 30, 43),
    "saturasi": RentangPerangkat("Saturasi", 50, 100),
}
# Jam perangkat boleh sedikit berbeda dengan server; pengukuran yang lebih jauh di masa depan atau lebih
# dari sehari yang lalu ditolak.
TOLERANSI_MASA_DEPAN = timedelta(minutes=2)
UMUR_MAKS_PENGUKURAN = timedelta(hours=24)
PANJANG_MAKS_ALASAN = 300


class KunciPerangkatTidakValidError(AplikasiError):
    status = 401
    tipe = Tipe.TIDAK_TERAUTENTIKASI
    judul = "Kunci perangkat tidak valid"


@dataclass(frozen=True)
class KunciBaru:
    kunci: str
    awalan: str
    hash: str


def hash_kunci(kunci: str) -> str:
    # Kunci berupa 32 karakter acak, jadi SHA-256 sudah cukup (tidak perlu hash lambat seperti password).
    return hashlib.sha256(kunci.encode()).hexdigest()


def buat_kunci() -> KunciBaru:
    awalan = secrets.token_hex(4)
    kunci = f"{AWALAN_KUNCI}_{awalan}_{secrets.token_urlsafe(24)}"
    return KunciBaru(kunci=kunci, awalan=awalan, hash=hash_kunci(kunci))


def status_koneksi(terakhir_terlihat: datetime | None, sekarang: datetime, batas_detik: int) -> str:
    if terakhir_terlihat is None:
        return "belum_pernah"
    if (sekarang - terakhir_terlihat).total_seconds() <= batas_detik:
        return "terhubung"
    return "terputus"


def _identitas(perangkat: Perangkat) -> str:
    return f"id_perangkat={perangkat.id_perangkat}; nama={perangkat.nama}; nomor_bed={perangkat.nomor_bed or '-'}"


def perangkat_aktif_per_bed(nomor_bed: list[str]) -> dict[str, Perangkat]:
    if not nomor_bed:
        return {}
    daftar = db.session.scalars(
        select(Perangkat).where(Perangkat.is_active.is_(True), Perangkat.nomor_bed.in_(nomor_bed))
    ).all()
    return {p.nomor_bed: p for p in daftar if p.nomor_bed is not None}


class PerangkatService:
    """Kelola perangkat oleh admin. Setiap perubahan masuk log audit seperti kelola staf."""

    def daftar(self) -> list[Perangkat]:
        return list(db.session.scalars(select(Perangkat).order_by(Perangkat.nomor_bed.nulls_last(), Perangkat.nama)))

    def tambah(self, data: PerangkatRequest, admin: Pengguna) -> tuple[Perangkat, str]:
        kunci = buat_kunci()
        try:
            if data.nomor_bed is not None:
                self._bed_kosong(data.nomor_bed)
            perangkat = Perangkat(
                nama=data.nama,
                jenis=data.jenis,
                nomor_bed=data.nomor_bed,
                kunci_awalan=kunci.awalan,
                kunci_hash=kunci.hash,
                dibuat_oleh=admin.id_pengguna,
            )
            db.session.add(perangkat)
            db.session.flush()
            AuditLogger().catat(
                AksiAudit.TAMBAH_PERANGKAT, admin, catatan=f"{_identitas(perangkat)}; jenis={perangkat.jenis.value}"
            )
            db.session.commit()
        except IntegrityError as galat:
            db.session.rollback()
            raise self._konflik(galat, data.nomor_bed) from galat
        except Exception:
            db.session.rollback()
            raise
        return perangkat, kunci.kunci

    def ubah(self, id_perangkat: uuid.UUID, data: PerangkatPatch, admin: Pengguna) -> tuple[Perangkat, str | None]:
        bed_baru = data.nomor_bed if "nomor_bed" in data.model_fields_set else None
        try:
            hasil = self._ubah(id_perangkat, data, admin)
            db.session.commit()
        except IntegrityError as galat:
            db.session.rollback()
            raise self._konflik(galat, bed_baru) from galat
        except Exception:
            db.session.rollback()
            raise
        return hasil

    def _ubah(self, id_perangkat: uuid.UUID, data: PerangkatPatch, admin: Pengguna) -> tuple[Perangkat, str | None]:
        perangkat = db.session.scalar(
            select(Perangkat)
            .where(Perangkat.id_perangkat == id_perangkat)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if perangkat is None:
            raise TidakDitemukanError("Perangkat tidak ditemukan.")

        dikirim = data.model_fields_set
        diubah = {
            f: getattr(data, f)
            for f in ("nama", "jenis", "nomor_bed")
            if f in dikirim and getattr(data, f) != getattr(perangkat, f)
        }
        aktif_baru = data.is_active if "is_active" in dikirim and data.is_active != perangkat.is_active else None
        aktif_nanti = perangkat.is_active if aktif_baru is None else aktif_baru
        bed_nanti = diubah.get("nomor_bed", perangkat.nomor_bed)
        if aktif_nanti and bed_nanti is not None and ("nomor_bed" in diubah or aktif_baru):
            self._bed_kosong(bed_nanti, kecuali=perangkat.id_perangkat)

        audit = AuditLogger()
        if diubah:
            catatan = "; ".join(
                f"{f}: {self._teks(getattr(perangkat, f))} -> {self._teks(v)}" for f, v in diubah.items()
            )
            audit.catat(AksiAudit.UBAH_PERANGKAT, admin, catatan=f"{_identitas(perangkat)}; {catatan}")
            for field, nilai in diubah.items():
                setattr(perangkat, field, nilai)
        if aktif_baru is not None:
            perangkat.is_active = aktif_baru
            aksi = AksiAudit.AKTIFKAN_PERANGKAT if aktif_baru else AksiAudit.NONAKTIFKAN_PERANGKAT
            audit.catat(aksi, admin, catatan=_identitas(perangkat))

        kunci = None
        if data.buat_ulang_kunci:
            baru = buat_kunci()
            perangkat.kunci_awalan = baru.awalan
            perangkat.kunci_hash = baru.hash
            kunci = baru.kunci
            # Kunci tidak pernah ditulis ke log audit maupun log aplikasi.
            audit.catat(AksiAudit.BUAT_ULANG_KUNCI_PERANGKAT, admin, catatan=_identitas(perangkat))
        db.session.flush()
        return perangkat, kunci

    @staticmethod
    def _teks(nilai: object) -> str:
        if nilai is None:
            return "-"
        return nilai.value if isinstance(nilai, JenisPerangkat) else str(nilai)

    @staticmethod
    def _bed_kosong(nomor_bed: str, kecuali: uuid.UUID | None = None) -> None:
        kueri = select(Perangkat.id_perangkat).where(Perangkat.is_active.is_(True), Perangkat.nomor_bed == nomor_bed)
        if kecuali is not None:
            kueri = kueri.where(Perangkat.id_perangkat != kecuali)
        if db.session.scalar(kueri) is not None:
            raise KonflikError(f"Bed {nomor_bed} sudah dipasangi perangkat aktif lain.")

    @staticmethod
    def _konflik(galat: IntegrityError, nomor_bed: str | None) -> KonflikError:
        nama = getattr(getattr(galat.orig, "diag", None), "constraint_name", None)
        if nama == "uq_perangkat_bed_aktif" and nomor_bed:
            return KonflikError(f"Bed {nomor_bed} sudah dipasangi perangkat aktif lain.")
        return KonflikError("Data perangkat bentrok dengan perangkat lain. Coba lagi.")


# ---------------------------------------------------------------- penerimaan pengukuran


def autentikasi(kunci: str | None) -> Perangkat:
    """Mencari perangkat aktif pemilik kunci. Kunci yang salah, dicabut, atau nonaktif dijawab sama (401)."""
    pesan = "Perangkat tidak dikenal atau sudah dinonaktifkan. Periksa kunci perangkat."
    if not kunci:
        raise KunciPerangkatTidakValidError("Header X-Kunci-Perangkat wajib dikirim.")
    cocok = POLA_KUNCI.fullmatch(kunci.strip())
    if cocok is None:
        raise KunciPerangkatTidakValidError(pesan)
    perangkat = db.session.scalar(select(Perangkat).where(Perangkat.kunci_awalan == cocok.group(1)))
    if (
        perangkat is None
        or not hmac.compare_digest(perangkat.kunci_hash, hash_kunci(kunci.strip()))
        or not perangkat.is_active
    ):
        raise KunciPerangkatTidakValidError(pesan)
    return perangkat


@dataclass(frozen=True)
class HasilSaring:
    nilai: dict[str, int | Decimal | None]
    alasan: list[str]

    @property
    def diterima(self) -> bool:
        return any(v is not None for v in self.nilai.values())


def _format(nilai: int | Decimal) -> str:
    return str(nilai).replace(".", ",")


def saring_pengukuran(item: ItemPengukuran, waktu_terima: datetime) -> HasilSaring:
    """Membuang nilai yang tidak masuk akal. Pengukuran dengan waktu tidak wajar ditolak seluruhnya."""
    if item.waktu_ukur > waktu_terima + TOLERANSI_MASA_DEPAN:
        return HasilSaring(dict.fromkeys(KOLOM_PENGUKURAN), ["Waktu ukur di masa depan; jam perangkat tidak sinkron."])
    if item.waktu_ukur < waktu_terima - UMUR_MAKS_PENGUKURAN:
        return HasilSaring(dict.fromkeys(KOLOM_PENGUKURAN), ["Waktu ukur lebih dari 24 jam yang lalu."])

    nilai: dict[str, int | Decimal | None] = {}
    alasan = []
    for kolom in KOLOM_PENGUKURAN:
        isi = getattr(item, kolom)
        rentang = RENTANG_PERANGKAT[kolom]
        if isi is not None and not rentang.bawah <= isi <= rentang.atas:
            alasan.append(
                f"{rentang.label} {_format(isi)} di luar rentang {_format(rentang.bawah)}-{_format(rentang.atas)}."
            )
            isi = None
        nilai[kolom] = isi
    sistolik, diastolik = nilai["td_sistolik"], nilai["td_diastolik"]
    if sistolik is not None and diastolik is not None and diastolik >= sistolik:
        alasan.append(f"Diastolik {diastolik} tidak lebih rendah dari sistolik {sistolik}.")
        nilai["td_sistolik"] = nilai["td_diastolik"] = None
    return HasilSaring(nilai, alasan)


@dataclass(frozen=True)
class HasilTerima:
    diterima: int
    ditolak: int
    diabaikan: int
    nomor_bed: str | None
    id_kunjungan: uuid.UUID | None
    pesan: str | None


class PenerimaPengukuran:
    def terima(self, perangkat: Perangkat, data: PengukuranRequest, waktu: datetime) -> HasilTerima:
        try:
            hasil = self._terima(perangkat, data, waktu)
            db.session.commit()
        except Exception:
            db.session.rollback()
            raise
        return hasil

    @staticmethod
    def _terima(perangkat: Perangkat, data: PengukuranRequest, waktu: datetime) -> HasilTerima:
        perangkat.terakhir_terlihat = waktu
        jumlah = len(data.pengukuran)
        if perangkat.nomor_bed is None:
            pesan = "Perangkat belum dipasangkan ke bed. Pasangkan lewat halaman Perangkat di web admin."
            return HasilTerima(0, 0, jumlah, None, None, pesan)
        kunjungan = db.session.scalar(
            select(Kunjungan).where(
                Kunjungan.nomor_bed == perangkat.nomor_bed, Kunjungan.status != StatusKunjungan.SELESAI
            )
        )
        if kunjungan is None:
            pesan = f"Bed {perangkat.nomor_bed} sedang kosong, jadi pengukuran tidak disimpan."
            return HasilTerima(0, 0, jumlah, perangkat.nomor_bed, None, pesan)

        diterima = ditolak = 0
        for item in data.pengukuran:
            saring = saring_pengukuran(item, waktu)
            status = StatusPengukuran.DITERIMA if saring.diterima else StatusPengukuran.DITOLAK
            alasan = " ".join(saring.alasan)[:PANJANG_MAKS_ALASAN] or None
            db.session.add(
                PengukuranPerangkat(
                    id_perangkat=perangkat.id_perangkat,
                    id_kunjungan=kunjungan.id_kunjungan,
                    waktu_ukur=item.waktu_ukur,
                    waktu_terima=waktu,
                    status=status,
                    alasan=alasan,
                    **saring.nilai,
                )
            )
            if saring.diterima:
                diterima += 1
            else:
                ditolak += 1
        pesan = None if ditolak == 0 else f"{ditolak} pengukuran ditolak karena nilainya tidak masuk akal."
        return HasilTerima(diterima, ditolak, 0, perangkat.nomor_bed, kunjungan.id_kunjungan, pesan)


def hapus_pengukuran_lama(hari: int, sekarang: datetime) -> int:
    """Menghapus pengukuran mentah yang lebih tua dari jumlah hari tertentu. Mengembalikan jumlah baris."""
    hasil = db.session.execute(
        delete(PengukuranPerangkat).where(PengukuranPerangkat.waktu_ukur < sekarang - timedelta(days=hari))
    )
    db.session.commit()
    return hasil.rowcount
