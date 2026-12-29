// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'informasi_keluarga.dart';

// **************************************************************************
// JsonSerializableGenerator
// **************************************************************************

InformasiKeluarga _$InformasiKeluargaFromJson(
  Map<String, dynamic> json,
) => InformasiKeluarga(
  penting: (json['penting'] as List<dynamic>).map((e) => e as String).toList(),
  alergi: (json['alergi'] as List<dynamic>).map((e) => e as String).toList(),
  ringkasanTersedia: json['ringkasan_tersedia'] as bool,
);

Map<String, dynamic> _$InformasiKeluargaToJson(InformasiKeluarga instance) =>
    <String, dynamic>{
      'penting': instance.penting,
      'alergi': instance.alergi,
      'ringkasan_tersedia': instance.ringkasanTersedia,
    };
