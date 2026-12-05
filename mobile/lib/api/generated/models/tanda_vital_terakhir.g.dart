// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'tanda_vital_terakhir.dart';

// **************************************************************************
// JsonSerializableGenerator
// **************************************************************************

TandaVitalTerakhir _$TandaVitalTerakhirFromJson(Map<String, dynamic> json) =>
    TandaVitalTerakhir(
      sumber: TandaVitalTerakhirSumber.fromJson(json['sumber'] as String),
      waktu: DateTime.parse(json['waktu'] as String),
      tdSistolik: (json['td_sistolik'] as num?)?.toInt(),
      tdDiastolik: (json['td_diastolik'] as num?)?.toInt(),
      nadi: (json['nadi'] as num?)?.toInt(),
      lajuNapas: (json['laju_napas'] as num?)?.toInt(),
      suhu: json['suhu'] as num?,
      saturasi: json['saturasi'] as num?,
    );

Map<String, dynamic> _$TandaVitalTerakhirToJson(TandaVitalTerakhir instance) =>
    <String, dynamic>{
      'sumber': _$TandaVitalTerakhirSumberEnumMap[instance.sumber]!,
      'waktu': instance.waktu.toIso8601String(),
      'td_sistolik': instance.tdSistolik,
      'td_diastolik': instance.tdDiastolik,
      'nadi': instance.nadi,
      'laju_napas': instance.lajuNapas,
      'suhu': instance.suhu,
      'saturasi': instance.saturasi,
    };

const _$TandaVitalTerakhirSumberEnumMap = {
  TandaVitalTerakhirSumber.observasi: 'observasi',
  TandaVitalTerakhirSumber.perangkat: 'perangkat',
  TandaVitalTerakhirSumber.$unknown: r'$unknown',
};
