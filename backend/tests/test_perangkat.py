"""Perangkat di samping bed (Tahap 8): kelola perangkat, kunci API, penerimaan pengukuran, penilaian sementara,
papan prioritas, peringatan, data untuk Form Observasi, dan perintah CLI."""

import json
import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace

import pytest
from sqlalchemy import func, select

from app.ai.klasifikasi import peluang_banyak
from app.models import LogAudit, Pengguna, PengukuranPerangkat, Perangkat, Triase
from app.models.enums import AksiAudit, JenisPerangkat, Peran, RiskLevel, StatusPengukuran, SumberTandaVital
from app.services.konfigurasi_service import cache_konfigurasi
from app.services.penilaian_perangkat_service import EntriPenilaian, PenilaiPerangkat, RingkasanPerangkat
from app.services.perangkat_service import (
    POLA_KUNCI,
    KunciPerangkatTidakValidError,
    PerangkatService,
    autentikasi,
    buat_kunci,
    hash_kunci,
    saring_pengukuran,
    status_koneksi,
)
from app.services.peringatan_service import PeringatanService
from app.utils.errors import KonflikError
from app.utils.schemas import ItemPengukuran
from app.utils.waktu import sekarang

URL_ADMIN = "/api/v1/admin/perangkat"
URL_KIRIM = "/api/v1/perangkat/pengukuran"


def url_tanda_vital(id_kunjungan) -> str:
    return f"/api/v1/kunjungan/{id_kunjungan}/tanda-vital-perangkat"


@pytest.fixture
def admin(masuk):
    return masuk(Peran.ADMIN)


@pytest.fixture
def perawat(masuk):
    return masuk(Peran.PERAWAT)


@pytest.fixture
def daftarkan(client, admin):
    """Mendaftarkan perangkat lewat API admin dan mengembalikan (data perangkat, kunci)."""
    _, header = admin

    def _daftarkan(nomor_bed: str | None = "ICU-1", nama: str = "Simulator 1", jenis: str = "simulator"):
        respons = client.post(URL_ADMIN, json={"nama": nama, "jenis": jenis, "nomor_bed": nomor_bed}, headers=header)
        assert respons.status_code == 201, respons.get_json()
        isi = respons.get_json()
        return isi["perangkat"], isi["kunci"]

    return _daftarkan


def pengukuran(waktu: datetime | None = None, **nilai) -> dict:
    return {"waktu_ukur": (waktu or sekarang()).isoformat(), **nilai}


def kirim(client, kunci: str, *daftar: dict):
    return client.post(URL_KIRIM, json={"pengukuran": list(daftar)}, headers={"X-Kunci-Perangkat": kunci})


VITAL_BURUK = {"td_sistolik": 88, "td_diastolik": 55, "nadi": 135, "laju_napas": 28, "suhu": 39.4, "saturasi": 89}
VITAL_NORMAL = {"td_sistolik": 122, "td_diastolik": 78, "nadi": 82, "laju_napas": 16, "suhu": 36.8, "saturasi": 98}


# ---------------------------------------------------------------- kunci dan penyaring


def test_kunci_perangkat_acak_dan_hanya_hash_yang_disimpan():
    kunci = buat_kunci()
    assert POLA_KUNCI.fullmatch(kunci.kunci)
    assert kunci.kunci.startswith(f"stp_{kunci.awalan}_")
    assert kunci.hash == hash_kunci(kunci.kunci)
    assert len(kunci.hash) == 64
    assert buat_kunci().kunci != kunci.kunci


def test_status_koneksi():
    waktu = sekarang()
    assert status_koneksi(None, waktu, 120) == "belum_pernah"
    assert status_koneksi(waktu - timedelta(seconds=120), waktu, 120) == "terhubung"
    assert status_koneksi(waktu - timedelta(seconds=121), waktu, 120) == "terputus"


def _item(**nilai) -> ItemPengukuran:
    return ItemPengukuran(waktu_ukur=nilai.pop("waktu", sekarang()), **nilai)


def test_penyaring_membuang_nilai_yang_tidak_masuk_akal():
    hasil = saring_pengukuran(_item(nadi=80, saturasi=0, suhu=Decimal("36.6")), sekarang())
    assert hasil.diterima
    assert hasil.nilai["nadi"] == 80
    assert hasil.nilai["saturasi"] is None
    assert hasil.alasan == ["Saturasi 0,0 di luar rentang 50-100."]

    tertukar = saring_pengukuran(_item(td_sistolik=80, td_diastolik=90, nadi=70), sekarang())
    assert tertukar.nilai["td_sistolik"] is None
    assert tertukar.nilai["td_diastolik"] is None
    assert tertukar.nilai["nadi"] == 70
    assert "Diastolik 90 tidak lebih rendah dari sistolik 80." in tertukar.alasan

    semua_salah = saring_pengukuran(_item(nadi=0, laju_napas=2), sekarang())
    assert not semua_salah.diterima
    assert len(semua_salah.alasan) == 2


def test_penyaring_menolak_waktu_yang_tidak_wajar():
    waktu = sekarang()
    depan = saring_pengukuran(_item(nadi=80, waktu=waktu + timedelta(minutes=3)), waktu)
    assert not depan.diterima
    assert "masa depan" in depan.alasan[0]
    lama = saring_pengukuran(_item(nadi=80, waktu=waktu - timedelta(hours=25)), waktu)
    assert not lama.diterima
    assert "24 jam" in lama.alasan[0]
    assert saring_pengukuran(_item(nadi=80, waktu=waktu + timedelta(minutes=1)), waktu).diterima


@pytest.mark.parametrize(
    ("isi", "pesan"),
    [
        ({"waktu_ukur": "2026-11-12T10:00:00"}, "zona waktu"),
        ({"waktu_ukur": "2026-11-12T10:00:00+07:00"}, "minimal satu"),
    ],
)
def test_item_pengukuran_tidak_valid(isi, pesan):
    with pytest.raises(ValueError, match=pesan):
        ItemPengukuran.model_validate({**isi, **({"nadi": 80} if pesan == "zona waktu" else {})})


def test_autentikasi_kunci(sesi_db, daftarkan):
    data, kunci = daftarkan()
    assert autentikasi(kunci).id_perangkat == uuid.UUID(data["id_perangkat"])
    assert autentikasi(f"  {kunci}  ").id_perangkat == uuid.UUID(data["id_perangkat"])
    for salah in (None, "", "bukan-kunci", kunci[:-1] + ("A" if kunci[-1] != "A" else "B"), "stp_00000000_" + "a" * 32):
        with pytest.raises(KunciPerangkatTidakValidError):
            autentikasi(salah)
    perangkat = sesi_db.get(Perangkat, uuid.UUID(data["id_perangkat"]))
    perangkat.is_active = False
    sesi_db.commit()
    with pytest.raises(KunciPerangkatTidakValidError):
        autentikasi(kunci)


# ---------------------------------------------------------------- kelola perangkat oleh admin


def test_tambah_perangkat_mengirim_kunci_sekali_dan_tercatat_di_audit(client, sesi_db, admin):
    pengguna, header = admin
    respons = client.post(URL_ADMIN, json={"nama": "  Simulator   Bed 3 ", "nomor_bed": "icu-3"}, headers=header)
    assert respons.status_code == 201
    isi = respons.get_json()
    assert POLA_KUNCI.fullmatch(isi["kunci"])
    perangkat = isi["perangkat"]
    assert (perangkat["nama"], perangkat["nomor_bed"], perangkat["jenis"]) == ("Simulator Bed 3", "ICU-3", "simulator")
    assert perangkat["is_active"] is True
    assert perangkat["status_koneksi"] == "belum_pernah"
    assert isi["kunci"].startswith(f"stp_{perangkat['kunci_awalan']}_")

    tersimpan = sesi_db.get(Perangkat, uuid.UUID(perangkat["id_perangkat"]))
    assert tersimpan.kunci_hash == hash_kunci(isi["kunci"])
    assert tersimpan.dibuat_oleh == pengguna.id_pengguna
    log = sesi_db.scalar(select(LogAudit).where(LogAudit.aksi == AksiAudit.TAMBAH_PERANGKAT))
    assert "nomor_bed=ICU-3" in log.catatan
    assert "jenis=simulator" in log.catatan
    assert isi["kunci"] not in log.catatan

    daftar = client.get(URL_ADMIN, headers=header).get_json()["items"]
    assert [p["id_perangkat"] for p in daftar] == [perangkat["id_perangkat"]]
    assert "kunci" not in daftar[0]


def test_hanya_admin_yang_mengelola_perangkat(client, perawat):
    _, header = perawat
    assert client.get(URL_ADMIN, headers=header).status_code == 403
    assert client.post(URL_ADMIN, json={"nama": "X"}, headers=header).status_code == 403


def test_satu_bed_hanya_untuk_satu_perangkat_aktif(client, admin, daftarkan):
    _, header = admin
    data, _ = daftarkan("ICU-2")
    bentrok = client.post(URL_ADMIN, json={"nama": "Kedua", "nomor_bed": "ICU-2"}, headers=header)
    assert bentrok.status_code == 409
    assert "ICU-2" in bentrok.get_json()["detail"]

    nonaktif = client.patch(f"{URL_ADMIN}/{data['id_perangkat']}", json={"is_active": False}, headers=header)
    assert nonaktif.status_code == 200
    kedua = client.post(URL_ADMIN, json={"nama": "Kedua", "nomor_bed": "ICU-2"}, headers=header)
    assert kedua.status_code == 201

    aktif_lagi = client.patch(f"{URL_ADMIN}/{data['id_perangkat']}", json={"is_active": True}, headers=header)
    assert aktif_lagi.status_code == 409
    pindah = client.patch(f"{URL_ADMIN}/{data['id_perangkat']}", json={"nomor_bed": "ICU-9"}, headers=header)
    assert pindah.status_code == 200
    assert (
        client.patch(f"{URL_ADMIN}/{data['id_perangkat']}", json={"is_active": True}, headers=header).status_code == 200
    )


def test_ubah_perangkat_dan_buat_ulang_kunci(client, sesi_db, admin, daftarkan):
    _, header = admin
    data, kunci_lama = daftarkan("ICU-4")
    url = f"{URL_ADMIN}/{data['id_perangkat']}"

    ubah = client.patch(url, json={"nama": "ESP32 Bed 5", "jenis": "esp32", "nomor_bed": "ICU-5"}, headers=header)
    assert ubah.status_code == 200
    assert ubah.get_json()["kunci"] is None
    assert ubah.get_json()["perangkat"]["nomor_bed"] == "ICU-5"
    log = sesi_db.scalar(select(LogAudit).where(LogAudit.aksi == AksiAudit.UBAH_PERANGKAT))
    assert "nomor_bed: ICU-4 -> ICU-5" in log.catatan
    assert "jenis: simulator -> esp32" in log.catatan

    lepas = client.patch(url, json={"nomor_bed": None}, headers=header)
    assert lepas.get_json()["perangkat"]["nomor_bed"] is None
    assert client.patch(url, json={"nomor_bed": ""}, headers=header).status_code == 200

    baru = client.patch(url, json={"buat_ulang_kunci": True}, headers=header).get_json()
    assert baru["kunci"] != kunci_lama
    with pytest.raises(KunciPerangkatTidakValidError):
        autentikasi(kunci_lama)
    assert autentikasi(baru["kunci"]).id_perangkat == uuid.UUID(data["id_perangkat"])

    client.patch(url, json={"is_active": False}, headers=header)
    client.patch(url, json={"is_active": True}, headers=header)
    aksi = sesi_db.scalars(select(LogAudit.aksi).order_by(LogAudit.waktu, LogAudit.id_log)).all()
    assert AksiAudit.BUAT_ULANG_KUNCI_PERANGKAT in aksi
    assert AksiAudit.NONAKTIFKAN_PERANGKAT in aksi
    assert AksiAudit.AKTIFKAN_PERANGKAT in aksi


def test_ubah_perangkat_tidak_valid(client, admin, daftarkan):
    _, header = admin
    data, _ = daftarkan()
    url = f"{URL_ADMIN}/{data['id_perangkat']}"
    assert client.patch(url, json={}, headers=header).status_code == 422
    assert client.patch(url, json={"nomor_bed": "ICU 1!"}, headers=header).status_code == 422
    assert client.patch(f"{URL_ADMIN}/{uuid.uuid4()}", json={"nama": "X"}, headers=header).status_code == 404
    assert client.post(URL_ADMIN, json={"nama": "  "}, headers=header).status_code == 422


def test_pesan_konflik_dari_basis_data():
    def galat(nama):
        return SimpleNamespace(orig=SimpleNamespace(diag=SimpleNamespace(constraint_name=nama)))

    assert "ICU-1" in PerangkatService._konflik(galat("uq_perangkat_bed_aktif"), "ICU-1").detail
    assert "bentrok" in PerangkatService._konflik(galat("uq_perangkat_kunci_awalan"), None).detail
    assert isinstance(PerangkatService._konflik(SimpleNamespace(orig=None), "ICU-1"), KonflikError)


# ---------------------------------------------------------------- menerima pengukuran


def test_pengukuran_masuk_ke_pasien_di_bed(client, sesi_db, daftarkan, buat_kunjungan):
    kunjungan = buat_kunjungan("Budi", nomor_bed="ICU-1")
    data, kunci = daftarkan("ICU-1")
    waktu = sekarang()
    respons = kirim(
        client,
        kunci,
        pengukuran(waktu - timedelta(seconds=10), **VITAL_NORMAL),
        pengukuran(waktu, nadi=84, saturasi=0),
        pengukuran(waktu, nadi=0, laju_napas=1),
    )
    assert respons.status_code == 200
    isi = respons.get_json()
    assert (isi["diterima"], isi["ditolak"], isi["diabaikan"]) == (2, 1, 0)
    assert isi["nomor_bed"] == "ICU-1"
    assert isi["id_kunjungan"] == str(kunjungan.id_kunjungan)
    assert "1 pengukuran ditolak" in isi["pesan"]

    baris = sesi_db.scalars(select(PengukuranPerangkat).order_by(PengukuranPerangkat.id_pengukuran)).all()
    assert [b.status for b in baris] == [StatusPengukuran.DITERIMA, StatusPengukuran.DITERIMA, StatusPengukuran.DITOLAK]
    assert baris[0].suhu == Decimal("36.8")
    assert baris[0].alasan is None
    assert baris[1].saturasi is None
    assert baris[1].nadi == 84
    assert "Saturasi" in baris[1].alasan
    assert all(b.id_kunjungan == kunjungan.id_kunjungan for b in baris)
    assert sesi_db.get(Perangkat, uuid.UUID(data["id_perangkat"])).terakhir_terlihat is not None


def test_pengukuran_diabaikan_bila_bed_kosong_atau_belum_dipasangkan(client, sesi_db, daftarkan, buat_kunjungan):
    _, kunci_kosong = daftarkan("ICU-6")
    kosong = kirim(client, kunci_kosong, pengukuran(nadi=80)).get_json()
    assert (kosong["diterima"], kosong["diabaikan"], kosong["id_kunjungan"]) == (0, 1, None)
    assert "ICU-6 sedang kosong" in kosong["pesan"]

    _, kunci_lepas = daftarkan(None, nama="Cadangan")
    lepas = kirim(client, kunci_lepas, pengukuran(nadi=80), pengukuran(nadi=81)).get_json()
    assert (lepas["diabaikan"], lepas["nomor_bed"]) == (2, None)
    assert "belum dipasangkan" in lepas["pesan"]

    # Pasien yang sudah keluar ICU tidak lagi menerima data dari bed itu.
    buat_kunjungan("Lama", nomor_bed="ICU-6", status="selesai")
    assert kirim(client, kunci_kosong, pengukuran(nadi=80)).get_json()["diabaikan"] == 1
    assert sesi_db.scalar(select(func.count()).select_from(PengukuranPerangkat)) == 0


def test_kiriman_perangkat_ditolak(client, app, monkeypatch, daftarkan, buat_kunjungan):
    buat_kunjungan(nomor_bed="ICU-1")
    _, kunci = daftarkan("ICU-1")
    assert client.post(URL_KIRIM, json={"pengukuran": [pengukuran(nadi=80)]}).status_code == 401
    salah = kirim(client, "stp_12345678_" + "x" * 32, pengukuran(nadi=80))
    assert salah.status_code == 401
    assert salah.get_json()["title"] == "Kunci perangkat tidak valid"

    assert kirim(client, kunci).status_code == 422
    assert kirim(client, kunci, *[pengukuran(nadi=80)] * 61).status_code == 422
    assert kirim(client, kunci, {"waktu_ukur": "2026-11-12T10:00:00", "nadi": 80}).status_code == 422
    assert kirim(client, kunci, pengukuran(nadi=1000)).status_code == 422

    monkeypatch.setitem(app.config, "BATAS_PENGUKURAN_PERANGKAT", "2 per 1 minute")
    assert kirim(client, kunci, pengukuran(nadi=80)).status_code == 200
    assert kirim(client, kunci, pengukuran(nadi=80)).status_code == 200
    batas = kirim(client, kunci, pengukuran(nadi=80))
    assert batas.status_code == 429
    assert int(batas.headers["Retry-After"]) >= 1


# ---------------------------------------------------------------- ringkasan dan penilaian sementara


def test_tanda_vital_perangkat_untuk_form_observasi(client, perawat, daftarkan, buat_kunjungan, buat_triase):
    kunjungan = buat_kunjungan("Citra", nomor_bed="ICU-2")
    _, header = perawat
    tanpa = client.get(url_tanda_vital(kunjungan.id_kunjungan), headers=header).get_json()
    assert tanpa == {"perangkat": None, "terkini": None, "penilaian": None, "tren": []}

    _, kunci = daftarkan("ICU-2")
    waktu = sekarang()
    kirim(
        client,
        kunci,
        pengukuran(waktu - timedelta(minutes=30), nadi=70, saturasi=97),
        pengukuran(waktu - timedelta(minutes=8), nadi=200),
        pengukuran(waktu - timedelta(minutes=2), nadi=100, saturasi=Decimal("95.2"), suhu=Decimal("37.4")),
        pengukuran(waktu - timedelta(minutes=1), nadi=110, saturasi=96, suhu=Decimal("37.6")),
        pengukuran(waktu, nadi=120, saturasi=97),
    )
    isi = client.get(url_tanda_vital(kunjungan.id_kunjungan), headers=header).get_json()
    assert isi["perangkat"]["status_koneksi"] == "terhubung"
    terkini = isi["terkini"]
    # Median dalam 5 menit terakhir; data menit ke-8 dan ke-30 tidak ikut.
    assert (terkini["nadi"], terkini["saturasi"], terkini["suhu"]) == (110, 96.0, 37.5)
    assert terkini["td_sistolik"] is None
    assert terkini["jumlah_pengukuran"] == 3
    # Belum pernah diobservasi perawat, jadi belum ada penilaian sementara.
    assert isi["penilaian"] is None
    assert len(isi["tren"]) == 5
    assert isi["tren"][0]["nadi"] == 70
    assert [t["waktu"] for t in isi["tren"]] == sorted(t["waktu"] for t in isi["tren"])

    buat_triase(kunjungan, RiskLevel.RENDAH)
    penilaian = client.get(url_tanda_vital(kunjungan.id_kunjungan), headers=header).get_json()["penilaian"]
    assert penilaian["kolom_dari_observasi"] == ["td_sistolik", "td_diastolik", "laju_napas"]
    assert penilaian["lebih_tinggi"] is (penilaian["risk_level"] != "rendah")


def test_tanda_vital_perangkat_tidak_ditemukan_dan_peran(client, masuk, buat_kunjungan):
    _, header = masuk(Peran.DOKTER)
    assert client.get(url_tanda_vital(uuid.uuid4()), headers=header).status_code == 404
    kunjungan = buat_kunjungan()
    assert client.get(url_tanda_vital(kunjungan.id_kunjungan), headers=header).status_code == 200
    _, header_admin = masuk(Peran.ADMIN)
    assert client.get(url_tanda_vital(kunjungan.id_kunjungan), headers=header_admin).status_code == 403


def test_papan_dan_peringatan_saat_perangkat_menunjukkan_perburukan(
    app, client, perawat, daftarkan, buat_kunjungan, buat_triase
):
    waktu = sekarang()
    stabil = buat_kunjungan("Stabil", nomor_bed="ICU-1")
    memburuk = buat_kunjungan("Memburuk", nomor_bed="ICU-3")
    buat_triase(stabil, RiskLevel.TINGGI, waktu=waktu - timedelta(minutes=5))
    buat_triase(memburuk, RiskLevel.RENDAH, waktu=waktu - timedelta(minutes=5))
    _, kunci = daftarkan("ICU-3")
    kirim(client, kunci, *[pengukuran(waktu - timedelta(seconds=10 * i), **VITAL_BURUK) for i in range(3)])

    _, header = perawat
    items = client.get("/api/v1/daftar-tunggu", headers=header).get_json()["items"]
    assert [i["pasien"]["nama"] for i in items] == ["Memburuk", "Stabil"]
    atas = items[0]
    assert atas["perangkat"]["status_koneksi"] == "terhubung"
    penilaian = atas["penilaian_perangkat"]
    assert penilaian["risk_level"] == "kritis"
    assert penilaian["lebih_tinggi"] is True
    assert penilaian["skor_news2"] >= 7
    assert penilaian["kolom_dari_observasi"] == []
    assert penilaian["peluang_perburukan"] is not None
    assert items[1]["perangkat"] is None
    assert items[1]["penilaian_perangkat"] is None
    # Triase terakhir tetap observasi resmi perawat; perangkat tidak membuat observasi.
    assert atas["triase_terakhir"]["risk_level"] == "rendah"

    peringatan = client.get("/api/v1/peringatan", headers=header).get_json()["items"]
    [perburukan] = [p for p in peringatan if p["jenis"] == "perburukan_perangkat"]
    assert perburukan["pasien"]["nama"] == "Memburuk"
    assert perburukan["risk_level"] == "kritis"
    assert "Lakukan observasi ulang" in perburukan["alasan"]
    assert peringatan[0]["jenis"] in ("menunggu_persetujuan", "perburukan_perangkat")


def test_perangkat_terputus(app, client, sesi_db, perawat, daftarkan, buat_kunjungan, buat_triase):
    kunjungan = buat_kunjungan("Dewi", nomor_bed="ICU-7")
    buat_triase(kunjungan, RiskLevel.SEDANG)
    data, kunci = daftarkan("ICU-7")
    kirim(client, kunci, pengukuran(nadi=80))
    perangkat = sesi_db.get(Perangkat, uuid.UUID(data["id_perangkat"]))
    perangkat.terakhir_terlihat = sekarang() - timedelta(minutes=10)
    sesi_db.commit()

    _, header = perawat
    [item] = client.get("/api/v1/daftar-tunggu", headers=header).get_json()["items"]
    assert item["perangkat"]["status_koneksi"] == "terputus"
    peringatan = client.get("/api/v1/peringatan", headers=header).get_json()["items"]
    [terputus] = [p for p in peringatan if p["jenis"] == "perangkat_terputus"]
    assert terputus["id_triase"] == item["triase_terakhir"]["id_triase"]
    assert terputus["risk_level"] == "sedang"
    assert "10 menit lalu" in terputus["alasan"]
    assert "ICU-7" in terputus["alasan"]

    # Pasien yang sedang tindakan tidak memicu peringatan perangkat.
    kunjungan.status = "ditangani"
    sesi_db.commit()
    with app.app_context():
        jenis = [p.jenis for p in PeringatanService(cache_konfigurasi().ambil()).kumpulkan(sekarang())]
    assert "perangkat_terputus" not in jenis


def test_tanda_vital_terakhir_di_kartu_papan(client, sesi_db, perawat, daftarkan, buat_kunjungan, buat_triase):
    """Tahap 9: angka di kartu papan diambil dari median perangkat 5 menit terakhir bila ada, kalau tidak dari
    observasi terakhir. Kolom yang tidak diukur perangkat tidak diisi dari observasi."""
    waktu = sekarang()
    belum = buat_kunjungan("Belum", nomor_bed="ICU-4")
    belum_alat = buat_kunjungan("Belum alat", nomor_bed="ICU-5")
    observasi = buat_kunjungan("Observasi", nomor_bed="ICU-6")
    alat = buat_kunjungan("Alat", nomor_bed="ICU-7")
    lama = buat_kunjungan("Lama", nomor_bed="ICU-8")
    triase = buat_triase(observasi, RiskLevel.SEDANG, waktu=waktu - timedelta(minutes=20))
    triase.nadi, triase.suhu = 96, Decimal("37.9")
    sesi_db.commit()
    buat_triase(alat, RiskLevel.RENDAH, waktu=waktu - timedelta(minutes=30))
    buat_triase(lama, RiskLevel.RENDAH, waktu=waktu - timedelta(minutes=40))
    _, kunci_alat = daftarkan("ICU-7", nama="Oksimeter ICU-7")
    _, kunci_lama = daftarkan("ICU-8", nama="Simulator ICU-8")
    _, kunci_belum = daftarkan("ICU-5", nama="Simulator ICU-5")
    kirim(
        client,
        kunci_alat,
        pengukuran(waktu - timedelta(minutes=2), nadi=104, saturasi=93),
        pengukuran(waktu - timedelta(minutes=1), nadi=110, saturasi=Decimal("92.5")),
        pengukuran(waktu, nadi=118, saturasi=92),
    )
    # Data ICU-8 sudah lewat jendela 5 menit, jadi kartunya kembali memakai observasi.
    kirim(client, kunci_lama, pengukuran(waktu - timedelta(minutes=9), **VITAL_BURUK))
    kirim(client, kunci_belum, pengukuran(waktu, **VITAL_NORMAL))

    _, header = perawat
    respons = client.get("/api/v1/daftar-tunggu", headers=header).get_json()["items"]
    items = {i["pasien"]["nama"]: i for i in respons}
    assert items["Belum"]["tanda_vital_terakhir"] is None
    assert belum.nomor_bed == "ICU-4"

    dari_observasi = items["Observasi"]["tanda_vital_terakhir"]
    assert dari_observasi == {
        "sumber": "observasi",
        "waktu": items["Observasi"]["triase_terakhir"]["waktu_triase"],
        "td_sistolik": 120,
        "td_diastolik": 80,
        "nadi": 96,
        "laju_napas": 18,
        "suhu": 37.9,
        "saturasi": 98.0,
    }
    assert observasi.nomor_bed == "ICU-6"

    dari_alat = items["Alat"]["tanda_vital_terakhir"]
    assert dari_alat["sumber"] == "perangkat"
    assert (dari_alat["nadi"], dari_alat["saturasi"]) == (110, 92.5)
    assert [dari_alat[k] for k in ("td_sistolik", "td_diastolik", "laju_napas", "suhu")] == [None] * 4
    selisih = datetime.fromisoformat(dari_alat["waktu"].replace("Z", "+00:00")) - waktu
    assert abs(selisih) < timedelta(seconds=1)
    assert alat.nomor_bed == "ICU-7"

    assert items["Lama"]["tanda_vital_terakhir"]["sumber"] == "observasi"
    assert items["Lama"]["tanda_vital_terakhir"]["nadi"] == 80
    assert lama.nomor_bed == "ICU-8"

    # Pasien yang belum dinilai tetap mendapat angka dari perangkat, tapi tanpa penilaian sementara.
    dari_alat_belum = items["Belum alat"]["tanda_vital_terakhir"]
    assert dari_alat_belum["sumber"] == "perangkat"
    assert dari_alat_belum["td_sistolik"] == 122
    assert items["Belum alat"]["penilaian_perangkat"] is None
    assert belum_alat.nomor_bed == "ICU-5"


def _ringkasan(**nilai) -> RingkasanPerangkat:
    waktu = sekarang()
    lengkap = dict.fromkeys(("td_sistolik", "td_diastolik", "nadi", "laju_napas", "suhu", "saturasi"))
    return RingkasanPerangkat(nilai={**lengkap, **nilai}, waktu_awal=waktu, waktu_akhir=waktu, jumlah=1)


def test_penilaian_sementara_tanpa_model_memakai_news2(app, buat_kunjungan, buat_triase):
    kunjungan = buat_kunjungan(nomor_bed="ICU-1")
    triase = buat_triase(kunjungan, RiskLevel.RENDAH)
    with app.app_context():
        penilai = PenilaiPerangkat(cache_konfigurasi().ambil(), None, 5, 60, 120)
        hasil = penilai.nilai(
            [EntriPenilaian(kunjungan, kunjungan.pasien, triase)],
            {kunjungan.id_kunjungan: _ringkasan(nadi=135, laju_napas=28, saturasi=Decimal("89.0"))},
            sekarang().date(),
        )[kunjungan.id_kunjungan]
    assert hasil.peluang is None
    # Nadi 135 (3), napas 28 (3), saturasi 89 (3); sisanya dari observasi yang normal.
    assert hasil.skor_news2 == 9
    assert hasil.risk_level == RiskLevel.KRITIS
    assert hasil.lebih_tinggi
    assert hasil.kolom_dari_observasi == ("td_sistolik", "td_diastolik", "suhu")
    with app.app_context():
        assert penilai.nilai([EntriPenilaian(kunjungan, kunjungan.pasien, None)], {}, sekarang().date()) == {}


def test_peluang_banyak_aman_bila_model_gagal(app):
    assert peluang_banyak(None, []) == []
    rusak = SimpleNamespace(prep=SimpleNamespace(transform=lambda _x: (_ for _ in ()).throw(RuntimeError("rusak"))))
    data = [SimpleNamespace(baris_model=dict)]
    assert peluang_banyak(rusak, data) == [None]


# ---------------------------------------------------------------- sumber tanda vital di observasi


def _observasi(**tambahan) -> dict:
    return {
        "tingkat_kesadaran": "A",
        "oksigen_tambahan": False,
        "tanda_vital": {
            "td_sistolik": 120,
            "td_diastolik": 80,
            "nadi": 80,
            "laju_napas": 16,
            "suhu": 36.8,
            "saturasi": 98,
        },
        **tambahan,
    }


def test_observasi_dari_perangkat_mencatat_sumbernya(client, sesi_db, perawat, daftarkan, buat_kunjungan):
    kunjungan = buat_kunjungan(nomor_bed="ICU-8")
    _, header = perawat
    url = f"/api/v1/kunjungan/{kunjungan.id_kunjungan}/triase"

    tanpa_alat = client.post(url, json=_observasi(kolom_perangkat=["nadi"]), headers=header)
    assert tanpa_alat.status_code == 422
    assert tanpa_alat.get_json()["errors"][0]["field"] == "kolom_perangkat"

    daftarkan("ICU-8")
    semua = ["td_sistolik", "td_diastolik", "nadi", "laju_napas", "suhu", "saturasi"]
    penuh = client.post(url, json=_observasi(kolom_perangkat=semua), headers=header)
    assert penuh.status_code == 201
    assert penuh.get_json()["sumber_tanda_vital"] == "perangkat"
    sebagian = client.post(url, json=_observasi(kolom_perangkat=["nadi", "saturasi"]), headers=header)
    assert sebagian.get_json()["sumber_tanda_vital"] == "campuran"
    manual = client.post(url, json=_observasi(), headers=header)
    assert manual.get_json()["sumber_tanda_vital"] == "manual"
    # Klien hasil generate mengirim null bila kolom ini tidak diisi.
    kosong = client.post(url, json=_observasi(kolom_perangkat=None), headers=header)
    assert kosong.status_code == 201
    assert kosong.get_json()["sumber_tanda_vital"] == "manual"
    assert client.post(url, json=_observasi(kolom_perangkat=["nadi", "nadi"]), headers=header).status_code == 422
    assert client.post(url, json=_observasi(kolom_perangkat=["keluhan"]), headers=header).status_code == 422

    sumber = sesi_db.scalars(select(Triase.sumber_tanda_vital).order_by(Triase.waktu_triase)).all()
    assert sumber == [
        SumberTandaVital.PERANGKAT,
        SumberTandaVital.CAMPURAN,
        SumberTandaVital.MANUAL,
        SumberTandaVital.MANUAL,
    ]


# ---------------------------------------------------------------- perintah CLI


def test_seed_perangkat(app, sesi_db, tmp_path, buat_pengguna):
    runner = app.test_cli_runner()
    berkas = tmp_path / "kunci.json"
    tanpa_admin = runner.invoke(args=["seed-perangkat", "--keluaran", str(berkas)])
    assert tanpa_admin.exit_code != 0
    assert "seed-demo" in tanpa_admin.output

    admin = buat_pengguna(Peran.ADMIN, email="admin@smarttriage.demo")
    lain = Perangkat(
        nama="Alat lain", jenis=JenisPerangkat.ESP32, nomor_bed="ICU-8", kunci_awalan="aaaa0000",
        kunci_hash="0" * 64, dibuat_oleh=admin.id_pengguna,
    )  # fmt: skip
    sesi_db.add(lain)
    sesi_db.commit()

    hasil = runner.invoke(args=["seed-perangkat", "--keluaran", str(berkas)])
    assert hasil.exit_code == 0, hasil.output
    assert "Lewati Simulator ICU-8" in hasil.output
    isi = json.loads(berkas.read_text())["perangkat"]
    assert [p["nomor_bed"] for p in isi] == [f"ICU-{i}" for i in range(1, 8)]
    with app.app_context():
        assert autentikasi(isi[0]["kunci"]).nomor_bed == "ICU-1"

    ulang = runner.invoke(args=["seed-perangkat", "--keluaran", str(berkas)])
    assert ulang.exit_code == 0
    assert ulang.output.count("dibuat ulang") == 7
    with app.app_context(), pytest.raises(KunciPerangkatTidakValidError):
        autentikasi(isi[0]["kunci"])
    assert sesi_db.scalar(select(func.count()).select_from(Perangkat)) == 8


def test_seed_perangkat_menulis_berkas_bawaan(app, monkeypatch, tmp_path, buat_pengguna):
    buat_pengguna(Peran.ADMIN, email="admin@smarttriage.demo")
    monkeypatch.setattr("app.cli.berkas_kunci_bawaan", lambda: tmp_path / "simulator" / "perangkat-demo.json")
    hasil = app.test_cli_runner().invoke(args=["seed-perangkat"])
    assert hasil.exit_code == 0, hasil.output
    assert len(json.loads((tmp_path / "simulator" / "perangkat-demo.json").read_text())["perangkat"]) == 8


def test_berkas_kunci_bawaan_di_folder_simulator(app):
    from app.cli import berkas_kunci_bawaan

    with app.app_context():
        assert berkas_kunci_bawaan().parts[-2:] == ("simulator", "perangkat-demo.json")


def test_bersihkan_pengukuran(app, client, sesi_db, daftarkan, buat_kunjungan):
    buat_kunjungan(nomor_bed="ICU-1")
    _, kunci = daftarkan("ICU-1")
    waktu = sekarang()
    kirim(client, kunci, pengukuran(waktu, nadi=80), pengukuran(waktu - timedelta(hours=20), nadi=81))
    lama = sesi_db.scalars(select(PengukuranPerangkat).where(PengukuranPerangkat.nadi == 81)).one()
    lama.waktu_ukur = datetime.now(UTC) - timedelta(days=8)
    sesi_db.commit()

    runner = app.test_cli_runner()
    hasil = runner.invoke(args=["bersihkan-pengukuran"])
    assert hasil.exit_code == 0, hasil.output
    assert "1 pengukuran yang lebih lama dari 7 hari dihapus" in hasil.output
    assert runner.invoke(args=["bersihkan-pengukuran", "--hari", "1"]).output.startswith("0 pengukuran")
    assert sesi_db.scalar(select(func.count()).select_from(PengukuranPerangkat)) == 1
    assert sesi_db.scalar(select(func.count()).select_from(Pengguna)) >= 1


# ---------------------------------------------------------------- jalur cadangan


def test_bentrok_bed_dari_basis_data_tetap_409(client, monkeypatch, admin, daftarkan):
    """Pemeriksaan awal dilewati supaya indeks unik basis data yang menolak, seperti dua request bersamaan."""
    _, header = admin
    daftarkan("ICU-1")
    data, _ = daftarkan("ICU-2", nama="Kedua")
    monkeypatch.setattr(PerangkatService, "_bed_kosong", staticmethod(lambda *_a, **_k: None))
    tambah = client.post(URL_ADMIN, json={"nama": "Ketiga", "nomor_bed": "ICU-1"}, headers=header)
    assert tambah.status_code == 409
    assert "ICU-1" in tambah.get_json()["detail"]
    ubah = client.patch(f"{URL_ADMIN}/{data['id_perangkat']}", json={"nomor_bed": "ICU-1"}, headers=header)
    assert ubah.status_code == 409
    assert "ICU-1" in ubah.get_json()["detail"]


def test_galat_lain_saat_menyimpan_digulung_balik(app, sesi_db, monkeypatch, admin, daftarkan, buat_kunjungan):
    from app.services import perangkat_service
    from app.services.perangkat_service import PenerimaPengukuran
    from app.utils.schemas import PengukuranRequest, PerangkatPatch, PerangkatRequest

    buat_kunjungan(nomor_bed="ICU-1")
    data, _ = daftarkan("ICU-1")
    pengguna, _ = admin
    perangkat = sesi_db.get(Perangkat, uuid.UUID(data["id_perangkat"]))

    def rusak(*_args, **_kwargs):
        raise RuntimeError("rusak")

    monkeypatch.setattr(perangkat_service, "saring_pengukuran", rusak)
    with pytest.raises(RuntimeError):
        PenerimaPengukuran().terima(
            perangkat, PengukuranRequest.model_validate({"pengukuran": [pengukuran(nadi=80)]}), sekarang()
        )
    monkeypatch.setattr(perangkat_service, "buat_kunci", rusak)
    with pytest.raises(RuntimeError):
        PerangkatService().tambah(PerangkatRequest(nama="Gagal"), pengguna)
    with pytest.raises(RuntimeError):
        PerangkatService().ubah(perangkat.id_perangkat, PerangkatPatch(buat_ulang_kunci=True), pengguna)
    assert sesi_db.scalar(select(func.count()).select_from(PengukuranPerangkat)) == 0


def test_tanpa_pembatas_dan_tanpa_kunjungan(app, client, monkeypatch, daftarkan, buat_kunjungan):
    from app.extensions import limiter

    buat_kunjungan(nomor_bed="ICU-1")
    _, kunci = daftarkan("ICU-1")
    monkeypatch.setitem(app.config, "BATAS_PENGUKURAN_PERANGKAT", "1 per 1 minute")
    monkeypatch.setattr(limiter, "enabled", False)
    assert kirim(client, kunci, pengukuran(nadi=80)).status_code == 200
    assert kirim(client, kunci, pengukuran(nadi=80)).status_code == 200
    with app.app_context():
        assert PenilaiPerangkat(cache_konfigurasi().ambil(), None, 5, 60, 120).ringkas([], sekarang()) == {}


def test_pasien_tindakan_tidak_memicu_peringatan_perburukan(
    app, client, sesi_db, daftarkan, buat_kunjungan, buat_triase
):
    kunjungan = buat_kunjungan(nomor_bed="ICU-3")
    buat_triase(kunjungan, RiskLevel.RENDAH)
    _, kunci = daftarkan("ICU-3")
    kirim(client, kunci, pengukuran(**VITAL_BURUK))
    kunjungan.status = "ditangani"
    sesi_db.commit()
    with app.app_context():
        jenis = [p.jenis for p in PeringatanService(cache_konfigurasi().ambil()).kumpulkan(sekarang())]
    assert "perburukan_perangkat" not in jenis
