// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:json_annotation/json_annotation.dart';

import 'penilaian_perangkat_kolom_dari_observasi.dart';
import 'risk_level.dart';

part 'penilaian_perangkat.g.dart';

/// Penilaian sementara dari median data perangkat 5 menit terakhir. Bukan observasi resmi.
///
/// Kesadaran, oksigen tambahan, hasil lab, dan tanda vital yang tidak diukur perangkat diambil dari observasi.
/// perawat yang terakhir. Bila levelnya lebih tinggi dari observasi terakhir, perawat diminta mengobservasi ulang.
@JsonSerializable()
class PenilaianPerangkat {
  const PenilaianPerangkat({
    required this.skorNews2,
    required this.riskLevel,
    required this.peluangPerburukan,
    required this.lebihTinggi,
    required this.waktuData,
    required this.kolomDariObservasi,
  });
  
  factory PenilaianPerangkat.fromJson(Map<String, Object?> json) => _$PenilaianPerangkatFromJson(json);
  
  @JsonKey(name: 'skor_news2')
  final int skorNews2;
  @JsonKey(name: 'risk_level')
  final RiskLevel riskLevel;
  @JsonKey(name: 'peluang_perburukan')
  final num? peluangPerburukan;

  /// true bila level sementara lebih tinggi dari level observasi terakhir.
  @JsonKey(name: 'lebih_tinggi')
  final bool lebihTinggi;

  /// Waktu pengukuran terbaru yang ikut dihitung.
  @JsonKey(name: 'waktu_data')
  final DateTime waktuData;

  /// Tanda vital yang tidak diukur perangkat sehingga diambil dari observasi terakhir.
  @JsonKey(name: 'kolom_dari_observasi')
  final List<PenilaianPerangkatKolomDariObservasi> kolomDariObservasi;

  Map<String, Object?> toJson() => _$PenilaianPerangkatToJson(this);
}
