// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:json_annotation/json_annotation.dart';

import 'jenis_perangkat.dart';
import 'perangkat_bed_status_koneksi.dart';

part 'perangkat_bed.g.dart';

/// Perangkat aktif yang dipasangkan ke bed pasien.
@JsonSerializable()
class PerangkatBed {
  const PerangkatBed({
    required this.idPerangkat,
    required this.nama,
    required this.jenis,
    required this.statusKoneksi,
    required this.terakhirTerlihat,
  });
  
  factory PerangkatBed.fromJson(Map<String, Object?> json) => _$PerangkatBedFromJson(json);
  
  @JsonKey(name: 'id_perangkat')
  final String idPerangkat;
  final String nama;
  final JenisPerangkat jenis;

  /// terputus bila tidak ada kiriman selama 2 menit; belum_pernah bila belum pernah mengirim.
  @JsonKey(name: 'status_koneksi')
  final PerangkatBedStatusKoneksi statusKoneksi;
  @JsonKey(name: 'terakhir_terlihat')
  final DateTime? terakhirTerlihat;

  Map<String, Object?> toJson() => _$PerangkatBedToJson(this);
}
