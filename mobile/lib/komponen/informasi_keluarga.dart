/// Alergi dan informasi penting dari keluarga lewat Eir. Selalu ditampilkan selama pasien dirawat, walaupun
/// peringatannya sudah hilang setelah observasi baru.
library;

import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../api/generated/models/informasi_keluarga.dart';
import '../rute.dart';
import '../tema.dart';
import 'umum.dart';

/// Kalimat untuk informasi keluarga. Kosong bila keluarga tidak menyebut alergi atau hal penting lain.
List<String> teksInformasiKeluarga(InformasiKeluarga informasi) => [
  if (informasi.penting.isNotEmpty) informasi.penting.join(' · '),
  if (informasi.alergi.isNotEmpty) 'Alergi menurut keluarga: ${informasi.alergi.join('; ')}',
];

/// Versi ringkas untuk kartu di papan prioritas.
class PitaInformasiKeluarga extends StatelessWidget {
  const PitaInformasiKeluarga(this.informasi, {super.key});

  final InformasiKeluarga informasi;

  @override
  Widget build(BuildContext context) {
    final teks = teksInformasiKeluarga(informasi);
    if (teks.isEmpty) return const SizedBox.shrink();
    final penting = informasi.penting.isNotEmpty;
    final warna = penting ? Warna.waspada : Warna.teksRedup;
    return Padding(
      padding: const EdgeInsets.only(top: 8),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(penting ? Icons.warning_amber_rounded : Icons.family_restroom, size: 18, color: warna),
          const SizedBox(width: 4),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                for (final baris in teks)
                  Text(
                    baris,
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                    style: TextStyle(color: warna, fontSize: 14, fontWeight: FontWeight.w700),
                  ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

/// Versi lengkap untuk Hasil Penilaian dan Form Observasi, dengan tombol untuk membuka percakapan Eir.
class KotakInformasiKeluarga extends StatelessWidget {
  const KotakInformasiKeluarga(
    this.informasi, {
    super.key,
    required this.idKunjungan,
    this.namaPasien,
    this.denganTombol = true,
  });

  final InformasiKeluarga informasi;
  final String idKunjungan;
  final String? namaPasien;

  /// false bila halamannya sudah punya tombol ke percakapan Eir.
  final bool denganTombol;

  @override
  Widget build(BuildContext context) {
    final teks = teksInformasiKeluarga(informasi);
    final tombol = denganTombol && informasi.ringkasanTersedia;
    if (teks.isEmpty && !tombol) return const SizedBox.shrink();
    return Padding(
      padding: const EdgeInsets.fromLTRB(16, 12, 16, 0),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          if (teks.isNotEmpty)
            KotakPesan(
              teks.join('\n'),
              judul: 'Informasi dari keluarga, periksa ulang',
              jenis: informasi.penting.isEmpty ? JenisPesan.info : JenisPesan.peringatan,
            ),
          if (tombol)
            Align(
              alignment: Alignment.centerRight,
              child: TextButton(
                onPressed: () => context.push(Rute.ringkasanEir(idKunjungan), extra: namaPasien),
                child: const Text('Baca percakapan Eir'),
              ),
            ),
        ],
      ),
    );
  }
}
