"""Alergi dan informasi penting dari keluarga yang harus tetap terlihat selama pasien dirawat (FR-08)."""

from datetime import timedelta

import pytest

from app.models import Kunjungan, SesiEir
from app.models.enums import PengisiEir, Peran, RiskLevel, StatusKunjungan, StatusSesiEir, StatusValidasi
from app.services.informasi_keluarga_service import informasi_keluarga_pasien
from app.utils.waktu import sekarang

ISIAN = {
    "tingkat_kesadaran": "A",
    "oksigen_tambahan": False,
    "tanda_vital": {
        "td_sistolik": 120,
        "td_diastolik": 80,
        "nadi": 82,
        "laju_napas": 18,
        "suhu": 36.8,
        "saturasi": 98,
    },
}


@pytest.fixture
def perawat(masuk):
    return masuk(Peran.PERAWAT)


@pytest.fixture
def buat_sesi(sesi_db):
    def _buat(kunjungan, menit_lalu=30, informasi="Alergi obat", alergi="Amoksisilin, kulit gatal", selesai=True):
        mulai = sekarang() - timedelta(minutes=menit_lalu)
        sesi = SesiEir(
            id_kunjungan=kunjungan.id_kunjungan,
            pengisi=PengisiEir.KELUARGA,
            waktu_persetujuan=mulai,
            status=StatusSesiEir.SELESAI if selesai else StatusSesiEir.BERJALAN,
            tanda_bahaya=informasi,
            ringkasan={"alergi": alergi} if selesai else None,
            waktu_selesai=mulai + timedelta(minutes=5) if selesai else None,
        )
        sesi_db.add(sesi)
        sesi_db.commit()
        return sesi

    return _buat


def _papan(client, header):
    return client.get("/api/v1/daftar-tunggu", headers=header).get_json()["items"]


def test_alergi_tetap_terlihat_setelah_observasi_baru(client, masuk, buat_kunjungan, buat_triase, buat_sesi):
    """Peringatan Eir hilang setelah observasi baru, tetapi alerginya tetap ada di papan dan di hasil penilaian."""
    kunjungan = buat_kunjungan("Lina")
    waktu = sekarang() - timedelta(minutes=40)
    buat_triase(kunjungan, RiskLevel.RENDAH, StatusValidasi.DISETUJUI, waktu=waktu)
    buat_sesi(kunjungan)
    _, header = masuk(Peran.PERAWAT)
    harapan = {"penting": ["Alergi obat"], "alergi": ["Amoksisilin, kulit gatal"], "ringkasan_tersedia": True}
    assert _papan(client, header)[0]["informasi_keluarga"] == harapan

    url = f"/api/v1/kunjungan/{kunjungan.id_kunjungan}/triase"
    detail = client.post(url, json=ISIAN, headers=header).get_json()
    jenis = [p["jenis"] for p in client.get("/api/v1/peringatan", headers=header).get_json()["items"]]
    assert "informasi_penting_eir" not in jenis
    assert detail["informasi_keluarga"] == harapan
    assert _papan(client, header)[0]["informasi_keluarga"] == harapan

    _, header_dokter = masuk(Peran.DOKTER)
    detail = client.get(f"/api/v1/triase/{detail['id_triase']}", headers=header_dokter).get_json()
    assert detail["informasi_keluarga"] == harapan


def test_semua_sesi_digabung_tanpa_duplikat(buat_kunjungan, buat_sesi):
    kunjungan = buat_kunjungan()
    buat_sesi(kunjungan, 60, "Alergi obat; Memakai insulin", "Amoksisilin")
    buat_sesi(kunjungan, 30, "Alergi obat", "Amoksisilin")
    buat_sesi(kunjungan, 10, None, "Tidak ada")
    informasi = informasi_keluarga_pasien([kunjungan])[kunjungan.id_kunjungan]
    assert informasi.penting == ("Alergi obat", "Memakai insulin")
    # Keterangan yang bertentangan ditampilkan semuanya supaya diperiksa ulang.
    assert informasi.alergi == ("Tidak ada", "Amoksisilin")


@pytest.mark.parametrize("alergi", ["Tidak disebutkan", "tidak tahu.", " "])
def test_alergi_yang_tidak_terjawab_tidak_ditampilkan(buat_kunjungan, buat_sesi, alergi):
    kunjungan = buat_kunjungan()
    buat_sesi(kunjungan, informasi=None, alergi=alergi)
    informasi = informasi_keluarga_pasien([kunjungan])[kunjungan.id_kunjungan]
    assert (informasi.penting, informasi.alergi, informasi.ringkasan_tersedia) == ((), (), True)


def test_sesi_yang_belum_selesai_ikut_dibaca(buat_kunjungan, buat_sesi):
    kunjungan = buat_kunjungan()
    buat_sesi(kunjungan, selesai=False)
    informasi = informasi_keluarga_pasien([kunjungan])[kunjungan.id_kunjungan]
    assert (informasi.penting, informasi.alergi) == (("Alergi obat",), ())


def test_hanya_alergi_yang_terbawa_dari_masa_rawat_sebelumnya(buat_kunjungan, buat_sesi, sesi_db):
    lama = buat_kunjungan("Dewi", status=StatusKunjungan.SELESAI)
    buat_sesi(lama, informasi="Alergi obat; Sedang hamil atau baru melahirkan")
    baru = Kunjungan(id_pasien=lama.id_pasien, nomor_bed="ICU-3")
    sesi_db.add(baru)
    sesi_db.commit()
    informasi = informasi_keluarga_pasien([baru])[baru.id_kunjungan]
    assert informasi.penting == ("Alergi obat",)
    assert informasi.alergi == ("Amoksisilin, kulit gatal",)
    assert informasi.ringkasan_tersedia is False


def test_informasi_tidak_tercampur_antar_pasien(client, perawat, buat_kunjungan, buat_sesi):
    lina, agus = buat_kunjungan("Lina"), buat_kunjungan("Agus")
    buat_sesi(lina)
    assert set(informasi_keluarga_pasien([lina, agus])) == {lina.id_kunjungan}
    _, header = perawat
    papan = {i["pasien"]["nama"]: i["informasi_keluarga"] for i in _papan(client, header)}
    assert papan["Agus"] is None
    assert papan["Lina"]["penting"] == ["Alergi obat"]
