// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:json_annotation/json_annotation.dart';

part 'pengukuran_diterima_response.g.dart';

@JsonSerializable()
class PengukuranDiterimaResponse {
  const PengukuranDiterimaResponse({
    required this.diterima,
    required this.ditolak,
    required this.diabaikan,
    required this.nomorBed,
    required this.idKunjungan,
    required this.pesan,
  });
  
  factory PengukuranDiterimaResponse.fromJson(Map<String, Object?> json) => _$PengukuranDiterimaResponseFromJson(json);
  
  /// Pengukuran yang disimpan dan dipakai.
  final int diterima;

  /// Pengukuran yang semua nilainya tidak masuk akal atau waktunya tidak wajar.
  final int ditolak;

  /// Pengukuran yang tidak disimpan karena bed sedang kosong.
  final int diabaikan;
  @JsonKey(name: 'nomor_bed')
  final String? nomorBed;
  @JsonKey(name: 'id_kunjungan')
  final String? idKunjungan;
  final String? pesan;

  Map<String, Object?> toJson() => _$PengukuranDiterimaResponseToJson(this);
}
