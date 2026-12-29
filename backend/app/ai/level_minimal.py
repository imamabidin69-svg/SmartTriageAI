"""Level minimal untuk pasien yang memakai vasopresor atau ventilator.

NEWS2 dan model hanya melihat tanda vital. Tekanan darah yang ditopang vasopresor, atau napas dan saturasi yang
diatur ventilator, bisa tampak normal walaupun pasiennya masih gawat. Aturan ini menetapkan level terendah untuk
pasien seperti itu. Aturannya hanya bisa menaikkan level, tidak pernah menurunkan.

Dasar aturan:
- Vasopresor dengan laktat di atas 2 mmol/L: Kritis. Kombinasi ini kriteria klinis syok septik di Sepsis-3
  (Singer M, dkk. JAMA 2016;315(8):801-810).
- Vasopresor saja: Tinggi, karena tekanan darahnya bergantung pada obat.
- Ventilator: Sedang. Tingkat kesadaran dan oksigen tambahan sudah menambah poin di NEWS2.

Laktat tidak diperiksa di setiap observasi. Bila kolomnya kosong, dipakai hasil terakhir yang umurnya paling lama
BATAS_UMUR_LAKTAT, supaya level tidak turun hanya karena laktat belum diperiksa ulang.

Dua aturan terakhir dan batas umur laktat adalah pilihan proyek ini, bukan standar resmi. Semuanya DRAF
dan wajib disepakati dengan dokter ICU sebelum dipakai untuk pasien sungguhan.
"""

from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal

from app.ai.penjelasan import format_angka
from app.models.enums import RiskLevel

BATAS_LAKTAT_SYOK = Decimal("2")
BATAS_UMUR_LAKTAT = timedelta(hours=6)


@dataclass(frozen=True)
class LevelMinimal:
    level: RiskLevel
    alasan: tuple[str, ...]


def hitung_level_minimal(
    *, ventilator: bool, vasopresor: bool, laktat: Decimal | None, laktat_sebelumnya: Decimal | None = None
) -> LevelMinimal | None:
    """None bila pasien tidak memakai vasopresor maupun ventilator."""
    if not ventilator and not vasopresor:
        return None
    alasan = []
    level = RiskLevel.SEDANG
    if vasopresor:
        nama_laktat, nilai = ("laktat terakhir", laktat_sebelumnya) if laktat is None else ("laktat", laktat)
        if nilai is not None and nilai > BATAS_LAKTAT_SYOK:
            level = RiskLevel.KRITIS
            alasan.append(f"Mendapat vasopresor dengan {nama_laktat} {format_angka(nilai)} mmol/L (di atas 2)")
        else:
            level = RiskLevel.TINGGI
            alasan.append("Mendapat vasopresor")
    if ventilator:
        alasan.append("Memakai ventilator")
    return LevelMinimal(level=level, alasan=tuple(alasan))
