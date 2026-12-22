import 'public_api.dart';

const sportNames = {
  'bodybuilding': 'بدنسازی',
  'boxing': 'بوکس',
  'mma': 'ام‌ام‌ای',
};
typedef Lesson = ({
  String id,
  String title,
  String sport,
  int version,
  String code,
});
typedef LessonPage = ({List<Lesson> items, String? next});

final _uuid = RegExp(r'^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$');

bool _isId(Object? value) => value is String && _uuid.hasMatch(value);
bool _text(Object? value) => value is String && value.trim().isNotEmpty;

LessonPage? parseLessonPage(Object? body) {
  if (body is! Map<String, dynamic> ||
      body['api_version'] != 1 ||
      !_isId(body['request_id']) ||
      body.containsKey('error'))
    return null;
  final time = body['server_time'];
  final data = body['data'];
  final page = body['page'];
  if (time is! String ||
      !time.endsWith('Z') ||
      DateTime.tryParse(time) == null ||
      data is! List ||
      page is! Map<String, dynamic> ||
      !page.containsKey('next_cursor'))
    return null;
  final limit = page['limit'];
  final next = page['next_cursor'];
  if (limit is! int ||
      limit < 1 ||
      limit > 50 ||
      data.length > limit ||
      (next != null &&
          (next is! String ||
              next.trim().isEmpty ||
              next.length > 128 ||
              data.isEmpty)))
    return null;

  final items = <Lesson>[];
  final ids = <String>{};
  for (final item in data) {
    if (item is! Map<String, dynamic>) return null;
    final movement = item['movement'];
    final version = item['version'];
    final id = item['id'];
    if (id is! String ||
        !_isId(id) ||
        !ids.add(id) ||
        !_isId(item['lesson_id']) ||
        !_text(item['title']) ||
        !sportNames.containsKey(item['sport']) ||
        version is! int ||
        version < 1 ||
        version > 9007199254740991 ||
        movement is! Map<String, dynamic> ||
        !_isId(movement['id']) ||
        !_text(movement['title']) ||
        !_text(movement['code']))
      return null;
    items.add((
      id: id,
      code: movement['code'] as String,
      title: item['title'] as String,
      sport: item['sport'] as String,
      version: version,
    ));
  }
  return (items: items, next: next as String?);
}

Future<LessonPage?> loadLessons({String base = apiBase, String? cursor}) async {
  final body = await readPublicJson(
    '/api/v1/samples/lessons/',
    base: base,
    query: {'limit': '2', 'cursor': ?cursor},
    maxBytes: 65536,
  );
  return parseLessonPage(body);
}
