/// Formatting only. API and storage values stay in their original units.
abstract final class Persian {
  static const _digits = '۰۱۲۳۴۵۶۷۸۹';
  static String digits(String text) =>
      text.replaceAllMapped(RegExp('[0-9]'), (m) => _digits[int.parse(m[0]!)]);

  static String number(int value) => digits(
    value.toString().replaceAllMapped(
      RegExp(r'(\d)(?=(\d{3})+$)'),
      (m) => '${m[0]}٬',
    ),
  );

  static String toman(int rials) {
    final whole = number(rials.abs() ~/ 10);
    final fraction = rials.abs() % 10;
    return '${rials < 0 ? '−' : ''}$whole${fraction == 0 ? '' : '٫${_digits[fraction]}'} تومان';
  }

  static String minutes(int value) => '${number(value)} دقیقه';

  static const _week = [
    'دوشنبه',
    'سه‌شنبه',
    'چهارشنبه',
    'پنجشنبه',
    'جمعه',
    'شنبه',
    'یکشنبه',
  ];
  static const _months = [
    'فروردین',
    'اردیبهشت',
    'خرداد',
    'تیر',
    'مرداد',
    'شهریور',
    'مهر',
    'آبان',
    'آذر',
    'دی',
    'بهمن',
    'اسفند',
  ];

  /// Current Tehran dates (no DST since 2023). The 33-year cycle used
  /// for this dashboard is for contemporary dates, not historical records.
  static int weekIndex(DateTime instant) {
    final now = instant.toUtc().add(const Duration(hours: 3, minutes: 30));
    return (now.weekday + 1) % 7;
  }

  static String today(DateTime instant, {bool dayOnly = false}) {
    final t = instant.toUtc().add(const Duration(hours: 3, minutes: 30));
    final days = DateTime.utc(
      t.year,
      t.month,
      t.day,
    ).difference(DateTime.utc(2007, 3, 21)).inDays;
    final cycles = (days / 12053).floor();
    var year = 1386 + cycles * 33;
    var day = days % 12053;
    const leap = {1, 5, 9, 13, 17, 22, 26, 30};
    while (true) {
      final length = leap.contains(year % 33) ? 366 : 365;
      if (day < length) break;
      day -= length;
      year++;
    }
    final month = day < 186 ? day ~/ 31 : 6 + (day - 186) ~/ 30;
    final date = (day < 186 ? day % 31 : (day - 186) % 30) + 1;
    return dayOnly
        ? digits('$date')
        : digits('${_week[t.weekday - 1]}، $date ${_months[month]} $year');
  }
}
