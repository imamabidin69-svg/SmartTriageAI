import 'dart:convert';
import 'dart:io';
import 'dart:ui';

import 'package:material_ui/material_ui.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:smarttriage_mobile/komponen/visual.dart';
import 'package:smarttriage_mobile/halaman/daftar_tunggu.dart';
import 'package:mocktail/mocktail.dart';
import 'package:smarttriage_mobile/api/galat_api.dart';
import 'package:smarttriage_mobile/api/generated/export.dart';
import 'package:smarttriage_mobile/komponen/grafik_tren.dart';
import 'package:smarttriage_mobile/rute.dart';

import '../bantuan/aplikasi.dart';
import '../bantuan/data.dart';

Finder _kolom(String kolom) => find.byKey(ValueKey('tanda-vital-$kolom'));

String _teks(WidgetTester tester, String kolom) => tester
    .widget<EditableText>(find.descendant(of: _kolom(kolom), matching: find.byType(EditableText)))
    .controller
    .text;

void main() {
  late RepoTiruan repo;

  setUpAll(daftarkanNilaiCadangan);
  setUp(() {
    repo = RepoTiruan();
    aturAntrean(repo);
  });

  // ------------------------------------------------------------ papan prioritas

  testWidgets('kartu papan menandai perangkat dan perburukan menurut perangkat', (tester) async {
    aturAntrean(
      repo,
      items: [
        jsonItemTunggu(
          nama: 'Memburuk',
          bed: 'ICU-3',
          perangkat: jsonPerangkatBed(),
          penilaianPerangkat: jsonPenilaianPerangkat(),
        ),
        jsonItemTunggu(
          id: idKunjunganDua,
          nama: 'Putus',
          bed: 'ICU-4',
          perangkat: jsonPerangkatBed(status: 'terputus'),
        ),
        jsonItemTunggu(
          id: 'k-3',
          nama: 'Baru',
          bed: 'ICU-5',
          perangkat: jsonPerangkatBed(status: 'belum_pernah'),
        ),
        jsonItemTunggu(
          id: 'k-4',
          nama: 'Membaik',
          bed: 'ICU-6',
          perangkat: jsonPerangkatBed(),
          penilaianPerangkat: jsonPenilaianPerangkat(level: 'rendah', skor: 1, lebihTinggi: false),
        ),
      ],
    );
    await jalankanAplikasi(tester, repo);
    expect(find.text('Perangkat: Kritis (NEWS2 9), perlu observasi'), findsOneWidget);
    // Tahap 9: perburukan dari perangkat tampil sebagai kotak merah, koneksi sebagai garis detak.
    expect(find.widgetWithText(PitaPerangkat, 'Perangkat: Kritis (NEWS2 9), perlu observasi'), findsOneWidget);
    expect(find.text('Perangkat terhubung'), findsOneWidget);
    expect(
      find.descendant(of: find.byType(BarisPasienTunggu).first, matching: find.byType(GarisDetak)),
      findsOneWidget,
    );
    await gulirSampaiAda(tester, find.text('Perangkat terputus'));
    expect(find.text('Perangkat terputus'), findsOneWidget);
    await gulirSampaiAda(tester, find.text('Perangkat belum mengirim data'));
    expect(find.text('Perangkat belum mengirim data'), findsOneWidget);
    await gulirSampaiAda(tester, find.text('Membaik'));
    // Perangkat yang menunjukkan kondisi lebih baik tidak memunculkan penanda perburukan.
    expect(find.textContaining('Perangkat: Rendah'), findsNothing);
    await tutupAplikasi(tester);
  });

  testWidgets('peringatan perangkat membuka hasil terakhir, atau tidak membuka apa pun tanpa observasi', (
    tester,
  ) async {
    aturAntrean(
      repo,
      daftarPeringatan: [
        peringatan(jenis: 'perburukan_perangkat', nama: 'Dewi', alasan: 'NEWS2 9 menurut perangkat'),
        peringatan(jenis: 'perangkat_terputus', nama: 'Lina', alasan: 'Tidak mengirim data', idTriaseItem: null),
      ],
    );
    when(() => repo.detailTriase(idTriaseKritis)).thenAnswer((_) async => triaseDetail(id: idTriaseKritis));
    await jalankanAplikasi(tester, repo);

    await tester.tap(find.byTooltip('2 peringatan'));
    await tester.pumpAndSettle();
    expect(find.text('Dewi: Memburuk menurut perangkat'), findsOneWidget);
    await tester.tap(find.text('Lina: Perangkat terputus'));
    await tester.pumpAndSettle();
    expect(find.text('Hasil Penilaian'), findsNothing);

    await tester.tap(find.byTooltip('2 peringatan'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Dewi: Memburuk menurut perangkat'));
    await tester.pumpAndSettle();
    expect(find.text('Hasil Penilaian'), findsOneWidget);
    await tutupAplikasi(tester);
  });

  // ------------------------------------------------------------ Form Observasi

  Future<void> bukaForm(WidgetTester tester) async {
    final container = await jalankanAplikasi(tester, repo);
    await bukaHalaman(
      tester,
      container,
      Rute.formTriase(idKunjungan),
      extra: InfoFormTriase(pasien: pasien(), nomorBed: 'ICU-2', triaseUlang: true),
    );
  }

  testWidgets('mengisi tanda vital dari perangkat dan mencatat kolom yang tidak diubah', (tester) async {
    aturPerangkat(repo, tandaVitalPerangkat(perangkat: jsonPerangkatBed(), terkini: jsonRingkasanTandaVital()));
    when(() => repo.buatTriase(idKunjungan, any())).thenAnswer((_) async => triaseDetail());
    await bukaForm(tester);

    expect(find.text('Simulator ICU-2'), findsOneWidget);
    expect(find.text('Perangkat terhubung · Data terakhir 09.01 · 54 pengukuran'), findsOneWidget);
    // Tahap 9: ikon monitor dan garis detak untuk perangkat yang terhubung, ikon di depan setiap kolom.
    expect(find.byType(GarisDetak), findsOneWidget);
    expect(find.byWidgetPredicate((w) => w is IkonMedis && w.jenis == JenisIkonMedis.perangkat), findsOneWidget);
    for (final kolom in ['td_sistolik', 'td_diastolik', 'nadi', 'saturasi', 'suhu', 'laju_napas']) {
      expect(
        find.descendant(of: _kolom(kolom), matching: find.byType(IkonMedis)),
        findsOneWidget,
        reason: kolom,
      );
    }
    await ketuk(tester, find.byKey(const ValueKey('ambil-perangkat')));
    expect(_teks(tester, 'td_sistolik'), '96');
    expect(_teks(tester, 'nadi'), '128');
    expect(_teks(tester, 'suhu'), '38,9');
    expect(_teks(tester, 'saturasi'), '92');
    // Laju napas tidak diukur perangkat, jadi tetap kosong untuk diisi perawat.
    expect(_teks(tester, 'laju_napas'), '');
    expect(find.text('dari perangkat'), findsNWidgets(5));
    expect(
      find.text('5 nilai diambil dari perangkat (median 5 menit terakhir). Periksa sebelum menyimpan.'),
      findsOneWidget,
    );

    await isi(tester, _kolom('laju_napas'), '26');
    await isi(tester, _kolom('nadi'), '130');
    await ketuk(tester, find.text('A'));
    await ketuk(tester, find.text('Udara ruangan'));
    await ketuk(tester, find.text('Nilai prioritas'));

    final input = verify(() => repo.buatTriase(idKunjungan, captureAny())).captured.single as TriaseInput;
    final json = jsonDecode(jsonEncode(input.toJson())) as Map<String, Object?>;
    expect(json['kolom_perangkat'], ['td_sistolik', 'td_diastolik', 'saturasi', 'suhu']);
    expect((json['tanda_vital']! as Map)['nadi'], 130);
    // Dibaca saat form dibuka, saat tombol ditekan, dan oleh Hasil Penilaian setelah observasi disimpan.
    verify(() => repo.tandaVitalPerangkat(idKunjungan)).called(3);
    await tutupAplikasi(tester);
  });

  testWidgets('perangkat tanpa data terkini atau gagal dibaca', (tester) async {
    aturPerangkat(repo, tandaVitalPerangkat(perangkat: jsonPerangkatBed(status: 'terputus')));
    await bukaForm(tester);
    expect(find.text('Perangkat terputus · Belum ada data dalam 5 menit terakhir'), findsOneWidget);
    // Perangkat terputus: ikon sensor dicoret, tanpa garis detak.
    expect(find.byIcon(Icons.sensors_off), findsOneWidget);
    expect(find.byType(GarisDetak), findsNothing);
    await ketuk(tester, find.byKey(const ValueKey('ambil-perangkat')));
    expect(
      find.text('Belum ada data perangkat dalam 5 menit terakhir. Periksa sensornya atau isi manual.'),
      findsOneWidget,
    );

    when(() => repo.tandaVitalPerangkat(any())).thenThrow(const GalatApi(status: 503, tipe: 'x', judul: 'Gagal'));
    await ketuk(tester, find.byKey(const ValueKey('ambil-perangkat')));
    expect(find.text('Data perangkat tidak bisa dibaca. Isi tanda vital secara manual.'), findsOneWidget);
    expect(_teks(tester, 'nadi'), '');
    await tutupAplikasi(tester);
  });

  testWidgets('bed tanpa perangkat tidak menampilkan tombol perangkat', (tester) async {
    when(() => repo.tandaVitalPerangkat(any())).thenThrow(const GalatApi(status: 500, tipe: 'x', judul: 'Gagal'));
    await bukaForm(tester);
    expect(find.byKey(const ValueKey('ambil-perangkat')), findsNothing);
    expect(find.text('Pindai monitor'), findsOneWidget);
    await tutupAplikasi(tester);
  });

  testWidgets('nilai dari foto menggantikan tanda perangkat pada kolom yang sama', (tester) async {
    aturPerangkat(
      repo,
      tandaVitalPerangkat(perangkat: jsonPerangkatBed(), terkini: jsonRingkasanTandaVital(lajuNapas: 24)),
    );
    Future<File?> kamera() async =>
        File('${Directory.systemTemp.createTempSync('foto').path}/layar.jpg')..writeAsBytesSync([0xFF, 0xD8, 0xFF]);
    when(() => repo.pindai(any(), any())).thenAnswer((_) async => hasilPemindaian());
    final container = await jalankanAplikasi(tester, repo, kamera: kamera);
    await bukaHalaman(
      tester,
      container,
      Rute.formTriase(idKunjungan),
      extra: InfoFormTriase(pasien: pasien(), nomorBed: 'ICU-2', triaseUlang: true),
    );
    await ketuk(tester, find.byKey(const ValueKey('ambil-perangkat')));
    expect(find.text('dari perangkat'), findsNWidgets(6));
    await ketuk(tester, find.text('Pindai monitor'));
    await ketuk(tester, find.text('Ambil foto'));
    await ketuk(tester, find.text('Pakai angka ini'));
    expect(_teks(tester, 'td_sistolik'), '158');
    expect(find.text('dari perangkat'), findsNWidgets(4));
    await tutupAplikasi(tester);
  });

  // ------------------------------------------------------------ Hasil Penilaian

  Future<void> bukaHasil(WidgetTester tester) async {
    when(() => repo.detailTriase(idTriase)).thenAnswer((_) async => triaseDetail());
    final container = await jalankanAplikasi(tester, repo);
    await bukaHalaman(tester, container, Rute.hasil(idTriase));
  }

  testWidgets('hasil penilaian menampilkan tren dan peringatan perangkat', (tester) async {
    aturPerangkat(
      repo,
      tandaVitalPerangkat(
        perangkat: jsonPerangkatBed(),
        penilaian: jsonPenilaianPerangkat(),
        tren: [
          for (var i = 0; i < 5; i++)
            jsonTitikTren(i, nadi: 100 + i * 5, saturasi: 96 - i, sistolik: i == 2 ? null : 110 - i),
        ],
      ),
    );
    await bukaHasil(tester);
    await gulirSampaiAda(tester, find.text('Perangkat di samping bed'));
    expect(find.text('Simulator ICU-2'), findsOneWidget);
    expect(find.text('Kondisi memburuk menurut perangkat'), findsOneWidget);
    expect(
      find.text(
        'Data perangkat 5 menit terakhir menunjukkan NEWS2 9 (Kritis), lebih tinggi dari observasi ini. '
        'Lakukan observasi ulang.',
      ),
      findsOneWidget,
    );
    await gulirSampaiAda(tester, find.text('Median per menit, 08.30 sampai 08.34.'));
    expect(find.text('120 x/mnt'), findsOneWidget);
    expect(find.text('92 %'), findsOneWidget);
    expect(find.text('106 mmHg'), findsOneWidget);
    // Grafik dibacakan pembaca layar sebagai ringkasan nilai terakhir dan rentangnya.
    Finder label(String teks) => find.byWidgetPredicate((w) => w is Semantics && w.properties.label == teks);
    expect(label('Nadi 120 x/mnt, rentang 100 sampai 120'), findsOneWidget);
    expect(label('SpO₂ 92 %, rentang 92 sampai 96'), findsOneWidget);
    expect(label('Sistolik 106 mmHg, rentang 106 sampai 110'), findsOneWidget);
    await tutupAplikasi(tester);
  });

  testWidgets('hasil penilaian tanpa data tren atau tanpa perangkat', (tester) async {
    aturPerangkat(repo, tandaVitalPerangkat(perangkat: jsonPerangkatBed(status: 'terputus')));
    await bukaHasil(tester);
    await gulirSampaiAda(tester, find.text('Belum ada data perangkat dalam 60 menit terakhir.'));
    expect(find.text('Perangkat terputus'), findsOneWidget);
    await tutupAplikasi(tester);
  });

  testWidgets('hasil penilaian tanpa perangkat tidak menampilkan kartu perangkat', (tester) async {
    await bukaHasil(tester);
    await gulirSampaiAda(tester, find.text('Data observasi'));
    expect(find.text('Perangkat di samping bed'), findsNothing);
    await tutupAplikasi(tester);
  });

  // ------------------------------------------------------------ grafik

  testWidgets('grafik tren tanpa nilai yang bisa digambar', (tester) async {
    final tren = [TitikTren.fromJson(jsonTitikTren(0))];
    await tester.pumpWidget(MaterialApp(home: Scaffold(body: GrafikTren(tren))));
    expect(find.text('Perangkat belum mengirim nadi, saturasi, atau tekanan darah.'), findsOneWidget);
  });

  test('pelukis garis', () {
    final perekam = PictureRecorder();
    final kanvas = Canvas(perekam);
    for (final nilai in <List<num?>>[
      [],
      [null],
      [80],
      [80, 80, 80],
      [80, null, 90, 100],
    ]) {
      PelukisGaris(nilai).paint(kanvas, const Size(200, 44));
    }
    perekam.endRecording();
    final nilai = <num?>[1];
    expect(PelukisGaris(nilai).shouldRepaint(PelukisGaris(nilai)), isFalse);
    expect(PelukisGaris(<num?>[1]).shouldRepaint(PelukisGaris(<num?>[1])), isTrue);
  });
}
