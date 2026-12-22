import 'dart:convert';
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:rokan/lessons.dart';

void main() {
  final fixtures = jsonDecode(
    File('../../backend/contracts/v1/examples.json').readAsStringSync(),
  );
  final valid = fixtures['lessons'] as Map<String, dynamic>;
  final first = valid['data'][0] as Map<String, dynamic>;

  test('reads the shared v1 page and ignores additive fields', () {
    final page = parseLessonPage({...valid, 'extra': true})!;
    expect(page.items.map((row) => row.sport), [
      'bodybuilding',
      'boxing',
      'mma',
    ]);
    expect(page.items.first.id, first['id']);
    expect(page.next, isNull);
    expect(parseLessonPage({...valid, 'data': <Object?>[]})!.items, isEmpty);
  });

  test('rejects invalid envelopes, pages and records', () {
    for (final body in [
      fixtures['error'],
      null,
      <Object?>[],
      {...valid, 'api_version': 2},
      {...valid, 'request_id': 'bad'},
      {...valid, 'server_time': 'bad'},
      {
        ...valid,
        'data': [first, first],
      },
      {
        ...valid,
        'page': {'limit': 1},
      },
      {
        ...valid,
        'data': [
          {...first, 'movement': null},
        ],
      },
      {
        ...valid,
        'data': [
          {...first, 'version': 0},
        ],
      },
    ]) {
      expect(parseLessonPage(body), isNull);
    }
  });

  test('fetches a page with encoded parameters and handles errors', () async {
    final server = await HttpServer.bind(InternetAddress.loopbackIPv4, 0);
    addTearDown(() => server.close(force: true));
    final origin = 'http://127.0.0.1:${server.port}';
    var ok = true;
    server.listen((request) async {
      expect(request.uri.path, '/api/v1/samples/lessons/');
      expect(request.uri.queryParameters, {'limit': '2', 'cursor': 'a&b'});
      request.response.statusCode = ok ? 200 : 400;
      request.response.headers.contentType = ContentType.json;
      request.response.add(
        utf8.encode(jsonEncode(ok ? valid : fixtures['error'])),
      );
      await request.response.close();
    });
    expect(
      (await loadLessons(base: origin, cursor: 'a&b'))!.items,
      hasLength(3),
    );
    ok = false;
    expect(await loadLessons(base: origin, cursor: 'a&b'), isNull);
    expect(await loadLessons(base: 'http://example.invalid'), isNull);
  });
}
