// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:json_annotation/json_annotation.dart';

/// Perangkat yang mengirim tanda vital langsung ke backend (Tahap 8).
@JsonEnum()
enum JenisPerangkat {
  @JsonValue('simulator')
  simulator('simulator'),
  @JsonValue('esp32')
  esp32('esp32'),
  @JsonValue('lainnya')
  lainnya('lainnya'),
  /// Default value for all unparsed values, allows backward compatibility when adding new values on the backend.
  $unknown(null);

  const JenisPerangkat(this.json);

  factory JenisPerangkat.fromJson(String json) => values.firstWhere(
        (e) => e.json == json,
        orElse: () => $unknown,
      );

  final String? json;

  @override
  String toString() => json?.toString() ?? super.toString();
  /// Returns all defined enum values excluding the $unknown value.
  static List<JenisPerangkat> get $valuesDefined => values.where((value) => value != $unknown).toList();
}
