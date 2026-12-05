// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'pengukuran_diterima_response.dart';

// **************************************************************************
// JsonSerializableGenerator
// **************************************************************************

PengukuranDiterimaResponse _$PengukuranDiterimaResponseFromJson(
  Map<String, dynamic> json,
) => PengukuranDiterimaResponse(
  diterima: (json['diterima'] as num).toInt(),
  ditolak: (json['ditolak'] as num).toInt(),
  diabaikan: (json['diabaikan'] as num).toInt(),
  nomorBed: json['nomor_bed'] as String?,
  idKunjungan: json['id_kunjungan'] as String?,
  pesan: json['pesan'] as String?,
);

Map<String, dynamic> _$PengukuranDiterimaResponseToJson(
  PengukuranDiterimaResponse instance,
) => <String, dynamic>{
  'diterima': instance.diterima,
  'ditolak': instance.ditolak,
  'diabaikan': instance.diabaikan,
  'nomor_bed': instance.nomorBed,
  'id_kunjungan': instance.idKunjungan,
  'pesan': instance.pesan,
};
