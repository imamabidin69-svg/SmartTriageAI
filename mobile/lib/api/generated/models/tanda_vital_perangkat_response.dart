// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:json_annotation/json_annotation.dart';

import 'penilaian_perangkat.dart';
import 'perangkat_bed.dart';
import 'ringkasan_tanda_vital.dart';
import 'titik_tren.dart';

part 'tanda_vital_perangkat_response.g.dart';

@JsonSerializable()
class TandaVitalPerangkatResponse {
  const TandaVitalPerangkatResponse({
    required this.perangkat,
    required this.terkini,
    required this.penilaian,
    required this.tren,
  });
  
  factory TandaVitalPerangkatResponse.fromJson(Map<String, Object?> json) => _$TandaVitalPerangkatResponseFromJson(json);
  
  /// null bila bed pasien belum dipasangi perangkat aktif.
  final PerangkatBed? perangkat;

  /// null bila tidak ada data dalam 5 menit terakhir.
  final RingkasanTandaVital? terkini;

  /// null bila tidak ada data terkini atau pasien belum pernah diobservasi perawat.
  final PenilaianPerangkat? penilaian;

  /// Median per menit selama 60 menit terakhir, dari yang terlama.
  final List<TitikTren> tren;

  Map<String, Object?> toJson() => _$TandaVitalPerangkatResponseToJson(this);
}
