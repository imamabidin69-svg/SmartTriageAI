// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:json_annotation/json_annotation.dart';

part 'item_pengukuran.g.dart';

/// Satu pengukuran dari perangkat. Minimal satu tanda vital diisi.
///
/// Rentang di sini sengaja lebar supaya nilai artefak (misalnya saturasi 0 karena sensor lepas) tetap.
/// diterima lalu ditandai ditolak oleh server, tanpa membuat seluruh kiriman gagal.
@JsonSerializable()
class ItemPengukuran {
  const ItemPengukuran({
    required this.waktuUkur,
    required this.tdSistolik,
    required this.tdDiastolik,
    required this.nadi,
    required this.lajuNapas,
    required this.suhu,
    required this.saturasi,
  });
  
  factory ItemPengukuran.fromJson(Map<String, Object?> json) => _$ItemPengukuranFromJson(json);
  
  /// Waktu pengukuran di perangkat, dengan zona waktu (ISO 8601).
  @JsonKey(name: 'waktu_ukur')
  final DateTime waktuUkur;
  @JsonKey(name: 'td_sistolik')
  final int? tdSistolik;
  @JsonKey(name: 'td_diastolik')
  final int? tdDiastolik;
  final int? nadi;
  @JsonKey(name: 'laju_napas')
  final int? lajuNapas;
  final dynamic suhu;
  final dynamic saturasi;

  Map<String, Object?> toJson() => _$ItemPengukuranToJson(this);
}
