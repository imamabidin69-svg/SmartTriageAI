"""Simulator perangkat (Tahap 8): skenario, putar ulang PhysioNet, pengirim HTTP, argumen, dan kontrak dengan API."""

import json
import random
import threading
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import ClassVar

import pytest

from app.models.enums import Peran
from simulator import jalankan as modul_jalankan
from simulator import skenario as modul_skenario
from simulator.jalankan import (
    PerangkatSimulasi,
    argumen,
    baca_berkas_kunci,
    jalankan,
    kirim_satu_putaran,
    ringkas_nilai,
    susun_perangkat,
    utama,
)
from simulator.pengirim import KirimGagalError, PengirimHttp
from simulator.skenario import KOLOM, NORMAL, DataPhysionetTidakSesuaiError, PutarPhysionet, Skenario

# ---------------------------------------------------------------- skenario


def _skenario(nama: str, seed: int = 1) -> Skenario:
    return Skenario(nama, random.Random(seed))  # noqa: S311


def test_skenario_tidak_dikenal():
    with pytest.raises(ValueError, match="tidak dikenal"):
        _skenario("terbang")


def test_skenario_stabil_dekat_nilai_normal():
    for menit in (0, 30, 500):
        nilai = _skenario("stabil", menit).nilai(menit)
        assert set(nilai) == set(KOLOM)
        assert abs(nilai["nadi"] - NORMAL["nadi"]) <= 10
        assert abs(nilai["suhu"] - NORMAL["suhu"]) <= 0.4
        assert nilai["saturasi"] <= 100
        assert isinstance(nilai["nadi"], int)


def test_skenario_memburuk_bergerak_ke_arah_sepsis(monkeypatch):
    monkeypatch.setattr(modul_skenario, "DERAU", dict.fromkeys(KOLOM, 0))
    s = _skenario("memburuk")
    awal, tengah, akhir, lewat = s.nilai(0), s.nilai(90), s.nilai(120), s.nilai(500)
    assert awal == {**NORMAL, "saturasi": 98.0}
    # Menit 90 tepat di tengah titik 60 dan 120.
    assert tengah["nadi"] == round((106 + 132) / 2)
    assert akhir["td_sistolik"] == 86
    assert akhir["suhu"] == 39.3
    assert lewat == akhir
    assert s.nilai(-5) == awal


def test_skenario_lain_dan_artefak(monkeypatch):
    monkeypatch.setattr(modul_skenario, "DERAU", dict.fromkeys(KOLOM, 0))
    assert _skenario("syok").nilai(30)["td_sistolik"] == 74
    assert _skenario("hipoksia").nilai(40)["saturasi"] == 86
    assert _skenario("pulih").nilai(120) == {**NORMAL, "saturasi": 98.0}
    monkeypatch.setattr(modul_skenario, "PELUANG_ARTEFAK", 1.0)
    artefak = [_skenario("artefak", seed).nilai(0) for seed in range(20)]
    assert any(n["saturasi"] == 0 or n["nadi"] == 0 or n["laju_napas"] == 0 for n in artefak)


def test_nilai_dirapikan():
    rapi = modul_skenario._rapikan({"saturasi": 101.4, "nadi": -3.2, "suhu": 36.84})
    assert rapi == {"saturasi": 100.0, "nadi": 0, "suhu": 36.8}


# ---------------------------------------------------------------- PhysioNet


def _psv(tmp_path, baris: list[str], kepala: str = "HR|O2Sat|Temp|SBP|DBP|Resp|SepsisLabel"):
    berkas = tmp_path / "p000001.psv"
    berkas.write_text("\n".join([kepala, *baris]) + "\n", encoding="utf-8")
    return berkas


def test_putar_physionet_forward_fill(tmp_path):
    berkas = _psv(tmp_path, ["NaN|NaN|NaN|NaN|NaN|NaN|0", "88|97|36.9|120|NaN|18|0", "95|NaN|37.4|NaN|70|20|0"])
    putar = PutarPhysionet.dari_berkas(berkas)
    assert len(putar.baris) == 2
    assert putar.nilai(0) == {"td_sistolik": 120, "nadi": 88, "laju_napas": 18, "suhu": 36.9, "saturasi": 97.0}
    assert putar.nilai(61) == {
        "td_sistolik": 120,
        "td_diastolik": 70,
        "nadi": 95,
        "laju_napas": 20,
        "suhu": 37.4,
        "saturasi": 97.0,
    }
    assert putar.nilai(10_000) == putar.nilai(61)


def test_putar_physionet_tidak_sesuai(tmp_path):
    with pytest.raises(DataPhysionetTidakSesuaiError, match="Kolom"):
        PutarPhysionet.dari_berkas(_psv(tmp_path, ["80|97"], kepala="HR|O2Sat"))
    with pytest.raises(DataPhysionetTidakSesuaiError, match="Tidak ada"):
        PutarPhysionet.dari_berkas(_psv(tmp_path, ["NaN|NaN|NaN|NaN|NaN|NaN|0"]))


# ---------------------------------------------------------------- pengirim HTTP


class _Penangan(BaseHTTPRequestHandler):
    respons: ClassVar[tuple[int, str, bytes]] = (200, "application/json", b'{"diterima": 1}')
    diterima: ClassVar[list[dict]] = []

    def do_POST(self):
        panjang = int(self.headers["Content-Length"])
        _Penangan.diterima.append(
            {"kunci": self.headers["X-Kunci-Perangkat"], "isi": json.loads(self.rfile.read(panjang)), "path": self.path}
        )
        kode, tipe, isi = _Penangan.respons
        self.send_response(kode)
        self.send_header("Content-Type", tipe)
        self.end_headers()
        self.wfile.write(isi)

    def log_message(self, *_args):
        pass


@pytest.fixture
def server_palsu():
    _Penangan.diterima = []
    server = HTTPServer(("127.0.0.1", 0), _Penangan)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}/"
    server.shutdown()
    server.server_close()


def test_pengirim_http(server_palsu):
    pengirim = PengirimHttp(server_palsu, "stp_kunci", batas_waktu=5)
    _Penangan.respons = (200, "application/json", b'{"diterima": 1}')
    assert pengirim.kirim([{"waktu_ukur": "x", "nadi": 80}]) == {"diterima": 1}
    [kiriman] = _Penangan.diterima
    assert kiriman == {
        "kunci": "stp_kunci",
        "isi": {"pengukuran": [{"waktu_ukur": "x", "nadi": 80}]},
        "path": "/api/v1/perangkat/pengukuran",
    }

    _Penangan.respons = (401, "application/problem+json", b'{"title": "Kunci", "detail": "Perangkat tidak dikenal."}')
    with pytest.raises(KirimGagalError, match=r"401.*Perangkat tidak dikenal"):
        pengirim.kirim([])
    _Penangan.respons = (429, "application/problem+json", b'{"title": "Terlalu banyak"}')
    with pytest.raises(KirimGagalError, match="Terlalu banyak"):
        pengirim.kirim([])
    _Penangan.respons = (500, "text/html", b"<html>rusak</html>")
    with pytest.raises(KirimGagalError, match="500"):
        pengirim.kirim([])
    _Penangan.respons = (502, "application/json", b"{}")
    with pytest.raises(KirimGagalError, match="tanpa keterangan"):
        pengirim.kirim([])


def test_pengirim_server_mati():
    with pytest.raises(KirimGagalError, match="tidak bisa dihubungi"):
        PengirimHttp("http://127.0.0.1:9", "k", batas_waktu=2).kirim([])


# ---------------------------------------------------------------- argumen dan susunan perangkat


def test_argumen():
    a = argumen(["--kunci", "k", "--kolom", "nadi, saturasi", "--skenario-bed", "icu-3=memburuk,ICU-5=syok"])
    assert a.kolom == ("nadi", "saturasi")
    assert a.skenario_bed == {"ICU-3": "memburuk", "ICU-5": "syok"}
    assert (a.interval, a.percepat, a.server) == (5.0, 1.0, "http://127.0.0.1:5000")
    for salah in (["--interval", "0"], ["--percepat", "-1"], ["--kolom", "keluhan"], ["--kolom", ","]):
        with pytest.raises(SystemExit):
            argumen(salah)
    with pytest.raises(SystemExit):
        argumen(["--skenario-bed", "ICU-3"])
    with pytest.raises(SystemExit):
        argumen(["--skenario-bed", "ICU-3=terbang"])


def _berkas_kunci(tmp_path):
    berkas = tmp_path / "kunci.json"
    data = {"perangkat": [{"nomor_bed": f"ICU-{i}", "nama": f"Simulator ICU-{i}", "kunci": f"k{i}"} for i in (1, 2, 3)]}
    berkas.write_text(json.dumps(data), encoding="utf-8")
    return berkas


class _PengirimPalsu:
    def __init__(self, server: str, kunci: str, hasil: dict | None = None) -> None:
        self.server, self.kunci = server, kunci
        self.hasil = hasil or {"diterima": 1}
        self.kiriman: list = []

    def kirim(self, pengukuran):
        self.kiriman.append(pengukuran)
        if isinstance(self.hasil, Exception):
            raise self.hasil
        return self.hasil


def test_susun_perangkat_dari_berkas_dan_kunci(tmp_path):
    berkas = _berkas_kunci(tmp_path)
    semua = susun_perangkat(
        argumen(["--berkas-kunci", str(berkas), "--semua-bed", "--skenario-bed", "ICU-2=syok", "--seed", "3"]),
        _PengirimPalsu,
    )
    assert [p.label for p in semua] == ["ICU-1", "ICU-2", "ICU-3"]
    assert [p.sumber.nama for p in semua] == ["stabil", "syok", "stabil"]
    assert semua[1].pengirim.kunci == "k2"

    [satu] = susun_perangkat(argumen(["--berkas-kunci", str(berkas), "--bed", "icu-3"]), _PengirimPalsu)
    assert satu.pengirim.kunci == "k3"
    [kunci] = susun_perangkat(argumen(["--kunci", "stp_x", "--skenario", "hipoksia"]), _PengirimPalsu)
    assert (kunci.label, kunci.sumber.nama, kunci.pengirim.server) == ("perangkat", "hipoksia", "http://127.0.0.1:5000")

    with pytest.raises(ValueError, match="ICU-9"):
        susun_perangkat(argumen(["--berkas-kunci", str(berkas), "--bed", "ICU-9"]), _PengirimPalsu)
    with pytest.raises(ValueError, match="--semua-bed"):
        susun_perangkat(argumen(["--berkas-kunci", str(berkas)]), _PengirimPalsu)
    with pytest.raises(FileNotFoundError, match="seed-perangkat"):
        baca_berkas_kunci(tmp_path / "tidak-ada.json")


def test_susun_perangkat_physionet(tmp_path):
    berkas = _psv(tmp_path, ["88|97|36.9|120|80|18|0"])
    [p] = susun_perangkat(argumen(["--kunci", "k", "--physionet", str(berkas)]), _PengirimPalsu)
    assert p.sumber.nama == "physionet"


def test_berkas_kunci_bawaan_dipakai_bila_tidak_diisi(tmp_path, monkeypatch):
    monkeypatch.setattr(modul_jalankan, "BERKAS_KUNCI_BAWAAN", _berkas_kunci(tmp_path))
    assert len(susun_perangkat(argumen(["--semua-bed"]), _PengirimPalsu)) == 3


# ---------------------------------------------------------------- putaran kirim


def _perangkat(hasil=None, kolom=KOLOM, label="ICU-1"):
    return PerangkatSimulasi(label, _PengirimPalsu("s", "k", hasil), _skenario("stabil"), kolom)


def test_satu_putaran_mencetak_status_tiap_perangkat():
    waktu = datetime(2026, 11, 12, 3, 0, tzinfo=UTC)
    daftar = [
        _perangkat({"diterima": 1}, label="ICU-1"),
        _perangkat({"diterima": 0, "ditolak": 1}, label="ICU-2"),
        _perangkat({"diterima": 0, "ditolak": 0, "diabaikan": 1, "pesan": "Bed ICU-3 sedang kosong."}, label="ICU-3"),
        _perangkat({"diterima": 0, "ditolak": 0, "diabaikan": 1, "pesan": None}, label="ICU-4"),
        _perangkat(KirimGagalError("Server tidak bisa dihubungi"), ("nadi", "saturasi"), label="ICU-5"),
    ]
    baris: list[str] = []
    assert kirim_satu_putaran(daftar, 1.5, waktu, baris.append) == 4
    assert "ICU-1 stabil menit 1.5" in baris[0]
    assert baris[0].endswith("-> diterima")
    assert baris[1].endswith("-> ditolak (nilai tidak masuk akal)")
    assert baris[2].endswith("-> diabaikan (Bed ICU-3 sedang kosong.)")
    assert baris[3].endswith("-> diabaikan (bed kosong)")
    assert "GAGAL: Server tidak bisa dihubungi" in baris[4]
    [kiriman] = daftar[4].pengirim.kiriman[0:1]
    assert set(kiriman[0]) == {"waktu_ukur", "nadi", "saturasi"}
    assert kiriman[0]["waktu_ukur"] == waktu.isoformat()
    assert daftar[0].terkirim == 1
    assert daftar[4].terkirim == 0


def test_ringkas_nilai():
    assert ringkas_nilai({"td_sistolik": 120, "td_diastolik": 80, "nadi": 70, "saturasi": 98.0}) == (
        "TD 120/80, Nadi 70, SpO2 98.0"
    )
    assert ringkas_nilai({"td_diastolik": 80, "suhu": 37.1, "laju_napas": 18}) == "TD -/80, Napas 18, Suhu 37.1"


def test_jalankan_berhenti_setelah_durasi():
    waktu = iter(range(0, 1000, 60))
    jeda: list[float] = []
    perangkat = _perangkat()
    putaran = jalankan(
        [perangkat],
        interval=60,
        percepat=10,
        durasi_menit=25,
        jam=lambda: next(waktu),
        tidur=jeda.append,
        cetak=lambda _t: None,
    )
    # Jam awal 0; putaran berikutnya membaca jam 60, 120, 180 detik = menit skenario 10, 20, 30.
    # Menit 10 dan 20 dikirim, menit 30 melewati durasi 25.
    assert putaran == 2
    assert jeda == [60, 60]
    assert perangkat.terkirim == 2


def test_jalankan_sekali_dan_ctrl_c():
    assert jalankan([_perangkat()], 5, 1, sekali=True, cetak=lambda _t: None) == 1

    def ctrl_c(_detik):
        raise KeyboardInterrupt

    baris: list[str] = []
    assert jalankan([_perangkat()], 5, 1, tidur=ctrl_c, cetak=baris.append) == 1
    assert baris[-1] == "Simulator dihentikan."


def test_utama(tmp_path):
    baris: list[str] = []
    assert utama(["--berkas-kunci", str(tmp_path / "x.json"), "--semua-bed"], cetak=baris.append) == 2
    assert "tidak bisa dimulai" in baris[0]

    baris.clear()
    kode = utama(["--kunci", "k", "--sekali"], cetak=baris.append, buat_pengirim=_PengirimPalsu)
    assert kode == 0
    assert baris[0].startswith("Simulator berjalan untuk perangkat (stabil)")
    assert baris[1].endswith("-> diterima")


# ---------------------------------------------------------------- kontrak dengan API sungguhan


def test_kiriman_simulator_diterima_backend(client, masuk, buat_kunjungan):
    _, header = masuk(Peran.ADMIN)
    buat_kunjungan(nomor_bed="ICU-3")
    kunci = client.post("/api/v1/admin/perangkat", json={"nama": "Sim", "nomor_bed": "ICU-3"}, headers=header)
    kunci = kunci.get_json()["kunci"]

    class PengirimFlask:
        def __init__(self, _server, kunci_perangkat):
            self.kunci = kunci_perangkat

        def kirim(self, pengukuran):
            respons = client.post(
                "/api/v1/perangkat/pengukuran",
                json={"pengukuran": pengukuran},
                headers={"X-Kunci-Perangkat": self.kunci},
            )
            assert respons.status_code == 200, respons.get_json()
            return respons.get_json()

    for nama in ("stabil", "memburuk", "syok", "hipoksia", "pulih", "artefak"):
        baris: list[str] = []
        kode = utama(
            ["--kunci", kunci, "--skenario", nama, "--sekali", "--seed", "7"],
            cetak=baris.append,
            buat_pengirim=PengirimFlask,
        )
        assert kode == 0
        assert ("-> diterima" in baris[1]) or ("-> ditolak" in baris[1])
