// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:dio/dio.dart';
import 'package:retrofit/retrofit.dart';

import '../models/pengukuran_diterima_response.dart';
import '../models/pengukuran_request.dart';
import '../models/tanda_vital_perangkat_response.dart';

part 'perangkat_client.g.dart';

@RestApi()
abstract class PerangkatClient {
  factory PerangkatClient(Dio dio, {String? baseUrl}) = _PerangkatClient;

  /// Mengirim pengukuran tanda vital dari perangkat.
  ///
  /// Dipakai simulator atau alat di samping bed, dengan kunci API di header X-Kunci-Perangkat. Satu kiriman berisi 1-60 pengukuran dengan waktu ukur berzona waktu. Data otomatis masuk ke pasien yang menempati bed pasangan perangkat; bila bed kosong, pengukuran diabaikan. Nilai yang tidak masuk akal (misalnya saturasi di bawah 50% karena sensor lepas) dibuang dan dicatat alasannya. Data ini bukan observasi resmi; perawat tetap menyimpan observasi lewat Form Observasi. Maksimal 120 kiriman per menit per perangkat.
  @POST('/api/v1/perangkat/pengukuran')
  Future<PengukuranDiterimaResponse> perangkatKirimPengukuranPerangkatPengukuranPost({
    @Body() required PengukuranRequest body,
  });

  /// Tanda vital terkini dan tren dari perangkat di bed pasien.
  ///
  /// Median pengukuran 5 menit terakhir untuk mengisi Form Observasi, penilaian sementara (NEWS2 dan peluang memburuk) bila pasien sudah pernah diobservasi, dan tren per menit selama 60 menit terakhir. Kesadaran, oksigen tambahan, dan hasil lab tidak diukur perangkat, jadi tetap diisi perawat.
  @GET('/api/v1/kunjungan/{id_kunjungan}/tanda-vital-perangkat')
  Future<TandaVitalPerangkatResponse> perangkatTandaVitalPerangkatKunjunganUuidIdKunjunganTandaVitalPerangkatGet({
    @Path('id_kunjungan') required String idKunjungan,
  });
}
