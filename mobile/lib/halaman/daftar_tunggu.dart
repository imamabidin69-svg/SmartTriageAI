import 'package:material_ui/material_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../api/generated/models/item_daftar_tunggu.dart';
import '../api/generated/models/item_daftar_tunggu_status_tanda.dart';
import '../api/generated/models/perangkat_bed_status_koneksi.dart';
import '../api/generated/models/peran.dart';
import '../api/generated/models/risk_level.dart';
import '../api/generated/models/status_kunjungan.dart';
import '../api/generated/models/tanda_vital_terakhir.dart';
import '../api/generated/models/tanda_vital_terakhir_sumber.dart';
import '../komponen/informasi_keluarga.dart';
import '../komponen/peringatan.dart';
import '../komponen/umum.dart';
import '../komponen/visual.dart';
import '../konfigurasi.dart';
import '../rute.dart';
import '../state/antrean.dart';
import '../state/sesi.dart';
import '../tema.dart';
import '../util/format.dart';
import '../util/label.dart';

/// Papan Prioritas ICU (pengganti Daftar Tunggu SKPL Tabel 7.1 no. 2): pasien yang masih di ICU, sudah diurutkan
/// server menurut siapa yang harus ditangani lebih dulu. Setiap kartu memuat bed, level, skor NEWS2, level
/// memburuk, waktu sejak observasi terakhir dibanding intervalnya, dan penanda persetujuan dokter. Tahap 9
/// menambah denah bed, angka tanda vital terakhir, bentuk level, dan ilustrasi saat papan kosong.
class HalamanDaftarTunggu extends ConsumerWidget {
  const HalamanDaftarTunggu({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final antrean = ref.watch(antreanProvider);
    return Scaffold(
      appBar: AppBar(title: const Text('Prioritas Pasien ICU'), actions: const [TombolPeringatan()]),
      body: switch (antrean) {
        AsyncData(:final value) => RefreshIndicator(
          onRefresh: () => ref.read(antreanProvider.notifier).muatUlang(),
          child: _IsiDaftar(value, perawat: ref.watch(peranProvider) == Peran.perawat),
        ),
        AsyncError(:final error) => TampilanGalat(error, cobaLagi: () => ref.invalidate(antreanProvider)),
        _ => const TampilanMemuat(pesan: 'Memuat papan prioritas...'),
      },
    );
  }
}

class _IsiDaftar extends StatelessWidget {
  const _IsiDaftar(this.data, {required this.perawat});

  final DataAntrean data;
  final bool perawat;

  @override
  Widget build(BuildContext context) {
    final items = data.daftar.items;
    final galat = data.galatMuatUlang;
    final jumlah = <RiskLevel, int>{};
    var belumDinilai = 0;
    for (final item in items) {
      final level = item.triaseTerakhir?.riskLevel;
      if (level == null) {
        belumDinilai++;
      } else {
        jumlah[level] = (jumlah[level] ?? 0) + 1;
      }
    }
    return ListView(
      padding: const EdgeInsets.only(bottom: 24),
      physics: const AlwaysScrollableScrollPhysics(),
      children: [
        _Sensus(jumlah: jumlah, belumDinilai: belumDinilai),
        _BarisKeterangan(jumlahPasien: items.length, waktuMuat: data.waktuMuat),
        if (galat != null)
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 0, 16, 12),
            child: KotakPesan(
              '${galat.pesan} Daftar di bawah adalah data terakhir yang berhasil dimuat.',
              jenis: JenisPesan.peringatan,
            ),
          ),
        if (data.peringatan.isNotEmpty) ...[PanelPeringatan(data.peringatan), const SizedBox(height: 12)],
        if (items.isEmpty)
          KeadaanKosong(
            ilustrasi: JenisIlustrasi.papanKosong,
            judul: 'Belum ada pasien yang dirawat di ICU.',
            penjelasan: 'Pasien yang masuk ICU akan muncul di sini, diurutkan menurut prioritas penanganan.',
            aksi: perawat
                ? OutlinedButton.icon(
                    onPressed: () => context.go(Rute.triaseBaru),
                    icon: const Icon(Icons.person_add_alt),
                    label: const Text('Pasien Masuk'),
                  )
                : null,
          )
        else ...[
          DenahIcu(items),
          const SizedBox(height: 12),
          const Divider(),
          for (final (i, item) in items.indexed) BarisPasienTunggu(item, urutan: i + 1),
        ],
      ],
    );
  }
}

/// Ringkasan jumlah pasien per level dalam satu baris angka, seperti kepala papan pantau ICU.
class _Sensus extends StatelessWidget {
  const _Sensus({required this.jumlah, required this.belumDinilai});

  final Map<RiskLevel, int> jumlah;
  final int belumDinilai;

  @override
  Widget build(BuildContext context) {
    final sel = <(RiskLevel?, String, Color, int, String)>[
      for (final level in const [RiskLevel.kritis, RiskLevel.tinggi, RiskLevel.sedang, RiskLevel.rendah])
        (
          level,
          labelLevel(level),
          Warna.level(level),
          jumlah[level] ?? 0,
          '${labelLevel(level)}: ${jumlah[level] ?? 0}',
        ),
      (null, 'Belum', Warna.belum, belumDinilai, 'Belum dinilai: $belumDinilai'),
    ];
    return DecoratedBox(
      decoration: const BoxDecoration(
        color: Colors.white,
        border: Border(bottom: BorderSide(color: Warna.garis)),
      ),
      child: Row(
        children: [
          for (final (i, (level, label, warna, n, bacaan)) in sel.indexed)
            Expanded(
              child: Semantics(
                container: true,
                label: '$bacaan pasien',
                excludeSemantics: true,
                child: Container(
                  padding: const EdgeInsets.only(top: 8, bottom: 8),
                  decoration: BoxDecoration(
                    border: Border(
                      top: BorderSide(color: warna, width: 4),
                      left: i == 0 ? BorderSide.none : const BorderSide(color: Warna.garisLembut),
                    ),
                  ),
                  child: Column(
                    children: [
                      Text(
                        '$n',
                        style: TextStyle(
                          fontSize: 22,
                          fontWeight: FontWeight.w700,
                          height: 1.15,
                          color: n == 0 ? Warna.nol : Warna.teks,
                        ),
                      ),
                      Row(
                        mainAxisAlignment: MainAxisAlignment.center,
                        children: [
                          BentukLevel(level, ukuran: 11),
                          const SizedBox(width: 3),
                          Flexible(
                            child: Text(
                              label,
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                              style: const TextStyle(fontSize: 12, color: Warna.teksRedup),
                            ),
                          ),
                        ],
                      ),
                    ],
                  ),
                ),
              ),
            ),
        ],
      ),
    );
  }
}

class _BarisKeterangan extends StatelessWidget {
  const _BarisKeterangan({required this.jumlahPasien, required this.waktuMuat});

  final int jumlahPasien;
  final DateTime waktuMuat;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.fromLTRB(16, 10, 16, 10),
      child: Wrap(
        alignment: WrapAlignment.spaceBetween,
        spacing: 12,
        runSpacing: 4,
        children: [
          Text(
            '$jumlahPasien dari $jumlahBedIcu bed terisi',
            style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w700),
          ),
          Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              const Icon(Icons.sync, size: 16, color: Warna.teksSamar),
              const SizedBox(width: 4),
              Text('Diperbarui ${jamWib(waktuMuat)}', style: const TextStyle(fontSize: 14, color: Warna.teksSamar)),
            ],
          ),
        ],
      ),
    );
  }
}

/// Satu pasien di papan prioritas: garis warna level di kiri, nomor urut dan bed, nama dan level, dasar penilaian,
/// waktu sejak observasi terakhir, penanda, dan tombol aksi untuk perawat.
class BarisPasienTunggu extends ConsumerWidget {
  const BarisPasienTunggu(this.item, {super.key, this.urutan});

  final ItemDaftarTunggu item;

  /// Nomor urut prioritas di papan (1 = ditangani paling dulu).
  final int? urutan;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final peran = ref.watch(peranProvider);
    final triase = item.triaseTerakhir;
    final pasien = item.pasien;
    final terlambat = item.statusTanda == ItemDaftarTungguStatusTanda.observasiTerlambat;
    final tindakan = item.status == StatusKunjungan.ditangani;
    final identitas = [
      if (pasien.usia != null) '${pasien.usia} th',
      singkatanKelamin(pasien.jenisKelamin),
      if (item.diagnosisMasuk != null) item.diagnosisMasuk!,
    ].join(' · ');

    final batas = item.batasTungguMenit;
    final dasar = triase == null
        ? 'Belum dinilai · masuk ${jamWib(item.waktuDatang)}'
        : dasarPenilaian(
            skorNews2: triase.skorNews2,
            levelModel: triase.levelModel,
            ventilator: triase.ventilator,
            vasopresor: triase.vasopresor,
          );
    final waktu = <Widget>[
      Text(
        triase == null
            ? 'Masuk ${durasiMenit(item.lamaMenungguMenit)} lalu'
            : 'Observasi ${durasiMenit(item.lamaMenungguMenit)} lalu',
      ),
      if (triase != null && terlambat && batas != null)
        Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            const Icon(Icons.schedule, size: 16, color: Warna.galat),
            const SizedBox(width: 3),
            Flexible(
              child: Text(
                'lewat interval $batas mnt',
                style: const TextStyle(color: Warna.galat, fontWeight: FontWeight.w700),
              ),
            ),
          ],
        )
      else if (triase != null && batas != null)
        Text('interval $batas mnt'),
    ];

    final tanda = <Widget>[
      if (tindakan) const Tanda('Sedang tindakan', warna: Warna.utama, ikon: Icons.medical_services_outlined),
      if (terlambat) const Tanda('Observasi terlambat', warna: Warna.waspada, ikon: Icons.update),
      if (item.reviewDiajukan)
        const Tanda('Review diajukan', warna: Warna.waspada, ikon: Icons.rate_review_outlined)
      else if (item.menungguValidasi)
        const Tanda('Menunggu persetujuan dokter', warna: Warna.galat, ikon: Icons.priority_high),
      if (item.ringkasanEirSiap)
        const Tanda('Ringkasan Eir siap', warna: Warna.utama, ikon: Icons.description_outlined),
      ?_tandaKoneksi(),
    ];
    final penilaianAlat = item.penilaianPerangkat;
    final tandaVital = item.tandaVitalTerakhir;
    final keluarga = item.informasiKeluarga;

    final perawat = peran == Peran.perawat;
    final gayaAksi = OutlinedButton.styleFrom(
      minimumSize: const Size(48, 40),
      padding: const EdgeInsets.symmetric(horizontal: 12),
      textStyle: const TextStyle(fontFamily: hurufAplikasi, fontSize: 14, fontWeight: FontWeight.w700),
    );
    final aksi = <Widget>[
      if (perawat)
        OutlinedButton.icon(
          style: gayaAksi,
          onPressed: () => _bukaForm(context, ulang: triase != null),
          icon: const Icon(Icons.edit_note, size: 20),
          label: Text(triase == null ? 'Nilai awal' : 'Observasi'),
        ),
      if (perawat)
        OutlinedButton.icon(
          style: gayaAksi,
          onPressed: () => context.push(Rute.kodeQrEir(item.idKunjungan), extra: pasien),
          icon: const Icon(Icons.qr_code_2, size: 20),
          label: const Text('QR Eir'),
        ),
    ];

    final bed = item.nomorBed;
    return Material(
      color: Colors.white,
      child: InkWell(
        onTap: () => _buka(context, peran),
        child: Container(
          decoration: BoxDecoration(
            border: Border(
              left: BorderSide(color: triase == null ? Warna.belum : Warna.level(triase.riskLevel), width: 5),
              bottom: const BorderSide(color: Warna.garis),
            ),
          ),
          padding: const EdgeInsets.fromLTRB(12, 12, 14, 12),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  if (urutan != null)
                    Semantics(
                      label: 'Prioritas ke-$urutan',
                      excludeSemantics: true,
                      child: Container(
                        width: 28,
                        margin: const EdgeInsets.only(right: 8, top: 1),
                        padding: const EdgeInsets.symmetric(vertical: 2),
                        decoration: BoxDecoration(
                          color: Warna.latar,
                          borderRadius: BorderRadius.circular(4),
                          border: Border.all(color: Warna.garis),
                        ),
                        child: Text(
                          '$urutan',
                          textAlign: TextAlign.center,
                          style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14),
                        ),
                      ),
                    ),
                  Expanded(
                    child: Wrap(
                      spacing: 8,
                      crossAxisAlignment: WrapCrossAlignment.center,
                      children: [
                        if (bed != null)
                          Text(
                            bed,
                            style: const TextStyle(fontSize: 17, fontWeight: FontWeight.w700, color: Warna.kepala),
                          ),
                        Text(pasien.nama, style: const TextStyle(fontSize: 17, fontWeight: FontWeight.w700)),
                      ],
                    ),
                  ),
                  const SizedBox(width: 8),
                  if (triase != null) LencanaRisiko(triase.riskLevel) else const LencanaBelumTriase(),
                ],
              ),
              const SizedBox(height: 2),
              Text(identitas, style: const TextStyle(color: Warna.teksRedup, fontSize: 14)),
              const SizedBox(height: 5),
              Text(dasar, style: const TextStyle(fontSize: 15)),
              const SizedBox(height: 4),
              DefaultTextStyle.merge(
                style: const TextStyle(color: Warna.teksRedup, fontSize: 14),
                child: Wrap(spacing: 12, runSpacing: 2, children: waktu),
              ),
              if (keluarga != null) PitaInformasiKeluarga(keluarga),
              if (penilaianAlat != null && penilaianAlat.lebihTinggi)
                PitaPerangkat(
                  'Perangkat: ${labelLevel(penilaianAlat.riskLevel)} (NEWS2 ${penilaianAlat.skorNews2}), '
                  'perlu observasi',
                ),
              if (tandaVital != null) ...[const SizedBox(height: 8), BarisTandaVital(tandaVital)],
              if (tanda.isNotEmpty) ...[const SizedBox(height: 8), Wrap(spacing: 12, runSpacing: 6, children: tanda)],
              if (aksi.isNotEmpty) ...[
                const SizedBox(height: 8),
                Align(
                  alignment: Alignment.centerRight,
                  child: Wrap(spacing: 8, runSpacing: 8, children: aksi),
                ),
              ],
            ],
          ),
        ),
      ),
    );
  }

  /// Status koneksi perangkat di samping bed. Perangkat yang terhubung ditandai garis detak (Tahap 9).
  Widget? _tandaKoneksi() {
    final alat = item.perangkat;
    if (alat == null) return null;
    final label = labelStatusKoneksi(alat.statusKoneksi);
    return switch (alat.statusKoneksi) {
      PerangkatBedStatusKoneksi.terhubung => Tanda(label, warna: Warna.teksSamar, penanda: const GarisDetak()),
      _ => Tanda(label, warna: Warna.waspada, ikon: Icons.sensors_off),
    };
  }

  void _bukaForm(BuildContext context, {required bool ulang}) => bukaFormObservasi(context, item, ulang: ulang);

  void _buka(BuildContext context, Peran? peran) => bukaPasien(context, item, peran);
}

void bukaFormObservasi(BuildContext context, ItemDaftarTunggu item, {required bool ulang}) {
  context.push(
    Rute.formTriase(item.idKunjungan),
    extra: InfoFormTriase(
      pasien: item.pasien,
      nomorBed: item.nomorBed,
      waktuDatang: item.waktuDatang,
      triaseUlang: ulang,
      ringkasanEirSiap: item.ringkasanEirSiap,
    ),
  );
}

/// Membuka pasien dari papan: hasil penilaian terakhir, atau form penilaian awal bila belum pernah dinilai.
void bukaPasien(BuildContext context, ItemDaftarTunggu item, Peran? peran) {
  final triase = item.triaseTerakhir;
  if (triase != null) {
    context.push(Rute.hasil(triase.idTriase));
  } else if (peran == Peran.perawat) {
    bukaFormObservasi(context, item, ulang: false);
  } else {
    tampilkanPesan(context, 'Pasien ini belum dinilai perawat.');
  }
}

/// Kotak merah di kartu saat penilaian dari data perangkat lebih tinggi dari observasi terakhir (Tahap 8 dan 9).
class PitaPerangkat extends StatelessWidget {
  const PitaPerangkat(this.teks, {super.key});

  final String teks;

  @override
  Widget build(BuildContext context) {
    return Container(
      margin: const EdgeInsets.only(top: 8),
      padding: const EdgeInsets.fromLTRB(9, 7, 10, 7),
      decoration: BoxDecoration(
        color: Warna.galatMuda,
        border: Border.all(color: Warna.galatGaris),
        borderRadius: BorderRadius.circular(8),
      ),
      child: Row(
        children: [
          const Icon(Icons.monitor_heart_outlined, size: 20, color: Warna.galat),
          const SizedBox(width: 7),
          Expanded(
            child: Text(
              teks,
              style: const TextStyle(color: Warna.galat, fontSize: 14, fontWeight: FontWeight.w700, height: 1.3),
            ),
          ),
        ],
      ),
    );
  }
}

/// Angka tanda vital terakhir di kartu papan (Tahap 9): median perangkat 5 menit terakhir, atau observasi terakhir
/// bila tidak ada data perangkat. Angka dari perangkat diberi keterangan jamnya.
class BarisTandaVital extends StatelessWidget {
  const BarisTandaVital(this.data, {super.key});

  final TandaVitalTerakhir data;

  @override
  Widget build(BuildContext context) {
    final sistolik = data.tdSistolik;
    final diastolik = data.tdDiastolik;
    final nadi = data.nadi;
    final saturasi = data.saturasi;
    final suhu = data.suhu;
    final napas = data.lajuNapas;
    final isi = <(JenisIkonMedis, String, String)>[
      if (sistolik != null)
        (
          JenisIkonMedis.tekananDarah,
          diastolik == null ? '$sistolik' : '$sistolik/$diastolik',
          diastolik == null ? 'tekanan darah sistolik $sistolik' : 'tekanan darah $sistolik per $diastolik',
        ),
      if (nadi != null) (JenisIkonMedis.nadi, '$nadi', 'nadi $nadi'),
      if (saturasi != null) (JenisIkonMedis.saturasi, '${angka(saturasi)}%', 'saturasi ${angka(saturasi)} persen'),
      if (suhu != null) (JenisIkonMedis.suhu, '${angka(suhu)}°', 'suhu ${angka(suhu)} derajat'),
      if (napas != null) (JenisIkonMedis.lajuNapas, '$napas', 'laju napas $napas'),
    ];
    if (isi.isEmpty) return const SizedBox.shrink();
    final dariPerangkat = data.sumber == TandaVitalTerakhirSumber.perangkat;
    final jam = jamWib(data.waktu);
    return Semantics(
      container: true,
      excludeSemantics: true,
      label: [
        dariPerangkat ? 'Tanda vital dari perangkat pukul $jam' : 'Tanda vital observasi terakhir',
        for (final (_, _, bacaan) in isi) bacaan,
      ].join(', '),
      child: Wrap(
        spacing: 6,
        runSpacing: 6,
        crossAxisAlignment: WrapCrossAlignment.center,
        children: [
          for (final (ikon, teks, _) in isi) _ChipTandaVital(ikon, teks),
          if (dariPerangkat) Text('perangkat $jam', style: const TextStyle(fontSize: 12, color: Warna.teksSamar)),
        ],
      ),
    );
  }
}

class _ChipTandaVital extends StatelessWidget {
  const _ChipTandaVital(this.ikon, this.teks);

  final JenisIkonMedis ikon;
  final String teks;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.fromLTRB(3, 2, 7, 2),
      decoration: BoxDecoration(color: Warna.utamaMuda, borderRadius: BorderRadius.circular(7)),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          IkonMedis(ikon, ukuran: 18),
          const SizedBox(width: 3),
          Text(
            teks,
            style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w700, fontFeatures: angkaRata),
          ),
        ],
      ),
    );
  }
}

/// Denah ICU (Tahap 9): satu kotak per bed dengan bentuk level dari observasi terakhir, ikon bed berwarna level,
/// titik untuk perangkat yang terhubung, dan garis merah bila data perangkat menunjukkan perburukan. Bed standar
/// ICU-1 sampai ICU-8 selalu tampil; bed lain yang terisi ditambahkan di belakang. Mengetuk bed membuka pasiennya.
class DenahIcu extends ConsumerWidget {
  const DenahIcu(this.items, {super.key});

  final List<ItemDaftarTunggu> items;

  static const _kolom = 4;
  static const _jarak = 6.0;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final peran = ref.watch(peranProvider);
    final perBed = <String, ItemDaftarTunggu>{for (final item in items) ?item.nomorBed: item};
    final standar = [for (var i = 1; i <= jumlahBedIcu; i++) 'ICU-$i'];
    final bed = [...standar, ...perBed.keys.where((b) => !standar.contains(b)).toList()..sort()];
    return Material(
      color: Colors.white,
      shape: const Border.symmetric(horizontal: BorderSide(color: Warna.garis)),
      child: Padding(
        padding: const EdgeInsets.fromLTRB(16, 12, 16, 14),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Wrap(
              alignment: WrapAlignment.spaceBetween,
              crossAxisAlignment: WrapCrossAlignment.center,
              spacing: 12,
              children: [
                Semantics(
                  header: true,
                  child: const Text('Denah ICU', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w700)),
                ),
                const Text('Ketuk bed untuk membuka pasien', style: TextStyle(fontSize: 12, color: Warna.teksSamar)),
              ],
            ),
            const SizedBox(height: 10),
            LayoutBuilder(
              builder: (context, batas) {
                final lebar = (batas.maxWidth - _jarak * (_kolom - 1)) / _kolom;
                return Wrap(
                  spacing: _jarak,
                  runSpacing: _jarak,
                  children: [
                    for (final nomor in bed)
                      SizedBox(
                        width: lebar,
                        child: _SelBed(
                          nomor,
                          perBed[nomor],
                          onTap: switch (perBed[nomor]) {
                            final item? => () => bukaPasien(context, item, peran),
                            null => null,
                          },
                        ),
                      ),
                  ],
                );
              },
            ),
          ],
        ),
      ),
    );
  }
}

class _SelBed extends StatelessWidget {
  const _SelBed(this.nomor, this.item, {required this.onTap});

  final String nomor;
  final ItemDaftarTunggu? item;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final item = this.item;
    if (item == null) {
      return Semantics(
        container: true,
        excludeSemantics: true,
        label: 'Bed $nomor kosong',
        child: Container(
          constraints: const BoxConstraints(minHeight: 50),
          padding: const EdgeInsets.fromLTRB(7, 5, 7, 5),
          decoration: BoxDecoration(
            color: Warna.latar,
            border: Border.all(color: Warna.garisLembut),
            borderRadius: BorderRadius.circular(8),
          ),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                nomor,
                style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w700, color: Warna.teksSamar),
              ),
              const SizedBox(height: 4),
              const Text('kosong', style: TextStyle(fontSize: 12, color: Warna.teksSamar)),
            ],
          ),
        ),
      );
    }
    final level = item.triaseTerakhir?.riskLevel;
    final naik = item.penilaianPerangkat?.lebihTinggi ?? false;
    final alat = item.perangkat;
    final terhubung = alat?.statusKoneksi == PerangkatBedStatusKoneksi.terhubung;
    final bacaan = [
      'Bed $nomor',
      item.pasien.nama,
      level == null ? 'belum dinilai' : labelLevel(level),
      if (naik) 'memburuk menurut perangkat',
      if (alat != null) labelStatusKoneksi(alat.statusKoneksi).toLowerCase(),
    ].join(', ');
    return Semantics(
      button: true,
      excludeSemantics: true,
      label: bacaan,
      child: Material(
        color: naik ? Warna.galatMuda : Colors.white,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(8),
          side: naik
              ? const BorderSide(color: Warna.galat, width: 2)
              : const BorderSide(color: Warna.garis, width: 1.5),
        ),
        child: InkWell(
          borderRadius: BorderRadius.circular(8),
          onTap: onTap,
          child: Container(
            constraints: const BoxConstraints(minHeight: 50),
            padding: const EdgeInsets.fromLTRB(7, 5, 6, 4),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Row(
                  children: [
                    Expanded(
                      child: Text(
                        nomor,
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w700),
                      ),
                    ),
                    BentukLevel(level, ukuran: 13),
                  ],
                ),
                const SizedBox(height: 2),
                Row(
                  children: [
                    IkonMedis(JenisIkonMedis.bed, ukuran: 22, warna: level == null ? Warna.belum : Warna.level(level)),
                    const Spacer(),
                    if (naik) const Icon(Icons.monitor_heart_outlined, size: 15, color: Warna.galat),
                    if (alat != null) ...[const SizedBox(width: 3), _TitikKoneksi(terhubung: terhubung)],
                  ],
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

/// Titik hijau berbingkai untuk perangkat terhubung; lingkaran kosong oranye bila terputus.
class _TitikKoneksi extends StatelessWidget {
  const _TitikKoneksi({required this.terhubung});

  final bool terhubung;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: 9,
      height: 9,
      decoration: BoxDecoration(
        shape: BoxShape.circle,
        color: terhubung ? Warna.detak : null,
        border: terhubung ? null : Border.all(color: Warna.waspada, width: 1.5),
        boxShadow: terhubung ? [BoxShadow(color: Warna.detak.withValues(alpha: 0.25), spreadRadius: 2.5)] : null,
      ),
    );
  }
}
