// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:json_annotation/json_annotation.dart';

/// terputus bila tidak ada kiriman selama 2 menit; belum_pernah bila belum pernah mengirim.
@JsonEnum()
enum PerangkatBedStatusKoneksi {
  @JsonValue('terhubung')
  terhubung('terhubung'),
  @JsonValue('terputus')
  terputus('terputus'),
  @JsonValue('belum_pernah')
  belumPernah('belum_pernah'),
  /// Default value for all unparsed values, allows backward compatibility when adding new values on the backend.
  $unknown(null);

  const PerangkatBedStatusKoneksi(this.json);

  factory PerangkatBedStatusKoneksi.fromJson(String json) => values.firstWhere(
        (e) => e.json == json,
        orElse: () => $unknown,
      );

  final String? json;

  @override
  String toString() => json?.toString() ?? super.toString();
  /// Returns all defined enum values excluding the $unknown value.
  static List<PerangkatBedStatusKoneksi> get $valuesDefined => values.where((value) => value != $unknown).toList();
}
