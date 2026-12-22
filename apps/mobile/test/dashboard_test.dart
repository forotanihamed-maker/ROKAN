import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:rokan/main.dart';
import 'package:rokan/persian.dart';
import 'package:rokan/practice.dart';
import 'package:rokan/rokan_ui.dart';

void main() {
  final content = Practice.fromText(
    File('assets/practice.fa.json').readAsStringSync(),
  );

  test('persian numbers, rials to toman and Tehran midnight at Nowruz', () {
    expect(Persian.toman(2500000), '۲۵۰٬۰۰۰ تومان');
    expect(Persian.toman(-31), '−۳٫۱ تومان');
    expect(Persian.minutes(15), '۱۵ دقیقه');
    final midnight = DateTime.utc(2026, 3, 20, 20, 30);
    expect(
      Persian.today(midnight.subtract(const Duration(seconds: 1))),
      'جمعه، ۲۹ اسفند ۱۴۰۴',
    );
    expect(Persian.today(midnight), 'شنبه، ۱ فروردین ۱۴۰۵');
    expect(Persian.weekIndex(midnight), 0);
    expect(
      Persian.today(DateTime.utc(2026, 12, 20, 12)),
      'یکشنبه، ۲۹ آذر ۱۴۰۵',
    );
    expect(content.moves.where((m) => m.timed).single.title, 'پلانک ساعد');
    expect(content.schedule(6), isEmpty);
  });

  Future<void> start(WidgetTester tester, Size size, {double scale = 1}) async {
    tester.view.devicePixelRatio = 1;
    tester.view.physicalSize = size;
    tester.platformDispatcher.textScaleFactorTestValue = scale;
    addTearDown(() {
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
      tester.platformDispatcher.clearTextScaleFactorTestValue();
    });
    await tester.pumpWidget(RokanApp(load: () async => content));
    await tester.pumpAndSettle();
    expect(tester.takeException(), isNull);
    expect(find.text('سلام، قهرمان!'), findsOneWidget);
    expect(
      Directionality.of(tester.element(find.text('سلام، قهرمان!'))),
      TextDirection.rtl,
    );
  }

  testWidgets(
    'phone navigation, three steps, save, back, remove and empty state',
    (tester) async {
      await start(tester, const Size(390, 844));
      await tester.tap(find.text('مشاهده تمرین'));
      await tester.pumpAndSettle();
      expect(find.text('مرحلهٔ ۱ از ۳'), findsOneWidget);
      await tester.tap(find.byTooltip('ذخیره تمرین'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('مرحلهٔ بعد'));
      await tester.pumpAndSettle();
      expect(find.text('مرحلهٔ ۲ از ۳'), findsOneWidget);
      await tester.tap(find.byType(BackButton));
      await tester.pumpAndSettle();
      expect(find.byTooltip('حذف از ذخیره‌ها'), findsOneWidget);
      await tester.tap(find.text('ذخیره‌ها'));
      await tester.pumpAndSettle();
      expect(find.text(content.guides.first.title), findsOneWidget);
      await tester.tap(find.byTooltip('حذف از ذخیره‌ها'));
      await tester.pumpAndSettle();
      expect(find.text('هنوز تمرینی ذخیره نکرده‌ای.'), findsOneWidget);
      await tester.binding.handlePopRoute();
      await tester.pumpAndSettle();
      expect(find.text('سلام، قهرمان!'), findsOneWidget);
    },
  );

  testWidgets('exercise filter, keyboard focus and arena are independent', (
    tester,
  ) async {
    await start(tester, const Size(1024, 900));
    await tester.sendKeyEvent(LogicalKeyboardKey.tab);
    await tester.pumpAndSettle();
    expect(FocusManager.instance.primaryFocus?.context, isNotNull);
    final tile = find.ancestor(
      of: find.text('بدنسازی'),
      matching: find.byType(ArtCard),
    );
    await tester.tap(find.descendant(of: tile, matching: find.byType(InkWell)));
    await tester.pumpAndSettle();
    expect(find.text(content.guides.last.title), findsOneWidget);
    expect(find.text(content.guides.first.title), findsNothing);
    await tester.enterText(find.byType(TextField), 'ناموجود');
    await tester.pumpAndSettle();
    expect(find.text('حذف فیلترها'), findsOneWidget);
    await tester.tap(find.text('حذف فیلترها'));
    await tester.pumpAndSettle();
    expect(find.text(content.guides.first.title), findsOneWidget);
    await tester.tap(find.text('میدان دوئل').last);
    await tester.pumpAndSettle();
    expect(find.byType(ChoiceChip), findsNWidgets(8));
    await tester.tap(find.text('پلانک ساعد'));
    await tester.pumpAndSettle();
    expect(find.textContaining('زمان معتبر به ثانیه'), findsOneWidget);
    await tester.tap(find.text('برپی کامل'));
    await tester.pumpAndSettle();
    expect(find.textContaining('فرود'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  testWidgets('small device and larger text keep the home and arena usable', (
    tester,
  ) async {
    await start(tester, const Size(320, 680), scale: 1.35);
    await tester.tap(find.byIcon(Icons.sports_mma_outlined));
    await tester.pumpAndSettle();
    expect(find.byType(ChoiceChip), findsNWidgets(8));
    expect(tester.takeException(), isNull);
  });

  testWidgets('asset load error and retry have separate states', (
    tester,
  ) async {
    var attempts = 0;
    await tester.pumpWidget(
      RokanApp(
        load: () async {
          if (attempts++ == 0) throw const FormatException();
          return content;
        },
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('بارگذاری راهنماهای محلی ممکن نشد.'), findsOneWidget);
    await tester.tap(find.text('تلاش دوباره'));
    await tester.pumpAndSettle();
    expect(find.text('سلام، قهرمان!'), findsOneWidget);
  });
}
