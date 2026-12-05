// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:json_annotation/json_annotation.dart';

part 'ringkasan_tanda_vital.g.dart';

/// Median pengukuran perangkat dalam jendela 5 menit terakhir. Kolom null berarti tidak diukur perangkat.
@JsonSerializable()
class RingkasanTandaVital {
  const RingkasanTandaVital({
    required this.tdSistolik,
    required this.tdDiastolik,
    required this.nadi,
    required this.lajuNapas,
    required this.suhu,
    required this.saturasi,
    required this.waktuAwal,
    required this.waktuAkhir,
    required this.jumlahPengukuran,
  });
  
  factory RingkasanTandaVital.fromJson(Map<String, Object?> json) => _$RingkasanTandaVitalFromJson(json);
  
  @JsonKey(name: 'td_sistolik')
  final int? tdSistolik;
  @JsonKey(name: 'td_diastolik')
  final int? tdDiastolik;
  final int? nadi;
  @JsonKey(name: 'laju_napas')
  final int? lajuNapas;
  final num? suhu;
  final num? saturasi;
  @JsonKey(name: 'waktu_awal')
  final DateTime waktuAwal;
  @JsonKey(name: 'waktu_akhir')
  final DateTime waktuAkhir;
  @JsonKey(name: 'jumlah_pengukuran')
  final int jumlahPengukuran;

  Map<String, Object?> toJson() => _$RingkasanTandaVitalToJson(this);
}
