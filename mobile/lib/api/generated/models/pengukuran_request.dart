// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:json_annotation/json_annotation.dart';

import 'item_pengukuran.dart';

part 'pengukuran_request.g.dart';

@JsonSerializable()
class PengukuranRequest {
  const PengukuranRequest({
    required this.pengukuran,
  });
  
  factory PengukuranRequest.fromJson(Map<String, Object?> json) => _$PengukuranRequestFromJson(json);
  
  final List<ItemPengukuran> pengukuran;

  Map<String, Object?> toJson() => _$PengukuranRequestToJson(this);
}
