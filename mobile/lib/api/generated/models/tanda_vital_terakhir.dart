// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:json_annotation/json_annotation.dart';

import 'tanda_vital_terakhir_sumber.dart';

part 'tanda_vital_terakhir.g.dart';

/// Angka tanda vital terbaru untuk kartu papan prioritas (Tahap 9).
///
/// Bila ada data perangkat 5 menit terakhir, nilainya median data itu. Kolom yang tidak diukur perangkat bernilai null.
/// Bila tidak ada data perangkat, nilainya dari observasi perawat yang terakhir.
@JsonSerializable()
class TandaVitalTerakhir {
  const TandaVitalTerakhir({
    required this.sumber,
    required this.waktu,
    required this.tdSistolik,
    required this.tdDiastolik,
    required this.nadi,
    required this.lajuNapas,
    required this.suhu,
    required this.saturasi,
  });
  
  factory TandaVitalTerakhir.fromJson(Map<String, Object?> json) => _$TandaVitalTerakhirFromJson(json);
  
  final TandaVitalTerakhirSumber sumber;

  /// Waktu observasi, atau waktu pengukuran perangkat terbaru.
  final DateTime waktu;
  @JsonKey(name: 'td_sistolik')
  final int? tdSistolik;
  @JsonKey(name: 'td_diastolik')
  final int? tdDiastolik;
  final int? nadi;
  @JsonKey(name: 'laju_napas')
  final int? lajuNapas;
  final num? suhu;
  final num? saturasi;

  Map<String, Object?> toJson() => _$TandaVitalTerakhirToJson(this);
}
