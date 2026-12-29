import 'package:material_ui/material_ui.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mocktail/mocktail.dart';
import 'package:smarttriage_mobile/api/galat_api.dart';
import 'package:smarttriage_mobile/api/generated/export.dart';
import 'package:smarttriage_mobile/halaman/daftar_tunggu.dart';
import 'package:smarttriage_mobile/komponen/visual.dart';
import 'package:smarttriage_mobile/state/antrean.dart';

import '../bantuan/aplikasi.dart';
import '../bantuan/data.dart';

void main() {
  late RepoTiruan repo;

  setUpAll(daftarkanNilaiCadangan);
  setUp(() => repo = RepoTiruan());

  testWidgets('kartu pasien ICU, ringkasan level, keterisian bed, dan penanda', (tester) async {
    aturAntrean(
      repo,
      items: [
        jsonItemTunggu(
          id: idKunjunganDua,
          nama: 'Sri Wahyuni',
          level: 'kritis',
          idTriaseTerakhir: idTriaseKritis,
          bed: 'ICU-1',
          skor: 11,
          levelModel: 'kritis',
          vasopresor: true,
          lama: 3,
          batas: 15,
          tanda: 'normal',
        ),
        jsonItemTunggu(),
        jsonItemTunggu(
          id: 'k3',
          nama: 'Dewi Anggraini',
          level: 'sedang',
          bed: 'ICU-3',
          diagnosis: null,
          skor: 3,
          peluang: null,
          levelModel: null,
          lama: 18,
          batas: 60,
          tanda: 'normal',
          menungguValidasi: false,
          eirSiap: true,
        ),
        jsonItemTunggu(
          id: 'k4',
          nama: 'Agus Pratama',
          level: null,
          bed: 'ICU-8',
          lama: 75,
          batas: null,
          tanda: 'belum_dinilai',
        ),
        jsonItemTunggu(
          id: 'k5',
          nama: 'Hartini',
          level: 'rendah',
          bed: 'ICU-5',
          status: 'ditangani',
          lama: 20,
          batas: 120,
          tanda: 'normal',
          review: true,
          statusValidasi: 'menunggu_review_dokter',
        ),
      ],
      daftarPeringatan: [peringatan()],
    );
    final semantik = tester.ensureSemantics();
    await jalankanAplikasi(tester, repo);

    // Ringkasan level dalam satu baris angka, keterisian bed, dan jam terakhir diperbarui.
    for (final label in ['Kritis: 1', 'Tinggi: 1', 'Sedang: 1', 'Rendah: 1', 'Belum dinilai: 1']) {
      expect(find.bySemanticsLabel('$label pasien'), findsOneWidget, reason: label);
    }
    expect(find.text('5 dari 8 bed terisi'), findsOneWidget);
    expect(find.textContaining('Diperbarui '), findsOneWidget);
    expect(find.text('Prioritas Pasien ICU'), findsOneWidget);

    expect(find.text('Peringatan'), findsWidgets);
    expect(find.text('Sri Wahyuni: Level naik dari Tinggi ke Kritis dan menunggu persetujuan dokter.'), findsOneWidget);
    // Nomor bed tampil di kartu dan di denah ICU.
    expect(find.descendant(of: find.byType(BarisPasienTunggu), matching: find.text('ICU-1')), findsOneWidget);
    expect(find.descendant(of: find.byType(DenahIcu), matching: find.text('ICU-1')), findsOneWidget);
    expect(find.text('NEWS2 11 · model AI: kritis · vasopresor'), findsOneWidget);
    expect(find.text('Observasi 3 mnt lalu'), findsOneWidget);
    expect(find.text('interval 15 mnt'), findsOneWidget);
    // Kartu kedua turun karena denah ICU, jadi digulir dulu sampai terlihat.
    await gulirSampaiAda(tester, find.text('lewat interval 30 mnt'));
    expect(find.text('Menunggu persetujuan dokter'), findsNWidgets(2));
    expect(find.text('Observasi terlambat'), findsOneWidget);
    expect(find.text('45 th · L · Syok sepsis'), findsWidgets);
    await tester.scrollUntilVisible(find.text('Hartini'), 200);
    expect(find.text('NEWS2 3'), findsOneWidget);
    expect(find.text('Ringkasan Eir siap'), findsOneWidget);
    expect(find.text('Belum dinilai'), findsOneWidget);
    expect(find.text('Belum dinilai · masuk 08.42'), findsOneWidget);
    expect(find.text('Masuk 1 jam 15 mnt lalu'), findsOneWidget);
    expect(find.text('Review diajukan'), findsOneWidget);
    expect(find.text('Sedang tindakan'), findsOneWidget);
    // Badge jumlah peringatan di kepala halaman.
    expect(find.byTooltip('1 peringatan'), findsOneWidget);
    await tutupAplikasi(tester);
    semantik.dispose();
  });

  testWidgets('alergi dari keluarga tetap ada di kartu walaupun peringatannya sudah hilang (FR-08)', (tester) async {
    aturAntrean(
      repo,
      items: [
        jsonItemTunggu(keluarga: jsonInformasiKeluarga()),
        jsonItemTunggu(
          id: 'k2',
          nama: 'Sari',
          bed: 'ICU-3',
          keluarga: jsonInformasiKeluarga(penting: const [], alergi: const ['Tidak ada']),
        ),
        jsonItemTunggu(
          id: 'k3',
          nama: 'Joko',
          bed: 'ICU-4',
          keluarga: jsonInformasiKeluarga(penting: const [], alergi: const []),
        ),
      ],
    );
    await jalankanAplikasi(tester, repo);
    await gulirSampaiAda(tester, find.text('Alergi menurut keluarga: Amoksisilin, kulit gatal'));
    expect(find.text('Alergi obat'), findsOneWidget);
    await gulirSampaiAda(tester, find.text('Alergi menurut keluarga: Tidak ada'));
    await gulirSampaiAda(tester, find.text('Joko'));
    expect(find.textContaining('Alergi menurut keluarga'), findsAtLeastNWidgets(1));
    await tutupAplikasi(tester);
  });

  testWidgets('daftar kosong dan error saat memuat pertama kali', (tester) async {
    var gagal = true;
    when(() => repo.daftarTunggu()).thenAnswer((_) async {
      if (gagal) {
        throw const GalatApi(status: 0, tipe: GalatApi.tipeJaringan, judul: 'Tidak dapat terhubung ke server.');
      }
      return daftarTunggu([]);
    });
    when(() => repo.peringatan()).thenAnswer((_) async => []);
    await jalankanAplikasi(tester, repo);
    expect(find.text('Tidak dapat terhubung ke server.'), findsOneWidget);
    // Server tidak terjangkau: ditambah ilustrasi koneksi terputus (Tahap 9).
    expect(_ilustrasi(JenisIlustrasi.koneksiPutus), findsOneWidget);

    gagal = false;
    await tester.tap(find.text('Coba lagi'));
    await tester.pumpAndSettle();
    expect(find.text('Belum ada pasien yang dirawat di ICU.'), findsOneWidget);
    expect(_ilustrasi(JenisIlustrasi.papanKosong), findsOneWidget);
    expect(find.byType(DenahIcu), findsNothing);
    // Perawat bisa langsung mencatat pasien masuk dari papan yang kosong.
    await tester.tap(find.text('Pasien Masuk').first);
    await tester.pumpAndSettle();
    expect(find.text('Pasien Masuk ICU'), findsOneWidget);
    await tutupAplikasi(tester);
  });

  testWidgets('galat selain jaringan tidak menampilkan ilustrasi; dokter tidak punya tombol Pasien Masuk', (
    tester,
  ) async {
    var gagal = true;
    when(() => repo.daftarTunggu()).thenAnswer((_) async {
      if (gagal) throw const GalatApi(status: 500, tipe: 'about:blank', judul: 'Terjadi kesalahan pada server');
      return daftarTunggu([]);
    });
    when(() => repo.peringatan()).thenAnswer((_) async => []);
    await jalankanAplikasi(tester, repo, peran: 'dokter');
    expect(find.text('Terjadi kesalahan pada server'), findsOneWidget);
    expect(find.byType(Ilustrasi), findsNothing);

    gagal = false;
    await tester.tap(find.text('Coba lagi'));
    await tester.pumpAndSettle();
    expect(_ilustrasi(JenisIlustrasi.papanKosong), findsOneWidget);
    expect(find.widgetWithText(OutlinedButton, 'Pasien Masuk'), findsNothing);
    await tutupAplikasi(tester);
  });

  testWidgets('denah ICU: bed standar dan tambahan, bed kosong, perangkat, dan membuka pasien', (tester) async {
    aturAntrean(
      repo,
      items: [
        jsonItemTunggu(
          id: idKunjunganDua,
          nama: 'Sri Wahyuni',
          level: 'kritis',
          idTriaseTerakhir: idTriaseKritis,
          bed: 'ICU-1',
          perangkat: jsonPerangkatBed(nama: 'Simulator ICU-1'),
        ),
        jsonItemTunggu(
          perangkat: jsonPerangkatBed(status: 'terputus'),
          penilaianPerangkat: jsonPenilaianPerangkat(),
        ),
        jsonItemTunggu(id: 'k4', nama: 'Agus Pratama', level: null, bed: 'ICU-8', tanda: 'belum_dinilai'),
        jsonItemTunggu(id: 'k5', nama: 'Lina', level: 'rendah', bed: 'HCU-1', tanda: 'normal'),
        jsonItemTunggu(id: 'k6', nama: 'Tanpa Bed', level: 'sedang', bed: null, tanda: 'normal'),
      ],
    );
    when(() => repo.detailTriase(idTriaseKritis)).thenAnswer((_) async => triaseDetail(id: idTriaseKritis));
    final semantik = tester.ensureSemantics();
    await jalankanAplikasi(tester, repo, peran: 'dokter');

    final denah = find.byType(DenahIcu);
    expect(denah, findsOneWidget);
    // Delapan bed standar selalu tampil, ditambah bed lain yang terisi di belakangnya.
    for (final bed in ['ICU-1', 'ICU-2', 'ICU-3', 'ICU-4', 'ICU-5', 'ICU-6', 'ICU-7', 'ICU-8', 'HCU-1']) {
      expect(
        find.descendant(of: denah, matching: find.text(bed)),
        findsOneWidget,
        reason: bed,
      );
    }
    expect(find.descendant(of: denah, matching: find.text('kosong')), findsNWidgets(5));
    expect(find.bySemanticsLabel('Bed ICU-3 kosong'), findsOneWidget);
    expect(find.bySemanticsLabel('Bed ICU-1, Sri Wahyuni, Kritis, perangkat terhubung'), findsOneWidget);
    expect(
      find.bySemanticsLabel('Bed ICU-2, Budi Santoso, Tinggi, memburuk menurut perangkat, perangkat terputus'),
      findsOneWidget,
    );
    expect(find.bySemanticsLabel('Bed ICU-8, Agus Pratama, belum dinilai'), findsOneWidget);
    expect(find.bySemanticsLabel('Bed HCU-1, Lina, Rendah'), findsOneWidget);
    // Bed yang memburuk menurut perangkat diberi ikon monitor merah.
    expect(find.descendant(of: denah, matching: find.byIcon(Icons.monitor_heart_outlined)), findsOneWidget);

    // Dokter mengetuk bed pasien yang belum dinilai: hanya pesan, tidak membuka form.
    await tester.tap(find.descendant(of: denah, matching: find.text('ICU-8')));
    await tester.pumpAndSettle();
    expect(find.text('Pasien ini belum dinilai perawat.'), findsOneWidget);
    // Bed kosong tidak bisa diketuk.
    await tester.tap(find.descendant(of: denah, matching: find.text('ICU-3')));
    await tester.pumpAndSettle();
    expect(find.text('Hasil Penilaian'), findsNothing);

    await tester.tap(find.descendant(of: denah, matching: find.text('ICU-1')));
    await tester.pumpAndSettle();
    expect(find.text('Hasil Penilaian'), findsOneWidget);
    await tutupAplikasi(tester);
    semantik.dispose();
  });

  testWidgets('perawat mengetuk bed pasien yang belum dinilai membuka penilaian awal', (tester) async {
    aturAntrean(
      repo,
      items: [jsonItemTunggu(level: null, bed: 'ICU-4', tanda: 'belum_dinilai')],
    );
    await jalankanAplikasi(tester, repo);
    await tester.tap(find.descendant(of: find.byType(DenahIcu), matching: find.text('ICU-4')));
    await tester.pumpAndSettle();
    expect(find.text('Penilaian Awal'), findsOneWidget);
    await tutupAplikasi(tester);
  });

  testWidgets('angka tanda vital terakhir di kartu, dari perangkat atau dari observasi', (tester) async {
    aturAntrean(
      repo,
      items: [
        jsonItemTunggu(
          nama: 'Dari Perangkat',
          perangkat: jsonPerangkatBed(),
          tandaVital: jsonTandaVitalTerakhir(
            sumber: 'perangkat',
            waktu: '2026-11-02T02:01:30Z',
            sistolik: null,
            diastolik: null,
            nadi: 134,
            napas: null,
            suhu: 39.3,
            saturasi: 91,
          ),
        ),
        jsonItemTunggu(id: idKunjunganDua, nama: 'Dari Observasi', bed: 'ICU-3', tandaVital: jsonTandaVitalTerakhir()),
        jsonItemTunggu(
          id: 'k3',
          nama: 'Sistolik Saja',
          bed: 'ICU-4',
          tandaVital: jsonTandaVitalTerakhir(diastolik: null, nadi: null, napas: null, suhu: null, saturasi: 92.5),
        ),
        jsonItemTunggu(
          id: 'k4',
          nama: 'Kosong',
          bed: 'ICU-5',
          tandaVital: jsonTandaVitalTerakhir(
            sistolik: null,
            diastolik: null,
            nadi: null,
            napas: null,
            suhu: null,
            saturasi: null,
          ),
        ),
        jsonItemTunggu(id: 'k5', nama: 'Tanpa Angka', bed: 'ICU-6'),
      ],
    );
    final semantik = tester.ensureSemantics();
    await jalankanAplikasi(tester, repo);

    final baris = find.byType(BarisTandaVital);
    await gulirSampaiAda(tester, find.text('Dari Perangkat'));
    expect(find.text('134'), findsOneWidget);
    expect(find.text('91%'), findsOneWidget);
    expect(find.text('39,3°'), findsOneWidget);
    expect(find.text('perangkat 09.01'), findsOneWidget);
    expect(
      find.bySemanticsLabel('Tanda vital dari perangkat pukul 09.01, nadi 134, saturasi 91 persen, suhu 39,3 derajat'),
      findsOneWidget,
    );
    // Perangkat yang terhubung ditandai garis detak.
    expect(find.byType(GarisDetak), findsOneWidget);

    await gulirSampaiAda(tester, find.text('120/80'));
    expect(find.text('36,8°'), findsOneWidget);
    expect(find.text('98%'), findsOneWidget);
    expect(
      find.bySemanticsLabel(
        'Tanda vital observasi terakhir, tekanan darah 120 per 80, nadi 80, saturasi 98 persen, suhu 36,8 derajat, '
        'laju napas 18',
      ),
      findsOneWidget,
    );
    await gulirSampaiAda(tester, find.text('92,5%'));
    expect(
      find.bySemanticsLabel('Tanda vital observasi terakhir, tekanan darah sistolik 120, saturasi 92,5 persen'),
      findsOneWidget,
    );
    // Kartu tanpa data tidak menampilkan baris tanda vital; data yang semuanya kosong tidak menampilkan chip.
    await gulirSampaiAda(tester, find.text('Tanpa Angka'));
    Finder kartu(String nama) => find.ancestor(of: find.text(nama), matching: find.byType(BarisPasienTunggu));
    expect(find.descendant(of: kartu('Tanpa Angka'), matching: baris), findsNothing);
    expect(find.descendant(of: kartu('Kosong'), matching: baris), findsOneWidget);
    expect(find.descendant(of: kartu('Kosong'), matching: find.byType(IkonMedis)), findsNothing);
    await tutupAplikasi(tester);
    semantik.dispose();
  });

  testWidgets('dimuat ulang tiap 15 detik, peringatan baru muncul sebagai toast (TC-12)', (tester) async {
    aturAntrean(repo);
    await jalankanAplikasi(tester, repo);
    verify(() => repo.daftarTunggu()).called(1);

    when(() => repo.peringatan()).thenAnswer((_) async => [peringatan()]);
    await tester.pump(const Duration(seconds: 15));
    await tester.pumpAndSettle();
    verify(() => repo.daftarTunggu()).called(1);
    expect(find.textContaining('Menunggu persetujuan dokter: Sri Wahyuni'), findsOneWidget);

    // Peringatan yang sama tidak dimunculkan lagi.
    await tester.pump(const Duration(seconds: 15));
    await tester.pumpAndSettle();
    expect(find.byType(SnackBar), findsOneWidget);

    // Toast bisa langsung membuka hasil penilaian pasien.
    when(() => repo.detailTriase(idTriaseKritis))
        .thenAnswer((_) async => triaseDetail(id: idTriaseKritis, level: 'kritis'));
    await tester.tap(find.text('Lihat'));
    await tester.pumpAndSettle();
    expect(find.text('Hasil Penilaian'), findsOneWidget);
    await tutupAplikasi(tester);
  });

  testWidgets('beberapa peringatan baru sekaligus diringkas dalam satu toast', (tester) async {
    aturAntrean(repo);
    await jalankanAplikasi(tester, repo);
    when(() => repo.peringatan()).thenAnswer(
      (_) async => [
        peringatan(),
        peringatan(jenis: 'informasi_penting_eir', nama: 'Hartini', alasan: 'Alergi obat', idTriaseItem: null),
      ],
    );
    await tester.pump(const Duration(seconds: 15));
    await tester.pumpAndSettle();
    expect(find.text('2 peringatan baru, salah satunya Sri Wahyuni.'), findsOneWidget);
    await tutupAplikasi(tester);
  });

  testWidgets('gagal memuat ulang tetap menampilkan data terakhir', (tester) async {
    aturAntrean(repo);
    await jalankanAplikasi(tester, repo);
    when(() => repo.daftarTunggu())
        .thenThrow(const GalatApi(status: 0, tipe: GalatApi.tipeJaringan, judul: 'Tidak dapat terhubung ke server.'));
    await tester.pump(const Duration(seconds: 15));
    await tester.pumpAndSettle();
    expect(find.textContaining('data terakhir yang berhasil dimuat'), findsOneWidget);
    expect(find.text('Budi Santoso'), findsOneWidget);
    await tutupAplikasi(tester);
  });

  testWidgets('tarik ke bawah memuat ulang', (tester) async {
    aturAntrean(repo);
    await jalankanAplikasi(tester, repo);
    await tester.fling(find.text('Budi Santoso'), const Offset(0, 400), 1000);
    await tester.pumpAndSettle();
    verify(() => repo.daftarTunggu()).called(2);
    await tutupAplikasi(tester);
  });

  testWidgets('aplikasi di latar belakang berhenti memuat ulang', (tester) async {
    aturAntrean(repo);
    await jalankanAplikasi(tester, repo);
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.inactive);
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.hidden);
    await tester.pump(const Duration(seconds: 45));
    verify(() => repo.daftarTunggu()).called(1);

    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.inactive);
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.resumed);
    await tester.pumpAndSettle();
    verify(() => repo.daftarTunggu()).called(1);
    await tutupAplikasi(tester);
  });

  testWidgets('panel dan lembar peringatan membuka halaman terkait', (tester) async {
    aturAntrean(
      repo,
      daftarPeringatan: [
        peringatan(
          jenis: 'informasi_penting_eir',
          nama: 'Hartini',
          alasan: 'Alergi obat',
          idTriaseItem: null,
          idKunjunganItem: idKunjungan,
        ),
      ],
    );
    when(() => repo.ringkasanEir(idKunjungan)).thenAnswer(
      (_) async => ringkasanEir(
        status: 'berjalan',
        denganRingkasan: false,
        tandaBahaya: 'Alergi obat; Memakai obat pengencer darah',
      ),
    );
    await jalankanAplikasi(tester, repo);

    await tester.tap(find.byTooltip('1 peringatan'));
    await tester.pumpAndSettle();
    expect(find.text('Hartini: Informasi penting dari keluarga'), findsOneWidget);
    await tester.tap(find.text('Hartini: Informasi penting dari keluarga'));
    await tester.pumpAndSettle();
    expect(find.text('Percakapan Eir'), findsOneWidget);
    expect(find.text('• Alergi obat\n• Memakai obat pengencer darah'), findsOneWidget);
    await kembali(tester);

    await tester.tap(find.text('Hartini: Alergi obat'));
    await tester.pumpAndSettle();
    expect(find.text('Percakapan Eir'), findsOneWidget);
    await tutupAplikasi(tester);
  });

  testWidgets('lembar peringatan kosong', (tester) async {
    aturAntrean(repo);
    await jalankanAplikasi(tester, repo);
    await tester.tap(find.byTooltip('Peringatan'));
    await tester.pumpAndSettle();
    expect(find.text('Tidak ada peringatan.'), findsOneWidget);
    await tutupAplikasi(tester);
  });

  testWidgets('perawat membuka hasil, form observasi, dan kode QR dari kartu', (tester) async {
    aturAntrean(
      repo,
      items: [
        jsonItemTunggu(),
        jsonItemTunggu(id: 'k4', nama: 'Agus Pratama', level: null, bed: 'ICU-8', tanda: 'belum_dinilai', batas: null),
      ],
    );
    when(() => repo.detailTriase(idTriase)).thenAnswer((_) async => triaseDetail());
    when(() => repo.tautanEir(idKunjungan)).thenAnswer((_) async => tautanEir());
    await jalankanAplikasi(tester, repo);

    await tester.tap(find.text('Budi Santoso'));
    await tester.pumpAndSettle();
    expect(find.text('Hasil Penilaian'), findsOneWidget);
    await kembali(tester);

    await tester.tap(find.text('Observasi'));
    await tester.pumpAndSettle();
    expect(find.text('Observasi Pasien'), findsOneWidget);
    expect(find.text('Observasi · Bed ICU-2'), findsOneWidget);
    await kembali(tester);

    await ketuk(tester, find.text('QR Eir').first);
    expect(find.textContaining('Berlaku sampai'), findsOneWidget);
    await kembali(tester);

    await ketuk(tester, find.text('Nilai awal'));
    expect(find.text('Penilaian Awal'), findsOneWidget);
    await kembali(tester);

    await ketuk(tester, find.text('Agus Pratama'));
    expect(find.text('Penilaian Awal'), findsOneWidget);
    await tutupAplikasi(tester);
  });

  testWidgets('dokter tidak melihat tombol observasi dan tab Pasien Masuk', (tester) async {
    aturAntrean(
      repo,
      items: [
        jsonItemTunggu(),
        jsonItemTunggu(id: 'k4', nama: 'Agus Pratama', level: null, tanda: 'belum_dinilai', batas: null),
      ],
    );
    await jalankanAplikasi(tester, repo, peran: 'dokter');
    expect(find.text('Pasien Masuk'), findsNothing);
    expect(find.text('Observasi'), findsNothing);
    expect(find.text('QR Eir'), findsNothing);
    await ketuk(tester, find.text('Agus Pratama'));
    expect(find.text('Pasien ini belum dinilai perawat.'), findsOneWidget);

    // Navigasi bawah dokter: Prioritas, Riwayat, Profil.
    await tester.tap(find.text('Profil'));
    await tester.pumpAndSettle();
    expect(find.text('dr. Bagus Kurniawan'), findsOneWidget);
    await tester.tap(find.text('Riwayat'));
    await tester.pumpAndSettle();
    expect(find.text('Riwayat Pasien'), findsOneWidget);
    await tester.tap(find.text('Prioritas'));
    await tester.pumpAndSettle();
    expect(find.text('Prioritas Pasien ICU'), findsOneWidget);
    await tutupAplikasi(tester);
  });

  test('kunci peringatan membedakan jenis, kunjungan, triase, dan sesi', () {
    final a = peringatan();
    final b = peringatan(jenis: 'observasi_terlambat');
    expect(kunciPeringatan(a), isNot(kunciPeringatan(b)));
    expect(kunciPeringatan(a), kunciPeringatan(peringatan()));
    expect(ItemPeringatanJenis.menungguPersetujuan.json, 'menunggu_persetujuan');
  });
}

Finder _ilustrasi(JenisIlustrasi jenis) =>
    find.byWidgetPredicate((widget) => widget is Ilustrasi && widget.jenis == jenis);
