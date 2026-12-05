// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'item_pengukuran.dart';

// **************************************************************************
// JsonSerializableGenerator
// **************************************************************************

ItemPengukuran _$ItemPengukuranFromJson(Map<String, dynamic> json) =>
    ItemPengukuran(
      waktuUkur: DateTime.parse(json['waktu_ukur'] as String),
      tdSistolik: (json['td_sistolik'] as num?)?.toInt(),
      tdDiastolik: (json['td_diastolik'] as num?)?.toInt(),
      nadi: (json['nadi'] as num?)?.toInt(),
      lajuNapas: (json['laju_napas'] as num?)?.toInt(),
      suhu: json['suhu'],
      saturasi: json['saturasi'],
    );

Map<String, dynamic> _$ItemPengukuranToJson(ItemPengukuran instance) =>
    <String, dynamic>{
      'waktu_ukur': instance.waktuUkur.toIso8601String(),
      'td_sistolik': instance.tdSistolik,
      'td_diastolik': instance.tdDiastolik,
      'nadi': instance.nadi,
      'laju_napas': instance.lajuNapas,
      'suhu': instance.suhu,
      'saturasi': instance.saturasi,
    };
