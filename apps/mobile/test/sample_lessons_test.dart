import 'dart:convert';
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:rokan/lessons.dart';
import 'package:rokan/sample_lessons.dart';

void main() {
  final fixtures = jsonDecode(
    File('../../backend/contracts/v1/examples.json').readAsStringSync(),
  );
  final valid = fixtures['lessons'] as Map<String, dynamic>;

  testWidgets(
    'sample list keeps the last page on failure and retries its cursor',
    (tester) async {
      final rows = parseLessonPage(valid)!.items;
      final calls = <String?>[];
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: SampleLessons(
              load: ({cursor}) async {
                calls.add(cursor);
                if (calls.length == 1)
                  return (items: rows.take(2).toList(), next: 'more');
                if (calls.length == 2) return null;
                return (items: [rows.last], next: null);
              },
            ),
          ),
        ),
      );
      await tester.tap(find.text('مشاهدهٔ درس‌های نمونه'));
      await tester.pumpAndSettle();
      expect(find.textContaining(rows.first.title), findsOneWidget);
      await tester.tap(find.text('صفحهٔ بعد'));
      await tester.pumpAndSettle();
      expect(find.textContaining(rows.first.title), findsOneWidget);
      await tester.tap(find.text('تلاش دوباره'));
      await tester.pumpAndSettle();
      expect(find.textContaining(rows.last.title), findsOneWidget);
      expect(calls, [null, 'more', 'more']);
    },
  );
}
