import 'dart:convert';
import 'dart:io';
import 'dart:math';
import 'dart:typed_data';

import 'public_api.dart';

String asciiNumber(String raw) => raw
    .trim()
    .replaceAllMapped(
      RegExp('[٠-٩۰-۹]'),
      (match) => (match[0]!.codeUnitAt(0) & 15).toString(),
    )
    .replaceAll('٫', '.');

class AccountError implements Exception {
  const AccountError(
    this.message, {
    this.status = 0,
    this.wait = 0,
    this.fields = const {},
  });
  final int status;
  final int wait;
  final String message;
  final Map<String, String> fields;
}

typedef JsonMap = Map<String, dynamic>;

class FitnessSnapshot {
  const FitnessSnapshot(this.revision, this.profile, this.picture);
  final int revision;
  final JsonMap? profile;
  final Uint8List? picture;

  factory FitnessSnapshot.parse(JsonMap data) {
    final revision = data['revision'];
    final profile = data['profile'];
    final image = data['photo_png'];
    if (revision is! int ||
        revision < 0 ||
        (revision == 0
            ? profile != null
            : profile is! JsonMap ||
                  profile['days'] is! List ||
                  profile['equipment'] is! List ||
                  profile['age'] is! int ||
                  profile['height_cm'] is! int ||
                  profile['experience_months'] is! int ||
                  profile['weight_kg'] is! String ||
                  profile['location'] is! String ||
                  profile['goal'] is! String ||
                  profile['level'] is! String) ||
        (image != null &&
            (image is! String ||
                !image.startsWith('iVBOR') ||
                image.length > 150000))) {
      throw const AccountError('پاسخ پروفایل کامل نیست. دوباره تلاش کن.');
    }
    try {
      return FitnessSnapshot(
        revision,
        profile as JsonMap?,
        image == null ? null : base64Decode(image as String),
      );
    } on FormatException {
      throw const AccountError('عکس پروفایل دریافت نشد. دوباره تلاش کن.');
    }
  }
}

const preferenceLabels = {
  'show_name': 'نمایش نام من به دیگران در پیگیری گزارش',
  'allow_invites': 'پذیرش دعوت به دوئل',
  'motivation': 'پیام انگیزشی روز',
  'training': 'یادآوری تمرین',
  'challenges': 'چالش روزانه',
  'results': 'نتیجهٔ مسابقات',
};
const reportCategories = {
  'abuse': 'رفتار نامناسب',
  'cheating': 'تقلب',
  'spam': 'مزاحمت و هرزنامه',
  'other': 'سایر موارد',
};
const reportStatuses = {
  'open': 'در انتظار بررسی',
  'confirmed': 'تخلف تأیید شد',
  'dismissed': 'رد شد',
};
final memberId = RegExp(r'^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$');

String reportKey() {
  final random = Random.secure();
  final bytes = List.generate(16, (_) => random.nextInt(256));
  bytes[6] = 0x40 | (bytes[6] & 15);
  bytes[8] = 0x80 | (bytes[8] & 63);
  return [
    for (var i = 0; i < 16; i++)
      '${const {4, 6, 8, 10}.contains(i) ? "-" : ""}${bytes[i].toRadixString(16).padLeft(2, "0")}',
  ].join();
}

class MemberSettings {
  const MemberSettings(this.revision, this.name, this.code, this.options);
  final int revision;
  final String name, code;
  final Map<String, bool> options;
  factory MemberSettings.parse(JsonMap data) {
    final revision = data['revision'],
        name = data['display_name'],
        code = data['public_code'],
        options = data['options'];
    if (revision is! int ||
        revision < 0 ||
        name is! String ||
        code is! String ||
        !memberId.hasMatch(code) ||
        options is! JsonMap ||
        preferenceLabels.keys.any((key) => options[key] is! bool)) {
      throw const AccountError('پاسخ تنظیمات کامل نیست.');
    }
    return MemberSettings(revision, name, code, {
      for (final key in preferenceLabels.keys) key: options[key] as bool,
    });
  }
}

const mediaKeys = ['camera', 'storage', 'upload', 'reuse'];

class MediaChoices {
  const MediaChoices(this.revision, this.values);
  final int revision;
  final Map<String, bool> values;

  factory MediaChoices.parse(JsonMap data) {
    final revision = data['revision'], values = data['choices'];
    if (revision is! int ||
        revision < 0 ||
        data['policy'] != 1 ||
        data['retention_hours'] != 24 ||
        values is! JsonMap ||
        mediaKeys.any((key) => values[key] is! bool)) {
      throw const AccountError('نسخهٔ مجوزها معتبر نیست. برنامه را به‌روز کن.');
    }
    return MediaChoices(revision, {
      for (final key in mediaKeys) key: values[key] as bool,
    });
  }
}

class AccountApi {
  AccountApi({this.base = apiBase});
  final String base;
  String? _token;
  bool get signedIn => _token != null;

  Future<JsonMap> challenge(String phone, String purpose) async {
    final result = await _request(
      'auth/challenges',
      body: {'phone': phone, 'purpose': purpose},
    );
    if (result['challenge_id'] is! String ||
        !RegExp(
          r'^[a-f0-9-]{36}$',
        ).hasMatch(result['challenge_id'] as String) ||
        result['resend_after'] is! int)
      throw const AccountError('شناسهٔ درخواست معتبر نیست.');
    return result;
  }

  Future<void> verify(String phone, String challengeId, String code) async {
    final data = await _request(
      'auth/verify',
      body: {
        'phone': phone,
        'challenge_id': challengeId,
        'code': code,
        'client': 'android',
      },
    );
    final token = data['access_token'];
    if (token is! String || !RegExp(r'^[\w-]{43}$').hasMatch(token)) {
      throw const AccountError('ورود تأیید نشد. دوباره تلاش کن.');
    }
    _token = token;
  }

  Future<FitnessSnapshot> profile() async =>
      FitnessSnapshot.parse(await _request('me/fitness', private: true));

  Future<FitnessSnapshot> save(
    int revision,
    JsonMap profile,
    String? photo,
  ) async => FitnessSnapshot.parse(
    await _request(
      'me/fitness/save',
      private: true,
      body: {'revision': revision, 'profile': profile, 'photo': photo},
    ),
  );

  Future<MediaChoices> privacy() async =>
      MediaChoices.parse(await _request('me/privacy', private: true));

  Future<MediaChoices> decide(
    int revision,
    String choice,
    bool enabled,
  ) async => MediaChoices.parse(
    await _request(
      'me/privacy/save',
      private: true,
      body: {
        'revision': revision,
        'policy': 1,
        'choice': choice,
        'enabled': enabled,
      },
    ),
  );

  Future<String> deletionCode() async {
    final data = await _request(
      'me/deletion/challenge',
      private: true,
      body: {},
    );
    final id = data['challenge_id'];
    if (id is! String || !memberId.hasMatch(id)) {
      throw const AccountError('شناسهٔ درخواست حذف معتبر نیست.');
    }
    return id;
  }

  Future<String> closeAccount(String id, String code) async {
    final data = await _request(
      'me/deletion/confirm',
      private: true,
      body: {'challenge_id': id, 'code': asciiNumber(code), 'confirm': true},
    );
    _token = null;
    final receipt = data['id'];
    if (receipt is! String || !memberId.hasMatch(receipt)) {
      return 'حساب بسته شد. برای پیگیری پاک‌سازی با پشتیبانی تماس بگیر.';
    }
    final status = data['pending_files'] == 0
        ? 'پاک‌سازی فایل‌ها کامل شد.'
        : 'پاک‌سازی فایل‌ها در صف است.';
    return 'حساب حذف شد. $status کد پیگیری $receipt';
  }

  Future<MemberSettings> settings() async =>
      MemberSettings.parse(await _request('me/settings', private: true));
  Future<MemberSettings> saveSettings(
    int revision,
    String name,
    Map<String, bool> options,
  ) async => MemberSettings.parse(
    await _request(
      'me/settings/save',
      private: true,
      body: {'revision': revision, 'display_name': name, 'options': options},
    ),
  );

  Future<List<JsonMap>> _rows(String path) async {
    final data = await _request(path, private: true);
    final items = data['items'];
    if (items is! List ||
        items.any(
          (row) =>
              row is! JsonMap ||
              row['id'] is! String ||
              !memberId.hasMatch(row['id'] as String) ||
              row['created_at'] is! String ||
              DateTime.tryParse(row['created_at'] as String) == null,
        )) {
      throw const AccountError('پاسخ دریافتی کامل نیست.');
    }
    return items.cast<JsonMap>();
  }

  Future<List<JsonMap>> sessions() async {
    final values = await _rows('auth/sessions');
    if (values.any(
      (s) =>
          s['current'] is! bool ||
          !const ['android', 'web'].contains(s['client']),
    )) {
      throw const AccountError('پاسخ نشست‌ها معتبر نیست.');
    }
    return values;
  }

  Future<void> revoke(String id) async {
    if (!memberId.hasMatch(id))
      throw const AccountError('شناسهٔ نشست معتبر نیست.');
    await _request('auth/sessions/$id/revoke', private: true, body: {});
  }

  Future<List<JsonMap>> reports() async {
    final values = await _rows('me/reports');
    if (values.any(
      (s) =>
          !reportCategories.containsKey(s['category']) ||
          !reportStatuses.containsKey(s['status']) ||
          (s['name'] != null && s['name'] is! String),
    )) {
      throw const AccountError('پاسخ گزارش‌ها معتبر نیست.');
    }
    return values;
  }

  Future<String> report(
    String code,
    String category,
    String description,
    String key,
  ) async {
    final response = await _request(
      'me/reports/create',
      private: true,
      idempotencyKey: key,
      body: {
        'public_code': code,
        'category': category,
        'description': description,
      },
    );
    final id = response['id'];
    if (id is! String || !memberId.hasMatch(id))
      throw const AccountError('شناسهٔ گزارش معتبر نیست.');
    return id;
  }

  Future<void> logout() async {
    await _request('auth/logout', private: true, body: {});
    _token = null;
  }

  Future<JsonMap> _request(
    String path, {
    bool private = false,
    JsonMap? body,
    String? idempotencyKey,
  }) async {
    final client = HttpClient()..connectionTimeout = const Duration(seconds: 5);
    try {
      final origin = apiOrigin(base);
      if (origin == null) throw const AccountError('نشانی سرور معتبر نیست.');
      return await _send(
        client,
        origin.replace(path: '/api/v1/$path/'),
        private ? _token : null,
        body,
        idempotencyKey,
      ).timeout(const Duration(seconds: 10));
    } on AccountError {
      rethrow;
    } on Exception {
      throw const AccountError('اتصال به سرور برقرار نشد. دوباره تلاش کن.');
    } finally {
      client.close(force: true);
    }
  }

  Future<JsonMap> _send(
    HttpClient client,
    Uri uri,
    String? token,
    JsonMap? body,
    String? idempotencyKey,
  ) async {
    final request = await client.openUrl(body == null ? 'GET' : 'POST', uri);
    request.followRedirects = false;
    if (idempotencyKey != null)
      request.headers.set('Idempotency-Key', idempotencyKey);
    if (token != null)
      request.headers.set(HttpHeaders.authorizationHeader, 'Bearer $token');
    if (body != null) {
      request.headers.contentType = ContentType.json;
      final bytes = utf8.encode(jsonEncode(body));
      request.contentLength = bytes.length;
      request.add(bytes);
    }
    final response = await request.close();
    if (response.statusCode == 401) {
      if (_token == token) _token = null;
      throw const AccountError(
        'نشستت پایان یافت. دوباره وارد شو.',
        status: 401,
      );
    }
    const invalid = AccountError('پاسخ سرور معتبر نیست. دوباره تلاش کن.');
    if (response.headers.contentType?.mimeType != 'application/json')
      throw invalid;
    final bytes = BytesBuilder(copy: false);
    await for (final chunk in response) {
      if (bytes.length + chunk.length > 170000) throw invalid;
      bytes.add(chunk);
    }
    final result = jsonDecode(utf8.decode(bytes.takeBytes()));
    if (result is! JsonMap || result['api_version'] != 1) throw invalid;
    if (response.statusCode >= 400) {
      final error = result['error'];
      if (error is! JsonMap || error['message'] is! String) throw invalid;
      final fields = error['fields'];
      throw AccountError(
        error['message'] as String,
        status: response.statusCode,
        fields: fields is JsonMap
            ? {
                for (final e in fields.entries)
                  if (e.value is String) e.key: e.value as String,
              }
            : {},
        wait: int.tryParse(response.headers.value('retry-after') ?? '') ?? 0,
      );
    }
    if (uri.path == '/api/v1/auth/sessions/' && result['data'] is List)
      return {'items': result['data']};
    if (result['data'] is! JsonMap) throw invalid;
    return result['data'] as JsonMap;
  }
}
