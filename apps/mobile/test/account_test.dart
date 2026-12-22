import 'dart:convert';
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:rokan/account_api.dart';
import 'package:rokan/account_page.dart';
import 'package:rokan/fitness_editor.dart';
import 'package:rokan/profile_photo.dart';
import 'package:rokan/rokan_ui.dart';

class _LocalAccount extends AccountApi {
  bool active = false;
  AccountError? problem;
  var current = const FitnessSnapshot(0, null, null);
  int saves = 0;

  @override
  bool get signedIn => active;
  @override
  Future<JsonMap> challenge(String phone, String purpose) async {
    expect(phone, '09000000001');
    expect(purpose, 'register');
    return {'challenge_id': 'sample', 'resend_after': 60};
  }

  @override
  Future<void> verify(String phone, String challengeId, String code) async {
    expect(challengeId, 'sample');
    expect(code, '123456');
    active = true;
  }

  @override
  Future<FitnessSnapshot> profile() async => current;
  @override
  Future<FitnessSnapshot> save(
    int revision,
    JsonMap profile,
    String? photo,
  ) async {
    if (problem != null) {
      if (problem!.status == 401) active = false;
      throw problem!;
    }
    expect(revision, current.revision);
    expect(photo, 'keep');
    saves++;
    return current = FitnessSnapshot(revision + 1, profile, null);
  }

  @override
  Future<void> logout() async {
    active = false;
  }
}

void main() {
  test('bounds, decimal notation, safe origin and response shape', () async {
    const values = {
      'age': '20',
      'height_cm': '163',
      'weight_kg': '61.5',
      'experience_months': '10',
    };
    expect(asciiNumber('۶١٫۵'), '61.5');
    expect(metricErrors(values), isEmpty);
    expect(
      metricErrors({...values, 'experience_months': '241'}),
      contains('experience_months'),
    );
    expect(
      metricErrors({...values, 'weight_kg': '1e2'}),
      contains('weight_kg'),
    );
    expect(
      () => FitnessSnapshot.parse({'revision': 1}),
      throwsA(isA<AccountError>()),
    );
    await expectLater(
      AccountApi(base: 'http://example.invalid').profile(),
      throwsA(isA<AccountError>()),
    );
  });

  testWidgets('phone image is cropped to a square with only raw pixels sent', (
    tester,
  ) async {
    await tester.runAsync(() async {
      final result = await cropProfilePhoto(
        File('assets/boxing.webp').readAsBytesSync(),
      );
      expect(base64Decode(result.pixels).length, 160 * 160 * 4);
      expect(result.preview.take(4).toList(), [137, 80, 78, 71]);
    });
  });

  testWidgets(
    'RTL auth, validation, reuse of draft, conflict resolution and expiry',
    (tester) async {
      tester.view.physicalSize = const Size(320, 680);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);
      final api = _LocalAccount();
      await tester.pumpWidget(
        MaterialApp(
          locale: const Locale('fa'),
          supportedLocales: const [Locale('fa')],
          localizationsDelegates: GlobalMaterialLocalizations.delegates,
          theme: appTheme,
          home: AccountPage(api: api),
        ),
      );
      await tester.pumpAndSettle();
      Finder field(String name) => find.byKey(ValueKey(name));
      Future<void> press(Finder finder) async {
        await tester.ensureVisible(finder);
        await tester.pumpAndSettle();
        await tester.tap(finder);
        await tester.pumpAndSettle();
      }

      await press(find.text('ثبت‌نام'));
      await tester.enterText(field('phone'), '۰۹۰۰۰۰۰۰۰۰۱');
      await press(find.text('دریافت کد'));
      await tester.enterText(field('code'), '۱۲۳۴۵۶');
      await press(find.text('تأیید و ادامه'));
      expect(api.signedIn, isTrue);
      expect(find.text('مشخصات ورزشی'), findsOneWidget);
      final save = find.text('ذخیرهٔ پروفایل');
      await press(save);
      expect(api.saves, 0);
      for (final e in const {
        'age': '۲۵',
        'height_cm': '۱۷۴',
        'weight_kg': '۶۱٫۵',
        'experience_months': '۰',
      }.entries) {
        await tester.ensureVisible(field(e.key));
        await tester.enterText(field(e.key), e.value);
        await tester.pumpAndSettle();
      }
      for (final selection in [
        'goal-strength',
        'level-beginner',
        'days-sat',
        'location-gym',
        'equipment-dumbbell',
      ]) {
        await press(field(selection));
      }
      api.problem = const AccountError('خطای شبکه');
      await press(save);
      expect(find.text('خطای شبکه'), findsOneWidget);
      api.problem = null;
      await press(save);
      expect(api.current.profile?['weight_kg'], '61.5');
      expect(api.current.profile?['equipment'], ['dumbbell']);
      expect(api.current.profile?['days'], ['sat']);
      expect(api.saves, 1);
      api.current = FitnessSnapshot(2, {
        ...api.current.profile!,
        'age': 32,
      }, null);
      api.problem = const AccountError('تعارض', status: 409);
      await press(save);
      expect(find.text('تعارض'), findsOneWidget);
      await press(find.text('کنار گذاشتن تغییرات و دریافت نسخهٔ جدید'));
      expect(tester.widget<TextField>(field('age')).controller!.text, '۳۲');
      api.problem = const AccountError('نشست تمام شد', status: 401);
      await press(save);
      expect(field('age'), findsNothing);
      expect(field('phone'), findsOneWidget);
      expect(find.text('نشست تمام شد'), findsOneWidget);
    },
  );
}
