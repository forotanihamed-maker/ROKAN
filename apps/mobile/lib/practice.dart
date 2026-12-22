import 'dart:convert';

import 'package:flutter/services.dart';

class Guide {
  Guide(Map<String, dynamic> row)
    : code = row['code'] as String,
      sport = row['sport'] as String,
      title = row['title'] as String,
      short = row['short'] as String,
      minutes = row['minutes'] as int,
      steps = (row['steps'] as List)
          .map((s) => (s as List).cast<String>())
          .toList();

  final String code, sport, title, short;
  final int minutes;
  final List<List<String>> steps;
}

class Movement {
  Movement(Map<String, dynamic> row)
    : title = row['title'] as String,
      view = row['view'] as String,
      rule = row['rule'] as String,
      timed = row['timed'] == true;
  final String title, view, rule;
  final bool timed;
}

class Practice {
  Practice.fromText(String text)
    : this._(jsonDecode(text) as Map<String, dynamic>);
  Practice._(Map<String, dynamic> data)
    : guides = (data['guides'] as List)
          .cast<Map<String, dynamic>>()
          .map(Guide.new)
          .toList(),
      moves = (data['arena'] as List)
          .cast<Map<String, dynamic>>()
          .map(Movement.new)
          .toList();

  static Future<Practice> load() async =>
      Practice.fromText(await rootBundle.loadString('assets/practice.fa.json'));

  final List<Guide> guides;
  final List<Movement> moves;

  List<Guide> schedule(int day) => day == 6
      ? []
      : [guides[day % guides.length], guides[(day + 1) % guides.length]];
}

String photo(String key) =>
    'assets/${key == "bodybuilding" ? "strength" : key}.webp';

String normalizeForSearch(String input) => input
    .toLowerCase()
    .replaceAll('ي', 'ی')
    .replaceAll('ك', 'ک')
    .replaceAll(RegExp(r'[\s\u200c\u064b-\u065f]'), '');
