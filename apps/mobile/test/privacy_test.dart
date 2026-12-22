import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:rokan/account_api.dart';
import 'package:rokan/privacy_page.dart';
import 'package:rokan/rokan_ui.dart';

class _Local extends AccountApi {
  MediaChoices latest = MediaChoices(0, {for (final k in mediaKeys) k: false});
  int deletes = 0;
  @override
  Future<MediaChoices> privacy() async => latest;
  @override
  Future<MediaChoices> decide(int revision, String key, bool enabled) async {
    expect(revision, latest.revision);
    return latest = MediaChoices(revision + 1, {
      ...latest.values,
      key: enabled,
    });
  }

  @override
  Future<String> deletionCode() async => 'aaaaaaaa-1111-2222-3333-444444444444';
  @override
  Future<String> closeAccount(String id, String code) async {
    deletes++;
    return 'حساب حذف شد.';
  }
}

void main() {
  test('incomplete media choices or unknown policy never grant camera', () {
    for (final version in [1, 2]) {
      expect(
        () => MediaChoices.parse({
          'revision': 1,
          'policy': version,
          'retention_hours': 24,
          'choices': {'camera': true},
        }),
        throwsA(isA<AccountError>()),
      );
    }
  });
  testWidgets(
    'camera opt-in, denial, remote withdrawal, cancel and confirm deletion on narrow RTL',
    (tester) async {
      tester.view.physicalSize = const Size(320, 720);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.resetDevicePixelRatio);
      addTearDown(tester.view.resetPhysicalSize);
      final api = _Local();
      const bridge = MethodChannel('rokan/camera-permission');
      var prompts = 0;
      final messenger =
          TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger;
      messenger.setMockMethodCallHandler(bridge, (call) async {
        expect(call.method, 'request');
        prompts++;
        if (prompts == 2)
          await api.decide(api.latest.revision, 'camera', false);
        return prompts == 2;
      });
      addTearDown(() => messenger.setMockMethodCallHandler(bridge, null));
      await tester.pumpWidget(
        MaterialApp(
          theme: appTheme,
          locale: const Locale('fa'),
          supportedLocales: const [Locale('fa')],
          localizationsDelegates: GlobalMaterialLocalizations.delegates,
          home: Builder(
            builder: (context) => Scaffold(
              body: TextButton(
                onPressed: () => Navigator.of(context).push<String>(
                  MaterialPageRoute(builder: (_) => PrivacyPage(api: api)),
                ),
                child: const Text('باز کن'),
              ),
            ),
          ),
        ),
      );
      Future<void> tap(String label) async {
        final item = find.text(label);
        await tester.ensureVisible(item);
        await tester.pumpAndSettle();
        await tester.tap(item);
        await tester.pumpAndSettle();
      }

      await tap('باز کن');
      expect(prompts, 0);
      expect(find.text('بررسی اجازهٔ دوربین گوشی'), findsNothing);
      await tap('دوربین تمرین');
      expect(api.latest.values.values.where((v) => v).length, 1);
      expect(prompts, 0);
      await tap('بررسی اجازهٔ دوربین گوشی');
      expect(find.textContaining('دوربین غیرفعال است'), findsOneWidget);
      await tap('بررسی اجازهٔ دوربین گوشی');
      expect(find.text('بررسی اجازهٔ دوربین گوشی'), findsNothing);
      expect(find.textContaining('دوربین غیرفعال است'), findsOneWidget);
      await tap('ادامه بدون دوربین');
      await tap('باز کن');
      await tap('حذف حساب');
      await tap('دریافت کد حذف');
      await tap('انصراف از حذف');
      expect(api.deletes, 0);
      await tap('حذف حساب');
      await tap('دریافت کد حذف');
      await tap('تأیید حذف دائمی');
      expect(api.deletes, 0);
      await tester.enterText(find.byType(TextField), '۱۲۳۴۵۶');
      await tap('تأیید حذف دائمی');
      expect(api.deletes, 1);
      expect(find.text('باز کن'), findsOneWidget);
      expect(tester.takeException(), isNull);
    },
  );
}
