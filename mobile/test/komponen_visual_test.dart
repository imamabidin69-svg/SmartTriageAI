import 'dart:io';

import 'package:material_ui/material_ui.dart';
import 'package:flutter_svg/flutter_svg.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:smarttriage_mobile/api/generated/models/risk_level.dart';
import 'package:smarttriage_mobile/komponen/umum.dart';
import 'package:smarttriage_mobile/komponen/visual.dart';
import 'package:smarttriage_mobile/tema.dart';

/// Komponen visual Tahap 9: bentuk level, ikon medis, ilustrasi, keadaan kosong, dan garis detak perangkat.
Widget _bungkus(Widget anak, {bool kurangiAnimasi = false}) => MaterialApp(
  home: MediaQuery(
    data: MediaQueryData(disableAnimations: kurangiAnimasi),
    child: Scaffold(body: Center(child: anak)),
  ),
);

Finder _pelukis(Finder induk) => find.descendant(of: induk, matching: find.byType(CustomPaint)).first;

void main() {
  testWidgets('bentuk level berbeda untuk setiap level, biasa dan terbalik', (tester) async {
    Future<void> periksa(RiskLevel? level, {bool terbalik = false, required PaintPattern pola}) async {
      await tester.pumpWidget(_bungkus(BentukLevel(level, ukuran: 32, terbalik: terbalik)));
      expect(_pelukis(find.byType(BentukLevel)), pola, reason: '$level terbalik=$terbalik');
    }

    await periksa(
      RiskLevel.kritis,
      pola: paints
        ..path(color: Warna.kritis)
        ..line(color: Colors.white)
        ..circle(color: Colors.white),
    );
    await periksa(
      RiskLevel.kritis,
      terbalik: true,
      pola: paints
        ..path(color: Colors.white)
        ..line(color: Warna.kritis)
        ..circle(color: Warna.kritis),
    );
    await periksa(
      RiskLevel.tinggi,
      pola: paints
        ..path(color: Warna.tinggi)
        ..path(color: Warna.tinggi)
        ..line(color: Colors.white)
        ..circle(color: Colors.white),
    );
    await periksa(
      RiskLevel.sedang,
      pola: paints
        ..path(color: Warna.sedang)
        ..line(color: Colors.white),
    );
    await periksa(
      RiskLevel.rendah,
      pola: paints
        ..circle(color: Warna.rendah)
        ..path(color: Colors.white),
    );
    await periksa(RiskLevel.$unknown, pola: paints..circle(color: Warna.rendah));
    await periksa(null, pola: paints..arc(color: Warna.belum));

    expect(PelukisBentukLevel(RiskLevel.kritis).shouldRepaint(PelukisBentukLevel(RiskLevel.kritis)), isFalse);
    expect(PelukisBentukLevel(RiskLevel.kritis).shouldRepaint(PelukisBentukLevel(RiskLevel.tinggi)), isTrue);
    expect(
      PelukisBentukLevel(RiskLevel.kritis).shouldRepaint(PelukisBentukLevel(RiskLevel.kritis, terbalik: true)),
      isTrue,
    );
  });

  testWidgets('lencana level memakai bentuk; Kritis berlatar merah dengan bentuk putih', (tester) async {
    await tester.pumpWidget(
      _bungkus(
        const Column(
          children: [
            LencanaRisiko(RiskLevel.kritis),
            LencanaRisiko(RiskLevel.sedang, besar: true),
            LencanaBelumTriase(),
          ],
        ),
      ),
    );
    final bentuk = tester.widgetList<BentukLevel>(find.byType(BentukLevel)).toList();
    expect(
      [for (final b in bentuk) (b.level, b.terbalik)],
      [(RiskLevel.kritis, true), (RiskLevel.sedang, false), (null, false)],
    );
    expect(find.text('Belum dinilai'), findsOneWidget);
  });

  test('ikon untuk setiap kolom tanda vital, dan semua berkas aset ada', () {
    expect(ikonTandaVital('td_sistolik'), JenisIkonMedis.tekananDarah);
    expect(ikonTandaVital('td_diastolik'), JenisIkonMedis.tekananDarah);
    expect(ikonTandaVital('nadi'), JenisIkonMedis.nadi);
    expect(ikonTandaVital('saturasi'), JenisIkonMedis.saturasi);
    expect(ikonTandaVital('suhu'), JenisIkonMedis.suhu);
    expect(ikonTandaVital('laju_napas'), JenisIkonMedis.lajuNapas);
    expect(() => ikonTandaVital('laktat'), throwsArgumentError);
    for (final jenis in JenisIkonMedis.values) {
      expect(File(jenis.aset).existsSync(), isTrue, reason: jenis.aset);
    }
    for (final jenis in JenisIlustrasi.values) {
      expect(File(jenis.aset).existsSync(), isTrue, reason: jenis.aset);
    }
  });

  testWidgets('ikon medis diwarnai dan dilewati pembaca layar; ilustrasi mengikuti rasio gambarnya', (tester) async {
    await tester.pumpWidget(
      _bungkus(
        const Column(
          children: [
            IkonMedis(JenisIkonMedis.nadi, ukuran: 30, warna: Warna.kritis),
            Ilustrasi(JenisIlustrasi.papanKosong, lebar: 200),
            Ilustrasi(JenisIlustrasi.masuk, lebar: 180),
          ],
        ),
      ),
    );
    await tester.pumpAndSettle();
    final ikon = tester.widget<SvgPicture>(find.byType(SvgPicture).first);
    expect((ikon.bytesLoader as SvgAssetLoader).assetName, 'assets/ikon/nadi.svg');
    expect(ikon.colorFilter, const ColorFilter.mode(Warna.kritis, BlendMode.srcIn));
    expect(ikon.excludeFromSemantics, isTrue);
    expect(tester.getSize(find.byType(IkonMedis)), const Size(30, 30));
    expect(tester.getSize(find.byType(Ilustrasi).first), const Size(200, 160));
    expect(tester.getSize(find.byType(Ilustrasi).last), const Size(180, 115));
  });

  testWidgets('keadaan kosong dengan dan tanpa penjelasan atau aksi', (tester) async {
    await tester.pumpWidget(
      _bungkus(
        Column(
          children: [
            const KeadaanKosong(ilustrasi: JenisIlustrasi.tidakDitemukan, judul: 'Judul saja', lebarIlustrasi: 100),
            KeadaanKosong(
              ilustrasi: JenisIlustrasi.tanpaPeringatan,
              judul: 'Lengkap',
              penjelasan: 'Penjelasan singkat.',
              aksi: TextButton(onPressed: () {}, child: const Text('Aksi')),
              lebarIlustrasi: 100,
            ),
          ],
        ),
      ),
    );
    expect(find.text('Judul saja'), findsOneWidget);
    expect(find.text('Penjelasan singkat.'), findsOneWidget);
    expect(find.text('Aksi'), findsOneWidget);
    expect(find.byType(Ilustrasi), findsNWidgets(2));
  });

  testWidgets('garis detak bergerak, diam bila animasi dikurangi, lalu bergerak lagi', (tester) async {
    await tester.pumpWidget(_bungkus(const GarisDetak(lebar: 42, tinggi: 16)));
    await tester.pump(const Duration(milliseconds: 600));
    // Garis dasar samar, bagian yang dilewati sapuan, dan titik di ujung sapuan.
    expect(
      _pelukis(find.byType(GarisDetak)),
      paints
        ..path(color: Warna.detak.withValues(alpha: 0.3))
        ..path(color: Warna.detak)
        ..circle(color: Warna.detak),
    );
    expect(tester.binding.hasScheduledFrame, isTrue);

    await tester.pumpWidget(_bungkus(const GarisDetak(lebar: 42, tinggi: 16), kurangiAnimasi: true));
    await tester.pumpAndSettle();
    expect(tester.binding.hasScheduledFrame, isFalse);
    expect(_pelukis(find.byType(GarisDetak)), paints..path(color: Warna.detak));
    expect(_pelukis(find.byType(GarisDetak)), isNot(paints..circle()));

    await tester.pumpWidget(_bungkus(const GarisDetak(lebar: 42, tinggi: 16)));
    await tester.pump(const Duration(milliseconds: 100));
    expect(tester.binding.hasScheduledFrame, isTrue);
    await tester.pumpWidget(const SizedBox());

    final diam = PelukisDetak(null, Warna.detak);
    expect(diam.shouldRepaint(PelukisDetak(null, Warna.detak)), isFalse);
    expect(diam.shouldRepaint(PelukisDetak(null, Warna.galat)), isTrue);
  });

  test('Tanda butuh ikon atau penanda', () {
    expect(() => Tanda('Terhubung', warna: Warna.teksSamar), throwsAssertionError);
    expect(const Tanda('Terhubung', warna: Warna.teksSamar, penanda: GarisDetak()).penanda, isA<GarisDetak>());
  });

  testWidgets('label pilihan chip terbaca: gelap bila tidak dipilih, putih bila dipilih', (tester) async {
    await tester.pumpWidget(
      MaterialApp(
        theme: temaAplikasi(),
        home: Scaffold(
          body: Wrap(
            children: [
              ChoiceChip(label: const Text('Tensimeter'), selected: true, onSelected: (_) {}),
              ChoiceChip(label: const Text('Oksimeter'), selected: false, onSelected: (_) {}),
            ],
          ),
        ),
      ),
    );
    Color? warna(String teks) => tester
        .widget<RichText>(find.descendant(of: find.text(teks), matching: find.byType(RichText)))
        .text
        .style
        ?.color;
    expect(warna('Tensimeter'), Colors.white);
    expect(warna('Oksimeter'), Warna.teks);
  });
}
