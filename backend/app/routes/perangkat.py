"""Blueprint perangkat: kiriman tanda vital dari perangkat di samping bed dan datanya untuk perawat (Tahap 8).

POST /perangkat/pengukuran tidak memakai JWT, melainkan kunci API perangkat di header X-Kunci-Perangkat.
GET /kunjungan/{id}/tanda-vital-perangkat dipakai aplikasi perawat dan dokter untuk mengisi Form Observasi
dan menampilkan tren.
"""

import math
import time
from collections.abc import Callable
from functools import wraps

from flask import current_app, g, jsonify, request
from flask_openapi3 import APIBlueprint, Tag, validate_request
from limits import parse
from sqlalchemy import select

from app.extensions import db, limiter
from app.middleware.auth import role_required
from app.models import Kunjungan, Pasien, Triase
from app.models.enums import Peran
from app.routes.antrean import penilaian_perangkat, perangkat_bed
from app.routes.dokumen import RESPONS_422, SEMUA_KANAL_ACCESS, respons_problem_doc
from app.services.konfigurasi_service import cache_konfigurasi
from app.services.penilaian_perangkat_service import EntriPenilaian, PenilaiPerangkat
from app.services.perangkat_service import PenerimaPengukuran, autentikasi
from app.services.triase_service import TriaseService
from app.utils.errors import TerlaluBanyakPercobaanError, TidakDitemukanError
from app.utils.schemas import (
    KunjunganPath,
    PengukuranDiterimaResponse,
    PengukuranRequest,
    RingkasanTandaVital,
    TandaVitalPerangkatResponse,
    TitikTren,
)
from app.utils.waktu import WIB, sekarang

KUNCI_PERANGKAT = [{"kunciPerangkat": []}]

perangkat_bp = APIBlueprint("perangkat", __name__, abp_tags=[Tag(name="Perangkat")], abp_responses=RESPONS_422)


def kunci_perangkat_wajib[**P, R](fungsi: Callable[P, R]) -> Callable[P, R]:
    """Memeriksa kunci perangkat sebelum isi request divalidasi, seperti role_required untuk staf."""

    @wraps(fungsi)
    def pembungkus(*args: P.args, **kwargs: P.kwargs) -> R:
        g.perangkat = autentikasi(request.headers.get("X-Kunci-Perangkat"))
        _batasi(g.perangkat.id_perangkat)
        return fungsi(*args, **kwargs)

    return pembungkus


def _batasi(id_perangkat) -> None:
    """Maksimal 120 kiriman per menit per perangkat, supaya perangkat yang macet tidak membanjiri server."""
    if not limiter.enabled:
        return
    item = parse(current_app.config["BATAS_PENGUKURAN_PERANGKAT"])
    kunci = f"pengukuran-perangkat:{id_perangkat}"
    if not limiter.limiter.hit(item, kunci):
        reset = limiter.limiter.get_window_stats(item, kunci).reset_time
        raise TerlaluBanyakPercobaanError(
            "Perangkat mengirim terlalu sering. Perlambat interval kirim.", max(1, math.ceil(reset - time.time()))
        )


@perangkat_bp.post(
    "/perangkat/pengukuran",
    summary="Mengirim pengukuran tanda vital dari perangkat",
    description=(
        "Dipakai simulator atau alat di samping bed, dengan kunci API di header X-Kunci-Perangkat. Satu kiriman "
        "berisi 1-60 pengukuran dengan waktu ukur berzona waktu. Data otomatis masuk ke pasien yang menempati bed "
        "pasangan perangkat; bila bed kosong, pengukuran diabaikan. Nilai yang tidak masuk akal (misalnya saturasi "
        "di bawah 50% karena sensor lepas) dibuang dan dicatat alasannya. Data ini bukan observasi resmi; perawat "
        "tetap menyimpan observasi lewat Form Observasi. Maksimal 120 kiriman per menit per perangkat."
    ),
    security=KUNCI_PERANGKAT,
    responses={200: PengukuranDiterimaResponse, **respons_problem_doc(401, 429)},
)
@kunci_perangkat_wajib
@validate_request()
def kirim_pengukuran(body: PengukuranRequest):
    hasil = PenerimaPengukuran().terima(g.perangkat, body, sekarang())
    respons = PengukuranDiterimaResponse(
        diterima=hasil.diterima,
        ditolak=hasil.ditolak,
        diabaikan=hasil.diabaikan,
        nomor_bed=hasil.nomor_bed,
        id_kunjungan=hasil.id_kunjungan,
        pesan=hasil.pesan,
    )
    return jsonify(respons.model_dump(mode="json"))


@perangkat_bp.get(
    "/kunjungan/<uuid:id_kunjungan>/tanda-vital-perangkat",
    summary="Tanda vital terkini dan tren dari perangkat di bed pasien",
    description=(
        "Median pengukuran 5 menit terakhir untuk mengisi Form Observasi, penilaian sementara (NEWS2 dan peluang "
        "memburuk) bila pasien sudah pernah diobservasi, dan tren per menit selama 60 menit terakhir. Kesadaran, "
        "oksigen tambahan, dan hasil lab tidak diukur perangkat, jadi tetap diisi perawat."
    ),
    security=SEMUA_KANAL_ACCESS,
    responses={200: TandaVitalPerangkatResponse, **respons_problem_doc(401, 403, 404)},
)
@role_required(Peran.PERAWAT, Peran.DOKTER)
@validate_request()
def tanda_vital_perangkat(path: KunjunganPath):
    baris = db.session.execute(
        select(Kunjungan, Pasien)
        .join(Pasien, Pasien.id_pasien == Kunjungan.id_pasien)
        .where(Kunjungan.id_kunjungan == path.id_kunjungan)
    ).one_or_none()
    if baris is None:
        raise TidakDitemukanError("Pasien ICU tidak ditemukan.")
    kunjungan, pasien = baris
    waktu = sekarang()
    penilai = PenilaiPerangkat.dari_app(cache_konfigurasi().ambil())
    alat = penilai.perangkat_per_bed([kunjungan.nomor_bed]).get(kunjungan.nomor_bed) if kunjungan.nomor_bed else None
    ringkasan = penilai.ringkas([kunjungan.id_kunjungan], waktu)
    terakhir: Triase | None = TriaseService.observasi_terakhir(kunjungan.id_kunjungan)
    penilaian = penilai.nilai([EntriPenilaian(kunjungan, pasien, terakhir)], ringkasan, waktu.astimezone(WIB).date())
    r = ringkasan.get(kunjungan.id_kunjungan)
    respons = TandaVitalPerangkatResponse(
        perangkat=perangkat_bed(alat, None if alat is None else penilai.status_koneksi(alat, waktu)),
        terkini=None
        if r is None
        else RingkasanTandaVital(
            **{k: (None if v is None else (float(v) if k in ("suhu", "saturasi") else v)) for k, v in r.nilai.items()},
            waktu_awal=r.waktu_awal,
            waktu_akhir=r.waktu_akhir,
            jumlah_pengukuran=r.jumlah,
        ),
        penilaian=penilaian_perangkat(penilaian.get(kunjungan.id_kunjungan)),
        tren=[
            TitikTren(
                waktu=t.waktu,
                **{
                    k: (None if v is None else (float(v) if k in ("suhu", "saturasi") else v))
                    for k, v in t.nilai.items()
                },
            )
            for t in penilai.tren(kunjungan.id_kunjungan, waktu)
        ],
    )
    return jsonify(respons.model_dump(mode="json"))
