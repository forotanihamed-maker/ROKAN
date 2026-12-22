import 'package:flutter/foundation.dart';
import 'package:flutter/widgets.dart';

import 'persian.dart';

/// Localized UI copy. New locales can provide another implementation here.
class Strings {
  const Strings();
  static Strings of(BuildContext context) =>
      Localizations.of<Strings>(context, Strings) ?? const Strings();
  static const delegate = _StringsDelegate();
  String get app => 'روکان';
  String get hello => 'سلام، قهرمان!';
  String get home => 'خانه';
  String get training => 'تمرین‌ها';
  String get arena => 'میدان دوئل';
  String get profile => 'پروفایل';
  String get inbox => 'پیام‌ها';
  String get noMessages => 'هنوز پیامی نداری.';
  String get guest => 'ورزشکار مهمان';
  String get bookmarks => 'ذخیره‌ها';
  String get savedOk => 'تمرین به ذخیره‌ها اضافه شد.';
  String get removed => 'تمرین از ذخیره‌ها حذف شد.';
  String get week => 'برنامهٔ هفته';
  String get demo => 'نمونه';
  String get rest => 'روز استراحت';
  String get seeAll => 'همهٔ تمرین‌ها';
  String get frame => 'جای دوربین';
  String get score => 'معیار امتیاز';
  String get rule => 'شرط ثبت';
  String get exerciseSearch => 'جست‌وجوی تمرین';
  String get reset => 'حذف فیلترها';
  String get service => 'وضعیت سرویس';
  String get note => 'این راهنما نمونه است و هنوز تأیید مربی را ندارد.';
  String get unavailable => 'بارگذاری راهنماهای محلی ممکن نشد.';
  List<String> get weekDays => const ['ش', 'ی', 'د', 'س', 'چ', 'پ', 'ج'];
  String sport(String id) => switch (id) {
    'boxing' => 'بوکس',
    'mma' => 'ام‌ام‌ای',
    'bodybuilding' => 'بدنسازی',
    _ => arena,
  };
  String get preview => 'پیش‌نمایش';
  String get featured => 'تمرین پیشنهادی';
  String get viewWorkout => 'مشاهده تمرین';
  String get selectSport => 'انتخاب رشته';
  String get lessonGuide => 'راهنمای حرکت';
  String get nextStep => 'مرحلهٔ بعد';
  String get previousStep => 'مرحلهٔ قبل';
  String get startOver => 'مرور دوباره';
  String get all => 'همه';
  String get back => 'بازگشت';
  String get difficulty => 'مبتدی';
  String get noGear => 'بدون وسیله';
  String get gear => 'با وسیله';
  String get save => 'ذخیره تمرین';
  String get remove => 'حذف از ذخیره‌ها';
  String get saved => 'تمرین‌های ذخیره‌شده';
  String get noSaved => 'هنوز تمرینی ذخیره نکرده‌ای.';
  String get savedHint => 'تمرین‌ها تا وقتی برنامه باز است اینجا می‌مانند.';
  String get browse => 'دیدن تمرین‌ها';
  String get previewHint => 'نمونهٔ آموزشی برای آشنایی با برنامه';
  String get chooseMove => 'یک حرکت انتخاب کن';
  String get arenaHint =>
      'اینجا می‌توانی قوانین پیشنهادی دوئل را مرور کنی. مسابقه و داوری دوربین هنوز فعال نیستند.';
  String get rep => 'تکرار صحیح';
  String get seconds => 'زمان معتبر به ثانیه';
  String get checking => 'در حال بررسی اتصال';
  String get connected => 'اتصال برقرار است';
  String get offline => 'اتصال برقرار نشد';
  String get retryProbe => 'بررسی دوباره';
  String get retry => 'تلاش دوباره';
  String get loading => 'در حال دریافت…';
  String get viewSamples => 'مشاهدهٔ درس‌های نمونه';
  String get samples => 'درس‌های نمونه';
  String get nextPage => 'صفحهٔ بعد';
  String get firstPage => 'بازگشت به صفحهٔ اول';
  String get noLessons => 'درسی برای نمایش وجود ندارد.';
  String get lessonsFailed => 'دریافت درس‌ها ممکن نشد.';
  String get noGuide => 'برای این درس هنوز راهنمای محلی آماده نشده است.';
  String get sample => 'نسخهٔ آزمایشی';
  String get licences => 'مجوزهای نرم‌افزار';
  String step(int current, int total) =>
      Persian.digits('مرحلهٔ $current از $total');
  String version(int value) => Persian.digits('نسخهٔ $value');
}

class _StringsDelegate extends LocalizationsDelegate<Strings> {
  const _StringsDelegate();
  @override
  bool isSupported(Locale locale) => locale.languageCode == 'fa';
  @override
  Future<Strings> load(Locale locale) => SynchronousFuture(const Strings());
  @override
  bool shouldReload(_StringsDelegate old) => false;
}
