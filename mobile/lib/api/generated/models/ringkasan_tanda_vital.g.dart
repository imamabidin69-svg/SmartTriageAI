// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'ringkasan_tanda_vital.dart';

// **************************************************************************
// JsonSerializableGenerator
// **************************************************************************

RingkasanTandaVital _$RingkasanTandaVitalFromJson(Map<String, dynamic> json) =>
    RingkasanTandaVital(
      tdSistolik: (json['td_sistolik'] as num?)?.toInt(),
      tdDiastolik: (json['td_diastolik'] as num?)?.toInt(),
      nadi: (json['nadi'] as num?)?.toInt(),
      lajuNapas: (json['laju_napas'] as num?)?.toInt(),
      suhu: json['suhu'] as num?,
      saturasi: json['saturasi'] as num?,
      waktuAwal: DateTime.parse(json['waktu_awal'] as String),
      waktuAkhir: DateTime.parse(json['waktu_akhir'] as String),
      jumlahPengukuran: (json['jumlah_pengukuran'] as num).toInt(),
    );

Map<String, dynamic> _$RingkasanTandaVitalToJson(
  RingkasanTandaVital instance,
) => <String, dynamic>{
  'td_sistolik': instance.tdSistolik,
  'td_diastolik': instance.tdDiastolik,
  'nadi': instance.nadi,
  'laju_napas': instance.lajuNapas,
  'suhu': instance.suhu,
  'saturasi': instance.saturasi,
  'waktu_awal': instance.waktuAwal.toIso8601String(),
  'waktu_akhir': instance.waktuAkhir.toIso8601String(),
  'jumlah_pengukuran': instance.jumlahPengukuran,
};
