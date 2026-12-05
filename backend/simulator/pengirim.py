"""Pengirim HTTP untuk simulator. Hanya memakai pustaka bawaan Python supaya bisa dijalankan di mana saja."""

import json
import urllib.error
import urllib.request
from typing import Any

JALUR_PENGUKURAN = "/api/v1/perangkat/pengukuran"


class KirimGagalError(RuntimeError):
    """Kiriman gagal: server tidak bisa dihubungi atau menolak kiriman."""


class PengirimHttp:
    def __init__(self, server: str, kunci: str, batas_waktu: float = 10) -> None:
        self.url = server.rstrip("/") + JALUR_PENGUKURAN
        self.kunci = kunci
        self.batas_waktu = batas_waktu

    def kirim(self, pengukuran: list[dict[str, Any]]) -> dict[str, Any]:
        isi = json.dumps({"pengukuran": pengukuran}).encode()
        permintaan = urllib.request.Request(  # noqa: S310 (alamat server dari pengguna simulator)
            self.url,
            data=isi,
            method="POST",
            headers={"Content-Type": "application/json", "X-Kunci-Perangkat": self.kunci},
        )
        try:
            with urllib.request.urlopen(permintaan, timeout=self.batas_waktu) as respons:  # noqa: S310
                return json.loads(respons.read() or b"{}")
        except urllib.error.HTTPError as galat:
            raise KirimGagalError(f"Server menolak ({galat.code}): {_detail(galat)}") from galat
        except (urllib.error.URLError, TimeoutError, OSError) as galat:
            alasan = getattr(galat, "reason", galat)
            raise KirimGagalError(f"Server tidak bisa dihubungi di {self.url}: {alasan}") from galat


def _detail(galat: urllib.error.HTTPError) -> str:
    try:
        isi = json.loads(galat.read() or b"{}")
    except ValueError:
        return galat.reason or "tanpa keterangan"
    return isi.get("detail") or isi.get("title") or "tanpa keterangan"
