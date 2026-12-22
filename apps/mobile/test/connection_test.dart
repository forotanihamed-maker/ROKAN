import 'dart:async';
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:rokan/main.dart';
import 'package:rokan/practice.dart';

void main() {
  testWidgets('Persian RTL, one pending request, failure and retry', (
    tester,
  ) async {
    final result = Completer<bool>();
    var calls = 0;
    await tester.pumpWidget(
      RokanApp(
        load: () async => Practice.fromText(
          File('assets/practice.fa.json').readAsStringSync(),
        ),
        probe: () => ++calls == 1 ? result.future : Future.value(true),
      ),
    );
    await tester.pumpAndSettle();
    await tester.tap(find.byTooltip('پروفایل'));
    await tester.pumpAndSettle();

    final checking = find.text('در حال بررسی اتصال');
    expect(checking, findsOneWidget);
    expect(Directionality.of(tester.element(checking)), TextDirection.rtl);
    await tester.tap(find.text('بررسی دوباره'));
    expect(calls, 1);

    result.complete(false);
    await tester.pumpAndSettle();
    expect(find.text('اتصال برقرار نشد'), findsOneWidget);
    await tester.tap(find.text('بررسی دوباره'));
    await tester.pumpAndSettle();
    expect(find.text('اتصال برقرار است'), findsOneWidget);
    expect(calls, 2);
  });
}
