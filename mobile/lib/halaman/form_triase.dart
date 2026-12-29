import 'dart:async';

import 'package:material_ui/material_ui.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../api/galat_api.dart';
import '../api/generated/models/hasil_lab.dart';
import '../api/generated/models/item_daftar_tunggu.dart';
import '../api/generated/models/jenis_alat.dart';
import '../api/generated/models/perangkat_bed_status_koneksi.dart';
import '../api/generated/models/ringkasan_tanda_vital.dart';
import '../api/generated/models/tanda_vital.dart';
import '../api/generated/models/tanda_vital_perangkat_response.dart';
import '../api/generated/models/tingkat_kesadaran.dart';
import '../api/generated/models/triase_input.dart';
import '../api/generated/models/triase_input_kolom_perangkat.dart';
import '../komponen/informasi_keluarga.dart';
import '../komponen/umum.dart';
import '../komponen/visual.dart';
import '../rute.dart';
import '../state/antrean.dart';
import '../state/penyedia.dart';
import '../tema.dart';
import '../util/format.dart';
import '../util/label.dart';
import '../util/validasi.dart';
import 'pemindaian.dart';

/// Form Observasi ICU (pengganti Form Triase SKPL Tabel 7.1 no. 4): tanda vital (bisa diambil dari perangkat di
/// samping bed atau dipindai dari foto layar alat), kesadaran AVPU, oksigen tambahan, hasil lab opsional, alat
/// bantu, dan catatan. Tombol Nilai prioritas mengirim observasi lalu membuka Hasil Penilaian.
class HalamanFormTriase extends ConsumerStatefulWidget {
  const HalamanFormTriase({super.key, required this.idKunjungan, this.info});

  final String idKunjungan;
  final InfoFormTriase? info;

  @override
  ConsumerState<HalamanFormTriase> createState() => _HalamanFormTriaseState();
}

class _HalamanFormTriaseState extends ConsumerState<HalamanFormTriase> {
  final _form = GlobalKey<FormState>();
  final _gulir = ScrollController();
  final _kunciKesadaran = GlobalKey();
  final _tandaVital = {for (final kolom in urutanTandaVital) kolom: TextEditingController()};
  final _lab = {for (final kolom in kolomLab.keys) kolom: TextEditingController()};
  final _catatan = TextEditingController();
  TingkatKesadaran? _kesadaran;
  bool? _oksigen;
  bool _ventilator = false;
  bool _vasopresor = false;

  /// Saklar alat bantu diisi dari observasi terakhir, supaya level pasien tidak turun hanya karena perawat lupa
  /// menyalakannya lagi.
  bool _alatBantuDariObservasi = false;
  bool _alatBantuSudahDiatur = false;

  /// Kolom yang angkanya dari foto: alat dan nilai terbaca. Bila perawat mengubah angkanya, tanda dihapus.
  final _dariFoto = <String, (JenisAlat, String)>{};
  final _idPemindaian = <String>[];

  /// Kolom yang angkanya dari perangkat di samping bed beserta teks yang diisikan. Hilang bila perawat mengubahnya.
  final _dariPerangkat = <String, String>{};
  TandaVitalPerangkatResponse? _perangkat;
  bool _memuatPerangkat = false;
  String? _pesanPerangkat;

  bool _sibuk = false;
  bool _sudahDicoba = false;
  GalatApi? _galat;

  @override
  void initState() {
    super.initState();
    for (final MapEntry(key: kolom, value: pengendali) in _tandaVital.entries) {
      pengendali.addListener(() {
        final asal = _dariFoto[kolom];
        if (asal != null && asal.$2 != pengendali.text) setState(() => _dariFoto.remove(kolom));
        final dariAlat = _dariPerangkat[kolom];
        if (dariAlat != null && dariAlat != pengendali.text) setState(() => _dariPerangkat.remove(kolom));
      });
    }
    unawaited(_muatPerangkat());
    ref.listenManual(antreanProvider, (_, antrean) => _isiAlatBantu(_cariPasien(antrean)), fireImmediately: true);
  }

  /// Data pasien ini di papan prioritas. Null bila papan belum dimuat.
  ItemDaftarTunggu? _cariPasien(AsyncValue<DataAntrean> antrean) =>
      antrean.value?.daftar.items.where((item) => item.idKunjungan == widget.idKunjungan).firstOrNull;

  /// Hanya sekali, dan tidak pernah menimpa saklar yang sudah disentuh perawat.
  void _isiAlatBantu(ItemDaftarTunggu? item) {
    if (item == null || _alatBantuSudahDiatur) return;
    _alatBantuSudahDiatur = true;
    final terakhir = item.triaseTerakhir;
    if (terakhir == null || !(terakhir.ventilator || terakhir.vasopresor)) return;
    setState(() {
      _ventilator = terakhir.ventilator;
      _vasopresor = terakhir.vasopresor;
      _alatBantuDariObservasi = true;
    });
  }

  /// Membaca perangkat di bed pasien. Gagal dibaca tidak mengganggu form; tombolnya saja yang tidak muncul.
  Future<TandaVitalPerangkatResponse?> _muatPerangkat() async {
    try {
      final hasil = await ref.read(repositoriProvider).tandaVitalPerangkat(widget.idKunjungan);
      if (mounted) setState(() => _perangkat = hasil);
      return hasil;
    } on GalatApi {
      return null;
    }
  }

  /// Mengisi tanda vital dari median data perangkat 5 menit terakhir. Data dibaca ulang supaya yang terbaru.
  Future<void> _ambilDariPerangkat() async {
    setState(() {
      _memuatPerangkat = true;
      _pesanPerangkat = null;
    });
    final hasil = await _muatPerangkat();
    if (!mounted) return;
    final terkini = hasil?.terkini;
    setState(() {
      _memuatPerangkat = false;
      if (hasil == null) {
        _pesanPerangkat = 'Data perangkat tidak bisa dibaca. Isi tanda vital secara manual.';
      } else if (terkini == null) {
        _pesanPerangkat = 'Belum ada data perangkat dalam 5 menit terakhir. Periksa sensornya atau isi manual.';
      } else {
        for (final MapEntry(key: kolom, value: nilai) in nilaiRingkasan(terkini).entries) {
          if (nilai == null) continue;
          final teks = angka(nilai);
          _dariFoto.remove(kolom);
          _tandaVital[kolom]!.text = teks;
          _dariPerangkat[kolom] = teks;
        }
      }
    });
  }

  @override
  void dispose() {
    for (final pengendali in [..._tandaVital.values, ..._lab.values, _catatan]) {
      pengendali.dispose();
    }
    _gulir.dispose();
    super.dispose();
  }

  Future<void> _pindai() async {
    final hasil = await context.push<HasilPindai>(Rute.pemindaian);
    if (hasil == null || !mounted) return;
    setState(() {
      for (final MapEntry(key: kolom, value: nilai) in hasil.nilai.entries) {
        final pengendali = _tandaVital[kolom];
        if (pengendali == null) continue;
        final teks = angka(nilai);
        _dariFoto[kolom] = (hasil.alat, teks);
        pengendali.text = teks;
      }
      if (!_idPemindaian.contains(hasil.idPemindaian) && _idPemindaian.length < 4) {
        _idPemindaian.add(hasil.idPemindaian);
      }
    });
  }

  HasilLab _hasilLab() {
    num? baca(String kolom) => bacaAngka(_lab[kolom]!.text);
    return HasilLab(
      laktat: baca('laktat'),
      kreatinin: baca('kreatinin'),
      trombosit: baca('trombosit')?.toInt(),
      leukosit: baca('leukosit'),
      bilirubin: baca('bilirubin'),
    );
  }

  Future<void> _kirim() async {
    setState(() => _sudahDicoba = true);
    final kolomSalah = _form.currentState!.validateGranularly();
    if (kolomSalah.isNotEmpty || _kesadaran == null || _oksigen == null) {
      // Tombolnya selalu terlihat, sedangkan isian yang salah bisa sudah tergulir keluar layar.
      final tujuan = kolomSalah.isEmpty ? _kunciKesadaran.currentContext : kolomSalah.first.context;
      if (tujuan != null) {
        unawaited(Scrollable.ensureVisible(tujuan, alignment: 0.1, duration: const Duration(milliseconds: 300)));
      }
      return;
    }
    setState(() {
      _sibuk = true;
      _galat = null;
    });
    final nilai = {for (final MapEntry(:key, :value) in _tandaVital.entries) key: bacaAngka(value.text)!};
    final catatan = _catatan.text.trim();
    final data = TriaseInput(
      tingkatKesadaran: _kesadaran!,
      oksigenTambahan: _oksigen!,
      tandaVital: TandaVital(
        tdSistolik: nilai['td_sistolik']!.toInt(),
        tdDiastolik: nilai['td_diastolik']!.toInt(),
        nadi: nilai['nadi']!.toInt(),
        lajuNapas: nilai['laju_napas']!.toInt(),
        suhu: nilai['suhu']!,
        saturasi: nilai['saturasi']!,
      ),
      lab: _hasilLab(),
      ventilator: _ventilator,
      vasopresor: _vasopresor,
      catatan: catatan.isEmpty ? null : catatan,
      idPemindaian: List.of(_idPemindaian),
      kolomPerangkat: [for (final kolom in _dariPerangkat.keys) TriaseInputKolomPerangkat.fromJson(kolom)],
    );
    try {
      final detail = await ref.read(repositoriProvider).buatTriase(widget.idKunjungan, data);
      if (!mounted) return;
      unawaited(ref.read(antreanProvider.notifier).muatUlang());
      context.pushReplacement(Rute.hasil(detail.idTriase), extra: InfoHasil(detail: detail));
    } on GalatApi catch (galat) {
      if (!mounted) return;
      setState(() => _galat = galat);
      // Pesan error ada di atas form, sedangkan perawat sedang di tombol paling bawah.
      if (_gulir.hasClients) {
        unawaited(_gulir.animateTo(0, duration: const Duration(milliseconds: 300), curve: Curves.easeOut));
      }
    } finally {
      if (mounted) setState(() => _sibuk = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final info = widget.info;
    final pasien = info?.pasien;
    final keluarga = _cariPasien(ref.watch(antreanProvider))?.informasiKeluarga;
    final galat = _galat;
    final pesanUmum = galat == null
        ? null
        : galat.pesanField.isEmpty
        ? galat.pesan
        : 'Periksa kembali kolom yang ditandai merah.';
    final waktuDatang = info?.waktuDatang;
    final ulang = info?.triaseUlang == true;
    return Scaffold(
      appBar: AppBar(title: Text(ulang ? 'Observasi Pasien' : 'Penilaian Awal')),
      body: Form(
        key: _form,
        autovalidateMode: _sudahDicoba ? AutovalidateMode.onUserInteraction : AutovalidateMode.disabled,
        // Bukan ListView: kolom yang tergulir keluar layar akan dilepas dan tidak ikut diperiksa saat disimpan.
        child: SingleChildScrollView(
          controller: _gulir,
          padding: const EdgeInsets.only(bottom: 24),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              DecoratedBox(
                decoration: const BoxDecoration(
                  color: Colors.white,
                  border: Border(bottom: BorderSide(color: Warna.garis)),
                ),
                child: Padding(
                  padding: const EdgeInsets.fromLTRB(16, 12, 16, 13),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        [
                          ulang ? 'Observasi' : 'Penilaian awal',
                          if (info?.nomorBed != null) 'Bed ${info!.nomorBed}',
                        ].join(' · '),
                        style: const TextStyle(color: Warna.teksRedup, fontSize: 14, fontWeight: FontWeight.w700),
                      ),
                      if (pasien != null) ...[
                        Text(pasien.nama, style: const TextStyle(fontSize: 20, fontWeight: FontWeight.w700)),
                        Text(
                          [
                            if (pasien.usia != null) '${pasien.usia} th',
                            labelKelamin(pasien.jenisKelamin),
                            if (waktuDatang != null) 'masuk ${jamWib(waktuDatang)}',
                          ].join(' · '),
                          style: const TextStyle(color: Warna.teksRedup, fontSize: 15),
                        ),
                      ],
                    ],
                  ),
                ),
              ),
              if (info?.ringkasanEirSiap == true) _barisEir(pasien?.nama),
              if (keluarga != null)
                KotakInformasiKeluarga(
                  keluarga,
                  idKunjungan: widget.idKunjungan,
                  namaPasien: pasien?.nama,
                  denganTombol: info?.ringkasanEirSiap != true,
                ),
              if (pesanUmum != null)
                Padding(padding: const EdgeInsets.fromLTRB(16, 12, 16, 0), child: KotakPesan(pesanUmum)),
              const SizedBox(height: 12),
              _kartuTandaVital(),
              const SizedBox(height: 12),
              KeyedSubtree(key: _kunciKesadaran, child: _kartuKesadaranOksigen()),
              const SizedBox(height: 12),
              _kartuLab(),
              const SizedBox(height: 12),
              _kartuAlatBantu(),
            ],
          ),
        ),
      ),
      // Tombol simpan selalu terlihat, jadi perawat tidak perlu menggulir ke akhir form.
      bottomNavigationBar: BilahBawah(
        tombol: [TombolProses(label: 'Nilai prioritas', sibuk: _sibuk, onPressed: _kirim)],
      ),
    );
  }

  /// Pemberitahuan bahwa keluarga sudah menjawab Eir, dengan tombol untuk membaca ringkasan riwayatnya.
  Widget _barisEir(String? namaPasien) {
    return DecoratedBox(
      decoration: const BoxDecoration(
        color: Colors.white,
        border: Border(bottom: BorderSide(color: Warna.garis)),
      ),
      child: Padding(
        padding: const EdgeInsets.fromLTRB(16, 12, 16, 8),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            const Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Icon(Icons.description_outlined, color: Warna.utama),
                SizedBox(width: 12),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text('Ringkasan Eir dari keluarga sudah masuk', style: TextStyle(fontWeight: FontWeight.w700)),
                      Text(
                        'Berisi riwayat penyakit, obat rutin, dan alergi pasien.',
                        style: TextStyle(color: Warna.teksRedup, fontSize: 14),
                      ),
                    ],
                  ),
                ),
              ],
            ),
            Align(
              alignment: Alignment.centerRight,
              child: TextButton(
                onPressed: () => context.push(Rute.ringkasanEir(widget.idKunjungan), extra: namaPasien),
                child: const Text('Baca ringkasan Eir'),
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _kartuTandaVital() {
    final jumlahFoto = _dariFoto.length;
    final jumlahPerangkat = _dariPerangkat.length;
    return KartuBagian(
      judul: 'Tanda vital',
      aksi: OutlinedButton.icon(
        style: OutlinedButton.styleFrom(
          minimumSize: const Size(48, 40),
          padding: const EdgeInsets.symmetric(horizontal: 12),
          textStyle: const TextStyle(fontFamily: hurufAplikasi, fontSize: 14, fontWeight: FontWeight.w700),
        ),
        onPressed: _sibuk ? null : _pindai,
        icon: const Icon(Icons.photo_camera_outlined, size: 20),
        label: const Text('Pindai monitor'),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          if (_perangkat?.perangkat != null) ...[_barisPerangkat(), const SizedBox(height: 14)],
          if (jumlahPerangkat > 0) ...[
            KotakPesan(
              '$jumlahPerangkat nilai diambil dari perangkat (median 5 menit terakhir). Periksa sebelum menyimpan.',
              jenis: JenisPesan.info,
            ),
            const SizedBox(height: 14),
          ],
          if (jumlahFoto > 0) ...[
            KotakPesan('$jumlahFoto nilai dibaca dari foto. Periksa sebelum menyimpan.', jenis: JenisPesan.info),
            const SizedBox(height: 14),
          ],
          LayoutBuilder(
            builder: (context, batas) {
              final lebar = (batas.maxWidth - 12) / 2;
              return Wrap(
                spacing: 12,
                runSpacing: 6,
                children: [
                  for (final kolom in urutanTandaVital) SizedBox(width: lebar, child: _kolomTandaVital(kolom)),
                ],
              );
            },
          ),
        ],
      ),
    );
  }

  /// Perangkat di bed pasien, waktu data terakhirnya, dan tombol untuk mengisi tanda vital dari datanya.
  Widget _barisPerangkat() {
    final data = _perangkat!;
    final alat = data.perangkat!;
    final terkini = data.terkini;
    final keterangan = terkini == null
        ? 'Belum ada data dalam 5 menit terakhir'
        : 'Data terakhir ${jamWib(terkini.waktuAkhir)} · ${terkini.jumlahPengukuran} pengukuran';
    final putus = alat.statusKoneksi != PerangkatBedStatusKoneksi.terhubung;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Row(
          children: [
            // Tahap 9: ikon monitor di lingkaran, hijau bila terhubung dan oranye bila terputus.
            Container(
              width: 42,
              height: 42,
              alignment: Alignment.center,
              decoration: BoxDecoration(shape: BoxShape.circle, color: putus ? Warna.waspadaMuda : Warna.detakMuda),
              child: putus
                  ? const Icon(Icons.sensors_off, color: Warna.waspada, size: 22)
                  : const IkonMedis(JenisIkonMedis.perangkat, ukuran: 26, warna: Warna.detakTua),
            ),
            const SizedBox(width: 10),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Wrap(
                    spacing: 6,
                    crossAxisAlignment: WrapCrossAlignment.center,
                    children: [
                      Text(alat.nama, style: const TextStyle(fontWeight: FontWeight.w700)),
                      if (!putus) const GarisDetak(),
                    ],
                  ),
                  Text(
                    '${labelStatusKoneksi(alat.statusKoneksi)} · $keterangan',
                    style: const TextStyle(color: Warna.teksRedup, fontSize: 13),
                  ),
                ],
              ),
            ),
          ],
        ),
        const SizedBox(height: 8),
        OutlinedButton.icon(
          key: const ValueKey('ambil-perangkat'),
          onPressed: _sibuk || _memuatPerangkat ? null : _ambilDariPerangkat,
          icon: _memuatPerangkat
              ? const SizedBox.square(dimension: 18, child: CircularProgressIndicator(strokeWidth: 2))
              : const Icon(Icons.download_outlined, size: 20),
          label: const Text('Ambil dari perangkat'),
        ),
        if (_pesanPerangkat != null) ...[
          const SizedBox(height: 8),
          KotakPesan(_pesanPerangkat!, jenis: JenisPesan.peringatan),
        ],
      ],
    );
  }

  Widget _kolomTandaVital(String kolom) {
    final asal = _dariFoto[kolom];
    final dariAlat = _dariPerangkat.containsKey(kolom);
    final desimal = kolomDesimal.contains(kolom);
    // Nilai dari foto atau perangkat diberi latar biru muda dan keterangan asalnya, sampai perawat mengubah angkanya.
    final biru = asal != null || dariAlat
        ? OutlineInputBorder(
            borderRadius: BorderRadius.circular(6),
            borderSide: const BorderSide(color: Warna.utamaGaris, width: 1.5),
          )
        : null;
    return TextFormField(
      key: ValueKey('tanda-vital-$kolom'),
      controller: _tandaVital[kolom],
      keyboardType: TextInputType.numberWithOptions(decimal: desimal),
      inputFormatters: [FilteringTextInputFormatter.allow(RegExp(desimal ? r'[0-9.,]' : r'[0-9]'))],
      textInputAction: TextInputAction.next,
      style: const TextStyle(fontSize: 17, fontWeight: FontWeight.w600),
      decoration: InputDecoration(
        labelText: labelPendekTandaVital[kolom],
        // Tahap 9: ikon tanda vital di depan angka, supaya kolom dikenali tanpa membaca labelnya.
        prefixIcon: Padding(
          padding: const EdgeInsets.only(left: 10, right: 6),
          child: IkonMedis(ikonTandaVital(kolom)),
        ),
        prefixIconConstraints: const BoxConstraints(minWidth: 38, minHeight: 24),
        suffixText: satuanTandaVital[kolom],
        fillColor: biru != null ? Warna.utamaMuda : Colors.white,
        enabledBorder: biru,
        helperText: asal != null
            ? 'dari ${labelAlat(asal.$1).toLowerCase()}'
            : dariAlat
            ? 'dari perangkat'
            : ' ',
        helperStyle: const TextStyle(color: Warna.utama, fontWeight: FontWeight.w700),
        errorText: _galat?.field('tanda_vital.$kolom'),
        errorMaxLines: 2,
      ),
      validator: (teks) => periksaTandaVital(kolom, teks ?? ''),
    );
  }

  Widget _pesanWajib(String? pesan) => Padding(
    padding: const EdgeInsets.only(top: 6),
    child: Text(
      pesan ?? '',
      style: const TextStyle(color: Warna.galat, fontSize: 13, fontWeight: FontWeight.w600),
    ),
  );

  Widget _kartuKesadaranOksigen() {
    final galat = _galat;
    final kesadaranKosong = _sudahDicoba && _kesadaran == null;
    final oksigenKosong = _sudahDicoba && _oksigen == null;
    return KartuBagian(
      judul: 'Kesadaran dan oksigen',
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          const Text('Tingkat kesadaran (AVPU)', style: TextStyle(fontWeight: FontWeight.w700)),
          const SizedBox(height: 8),
          SegmentedButton<TingkatKesadaran>(
            style: const ButtonStyle(
              minimumSize: WidgetStatePropertyAll(Size(48, 56)),
              padding: WidgetStatePropertyAll(EdgeInsets.symmetric(horizontal: 4)),
            ),
            segments: [
              for (final tingkat in TingkatKesadaran.$valuesDefined)
                ButtonSegment(
                  value: tingkat,
                  tooltip: labelKesadaran(tingkat),
                  label: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Text(tingkat.json!),
                      // Satu baris untuk semua pilihan; teks terpanjang diperkecil sedikit bila tidak muat.
                      FittedBox(
                        fit: BoxFit.scaleDown,
                        child: Text(
                          singkatanKesadaran(tingkat),
                          maxLines: 1,
                          style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w400),
                        ),
                      ),
                    ],
                  ),
                ),
            ],
            selected: {?_kesadaran},
            emptySelectionAllowed: true,
            showSelectedIcon: false,
            onSelectionChanged: (pilihan) => setState(() => _kesadaran = pilihan.firstOrNull),
          ),
          if (kesadaranKosong || galat?.field('tingkat_kesadaran') != null)
            _pesanWajib(galat?.field('tingkat_kesadaran') ?? 'Pilih tingkat kesadaran.'),
          const SizedBox(height: 20),
          const Row(
            children: [
              IkonMedis(JenisIkonMedis.oksigen, ukuran: 24),
              SizedBox(width: 6),
              Text('Oksigen tambahan', style: TextStyle(fontWeight: FontWeight.w700)),
            ],
          ),
          const Text(
            'Nasal kanul, masker, HFNC, atau ventilator. Menambah 2 poin NEWS2.',
            style: TextStyle(color: Warna.teksRedup, fontSize: 13),
          ),
          const SizedBox(height: 8),
          SegmentedButton<bool>(
            style: const ButtonStyle(minimumSize: WidgetStatePropertyAll(Size(48, 48))),
            segments: const [
              ButtonSegment(value: false, label: Text('Udara ruangan')),
              ButtonSegment(value: true, label: Text('Ya, oksigen')),
            ],
            selected: {?_oksigen},
            emptySelectionAllowed: true,
            showSelectedIcon: false,
            onSelectionChanged: (pilihan) => setState(() => _oksigen = pilihan.firstOrNull),
          ),
          if (oksigenKosong || galat?.field('oksigen_tambahan') != null)
            _pesanWajib(galat?.field('oksigen_tambahan') ?? 'Pilih apakah pasien mendapat oksigen tambahan.'),
        ],
      ),
    );
  }

  Widget _kartuLab() {
    return KartuBagian(
      judul: 'Hasil lab terakhir (opsional)',
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          const Text(
            'Isi bila ada. Kolom yang kosong tidak dipakai sebagai faktor penjelas.',
            style: TextStyle(color: Warna.teksRedup, fontSize: 13),
          ),
          const SizedBox(height: 12),
          LayoutBuilder(
            builder: (context, batas) {
              final lebar = (batas.maxWidth - 12) / 2;
              return Wrap(
                spacing: 12,
                runSpacing: 6,
                children: [
                  for (final MapEntry(key: kolom, value: (label, satuan, desimal)) in kolomLab.entries)
                    SizedBox(
                      width: lebar,
                      child: TextFormField(
                        key: ValueKey('lab-$kolom'),
                        controller: _lab[kolom],
                        keyboardType: TextInputType.numberWithOptions(decimal: desimal > 0),
                        inputFormatters: [
                          FilteringTextInputFormatter.allow(RegExp(desimal > 0 ? r'[0-9.,]' : r'[0-9]')),
                        ],
                        textInputAction: TextInputAction.next,
                        style: const TextStyle(fontSize: 17, fontWeight: FontWeight.w600),
                        decoration: InputDecoration(
                          labelText: label,
                          suffixText: satuan,
                          helperText: ' ',
                          errorText: _galat?.field('lab.$kolom'),
                          errorMaxLines: 2,
                        ),
                        validator: (teks) => periksaLab(kolom, teks ?? ''),
                      ),
                    ),
                ],
              );
            },
          ),
        ],
      ),
    );
  }

  Widget _kartuAlatBantu() {
    return KartuBagian(
      judul: 'Alat bantu dan catatan',
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          SwitchListTile(
            key: const ValueKey('ventilator'),
            contentPadding: EdgeInsets.zero,
            secondary: const IkonMedis(JenisIkonMedis.ventilator, ukuran: 26),
            title: const Text('Memakai ventilator'),
            subtitle: const Text('Level minimal Sedang.'),
            value: _ventilator,
            onChanged: (nilai) => setState(() {
              _ventilator = nilai;
              _alatBantuSudahDiatur = true;
            }),
          ),
          SwitchListTile(
            key: const ValueKey('vasopresor'),
            contentPadding: EdgeInsets.zero,
            secondary: const IkonMedis(JenisIkonMedis.vasopresor, ukuran: 26),
            title: const Text('Mendapat vasopresor'),
            subtitle: const Text('Level minimal Tinggi, atau Kritis bila laktat di atas 2 mmol/L.'),
            value: _vasopresor,
            onChanged: (nilai) => setState(() {
              _vasopresor = nilai;
              _alatBantuSudahDiatur = true;
            }),
          ),
          if (_alatBantuDariObservasi)
            const Text(
              'Diisi dari observasi terakhir. Matikan bila alat atau obatnya sudah dihentikan.',
              style: TextStyle(color: Warna.teksRedup, fontSize: 14),
            ),
          const SizedBox(height: 8),
          TextFormField(
            key: const ValueKey('catatan'),
            controller: _catatan,
            minLines: 2,
            maxLines: 5,
            maxLength: 500,
            decoration: InputDecoration(
              labelText: 'Catatan (opsional)',
              alignLabelWithHint: true,
              hintText: 'Misalnya produksi urin, keluhan baru, atau tindakan yang baru diberikan',
              errorText: _galat?.field('catatan'),
            ),
          ),
        ],
      ),
    );
  }
}

/// Nilai ringkasan perangkat per kolom tanda vital, dengan nama kolom yang sama seperti di form.
Map<String, num?> nilaiRingkasan(RingkasanTandaVital r) => {
  'td_sistolik': r.tdSistolik,
  'td_diastolik': r.tdDiastolik,
  'nadi': r.nadi,
  'saturasi': r.saturasi,
  'suhu': r.suhu,
  'laju_napas': r.lajuNapas,
};
