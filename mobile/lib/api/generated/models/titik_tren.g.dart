// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'titik_tren.dart';

// **************************************************************************
// JsonSerializableGenerator
// **************************************************************************

TitikTren _$TitikTrenFromJson(Map<String, dynamic> json) => TitikTren(
  waktu: DateTime.parse(json['waktu'] as String),
  tdSistolik: (json['td_sistolik'] as num?)?.toInt(),
  tdDiastolik: (json['td_diastolik'] as num?)?.toInt(),
  nadi: (json['nadi'] as num?)?.toInt(),
  lajuNapas: (json['laju_napas'] as num?)?.toInt(),
  suhu: json['suhu'] as num?,
  saturasi: json['saturasi'] as num?,
);

Map<String, dynamic> _$TitikTrenToJson(TitikTren instance) => <String, dynamic>{
  'waktu': instance.waktu.toIso8601String(),
  'td_sistolik': instance.tdSistolik,
  'td_diastolik': instance.tdDiastolik,
  'nadi': instance.nadi,
  'laju_napas': instance.lajuNapas,
  'suhu': instance.suhu,
  'saturasi': instance.saturasi,
};
