import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:rokan/account_api.dart';
import 'package:rokan/member_page.dart';
import 'package:rokan/rokan_ui.dart';

const mine = 'aaaa1111-2222-4444-8111-111111111111';
const other = 'bbbb1111-2222-4444-8111-111111111111';

class _Local extends AccountApi {
  MemberSettings value = MemberSettings(0, 'ورزشکار', mine, {
    for (final key in preferenceLabels.keys) key: false,
  });
  bool stale = false, revoked = false;
  String? submitted;
  final keys = <String>[];
  @override
  Future<MemberSettings> settings() async => value;
  @override
  Future<MemberSettings> saveSettings(
    int revision,
    String name,
    Map<String, bool> options,
  ) async {
    if (stale) throw const AccountError('تعارض', status: 409);
    expect(revision, value.revision);
    return value = MemberSettings(revision + 1, name, mine, Map.of(options));
  }

  @override
  Future<List<JsonMap>> sessions() async => [
    {
      'id': mine,
      'client': 'android',
      'created_at': '2026-12-20T10:00:00Z',
      'current': true,
    },
    if (!revoked)
      {
        'id': other,
        'client': 'web',
        'created_at': '2026-12-20T12:00:00Z',
        'current': false,
      },
  ];
  @override
  Future<void> revoke(String id) async {
    expect(id, other);
    revoked = true;
  }

  @override
  Future<String> report(
    String code,
    String category,
    String description,
    String key,
  ) async {
    expect(code, other);
    expect(category, 'abuse');
    keys.add(key);
    if (keys.length == 1) throw const AccountError('قطع شبکه');
    submitted = description;
    return other;
  }

  @override
  Future<List<JsonMap>> reports() async => [
    if (submitted != null)
      {'id': other, 'category': 'abuse', 'status': 'open', 'name': null},
  ];
}

void main() {
  test('private defaults, UUID retries and complete setting responses', () {
    expect(memberId.hasMatch(reportKey()), true);
    expect(reportKey(), isNot(reportKey()));
    expect(
      () => MemberSettings.parse({
        'display_name': 'کاربر',
        'revision': 0,
        'public_code': mine,
        'options': <String, bool>{},
      }),
      throwsA(isA<AccountError>()),
    );
  });
  testWidgets(
    'RTL settings, conflict reload, session revoke, self report and network retry',
    (tester) async {
      tester.view.physicalSize = const Size(320, 720);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);
      final api = _Local();
      await tester.pumpWidget(
        MaterialApp(
          locale: const Locale('fa'),
          supportedLocales: const [Locale('fa')],
          localizationsDelegates: GlobalMaterialLocalizations.delegates,
          theme: appTheme,
          home: MemberPage(api: api),
        ),
      );
      await tester.pumpAndSettle();
      Future<void> press(Finder f) async {
        await tester.ensureVisible(f);
        await tester.pumpAndSettle();
        await tester.tap(f);
        await tester.pumpAndSettle();
      }

      Finder key(String value) => find.byKey(ValueKey(value));
      await tester.enterText(key('member-name'), 'نام تمرینی');
      await press(key('preference-training'));
      await press(find.text('ذخیرهٔ تنظیمات'));
      expect(api.value.options['training'], true);
      expect(api.value.name, 'نام تمرینی');
      api.stale = true;
      await press(find.text('ذخیرهٔ تنظیمات'));
      await press(find.text('کنار گذاشتن تغییرات و دریافت نسخهٔ جدید'));
      await press(find.text('نشست‌ها'));
      expect(find.text('همین دستگاه'), findsOneWidget);
      await press(find.text('بستن نشست'));
      await press(find.text('تأیید خروج'));
      expect(api.revoked, true);
      await press(find.text('گزارش تخلف'));
      await tester.enterText(key('report-code'), mine);
      await tester.enterText(key('report-description'), 'شرح تخلف آزمایشی');
      await press(find.text('ثبت گزارش'));
      expect(api.keys, isEmpty);
      await tester.enterText(key('report-code'), other);
      await press(find.text('ثبت گزارش'));
      await press(find.text('ثبت گزارش'));
      expect(api.keys.length, 2);
      expect(api.keys.first, api.keys.last);
      expect(find.textContaining('در انتظار بررسی'), findsOneWidget);
      expect(tester.takeException(), isNull);
    },
  );
}
