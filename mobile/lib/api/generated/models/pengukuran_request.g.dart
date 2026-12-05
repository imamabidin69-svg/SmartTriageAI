// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'pengukuran_request.dart';

// **************************************************************************
// JsonSerializableGenerator
// **************************************************************************

PengukuranRequest _$PengukuranRequestFromJson(Map<String, dynamic> json) =>
    PengukuranRequest(
      pengukuran: (json['pengukuran'] as List<dynamic>)
          .map((e) => ItemPengukuran.fromJson(e as Map<String, dynamic>))
          .toList(),
    );

Map<String, dynamic> _$PengukuranRequestToJson(PengukuranRequest instance) =>
    <String, dynamic>{'pengukuran': instance.pengukuran};
