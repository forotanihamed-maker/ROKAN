import 'dart:convert';
import 'dart:ui' as ui;

import 'package:flutter/services.dart';

const _picker = MethodChannel('rokan/profile-photo');

Future<({String pixels, Uint8List preview})?> pickProfilePhoto() async {
  final bytes = await _picker.invokeMethod<Uint8List>('pick');
  if (bytes == null) return null;
  return cropProfilePhoto(bytes);
}

Future<({String pixels, Uint8List preview})> cropProfilePhoto(
  Uint8List bytes,
) async {
  if (bytes.isEmpty || bytes.length > 6 * 1024 * 1024)
    throw const FormatException();
  final buffer = await ui.ImmutableBuffer.fromUint8List(bytes);
  ui.ImageDescriptor? descriptor;
  ui.Codec? codec;
  ui.Image? source, output;
  ui.Picture? picture;
  try {
    descriptor = await ui.ImageDescriptor.encoded(buffer);
    final width = descriptor.width;
    final height = descriptor.height;
    if (width <= 0 || height <= 0 || width * height > 32000000)
      throw const FormatException();
    final side = width < height ? width : height;
    codec = await descriptor.instantiateCodec(
      targetWidth: (width * 160 / side).round().clamp(1, width),
      targetHeight: (height * 160 / side).round().clamp(1, height),
    );
    source = (await codec.getNextFrame()).image;
    final edge = (source.width < source.height ? source.width : source.height)
        .toDouble();
    final recorder = ui.PictureRecorder();
    ui.Canvas(recorder).drawImageRect(
      source,
      ui.Rect.fromLTWH(
        (source.width - edge) / 2,
        (source.height - edge) / 2,
        edge,
        edge,
      ),
      const ui.Rect.fromLTWH(0, 0, 160, 160),
      ui.Paint()..filterQuality = ui.FilterQuality.medium,
    );
    picture = recorder.endRecording();
    output = await picture.toImage(160, 160);
    final rgba = await output.toByteData(
      format: ui.ImageByteFormat.rawStraightRgba,
    );
    final png = await output.toByteData(format: ui.ImageByteFormat.png);
    if (rgba == null || png == null) throw const FormatException();
    return (
      pixels: base64Encode(Uint8List.sublistView(rgba)),
      preview: Uint8List.sublistView(png),
    );
  } finally {
    output?.dispose();
    picture?.dispose();
    source?.dispose();
    codec?.dispose();
    descriptor?.dispose();
    buffer.dispose();
  }
}
