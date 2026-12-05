// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'perangkat_bed.dart';

// **************************************************************************
// JsonSerializableGenerator
// **************************************************************************

PerangkatBed _$PerangkatBedFromJson(Map<String, dynamic> json) => PerangkatBed(
  idPerangkat: json['id_perangkat'] as String,
  nama: json['nama'] as String,
  jenis: JenisPerangkat.fromJson(json['jenis'] as String),
  statusKoneksi: PerangkatBedStatusKoneksi.fromJson(
    json['status_koneksi'] as String,
  ),
  terakhirTerlihat: json['terakhir_terlihat'] == null
      ? null
      : DateTime.parse(json['terakhir_terlihat'] as String),
);

Map<String, dynamic> _$PerangkatBedToJson(
  PerangkatBed instance,
) => <String, dynamic>{
  'id_perangkat': instance.idPerangkat,
  'nama': instance.nama,
  'jenis': _$JenisPerangkatEnumMap[instance.jenis]!,
  'status_koneksi': _$PerangkatBedStatusKoneksiEnumMap[instance.statusKoneksi]!,
  'terakhir_terlihat': instance.terakhirTerlihat?.toIso8601String(),
};

const _$JenisPerangkatEnumMap = {
  JenisPerangkat.simulator: 'simulator',
  JenisPerangkat.esp32: 'esp32',
  JenisPerangkat.lainnya: 'lainnya',
  JenisPerangkat.$unknown: r'$unknown',
};

const _$PerangkatBedStatusKoneksiEnumMap = {
  PerangkatBedStatusKoneksi.terhubung: 'terhubung',
  PerangkatBedStatusKoneksi.terputus: 'terputus',
  PerangkatBedStatusKoneksi.belumPernah: 'belum_pernah',
  PerangkatBedStatusKoneksi.$unknown: r'$unknown',
};
