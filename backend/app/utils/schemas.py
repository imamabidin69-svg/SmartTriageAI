"""Model Pydantic untuk request dan response API."""

import re
import uuid
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated, Any, Literal

from email_validator import EmailNotValidError, validate_email
from flask_openapi3 import FileStorage
from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationInfo,
    field_validator,
    model_validator,
)
from pydantic_core import PydanticCustomError

from app.ai.news2 import SKOR_MAKSIMUM as SKOR_MAKSIMUM_NEWS2
from app.models.enums import (
    AksiAudit,
    JenisAlat,
    JenisKelamin,
    JenisPerangkat,
    JenisTriase,
    PengisiEir,
    Peran,
    RiskLevel,
    StatusKunjungan,
    StatusSesiEir,
    StatusValidasi,
    SumberRekomendasi,
    SumberTandaVital,
    TingkatKesadaran,
)
from app.utils.waktu import hari_ini

PANJANG_MAKS_EMAIL = 150


def normalisasi_email(nilai: str) -> str:
    """Memvalidasi email lalu mengubahnya ke bentuk baku (tanpa spasi, huruf kecil).

    Fungsi yang sama dipakai untuk pencarian akun dan kunci pembatas login, supaya variasi
    spasi atau huruf besar tidak dianggap sebagai email yang berbeda.
    """
    try:
        hasil = validate_email(nilai.strip(), check_deliverability=False)
    except EmailNotValidError as galat:
        raise PydanticCustomError("kustom_email", "Format email tidak valid.") from galat
    return hasil.normalized.lower()


Email = Annotated[str, StringConstraints(max_length=PANJANG_MAKS_EMAIL), AfterValidator(normalisasi_email)]


class SkemaDasar(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LoginRequest(SkemaDasar):
    email: Email
    password: str = Field(min_length=1, max_length=128)


class LoginHeader(BaseModel):
    """Aplikasi Flutter mengirim X-Client: mobile supaya token dikirim di body, bukan cookie."""

    model_config = ConfigDict(populate_by_name=True)

    x_client: Literal["web", "mobile"] = Field(
        "web",
        alias="X-Client",
        description="Jenis klien. Tanpa header ini klien dianggap web dan token disimpan di cookie HttpOnly.",
    )


class PenggunaResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id_pengguna: uuid.UUID
    nama: str
    email: str
    peran: Peran
    is_active: bool


class SesiResponse(BaseModel):
    """Respons login dan refresh. Token hanya diisi untuk klien mobile."""

    pengguna: PenggunaResponse
    access_token: str | None = None
    refresh_token: str | None = None
    token_type: Literal["Bearer"] | None = None
    expires_in: int | None = Field(None, description="Umur access token dalam detik.")


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded", "gagal"]
    komponen: dict[str, Literal["ok", "gagal"]]


# ---------------------------------------------------------------- umum


def _kosong_jadi_none(nilai: Any) -> Any:
    """Isian teks opsional yang dikirim kosong ("") dianggap tidak diisi."""
    if isinstance(nilai, str) and not nilai.strip():
        return None
    return nilai


# Karakter kontrol ditolak di semua isian teks. NUL membuat PostgreSQL menolak query (500), sedangkan
# pemisah \x1c-\x1f lolos strip tetapi dianggap spasi oleh str.split(). Tab dan baris baru tetap boleh.
KARAKTER_KONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def _tanpa_karakter_kontrol(nilai: str) -> str:
    if KARAKTER_KONTROL.search(nilai):
        raise PydanticCustomError("karakter_tidak_diizinkan", "Isian berisi karakter yang tidak diizinkan.")
    return nilai


def _rapikan_spasi(nilai: str) -> str:
    return " ".join(nilai.split())


def Teks(minimal: int, maksimal: int) -> Any:  # noqa: N802 (dipakai seperti tipe)
    return Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=minimal, max_length=maksimal),
        AfterValidator(_tanpa_karakter_kontrol),
    ]


class PenggunaRingkas(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id_pengguna: uuid.UUID
    nama: str


class Peringatan(BaseModel):
    """Peringatan yang tidak menolak request, misalnya nilai tanda vital yang tidak wajar (Desain 2.3)."""

    field: str | None = Field(description="Path field yang bersangkutan, misalnya tanda_vital.saturasi.")
    pesan: str


# ---------------------------------------------------------------- pasien dan kunjungan (FR-02)


def _cek_nik(nilai: str) -> str:
    if not re.fullmatch(r"[0-9]{16}", nilai):
        raise PydanticCustomError("kustom_nik", "NIK harus 16 digit angka.")
    return nilai


def _cek_telepon(nilai: str) -> str:
    if not re.fullmatch(r"\+?[0-9][0-9 -]{5,19}", nilai):
        raise PydanticCustomError(
            "kustom_telepon", "Nomor telepon hanya boleh berisi angka, spasi, tanda hubung, dan tanda + di depan."
        )
    return nilai


def _cek_tanggal_lahir(nilai: date) -> date:
    if nilai > hari_ini():
        raise PydanticCustomError("kustom_tanggal_lahir", "Tanggal lahir tidak boleh melewati hari ini.")
    if nilai.year < hari_ini().year - 150:
        raise PydanticCustomError("kustom_tanggal_lahir", "Tanggal lahir terlalu jauh di masa lalu.")
    return nilai


Nik = Annotated[str, StringConstraints(strip_whitespace=True), AfterValidator(_cek_nik)]
NoTelepon = Annotated[str, StringConstraints(strip_whitespace=True, max_length=20), AfterValidator(_cek_telepon)]


class CariPasienQuery(BaseModel):
    q: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=2, max_length=120),
        AfterValidator(_tanpa_karakter_kontrol),
        Field(description="Potongan nama pasien, atau NIK lengkap 16 digit."),
    ]


class PasienRingkas(BaseModel):
    id_pasien: uuid.UUID
    nama: str
    jenis_kelamin: JenisKelamin
    tanggal_lahir: date | None
    perkiraan_usia: int | None
    usia: int | None
    nik_tersamar: str | None = Field(description="Hanya empat digit terakhir NIK yang ditampilkan.")
    id_kunjungan_aktif: uuid.UUID | None = Field(description="Masa rawat ICU yang belum selesai, bila ada.")


class DaftarPasienResponse(BaseModel):
    items: list[PasienRingkas]


FIELD_IDENTITAS = ("nama", "tanggal_lahir", "perkiraan_usia", "jenis_kelamin", "nik", "no_telepon")


def _cek_nomor_bed(nilai: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 -]{0,9}", nilai):
        raise PydanticCustomError(
            "kustom_nomor_bed", "Nomor bed hanya boleh berisi huruf, angka, spasi, dan tanda hubung."
        )
    return nilai.upper()


NomorBed = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=10), AfterValidator(_cek_nomor_bed)
]
AsalRuangan = Literal["IGD", "Kamar operasi", "Rawat inap", "Rujukan rumah sakit lain", "Lainnya"]


class RegistrasiRequest(SkemaDasar):
    """Pasien masuk ICU (Desain Gambar 2.5, disesuaikan untuk ICU): identitas, nomor bed, asal, dan diagnosis.

    Bila id_pasien diisi, pasien lama dipakai dan isian identitas lain diabaikan tanpa divalidasi
    (keputusan K8), karena form bisa saja masih membawa isian dari pencarian sebelumnya. Bila tidak,
    nama, jenis kelamin, dan tanggal lahir atau perkiraan usia wajib diisi; pemeriksaan ini dilakukan
    KunjunganService supaya pesannya tetap per field.
    """

    id_pasien: uuid.UUID | None = None
    nama: Annotated[Teks(1, 120), AfterValidator(_rapikan_spasi)] | None = None
    tanggal_lahir: Annotated[date, AfterValidator(_cek_tanggal_lahir)] | None = None
    perkiraan_usia: Annotated[int, Field(ge=0, le=150)] | None = None
    jenis_kelamin: JenisKelamin | None = None
    nik: Annotated[Nik | None, BeforeValidator(_kosong_jadi_none)] = None
    no_telepon: Annotated[NoTelepon | None, BeforeValidator(_kosong_jadi_none)] = None
    nomor_bed: NomorBed = Field(description="Bed ICU yang ditempati, misalnya ICU-3. Satu bed untuk satu pasien.")
    asal_ruangan: AsalRuangan | None = None
    diagnosis_masuk: Annotated[Teks(1, 200) | None, BeforeValidator(_kosong_jadi_none)] = None

    @model_validator(mode="before")
    @classmethod
    def _abaikan_identitas_bila_pasien_dipilih(cls, data: Any) -> Any:
        if isinstance(data, dict) and data.get("id_pasien") not in (None, ""):
            return {kunci: nilai for kunci, nilai in data.items() if kunci not in FIELD_IDENTITAS}
        return data


class KunjunganDibuatResponse(BaseModel):
    id_kunjungan: uuid.UUID
    id_pasien: uuid.UUID
    pasien_baru: bool
    status: StatusKunjungan
    waktu_datang: datetime
    nomor_bed: str | None


class KunjunganPath(BaseModel):
    id_kunjungan: uuid.UUID


# ---------------------------------------------------------------- triase (FR-03, FR-05)


def _satu_desimal(nilai: Decimal) -> Decimal:
    # Kolom suhu dan saturasi NUMERIC dengan satu desimal; dibulatkan di sini supaya nilai yang
    # diklasifikasi sama dengan nilai yang tersimpan.
    return nilai.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


def _tanpa_duplikat(nilai: list[uuid.UUID]) -> list[uuid.UUID]:
    if len(set(nilai)) != len(nilai):
        raise PydanticCustomError("kustom_duplikat", "ID pemindaian tidak boleh dikirim lebih dari sekali.")
    return nilai


KolomTandaVital = Literal["td_sistolik", "td_diastolik", "nadi", "laju_napas", "suhu", "saturasi"]


def _null_jadi_daftar_kosong(nilai: Any) -> Any:
    """Klien lama atau klien hasil generate bisa mengirim null untuk daftar yang tidak diisi."""
    return [] if nilai is None else nilai


def _kolom_tanpa_duplikat(nilai: list[str]) -> list[str]:
    if len(set(nilai)) != len(nilai):
        raise PydanticCustomError("kustom_duplikat", "Nama kolom tidak boleh dikirim lebih dari sekali.")
    return nilai


class TandaVital(SkemaDasar):
    """Batas di sini adalah nilai yang mungkin dicatat (sama dengan CHECK di basis data).

    Nilai yang mungkin tetapi tidak wajar, misalnya saturasi 85%, tetap diterima lalu ditandai
    sebagai peringatan (Desain 2.3).
    """

    td_sistolik: Annotated[int, Field(ge=0, le=320)]
    td_diastolik: Annotated[int, Field(ge=0, le=200)]
    nadi: Annotated[int, Field(ge=0, le=300)]
    laju_napas: Annotated[int, Field(ge=0, le=80)]
    suhu: Annotated[Decimal, Field(ge=20, le=45), AfterValidator(_satu_desimal)]
    saturasi: Annotated[Decimal, Field(ge=0, le=100), AfterValidator(_satu_desimal)]


def _dua_desimal_lab(nilai: Decimal) -> Decimal:
    return nilai.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


class HasilLab(SkemaDasar):
    """Hasil laboratorium terakhir. Semuanya boleh kosong; yang kosong diisi median oleh model."""

    laktat: Annotated[Decimal, Field(ge=0, le=30, description="mmol/L"), AfterValidator(_satu_desimal)] | None = None
    kreatinin: Annotated[Decimal, Field(ge=0, le=25, description="mg/dL"), AfterValidator(_dua_desimal_lab)] | None = (
        None
    )
    trombosit: Annotated[int, Field(ge=0, le=2000, description="ribu/µL")] | None = None
    leukosit: Annotated[Decimal, Field(ge=0, le=300, description="ribu/µL"), AfterValidator(_satu_desimal)] | None = (
        None
    )
    bilirubin: Annotated[Decimal, Field(ge=0, le=60, description="mg/dL"), AfterValidator(_satu_desimal)] | None = None


class TriaseInput(SkemaDasar):
    """Observasi pasien ICU. Tanda vital, kesadaran, dan oksigen wajib karena dipakai NEWS2; sisanya opsional."""

    tingkat_kesadaran: TingkatKesadaran = Field(description="AVPU: A sadar penuh, V suara, P nyeri, U tidak respons.")
    oksigen_tambahan: bool = Field(
        description="true bila pasien mendapat oksigen tambahan (nasal, masker, ventilator)."
    )
    tanda_vital: TandaVital
    lab: HasilLab = Field(default_factory=HasilLab)
    ventilator: bool = False
    vasopresor: bool = False
    catatan: Annotated[Teks(0, 500) | None, BeforeValidator(_kosong_jadi_none)] = None
    id_pemindaian: Annotated[list[uuid.UUID], Field(max_length=4), AfterValidator(_tanpa_duplikat)] = Field(
        default_factory=list, description="Hasil POST /pemindaian yang nilainya dipakai di form ini."
    )
    kolom_perangkat: Annotated[
        list[KolomTandaVital],
        Field(max_length=6),
        BeforeValidator(_null_jadi_daftar_kosong),
        AfterValidator(_kolom_tanpa_duplikat),
    ] = Field(
        default_factory=list,
        description=(
            "Kolom tanda vital yang diambil dari perangkat di samping bed dan tidak diubah perawat. "
            "Dipakai untuk mencatat sumber tanda vital; bed harus terpasang perangkat aktif."
        ),
    )


class TriasePath(BaseModel):
    id_triase: uuid.UUID


class TandaVitalResponse(BaseModel):
    td_sistolik: int
    td_diastolik: int
    nadi: int
    laju_napas: int
    suhu: float
    saturasi: float


class FaktorResponse(BaseModel):
    fitur: str | None
    label: str
    nilai: str | float | int | bool | None
    kontribusi: float = Field(description="Nilai SHAP untuk faktor model, atau poin untuk komponen NEWS2.")
    arah: Literal["naik", "turun", "netral"] = Field(
        description="Faktor model: naik berarti menaikkan peluang perburukan. Komponen NEWS2 selalu naik."
    )


KETERANGAN_PELUANG = (
    "Keluaran mentah model (0-1), null tanpa model. Hanya untuk mengurutkan pasien. Angkanya belum dikalibrasi, jadi "
    "jangan ditampilkan sebagai persen peluang; tampilkan level_model."
)


class PenjelasanResponse(BaseModel):
    versi_model: str | None
    skor_news2: int
    level_news2: RiskLevel
    komponen_news2: list[FaktorResponse] = Field(description="Parameter NEWS2 yang menyumbang poin.")
    peluang_perburukan: float | None = Field(description=KETERANGAN_PELUANG)
    level_model: RiskLevel | None
    faktor: list[FaktorResponse] = Field(description="Tiga faktor SHAP terbesar dari model; kosong tanpa model.")
    level_minimal: RiskLevel | None = Field(
        default=None, description="Level terendah karena vasopresor atau ventilator; null bila keduanya tidak dipakai."
    )
    alasan_level_minimal: list[str] = Field(
        default_factory=list, description="Alasan level minimal, misalnya mendapat vasopresor."
    )


class HasilLabResponse(BaseModel):
    laktat: float | None
    kreatinin: float | None
    trombosit: int | None
    leukosit: float | None
    bilirubin: float | None


class PasienTriase(BaseModel):
    id_pasien: uuid.UUID
    nama: str
    usia: int | None
    jenis_kelamin: JenisKelamin


class InformasiKeluarga(BaseModel):
    """Informasi dari keluarga lewat Eir. Tetap dikirim walaupun peringatannya sudah hilang dari GET /peringatan."""

    penting: list[str] = Field(description="Label yang ditandai Eir, misalnya Alergi obat. Wajib diperiksa ulang.")
    alergi: list[str] = Field(description="Keterangan alergi dari ringkasan Eir sesuai kata keluarga, terbaru dulu.")
    ringkasan_tersedia: bool = Field(description="Ada sesi Eir di masa rawat ini, jadi ringkasannya bisa dibuka.")


class TriaseDetail(BaseModel):
    """Bentuk yang sama dipakai respons POST /kunjungan/{id}/triase dan GET /triase/{id}."""

    id_triase: uuid.UUID
    id_kunjungan: uuid.UUID
    jenis: JenisTriase
    pasien: PasienTriase
    nomor_bed: str | None
    status_kunjungan: StatusKunjungan = Field(description="Status pasien saat ini: dirawat, sedang tindakan, keluar.")
    tingkat_kesadaran: TingkatKesadaran
    oksigen_tambahan: bool
    tanda_vital: TandaVitalResponse
    lab: HasilLabResponse
    ventilator: bool
    vasopresor: bool
    catatan: str | None
    sumber_tanda_vital: SumberTandaVital
    skor_news2: int
    peluang_perburukan: float | None
    level_sebelumnya: RiskLevel | None = Field(description="Level observasi sebelumnya di masa rawat yang sama.")
    risk_level: RiskLevel
    sumber_rekomendasi: SumberRekomendasi
    penjelasan_ai: PenjelasanResponse
    status_validasi: StatusValidasi
    dibuat_oleh: PenggunaRingkas
    divalidasi_oleh: PenggunaRingkas | None
    waktu_triase: datetime
    peringatan: list[Peringatan]
    catatan_validasi_terakhir: str | None = Field(description="Alasan koreksi atau ajuan review terakhir, bila ada.")
    informasi_keluarga: InformasiKeluarga | None = Field(
        description="Alergi dan informasi penting dari keluarga; null bila belum ada."
    )


# ---------------------------------------------------------------- konfigurasi (FR-05, FR-07)


def _dua_desimal(nilai: Decimal) -> Decimal:
    # Dibakukan seperti kolom NUMERIC(3,2) supaya catatan audit selalu bertulis "0.85 -> 0.90".
    return nilai.quantize(Decimal("0.01")) + Decimal("0")


AmbangKonfigurasi = Annotated[int, Field(ge=1, le=SKOR_MAKSIMUM_NEWS2, description="Skor NEWS2.")]
BatasTunggu = Annotated[int, Field(ge=1, le=1440, description="Interval observasi dalam menit.")]


class KonfigurasiPatch(SkemaDasar):
    """Perubahan sebagian. Urutan ambang dan batas tunggu diperiksa KonfigurasiService terhadap nilai tersimpan."""

    versi_model: Teks(1, 50) = Field(default=None)
    ambang_kritis: AmbangKonfigurasi = Field(default=None)
    ambang_tinggi: AmbangKonfigurasi = Field(default=None)
    ambang_sedang: AmbangKonfigurasi = Field(default=None)
    batas_tunggu_kritis: BatasTunggu = Field(default=None)
    batas_tunggu_tinggi: BatasTunggu = Field(default=None)
    batas_tunggu_sedang: BatasTunggu = Field(default=None)
    batas_tunggu_rendah: BatasTunggu = Field(default=None)
    ambang_keyakinan: Annotated[Decimal, Field(ge=0, le=1, decimal_places=2), AfterValidator(_dua_desimal)] = Field(
        default=None
    )

    @model_validator(mode="after")
    def _minimal_satu_field(self) -> "KonfigurasiPatch":
        if not self.model_fields_set:
            raise PydanticCustomError("kustom_kosong", "Isi minimal satu pengaturan yang ingin diubah.")
        return self


class KonfigurasiResponse(BaseModel):
    versi_model: str
    ambang_kritis: int
    ambang_tinggi: int
    ambang_sedang: int
    batas_tunggu_kritis: int
    batas_tunggu_tinggi: int
    batas_tunggu_sedang: int
    batas_tunggu_rendah: int
    ambang_keyakinan: float
    versi_model_termuat: str | None = Field(description="Versi bundle model yang sedang dimuat, null bila tidak ada.")


# ---------------------------------------------------------------- validasi (FR-06)

PANJANG_MINIMAL_ALASAN = 5
AKSI_BERALASAN = ("koreksi", "ajukan_review")
NAMA_AKSI = {"koreksi": "koreksi", "ajukan_review": "ajuan review"}


class ValidasiRequest(SkemaDasar):
    """Desain Gambar 2.17. Alasan wajib minimal lima karakter untuk koreksi dan ajuan review (NFR-06)."""

    aksi: Literal["setujui", "koreksi", "ajukan_review"]
    risk_level: RiskLevel | None = Field(
        default=None, validate_default=True, description="Level hasil koreksi. Hanya diisi untuk aksi koreksi."
    )
    alasan: Annotated[Teks(0, 500) | None, BeforeValidator(_kosong_jadi_none)] = Field(
        default=None,
        validate_default=True,
        description="Wajib minimal 5 karakter untuk koreksi dan ajuan review. Boleh diisi saat menyetujui.",
    )

    @field_validator("risk_level")
    @classmethod
    def _risk_level_hanya_untuk_koreksi(cls, nilai: RiskLevel | None, info: ValidationInfo) -> RiskLevel | None:
        aksi = info.data.get("aksi")
        if aksi == "koreksi" and nilai is None:
            raise PydanticCustomError("kustom_risk_level", "Risk level hasil koreksi wajib diisi.")
        if aksi in ("setujui", "ajukan_review") and nilai is not None:
            raise PydanticCustomError("kustom_risk_level", "Risk level hanya diisi untuk aksi koreksi.")
        return nilai

    @field_validator("alasan")
    @classmethod
    def _alasan_wajib(cls, nilai: str | None, info: ValidationInfo) -> str | None:
        aksi = info.data.get("aksi")
        if aksi in AKSI_BERALASAN and (nilai is None or len(nilai) < PANJANG_MINIMAL_ALASAN):
            raise PydanticCustomError(
                "kustom_alasan",
                "Alasan {aksi} wajib diisi minimal {minimal} karakter.",
                {"aksi": NAMA_AKSI[aksi], "minimal": PANJANG_MINIMAL_ALASAN},
            )
        return nilai


# ---------------------------------------------------------------- perangkat di samping bed (Tahap 8)


class PerangkatBed(BaseModel):
    """Perangkat aktif yang dipasangkan ke bed pasien."""

    id_perangkat: uuid.UUID
    nama: str
    jenis: JenisPerangkat
    status_koneksi: Literal["terhubung", "terputus", "belum_pernah"] = Field(
        description="terputus bila tidak ada kiriman selama 2 menit; belum_pernah bila belum pernah mengirim."
    )
    terakhir_terlihat: datetime | None


class PenilaianPerangkat(BaseModel):
    """Penilaian sementara dari median data perangkat 5 menit terakhir. Bukan observasi resmi.

    Kesadaran, oksigen tambahan, hasil lab, dan tanda vital yang tidak diukur perangkat diambil dari observasi
    perawat yang terakhir. Bila levelnya lebih tinggi dari observasi terakhir, perawat diminta mengobservasi ulang.
    """

    skor_news2: int
    risk_level: RiskLevel
    peluang_perburukan: float | None
    lebih_tinggi: bool = Field(description="true bila level sementara lebih tinggi dari level observasi terakhir.")
    waktu_data: datetime = Field(description="Waktu pengukuran terbaru yang ikut dihitung.")
    kolom_dari_observasi: list[KolomTandaVital] = Field(
        description="Tanda vital yang tidak diukur perangkat sehingga diambil dari observasi terakhir."
    )


class RingkasanTandaVital(BaseModel):
    """Median pengukuran perangkat dalam jendela 5 menit terakhir. Kolom null berarti tidak diukur perangkat."""

    td_sistolik: int | None
    td_diastolik: int | None
    nadi: int | None
    laju_napas: int | None
    suhu: float | None
    saturasi: float | None
    waktu_awal: datetime
    waktu_akhir: datetime
    jumlah_pengukuran: int


class TitikTren(BaseModel):
    waktu: datetime = Field(description="Awal menit.")
    td_sistolik: int | None
    td_diastolik: int | None
    nadi: int | None
    laju_napas: int | None
    suhu: float | None
    saturasi: float | None


class TandaVitalPerangkatResponse(BaseModel):
    perangkat: PerangkatBed | None = Field(description="null bila bed pasien belum dipasangi perangkat aktif.")
    terkini: RingkasanTandaVital | None = Field(description="null bila tidak ada data dalam 5 menit terakhir.")
    penilaian: PenilaianPerangkat | None = Field(
        description="null bila tidak ada data terkini atau pasien belum pernah diobservasi perawat."
    )
    tren: list[TitikTren] = Field(description="Median per menit selama 60 menit terakhir, dari yang terlama.")


AngkaPerangkat = Annotated[int, Field(ge=0, le=999)]
DesimalPerangkat = Annotated[Decimal, Field(ge=0, le=999), AfterValidator(_satu_desimal)]


class ItemPengukuran(SkemaDasar):
    """Satu pengukuran dari perangkat. Minimal satu tanda vital diisi.

    Rentang di sini sengaja lebar supaya nilai artefak (misalnya saturasi 0 karena sensor lepas) tetap
    diterima lalu ditandai ditolak oleh server, tanpa membuat seluruh kiriman gagal.
    """

    waktu_ukur: datetime = Field(description="Waktu pengukuran di perangkat, dengan zona waktu (ISO 8601).")
    td_sistolik: AngkaPerangkat | None = None
    td_diastolik: AngkaPerangkat | None = None
    nadi: AngkaPerangkat | None = None
    laju_napas: AngkaPerangkat | None = None
    suhu: DesimalPerangkat | None = None
    saturasi: DesimalPerangkat | None = None

    @field_validator("waktu_ukur")
    @classmethod
    def _wajib_zona_waktu(cls, nilai: datetime) -> datetime:
        if nilai.tzinfo is None or nilai.utcoffset() is None:
            raise PydanticCustomError("kustom_zona_waktu", "Waktu ukur wajib memakai zona waktu, misalnya +07:00.")
        return nilai

    @model_validator(mode="after")
    def _minimal_satu_nilai(self) -> "ItemPengukuran":
        if all(
            getattr(self, k) is None for k in ("td_sistolik", "td_diastolik", "nadi", "laju_napas", "suhu", "saturasi")
        ):
            raise PydanticCustomError("kustom_kosong", "Isi minimal satu tanda vital.")
        return self


class PengukuranRequest(SkemaDasar):
    pengukuran: Annotated[list[ItemPengukuran], Field(min_length=1, max_length=60)]


class PengukuranDiterimaResponse(BaseModel):
    diterima: int = Field(description="Pengukuran yang disimpan dan dipakai.")
    ditolak: int = Field(description="Pengukuran yang semua nilainya tidak masuk akal atau waktunya tidak wajar.")
    diabaikan: int = Field(description="Pengukuran yang tidak disimpan karena bed sedang kosong.")
    nomor_bed: str | None
    id_kunjungan: uuid.UUID | None
    pesan: str | None


NamaPerangkat = Annotated[Teks(1, 60), AfterValidator(_rapikan_spasi)]


class PerangkatRequest(SkemaDasar):
    nama: NamaPerangkat
    jenis: JenisPerangkat = JenisPerangkat.SIMULATOR
    nomor_bed: Annotated[NomorBed | None, BeforeValidator(_kosong_jadi_none)] = Field(
        default=None, description="Bed tempat perangkat dipasang. Satu bed hanya untuk satu perangkat aktif."
    )


class PerangkatPatch(SkemaDasar):
    nama: NamaPerangkat = Field(default=None)
    jenis: JenisPerangkat = Field(default=None)
    nomor_bed: Annotated[NomorBed | None, BeforeValidator(_kosong_jadi_none)] = Field(
        default=None, description="null untuk melepas perangkat dari bed."
    )
    is_active: bool = Field(default=None)
    buat_ulang_kunci: bool = Field(
        default=False, description="true untuk membuat kunci baru. Kunci lama langsung tidak berlaku."
    )

    @model_validator(mode="after")
    def _minimal_satu_field(self) -> "PerangkatPatch":
        if not self.model_fields_set:
            raise PydanticCustomError("kustom_kosong", "Isi minimal satu data perangkat yang ingin diubah.")
        return self


class PerangkatPath(BaseModel):
    id_perangkat: uuid.UUID


class PerangkatResponse(BaseModel):
    id_perangkat: uuid.UUID
    nama: str
    jenis: JenisPerangkat
    nomor_bed: str | None
    is_active: bool
    kunci_awalan: str = Field(description="Bagian awal kunci untuk mengenali perangkat. Kunci lengkap tidak disimpan.")
    dibuat_pada: datetime
    terakhir_terlihat: datetime | None
    status_koneksi: Literal["terhubung", "terputus", "belum_pernah"]


class PerangkatDisimpanResponse(BaseModel):
    perangkat: PerangkatResponse
    kunci: str | None = Field(
        description="Hanya diisi saat perangkat dibuat atau kuncinya dibuat ulang. Tidak bisa dilihat lagi."
    )


class DaftarPerangkatResponse(BaseModel):
    items: list[PerangkatResponse]


# ---------------------------------------------------------------- status kunjungan dan antrean (FR-07)


class StatusKunjunganRequest(SkemaDasar):
    status: Literal["menunggu", "ditangani", "selesai"] = Field(
        description=(
            "ditangani saat pasien mulai menjalani tindakan atau operasi, menunggu saat kembali dipantau setelah "
            "tindakan, selesai saat pasien keluar ICU (pindah ruangan, pulang, atau meninggal)."
        )
    )


class StatusKunjunganResponse(BaseModel):
    id_kunjungan: uuid.UUID
    status: StatusKunjungan
    waktu_ditangani: datetime | None


class TriaseTerakhir(BaseModel):
    id_triase: uuid.UUID
    jenis: JenisTriase
    risk_level: RiskLevel
    status_validasi: StatusValidasi
    skor_news2: int
    peluang_perburukan: float | None = Field(description=KETERANGAN_PELUANG)
    level_model: RiskLevel | None = Field(description="Level dari model saja; null tanpa model.")
    ventilator: bool = False
    vasopresor: bool = False
    waktu_triase: datetime


class TandaVitalTerakhir(BaseModel):
    """Angka tanda vital terbaru untuk kartu papan prioritas (Tahap 9).

    Bila ada data perangkat 5 menit terakhir, nilainya median data itu. Kolom yang tidak diukur perangkat bernilai null.
    Bila tidak ada data perangkat, nilainya dari observasi perawat yang terakhir.
    """

    sumber: Literal["observasi", "perangkat"]
    waktu: datetime = Field(description="Waktu observasi, atau waktu pengukuran perangkat terbaru.")
    td_sistolik: int | None
    td_diastolik: int | None
    nadi: int | None
    laju_napas: int | None
    suhu: float | None
    saturasi: float | None


class ItemDaftarTunggu(BaseModel):
    """Satu pasien di papan prioritas ICU. Urutan daftar sudah merupakan urutan prioritas penanganan."""

    id_kunjungan: uuid.UUID
    pasien: PasienTriase
    nomor_bed: str | None
    diagnosis_masuk: str | None
    status: StatusKunjungan = Field(description="menunggu: dirawat; ditangani: sedang tindakan atau operasi.")
    waktu_datang: datetime
    triase_terakhir: TriaseTerakhir | None
    lama_menunggu_menit: int = Field(description="Menit sejak observasi terakhir, atau sejak masuk bila belum dinilai.")
    batas_tunggu_menit: int | None = Field(description="Interval observasi level ini; null bila belum dinilai.")
    status_tanda: Literal["belum_dinilai", "observasi_terlambat", "normal"]
    menunggu_validasi: bool = Field(description="Ada penilaian awal atau kenaikan level yang belum disetujui dokter.")
    review_diajukan: bool
    ringkasan_eir_siap: bool = Field(description="Keluarga sudah menyelesaikan sesi Eir dan ringkasannya bisa dibaca.")
    perangkat: PerangkatBed | None = Field(description="Perangkat aktif di bed ini, null bila tidak ada.")
    penilaian_perangkat: PenilaianPerangkat | None = Field(
        description="Penilaian sementara dari data perangkat 5 menit terakhir, null bila tidak ada data."
    )
    tanda_vital_terakhir: TandaVitalTerakhir | None = Field(
        description="Angka tanda vital untuk kartu papan; null bila belum dinilai dan tidak ada data perangkat."
    )
    informasi_keluarga: InformasiKeluarga | None = Field(
        description="Alergi dan informasi penting dari keluarga; null bila belum ada."
    )


class DaftarTungguResponse(BaseModel):
    items: list[ItemDaftarTunggu]
    waktu_server: datetime


class PasienPeringatan(BaseModel):
    id_pasien: uuid.UUID
    nama: str


class ItemPeringatan(BaseModel):
    jenis: Literal[
        "menunggu_persetujuan",
        "observasi_terlambat",
        "informasi_penting_eir",
        "perburukan_perangkat",
        "perangkat_terputus",
    ]
    id_kunjungan: uuid.UUID
    id_triase: uuid.UUID | None
    id_sesi: uuid.UUID | None
    pasien: PasienPeringatan
    risk_level: RiskLevel | None
    alasan: str
    waktu: datetime


class DaftarPeringatanResponse(BaseModel):
    items: list[ItemPeringatan]


# ---------------------------------------------------------------- staf dan password (FR-01)

PANJANG_MINIMAL_PASSWORD = 8
PANJANG_MAKSIMAL_PASSWORD = 128
Nama = Annotated[Teks(1, 120), AfterValidator(_rapikan_spasi)]


class StafRequest(SkemaDasar):
    """Desain Gambar 2.2. Password tidak dikirim admin; server membuat password sementara (K7)."""

    nama: Nama
    email: Email
    peran: Peran


class StafPatch(SkemaDasar):
    nama: Nama = Field(default=None)
    email: Email = Field(default=None)
    peran: Peran = Field(default=None)
    is_active: bool = Field(default=None)
    atur_ulang_password: bool = Field(
        default=False, description="true untuk membuat password sementara baru. Password dikirim sekali di respons."
    )

    @model_validator(mode="after")
    def _minimal_satu_field(self) -> "StafPatch":
        if not self.model_fields_set:
            raise PydanticCustomError("kustom_kosong", "Isi minimal satu data staf yang ingin diubah.")
        return self


class StafQuery(BaseModel):
    peran: Peran | None = None
    aktif: bool | None = None


class StafPath(BaseModel):
    id_pengguna: uuid.UUID


class StafResponse(PenggunaResponse):
    created_at: datetime


class StafDisimpanResponse(BaseModel):
    staf: StafResponse
    password_sementara: str | None = Field(
        description="Hanya diisi saat staf dibuat atau password diatur ulang. Tidak bisa dilihat lagi."
    )


class DaftarStafResponse(BaseModel):
    items: list[StafResponse]


Password = Annotated[str, Field(min_length=PANJANG_MINIMAL_PASSWORD, max_length=PANJANG_MAKSIMAL_PASSWORD)]


class GantiPasswordRequest(SkemaDasar):
    password_lama: str = Field(min_length=1, max_length=PANJANG_MAKSIMAL_PASSWORD)
    password_baru: Password

    @field_validator("password_baru")
    @classmethod
    def _beda_dari_lama(cls, nilai: str, info: ValidationInfo) -> str:
        if nilai == info.data.get("password_lama"):
            raise PydanticCustomError("kustom_password_sama", "Password baru harus berbeda dari password lama.")
        return nilai


# ---------------------------------------------------------------- riwayat, rekap, log audit (FR-09)


class HalamanQuery(BaseModel):
    kursor: str | None = Field(default=None, max_length=200, description="Dari kursor_berikutnya halaman sebelumnya.")
    ukuran: int = Field(default=20, ge=1, le=50)


class PasienPath(BaseModel):
    id_pasien: uuid.UUID


class KunjunganRiwayat(BaseModel):
    id_kunjungan: uuid.UUID
    waktu_datang: datetime
    waktu_ditangani: datetime | None
    status: StatusKunjungan
    nomor_bed: str | None
    diagnosis_masuk: str | None


class ItemRiwayat(BaseModel):
    id_triase: uuid.UUID
    jenis: JenisTriase
    waktu_triase: datetime
    skor_news2: int
    peluang_perburukan: float | None = Field(description=KETERANGAN_PELUANG)
    level_model: RiskLevel | None = Field(description="Level dari model saja; null tanpa model.")
    ventilator: bool = False
    vasopresor: bool = False
    risk_level: RiskLevel
    sumber_rekomendasi: SumberRekomendasi
    status_validasi: StatusValidasi
    tanda_vital: TandaVitalResponse
    dibuat_oleh: PenggunaRingkas
    divalidasi_oleh: PenggunaRingkas | None
    kunjungan: KunjunganRiwayat


class RiwayatResponse(BaseModel):
    pasien: PasienTriase
    items: list[ItemRiwayat]
    kursor_berikutnya: str | None = Field(description="null bila sudah halaman terakhir.")


class RekapQuery(BaseModel):
    dari: date | None = Field(default=None, description="YYYY-MM-DD (WIB). Bawaan: 6 hari sebelum sampai.")
    sampai: date | None = Field(default=None, description="YYYY-MM-DD (WIB), inklusif. Bawaan: hari ini.")
    format: Literal["json", "csv"] = "json"


class RekapResponse(BaseModel):
    dari: date
    sampai: date
    total_triase: int
    per_level: dict[RiskLevel, int]
    rata_tunggu_menit: dict[RiskLevel, float | None] = Field(
        description="Rata-rata menit dari datang sampai ditangani, menurut level triase terakhir kunjungan."
    )
    persen_koreksi: float | None = Field(description="Triase yang dikoreksi dokter dibagi semua triase, dalam persen.")
    triase_ulang: int
    akurasi_pemindaian: float | None = Field(
        description="Persen kolom hasil pemindaian yang sama dengan nilai konfirmasi perawat; null bila belum ada."
    )


class LogAuditQuery(BaseModel):
    dari: date | None = None
    sampai: date | None = None
    aksi: AksiAudit | None = None
    id_aktor: uuid.UUID | None = None
    id_triase: uuid.UUID | None = None
    kursor: str | None = Field(default=None, max_length=200)
    ukuran: int = Field(default=50, ge=1, le=50)


class ItemLogAudit(BaseModel):
    id_log: uuid.UUID
    waktu: datetime
    aksi: AksiAudit
    aktor: PenggunaRingkas
    id_triase: uuid.UUID | None
    level_sebelum: RiskLevel | None
    level_sesudah: RiskLevel | None
    catatan: str | None


class LogAuditResponse(BaseModel):
    items: list[ItemLogAudit]
    kursor_berikutnya: str | None


# ---------------------------------------------------------------- pemindaian layar alat (FR-04)


class UnggahFoto(BaseModel):
    """Desain Gambar 2.11. Foto JPEG atau PNG maksimal 5 MB, diproses di memori lalu dibuang."""

    jenis_alat: JenisAlat
    berkas: FileStorage = Field(description="Foto layar alat (JPEG atau PNG, maksimal 5 MB).")


class HasilPemindaianResponse(BaseModel):
    id_pemindaian: uuid.UUID = Field(description="Dikirim lewat field id_pemindaian di form triase.")
    jenis_alat: JenisAlat
    nilai: dict[str, int | float | None] = Field(
        description="Nilai per kolom tanda vital. null berarti kolom dibiarkan kosong untuk diisi manual."
    )
    keyakinan: dict[str, float | None] = Field(description="Keyakinan model per kolom, null bila tidak terbaca.")
    kolom_kosong: list[str]
    pembaca_tersedia: bool = Field(description="false bila model pembaca layar belum dimuat; semua kolom kosong.")


# ---------------------------------------------------------------- Eir (FR-08)


def _wajib_setuju(nilai: bool) -> bool:
    if nilai is not True:
        raise PydanticCustomError("kustom_setuju", "Persetujuan wajib diberikan sebelum memakai Eir.")
    return nilai


class RingkasanKeluarga(BaseModel):
    """Desain Gambar 2.23, disesuaikan untuk ICU. Ringkasan riwayat dari keluarga yang divalidasi sebelum disimpan.

    Isinya hanya keterangan keluarga dan wajib diperiksa perawat; "Tidak disebutkan" bila topik itu tidak dibahas.
    """

    kronologi: Teks(1, 1000)
    riwayat_penyakit: Teks(1, 1000)
    obat_rutin: Teks(1, 1000)
    alergi: Teks(1, 500)
    informasi_lain: Teks(1, 1000)


class TautanEirResponse(BaseModel):
    token: str = Field(description="Dikirim lewat body POST /eir/sesi.")
    url: str = Field(description="Alamat halaman Eir untuk kode QR. Token ada di fragmen (#t=), tidak tercatat di log.")
    kedaluwarsa: datetime


class BukaSesiEirRequest(SkemaDasar):
    token: str = Field(min_length=1, max_length=500)
    setuju: Annotated[bool, AfterValidator(_wajib_setuju)]
    pengisi: PengisiEir


class SesiEirPath(BaseModel):
    id_sesi: uuid.UUID


class SesiEirDibuatResponse(BaseModel):
    id_sesi: uuid.UUID
    token_sesi: str = Field(description="Dikirim lewat header X-Token-Eir pada pesan berikutnya.")
    kedaluwarsa: datetime
    pesan: str = Field(description="Pertanyaan pertama Eir.")


class PesanEirRequest(SkemaDasar):
    teks: Teks(1, 1000)


class UnggahSuara(BaseModel):
    berkas: FileStorage = Field(description="Rekaman suara (webm, ogg, mp3, m4a, atau wav, maksimal 5 MB).")


class BalasanEirResponse(BaseModel):
    status: StatusSesiEir
    pesan: str = Field(description="Pertanyaan berikutnya atau penutup.")
    jumlah_jawaban: int
    boleh_selesai: bool = Field(description="true bila jawaban sudah cukup untuk menekan Selesai.")
    transkripsi: str | None = Field(None, description="Hasil ubah suara ke teks (khusus mode suara).")


class ItemTranskrip(BaseModel):
    peran: Literal["eir", "pengisi"]
    teks: str
    waktu: datetime


class RingkasanEirResponse(BaseModel):
    id_sesi: uuid.UUID
    id_kunjungan: uuid.UUID
    pengisi: PengisiEir
    status: StatusSesiEir
    waktu_persetujuan: datetime
    waktu_selesai: datetime | None
    tanda_bahaya: str | None = Field(
        description="Informasi penting yang ditandai Eir, misalnya alergi obat atau obat pengencer darah."
    )
    ringkasan: RingkasanKeluarga | None = Field(description="Ringkasan riwayat dari keluarga; wajib diperiksa perawat.")
    transkrip: list[ItemTranskrip]
