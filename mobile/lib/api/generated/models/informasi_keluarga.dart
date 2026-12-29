// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:json_annotation/json_annotation.dart';

part 'informasi_keluarga.g.dart';

/// Informasi dari keluarga lewat Eir. Tetap dikirim walaupun peringatannya sudah hilang dari GET /peringatan.
@JsonSerializable()
class InformasiKeluarga {
  const InformasiKeluarga({
    required this.penting,
    required this.alergi,
    required this.ringkasanTersedia,
  });
  
  factory InformasiKeluarga.fromJson(Map<String, Object?> json) => _$InformasiKeluargaFromJson(json);
  
  /// Label yang ditandai Eir, misalnya Alergi obat. Wajib diperiksa ulang.
  final List<String> penting;

  /// Keterangan alergi dari ringkasan Eir sesuai kata keluarga, terbaru dulu.
  final List<String> alergi;

  /// Ada sesi Eir di masa rawat ini, jadi ringkasannya bisa dibuka.
  @JsonKey(name: 'ringkasan_tersedia')
  final bool ringkasanTersedia;

  Map<String, Object?> toJson() => _$InformasiKeluargaToJson(this);
}
