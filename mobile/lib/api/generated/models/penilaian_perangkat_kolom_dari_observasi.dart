// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:json_annotation/json_annotation.dart';

@JsonEnum()
enum PenilaianPerangkatKolomDariObservasi {
  @JsonValue('td_sistolik')
  tdSistolik('td_sistolik'),
  @JsonValue('td_diastolik')
  tdDiastolik('td_diastolik'),
  @JsonValue('nadi')
  nadi('nadi'),
  @JsonValue('laju_napas')
  lajuNapas('laju_napas'),
  @JsonValue('suhu')
  suhu('suhu'),
  @JsonValue('saturasi')
  saturasi('saturasi'),
  /// Default value for all unparsed values, allows backward compatibility when adding new values on the backend.
  $unknown(null);

  const PenilaianPerangkatKolomDariObservasi(this.json);

  factory PenilaianPerangkatKolomDariObservasi.fromJson(String json) => values.firstWhere(
        (e) => e.json == json,
        orElse: () => $unknown,
      );

  final String? json;

  @override
  String toString() => json?.toString() ?? super.toString();
  /// Returns all defined enum values excluding the $unknown value.
  static List<PenilaianPerangkatKolomDariObservasi> get $valuesDefined => values.where((value) => value != $unknown).toList();
}
