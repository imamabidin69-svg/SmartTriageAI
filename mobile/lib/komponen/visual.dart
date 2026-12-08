import 'dart:math' as math;

import 'package:material_ui/material_ui.dart';
import 'package:flutter_svg/flutter_svg.dart';

import '../api/generated/models/risk_level.dart';
import '../tema.dart';

/// Bentuk penanda level (Tahap 9): segi delapan Kritis, segitiga Tinggi, belah ketupat Sedang, lingkaran centang
/// Rendah, dan lingkaran putus-putus untuk pasien yang belum dinilai. Bentuknya berbeda supaya level bisa dikenali
/// sekilas tanpa bergantung pada warna (WCAG 1.4.1). Hanya hiasan: teks level selalu ada di sebelahnya.
class BentukLevel extends StatelessWidget {
  const BentukLevel(this.level, {super.key, this.ukuran = 12, this.terbalik = false});

  /// null berarti belum dinilai.
  final RiskLevel? level;
  final double ukuran;

  /// Bentuk putih dengan tanda berwarna, untuk dipasang di atas latar berwarna level.
  final bool terbalik;

  @override
  Widget build(BuildContext context) {
    return SizedBox.square(
      dimension: ukuran,
      child: CustomPaint(painter: PelukisBentukLevel(level, terbalik: terbalik)),
    );
  }
}

class PelukisBentukLevel extends CustomPainter {
  PelukisBentukLevel(this.level, {this.terbalik = false});

  final RiskLevel? level;
  final bool terbalik;

  @override
  void paint(Canvas canvas, Size size) {
    // Semua bentuk digambar di kotak 16 x 16 lalu diperbesar, sama seperti SVG di aplikasi web.
    canvas.scale(size.width / 16, size.height / 16);
    final level = this.level;
    if (level == null) {
      _lingkaranPutus(canvas);
      return;
    }
    final warna = Warna.level(level);
    final isi = Paint()..color = terbalik ? Colors.white : warna;
    final tanda = Paint()
      ..color = terbalik ? warna : Colors.white
      ..style = PaintingStyle.stroke
      ..strokeCap = StrokeCap.round
      ..strokeJoin = StrokeJoin.round;
    final titik = Paint()..color = tanda.color;
    switch (level) {
      case RiskLevel.kritis:
        canvas.drawPath(
          Path()
            ..moveTo(5, 1)
            ..lineTo(11, 1)
            ..lineTo(15, 5)
            ..lineTo(15, 11)
            ..lineTo(11, 15)
            ..lineTo(5, 15)
            ..lineTo(1, 11)
            ..lineTo(1, 5)
            ..close(),
          isi,
        );
        canvas.drawLine(const Offset(8, 4.2), const Offset(8, 8.8), tanda..strokeWidth = 2);
        canvas.drawCircle(const Offset(8, 11.6), 1.1, titik);
      case RiskLevel.tinggi:
        final segitiga = Path()
          ..moveTo(8, 1.2)
          ..lineTo(15.3, 14.6)
          ..lineTo(0.7, 14.6)
          ..close();
        canvas.drawPath(segitiga, isi);
        // Garis tepi sewarna supaya sudut segitiga sedikit membulat, seperti versi web.
        canvas.drawPath(
          segitiga,
          Paint()
            ..color = isi.color
            ..style = PaintingStyle.stroke
            ..strokeJoin = StrokeJoin.round,
        );
        canvas.drawLine(const Offset(8, 6), const Offset(8, 10), tanda..strokeWidth = 1.9);
        canvas.drawCircle(const Offset(8, 12.3), 1, titik);
      case RiskLevel.sedang:
        canvas.drawPath(
          Path()
            ..moveTo(8, 0.8)
            ..lineTo(15.2, 8)
            ..lineTo(8, 15.2)
            ..lineTo(0.8, 8)
            ..close(),
          isi,
        );
        canvas.drawLine(const Offset(5.3, 8), const Offset(10.7, 8), tanda..strokeWidth = 1.9);
      case RiskLevel.rendah || RiskLevel.$unknown:
        canvas.drawCircle(const Offset(8, 8), 7.2, isi);
        canvas.drawPath(
          Path()
            ..moveTo(4.9, 8.2)
            ..lineTo(7, 10.3)
            ..lineTo(11.1, 5.9),
          tanda..strokeWidth = 1.8,
        );
    }
  }

  void _lingkaranPutus(Canvas canvas) {
    final garis = Paint()
      ..color = Warna.belum
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1.8;
    final kotak = Rect.fromCircle(center: const Offset(8, 8), radius: 6.4);
    const potong = 8;
    for (var i = 0; i < potong; i++) {
      canvas.drawArc(kotak, i * 2 * math.pi / potong, 2 * math.pi / potong * 0.55, false, garis);
    }
  }

  @override
  bool shouldRepaint(PelukisBentukLevel lama) => lama.level != level || lama.terbalik != terbalik;
}

/// Ikon medis dari Healthicons (healthicons.org, lisensi CC0), disimpan di assets/ikon/.
enum JenisIkonMedis {
  nadi('nadi'),
  saturasi('saturasi'),
  tekananDarah('tekanan_darah'),
  suhu('suhu'),
  lajuNapas('laju_napas'),
  oksigen('oksigen'),
  ventilator('ventilator'),
  vasopresor('vasopresor'),
  bed('bed'),
  perangkat('perangkat');

  const JenisIkonMedis(this.berkas);

  final String berkas;

  String get aset => 'assets/ikon/$berkas.svg';
}

/// Ikon untuk satu kolom tanda vital, dengan nama kolom seperti di API (td_sistolik, nadi, dan seterusnya).
JenisIkonMedis ikonTandaVital(String kolom) => switch (kolom) {
  'td_sistolik' || 'td_diastolik' => JenisIkonMedis.tekananDarah,
  'nadi' => JenisIkonMedis.nadi,
  'saturasi' => JenisIkonMedis.saturasi,
  'suhu' => JenisIkonMedis.suhu,
  'laju_napas' => JenisIkonMedis.lajuNapas,
  _ => throw ArgumentError.value(kolom, 'kolom', 'Bukan kolom tanda vital'),
};

/// Ikon medis satu warna. Selalu dilewati pembaca layar, karena maknanya sudah ada di teks di sebelahnya.
class IkonMedis extends StatelessWidget {
  const IkonMedis(this.jenis, {super.key, this.ukuran = 22, this.warna = Warna.utama});

  final JenisIkonMedis jenis;
  final double ukuran;
  final Color warna;

  @override
  Widget build(BuildContext context) {
    return SvgPicture.asset(
      jenis.aset,
      width: ukuran,
      height: ukuran,
      colorFilter: ColorFilter.mode(warna, BlendMode.srcIn),
      excludeFromSemantics: true,
    );
  }
}

/// Ilustrasi buatan sendiri (SVG di assets/ilustrasi/), hanya untuk layar yang tidak mendesak.
enum JenisIlustrasi {
  masuk('masuk', 360 / 230),
  papanKosong('papan_kosong', 200 / 160),
  tanpaPeringatan('tanpa_peringatan', 200 / 160),
  koneksiPutus('koneksi_putus', 200 / 160),
  tidakDitemukan('tidak_ditemukan', 200 / 160);

  const JenisIlustrasi(this.berkas, this.rasio);

  final String berkas;

  /// Lebar dibagi tinggi, supaya ruangnya sudah tersedia sebelum gambar selesai dimuat.
  final double rasio;

  String get aset => 'assets/ilustrasi/$berkas.svg';
}

class Ilustrasi extends StatelessWidget {
  const Ilustrasi(this.jenis, {super.key, required this.lebar});

  final JenisIlustrasi jenis;
  final double lebar;

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: lebar,
      height: lebar / jenis.rasio,
      child: SvgPicture.asset(jenis.aset, excludeFromSemantics: true, fit: BoxFit.contain),
    );
  }
}

/// Isi layar saat tidak ada data: ilustrasi, judul, penjelasan, dan aksi opsional.
class KeadaanKosong extends StatelessWidget {
  const KeadaanKosong({
    super.key,
    required this.ilustrasi,
    required this.judul,
    this.penjelasan,
    this.aksi,
    this.lebarIlustrasi = 200,
  });

  final JenisIlustrasi ilustrasi;
  final String judul;
  final String? penjelasan;
  final Widget? aksi;
  final double lebarIlustrasi;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.fromLTRB(24, 20, 24, 24),
      child: Column(
        children: [
          Ilustrasi(ilustrasi, lebar: lebarIlustrasi),
          const SizedBox(height: 12),
          Text(
            judul,
            textAlign: TextAlign.center,
            style: const TextStyle(fontSize: 17, fontWeight: FontWeight.w700),
          ),
          if (penjelasan != null) ...[
            const SizedBox(height: 6),
            Text(
              penjelasan!,
              textAlign: TextAlign.center,
              style: const TextStyle(color: Warna.teksRedup, height: 1.4),
            ),
          ],
          if (aksi != null) ...[const SizedBox(height: 16), aksi!],
        ],
      ),
    );
  }
}

/// Garis detak kecil penanda perangkat yang sedang terhubung. Sapuannya bergerak pelan seperti monitor, dan diam
/// bila pengaturan HP meminta animasi dikurangi. Status koneksi tetap ditulis dengan teks di sebelahnya.
class GarisDetak extends StatefulWidget {
  const GarisDetak({super.key, this.lebar = 30, this.tinggi = 14, this.warna = Warna.detak});

  final double lebar;
  final double tinggi;
  final Color warna;

  @override
  State<GarisDetak> createState() => _GarisDetakState();
}

class _GarisDetakState extends State<GarisDetak> with SingleTickerProviderStateMixin {
  late final AnimationController _sapuan = AnimationController(
    vsync: this,
    duration: const Duration(milliseconds: 1600),
  );

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (MediaQuery.disableAnimationsOf(context)) {
      _sapuan.stop();
    } else if (!_sapuan.isAnimating) {
      _sapuan.repeat();
    }
  }

  @override
  void dispose() {
    _sapuan.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final diam = MediaQuery.disableAnimationsOf(context);
    return ExcludeSemantics(
      child: RepaintBoundary(
        child: CustomPaint(
          size: Size(widget.lebar, widget.tinggi),
          painter: PelukisDetak(diam ? null : _sapuan, widget.warna),
        ),
      ),
    );
  }
}

class PelukisDetak extends CustomPainter {
  PelukisDetak(this.sapuan, this.warna) : super(repaint: sapuan);

  /// null berarti garis digambar diam dan utuh.
  final Animation<double>? sapuan;
  final Color warna;

  // Titik garis detak dalam kotak 42 x 16, sama dengan ilustrasi di aplikasi web.
  static const _titik = [
    Offset(1, 9),
    Offset(10, 9),
    Offset(13, 3),
    Offset(17, 14),
    Offset(20, 6),
    Offset(23, 9),
    Offset(41, 9),
  ];

  @override
  void paint(Canvas canvas, Size size) {
    canvas.scale(size.width / 42, size.height / 16);
    final jalur = Path()..moveTo(_titik.first.dx, _titik.first.dy);
    for (final t in _titik.skip(1)) {
      jalur.lineTo(t.dx, t.dy);
    }
    final pena = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = 2
      ..strokeCap = StrokeCap.round
      ..strokeJoin = StrokeJoin.round;
    final sapuan = this.sapuan;
    if (sapuan == null) {
      canvas.drawPath(jalur, pena..color = warna);
      return;
    }
    // Garis dasar samar, lalu bagian yang baru dilewati sapuan digambar penuh beserta titik di ujungnya.
    canvas.drawPath(jalur, Paint.from(pena)..color = warna.withValues(alpha: 0.3));
    final ukur = jalur.computeMetrics().first;
    final ujung = ukur.length * sapuan.value;
    final awal = math.max(0.0, ujung - ukur.length * 0.45);
    canvas.drawPath(ukur.extractPath(awal, ujung), pena..color = warna);
    final posisi = ukur.getTangentForOffset(ujung)?.position;
    if (posisi != null) canvas.drawCircle(posisi, 1.8, Paint()..color = warna);
  }

  @override
  bool shouldRepaint(PelukisDetak lama) => lama.warna != warna || lama.sapuan != sapuan;
}
