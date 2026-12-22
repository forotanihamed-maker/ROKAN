import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:rokan/health.dart';

void main() {
  test('only accepts the expected JSON response from a local server', () async {
    final server = await HttpServer.bind(InternetAddress.loopbackIPv4, 0);
    addTearDown(() => server.close(force: true));
    final origin = 'http://127.0.0.1:${server.port}';
    var body = '{"service":"rokan","status":"ok"}';
    final paths = <String>[];
    server.listen((request) async {
      paths.add(request.uri.path);
      request.response.headers.contentType = ContentType.json;
      request.response.write(body);
      await request.response.close();
    });
    expect(await checkHealth(base: origin), isTrue);
    body = '{"service":"other","status":"ok"}';
    expect(await checkHealth(base: origin), isFalse);
    body = '<html>';
    expect(await checkHealth(base: origin), isFalse);
    expect(paths, List.filled(3, '/api/health/'));
    expect(await checkHealth(base: 'http://example.invalid'), isFalse);
  });
}
