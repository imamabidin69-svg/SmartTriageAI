// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'penilaian_perangkat.dart';

// **************************************************************************
// JsonSerializableGenerator
// **************************************************************************

PenilaianPerangkat _$PenilaianPerangkatFromJson(Map<String, dynamic> json) =>
    PenilaianPerangkat(
      skorNews2: (json['skor_news2'] as num).toInt(),
      riskLevel: RiskLevel.fromJson(json['risk_level'] as String),
      peluangPerburukan: json['peluang_perburukan'] as num?,
      lebihTinggi: json['lebih_tinggi'] as bool,
      waktuData: DateTime.parse(json['waktu_data'] as String),
      kolomDariObservasi: (json['kolom_dari_observasi'] as List<dynamic>)
          .map(
            (e) => PenilaianPerangkatKolomDariObservasi.fromJson(e as String),
          )
          .toList(),
    );

Map<String, dynamic> _$PenilaianPerangkatToJson(PenilaianPerangkat instance) =>
    <String, dynamic>{
      'skor_news2': instance.skorNews2,
      'risk_level': _$RiskLevelEnumMap[instance.riskLevel]!,
      'peluang_perburukan': instance.peluangPerburukan,
      'lebih_tinggi': instance.lebihTinggi,
      'waktu_data': instance.waktuData.toIso8601String(),
      'kolom_dari_observasi': instance.kolomDariObservasi
          .map((e) => _$PenilaianPerangkatKolomDariObservasiEnumMap[e]!)
          .toList(),
    };

const _$RiskLevelEnumMap = {
  RiskLevel.rendah: 'rendah',
  RiskLevel.sedang: 'sedang',
  RiskLevel.tinggi: 'tinggi',
  RiskLevel.kritis: 'kritis',
  RiskLevel.$unknown: r'$unknown',
};

const _$PenilaianPerangkatKolomDariObservasiEnumMap = {
  PenilaianPerangkatKolomDariObservasi.tdSistolik: 'td_sistolik',
  PenilaianPerangkatKolomDariObservasi.tdDiastolik: 'td_diastolik',
  PenilaianPerangkatKolomDariObservasi.nadi: 'nadi',
  PenilaianPerangkatKolomDariObservasi.lajuNapas: 'laju_napas',
  PenilaianPerangkatKolomDariObservasi.suhu: 'suhu',
  PenilaianPerangkatKolomDariObservasi.saturasi: 'saturasi',
  PenilaianPerangkatKolomDariObservasi.$unknown: r'$unknown',
};
