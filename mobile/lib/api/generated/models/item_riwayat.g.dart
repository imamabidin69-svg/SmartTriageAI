// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'item_riwayat.dart';

// **************************************************************************
// JsonSerializableGenerator
// **************************************************************************

ItemRiwayat _$ItemRiwayatFromJson(Map<String, dynamic> json) => ItemRiwayat(
  idTriase: json['id_triase'] as String,
  jenis: JenisTriase.fromJson(json['jenis'] as String),
  waktuTriase: DateTime.parse(json['waktu_triase'] as String),
  skorNews2: (json['skor_news2'] as num).toInt(),
  peluangPerburukan: json['peluang_perburukan'] as num?,
  levelModel: json['level_model'] == null
      ? null
      : RiskLevel.fromJson(json['level_model'] as String),
  riskLevel: RiskLevel.fromJson(json['risk_level'] as String),
  sumberRekomendasi: SumberRekomendasi.fromJson(
    json['sumber_rekomendasi'] as String,
  ),
  statusValidasi: StatusValidasi.fromJson(json['status_validasi'] as String),
  tandaVital: TandaVitalResponse.fromJson(
    json['tanda_vital'] as Map<String, dynamic>,
  ),
  dibuatOleh: PenggunaRingkas.fromJson(
    json['dibuat_oleh'] as Map<String, dynamic>,
  ),
  divalidasiOleh: json['divalidasi_oleh'] == null
      ? null
      : PenggunaRingkas.fromJson(
          json['divalidasi_oleh'] as Map<String, dynamic>,
        ),
  kunjungan: KunjunganRiwayat.fromJson(
    json['kunjungan'] as Map<String, dynamic>,
  ),
  ventilator: json['ventilator'] as bool? ?? false,
  vasopresor: json['vasopresor'] as bool? ?? false,
);

Map<String, dynamic> _$ItemRiwayatToJson(
  ItemRiwayat instance,
) => <String, dynamic>{
  'id_triase': instance.idTriase,
  'jenis': _$JenisTriaseEnumMap[instance.jenis]!,
  'waktu_triase': instance.waktuTriase.toIso8601String(),
  'skor_news2': instance.skorNews2,
  'peluang_perburukan': instance.peluangPerburukan,
  'level_model': _$RiskLevelEnumMap[instance.levelModel],
  'ventilator': instance.ventilator,
  'vasopresor': instance.vasopresor,
  'risk_level': _$RiskLevelEnumMap[instance.riskLevel]!,
  'sumber_rekomendasi': _$SumberRekomendasiEnumMap[instance.sumberRekomendasi]!,
  'status_validasi': _$StatusValidasiEnumMap[instance.statusValidasi]!,
  'tanda_vital': instance.tandaVital,
  'dibuat_oleh': instance.dibuatOleh,
  'divalidasi_oleh': instance.divalidasiOleh,
  'kunjungan': instance.kunjungan,
};

const _$JenisTriaseEnumMap = {
  JenisTriase.awal: 'awal',
  JenisTriase.ulang: 'ulang',
  JenisTriase.$unknown: r'$unknown',
};

const _$RiskLevelEnumMap = {
  RiskLevel.rendah: 'rendah',
  RiskLevel.sedang: 'sedang',
  RiskLevel.tinggi: 'tinggi',
  RiskLevel.kritis: 'kritis',
  RiskLevel.$unknown: r'$unknown',
};

const _$SumberRekomendasiEnumMap = {
  SumberRekomendasi.model: 'model',
  SumberRekomendasi.aturan: 'aturan',
  SumberRekomendasi.$unknown: r'$unknown',
};

const _$StatusValidasiEnumMap = {
  StatusValidasi.menunggu: 'menunggu',
  StatusValidasi.disetujui: 'disetujui',
  StatusValidasi.menungguReviewDokter: 'menunggu_review_dokter',
  StatusValidasi.dikoreksi: 'dikoreksi',
  StatusValidasi.tercatat: 'tercatat',
  StatusValidasi.$unknown: r'$unknown',
};
