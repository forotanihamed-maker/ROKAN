import 'dart:convert';
import 'dart:io';

const apiBase = String.fromEnvironment(
  'ROKAN_API_BASE',
  defaultValue: 'http://127.0.0.1:8000',
);

Uri? apiOrigin(String base) {
  final origin = Uri.parse(base);
  if (!origin.hasAuthority ||
      origin.host.isEmpty ||
      origin.userInfo.isNotEmpty ||
      origin.hasQuery ||
      origin.hasFragment ||
      (origin.path.isNotEmpty && origin.path != '/') ||
      !(origin.scheme == 'https' ||
          (origin.scheme == 'http' &&
              const {'localhost', '127.0.0.1', '::1'}.contains(origin.host)))) {
    return null;
  }
  return origin;
}

Future<Map<String, dynamic>?> readPublicJson(
  String path, {
  required String base,
  Map<String, String>? query,
  int maxBytes = 4096,
}) async {
  final client = HttpClient()..connectionTimeout = const Duration(seconds: 5);
  try {
    final origin = apiOrigin(base);
    if (origin == null) return null;
    return await _readJson(
      client,
      origin.replace(path: path, queryParameters: query),
      maxBytes,
    ).timeout(const Duration(seconds: 5));
  } on Exception {
    return null;
  } finally {
    client.close(force: true);
  }
}

Future<Map<String, dynamic>?> _readJson(
  HttpClient client,
  Uri uri,
  int maxBytes,
) async {
  final request = await client.getUrl(uri);
  request.followRedirects = false;
  final response = await request.close();
  if (response.statusCode != HttpStatus.ok ||
      response.headers.contentType?.mimeType != 'application/json') {
    return null;
  }
  final bytes = <int>[];
  await for (final chunk in response) {
    if (bytes.length + chunk.length > maxBytes) return null;
    bytes.addAll(chunk);
  }
  final Object? data = jsonDecode(utf8.decode(bytes));
  return data is Map<String, dynamic> ? data : null;
}
