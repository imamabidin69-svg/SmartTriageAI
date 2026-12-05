// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'tanda_vital_perangkat_response.dart';

// **************************************************************************
// JsonSerializableGenerator
// **************************************************************************

TandaVitalPerangkatResponse _$TandaVitalPerangkatResponseFromJson(
  Map<String, dynamic> json,
) => TandaVitalPerangkatResponse(
  perangkat: json['perangkat'] == null
      ? null
      : PerangkatBed.fromJson(json['perangkat'] as Map<String, dynamic>),
  terkini: json['terkini'] == null
      ? null
      : RingkasanTandaVital.fromJson(json['terkini'] as Map<String, dynamic>),
  penilaian: json['penilaian'] == null
      ? null
      : PenilaianPerangkat.fromJson(json['penilaian'] as Map<String, dynamic>),
  tren: (json['tren'] as List<dynamic>)
      .map((e) => TitikTren.fromJson(e as Map<String, dynamic>))
      .toList(),
);

Map<String, dynamic> _$TandaVitalPerangkatResponseToJson(
  TandaVitalPerangkatResponse instance,
) => <String, dynamic>{
  'perangkat': instance.perangkat,
  'terkini': instance.terkini,
  'penilaian': instance.penilaian,
  'tren': instance.tren,
};
