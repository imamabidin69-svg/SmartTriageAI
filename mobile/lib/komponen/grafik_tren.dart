import 'package:material_ui/material_ui.dart';

import '../api/generated/models/titik_tren.dart';
import '../tema.dart';
import '../util/format.dart';

/// Satu garis tren: label, satuan, dan cara mengambil nilainya dari titik tren.
class SeriTren {
  const SeriTren(this.label, this.satuan, this.ambil);

  final String label;
  final String satuan;
  final num? Function(TitikTren titik) ambil;
}

/// Tiga tanda vital yang paling cepat berubah saat pasien memburuk.
final seriTrenBawaan = [
  SeriTren('Nadi', 'x/mnt', (t) => t.nadi),
  SeriTren('SpO₂', '%', (t) => t.saturasi),
  SeriTren('Sistolik', 'mmHg', (t) => t.tdSistolik),
];

/// Grafik garis kecil per tanda vital dari data perangkat 60 menit terakhir (median per menit).
/// Setiap baris punya skala sendiri, jadi yang dibaca adalah arah perubahannya, ditambah nilai terakhir dan
/// rentangnya dalam teks.
class GrafikTren extends StatelessWidget {
  GrafikTren(this.tren, {super.key, List<SeriTren>? seri}) : seri = seri ?? seriTrenBawaan;

  final List<TitikTren> tren;
  final List<SeriTren> seri;

  @override
  Widget build(BuildContext context) {
    final baris = <Widget>[];
    for (final s in seri) {
      final nilai = [for (final t in tren) s.ambil(t)];
      final ada = nilai.whereType<num>().toList();
      if (ada.isEmpty) continue;
      final kecil = ada.reduce((a, b) => a < b ? a : b);
      final besar = ada.reduce((a, b) => a > b ? a : b);
      final terakhir = ada.last;
      final ringkas = '${s.label} ${angka(terakhir)} ${s.satuan}, rentang ${angka(kecil)} sampai ${angka(besar)}';
      baris.add(
        Semantics(
          label: ringkas,
          excludeSemantics: true,
          child: Padding(
            padding: const EdgeInsets.only(bottom: 10),
            child: Row(
              children: [
                SizedBox(
                  width: 104,
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(s.label, style: const TextStyle(fontSize: 13, color: Warna.teksRedup)),
                      Text(
                        '${angka(terakhir)} ${s.satuan}',
                        style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w700),
                      ),
                    ],
                  ),
                ),
                Expanded(
                  child: SizedBox(height: 44, child: CustomPaint(painter: PelukisGaris(nilai))),
                ),
              ],
            ),
          ),
        ),
      );
    }
    if (baris.isEmpty) {
      return const Text('Perangkat belum mengirim nadi, saturasi, atau tekanan darah.');
    }
    final awal = tren.first.waktu;
    final akhir = tren.last.waktu;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        ...baris,
        Text(
          'Median per menit, ${jamWib(awal)} sampai ${jamWib(akhir)}.',
          style: const TextStyle(fontSize: 13, color: Warna.teksSamar),
        ),
      ],
    );
  }
}

/// Menggambar garis dari nilai berurutan. Nilai kosong memutus garis; titik terakhir diberi lingkaran.
class PelukisGaris extends CustomPainter {
  PelukisGaris(this.nilai);

  final List<num?> nilai;

  @override
  void paint(Canvas canvas, Size size) {
    final ada = nilai.whereType<num>();
    if (ada.isEmpty) return;
    final kecil = ada.reduce((a, b) => a < b ? a : b).toDouble();
    final besar = ada.reduce((a, b) => a > b ? a : b).toDouble();
    final rentang = besar - kecil == 0 ? 1.0 : besar - kecil;
    final langkah = nilai.length > 1 ? size.width / (nilai.length - 1) : 0.0;
    Offset titik(int i, num v) => Offset(
      nilai.length > 1 ? i * langkah : size.width / 2,
      size.height - 4 - (v.toDouble() - kecil) / rentang * (size.height - 8),
    );

    final garis = Paint()
      ..color = Warna.utama
      ..strokeWidth = 2
      ..style = PaintingStyle.stroke;
    final jalur = Path();
    var mulai = true;
    Offset? terakhir;
    for (final (i, v) in nilai.indexed) {
      if (v == null) {
        mulai = true;
        continue;
      }
      final p = titik(i, v);
      if (mulai) {
        jalur.moveTo(p.dx, p.dy);
        mulai = false;
      } else {
        jalur.lineTo(p.dx, p.dy);
      }
      terakhir = p;
    }
    canvas.drawLine(
      Offset(0, size.height - 1),
      Offset(size.width, size.height - 1),
      Paint()..color = Warna.garisLembut,
    );
    canvas.drawPath(jalur, garis);
    if (terakhir != null) canvas.drawCircle(terakhir, 3.5, Paint()..color = Warna.utama);
  }

  @override
  bool shouldRepaint(PelukisGaris lama) => lama.nilai != nilai;
}
