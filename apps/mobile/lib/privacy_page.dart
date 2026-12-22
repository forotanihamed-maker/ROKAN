import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import 'account_api.dart';
import 'rokan_ui.dart';

const _permissions = MethodChannel('rokan/camera-permission');
const _labels = {
  'camera': (
    'دوربین تمرین',
    'شمارش حرکت و بررسی فرم روی همین گوشی. این اجازه به‌تنهایی تصویری ذخیره یا ارسال نمی‌کند.',
  ),
  'storage': (
    'ذخیرهٔ ویدئو',
    'نگهداری کلیپ تمرین برای بازبینی خصوصی، حداکثر ۲۴ ساعت از زمان ثبت.',
  ),
  'upload': (
    'ارسال به سرور',
    'تحلیل کلیپ در سرور خصوصی روکان، فقط با اجازهٔ ذخیره.',
  ),
  'reuse': (
    'استفادهٔ مجدد',
    'بهبود مدل تشخیص حرکت با همان کلیپ روی سرور، فقط با اجازهٔ ذخیره و ارسال.',
  ),
};

class PrivacyPage extends StatefulWidget {
  const PrivacyPage({super.key, required this.api});
  final AccountApi api;

  @override
  State<PrivacyPage> createState() => _PrivacyPageState();
}

class _PrivacyPageState extends State<PrivacyPage> {
  MediaChoices? current;
  final code = TextEditingController();
  String notice = '', error = '', challenge = '';
  bool busy = false, deleting = false;

  @override
  void initState() {
    super.initState();
    _refresh();
  }

  @override
  void dispose() {
    code.dispose();
    super.dispose();
  }

  Future<void> _run(Future<void> Function() task) async {
    if (busy) return;
    setState(() {
      busy = true;
      notice = error = '';
    });
    try {
      await task();
    } on AccountError catch (e) {
      if (!mounted) return;
      if (e.status == 401) {
        Navigator.of(context).pop();
        return;
      }
      if (e.status == 409 || e.status == 0) current = null;
      error = e.message;
    } on Exception {
      error = 'دسترسی ممکن نشد. آموزش بدون دوربین در دسترس است.';
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  Future<void> _refresh() => _run(() async {
    current = await widget.api.privacy();
  });

  Future<void> _decide(String key, bool enabled) => _run(() async {
    current = await widget.api.decide(current!.revision, key, enabled);
    notice = !enabled && (key == 'upload' || key == 'storage')
        ? 'دسترسی به کلیپ‌ها قطع شد. فایل‌ها برای پاک‌سازی ثبت شدند.'
        : 'انتخابت در حساب ذخیره شد.';
  });

  Future<void> _requestCamera() => _run(() async {
    final before = await widget.api.privacy();
    current = before;
    if (!mounted || before.values['camera'] != true) {
      notice = 'مجوز دوربین در حساب خاموش است.';
      return;
    }
    final granted = await _permissions.invokeMethod<bool>('request');
    if (!mounted) return;
    final after = await widget.api.privacy();
    current = after;
    notice =
        granted == true &&
            after.revision == before.revision &&
            after.values['camera'] == true
        ? 'اجازهٔ گوشی تأیید شد. دوربین باز نشده است.'
        : 'دوربین غیرفعال است. آموزش بدون دوربین در دسترس است.';
  });

  Future<void> _ask() => _run(() async {
    final id = await widget.api.deletionCode();
    if (!mounted) return;
    challenge = id;
    code.clear();
  });

  Future<void> _confirm() => _run(() async {
    if (!RegExp(r'^[0-9]{6}$').hasMatch(asciiNumber(code.text))) {
      throw const AccountError('کد شش‌رقمی حذف را وارد کن.');
    }
    final message = await widget.api.closeAccount(challenge, code.text);
    if (mounted) Navigator.of(context).pop(message);
  });

  Widget _feedback() => Semantics(
    liveRegion: true,
    child: Text(
      error.isNotEmpty ? error : notice,
      style: TextStyle(
        height: 1.75,
        color: error.isNotEmpty ? Colors.orangeAccent : lime,
      ),
    ),
  );

  void _toggleDelete() {
    setState(() {
      deleting = !deleting;
      code.clear();
      challenge = notice = error = '';
    });
  }

  @override
  Widget build(BuildContext context) => PopScope(
    canPop: !busy,
    child: Scaffold(
      appBar: AppBar(title: const Text('تصویر و حریم خصوصی')),
      body: CenterColumn([
        if (busy) const LinearProgressIndicator(),
        if (!deleting) ...[
          const Text('آموزش بدون دوربین', style: headline),
          const SizedBox(height: 6),
          const Text(
            'همهٔ مجوزها اختیاری‌اند و جداگانه ذخیره می‌شوند. در این نسخه ضبط و ارسال ویدئو فعال نیست. عکس پروفایل جداست.',
            style: subtitle,
          ),
          const SizedBox(height: 12),
          if (current != null)
            SurfaceBox(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  for (final item in _labels.entries) ...[
                    SwitchListTile.adaptive(
                      key: ValueKey('privacy-${item.key}'),
                      contentPadding: EdgeInsets.zero,
                      title: Text(item.value.$1, style: bold),
                      subtitle: Text(item.value.$2, style: subtitle),
                      value: current!.values[item.key]!,
                      onChanged: busy
                          ? null
                          : (value) => _decide(item.key, value),
                    ),
                    if (item.key == 'camera') ...[
                      if (current!.values['camera'] == true)
                        OutlinedButton(
                          onPressed: busy ? null : _requestCamera,
                          child: const Text('بررسی اجازهٔ دوربین گوشی'),
                        ),
                      TextButton(
                        onPressed: busy
                            ? null
                            : () => _run(() async {
                                await _permissions.invokeMethod<void>(
                                  'settings',
                                );
                              }),
                        child: const Text('تنظیمات مجوزهای اندروید'),
                      ),
                    ],
                    if (item.key != 'reuse') const Divider(),
                  ],
                  const Text(
                    'با لغو ذخیره یا ارسال، دسترسی به کلیپ‌های سرور فوراً قطع می‌شود و پاک‌سازی شروع می‌شود. لغو استفادهٔ مجدد، پردازش بعدی برای آموزش مدل را می‌بندد.',
                    style: subtitle,
                  ),
                ],
              ),
            ),
          if (error.isNotEmpty || notice.isNotEmpty) _feedback(),
          TextButton.icon(
            icon: const Icon(Icons.sync),
            onPressed: busy ? null : _refresh,
            label: const Text('بازخوانی مجوزها'),
          ),
          OutlinedButton(
            onPressed: busy ? null : () => Navigator.pop(context),
            child: const Text('ادامه بدون دوربین'),
          ),
          const SizedBox(height: 20),
          TextButton(
            onPressed: busy ? null : _toggleDelete,
            child: const Text(
              'حذف حساب',
              style: TextStyle(color: Colors.orangeAccent),
            ),
          ),
        ] else ...[
          const Text('حذف دائمی حساب', style: headline),
          const SizedBox(height: 8),
          const Text(
            'همهٔ نشست‌ها بسته می‌شوند. شماره، مشخصات ورزشی، عکس و کلیپ‌ها حذف می‌شوند. سابقهٔ تصمیم‌های مدیریتی و رسید حذف برای پیگیری می‌ماند. نسخهٔ پشتیبان پیش از حذف قابل بازیابی نیست.',
            style: subtitle,
          ),
          const SizedBox(height: 12),
          if (challenge.isNotEmpty) ...[
            const Text('شناسهٔ پیامک آزمایشی', style: subtitle),
            SelectableText(challenge, textDirection: TextDirection.ltr),
            const SizedBox(height: 12),
            TextField(
              controller: code,
              enabled: !busy,
              keyboardType: TextInputType.number,
              textDirection: TextDirection.ltr,
              maxLength: 6,
              obscureText: true,
              decoration: const InputDecoration(labelText: 'کد شش‌رقمی حذف'),
            ),
            FilledButton(
              style: FilledButton.styleFrom(
                backgroundColor: Colors.orangeAccent,
              ),
              onPressed: busy ? null : _confirm,
              child: const Text('تأیید حذف دائمی'),
            ),
          ],
          if (error.isNotEmpty) _feedback(),
          TextButton(
            onPressed: busy ? null : _ask,
            child: Text(
              challenge.isEmpty ? 'دریافت کد حذف' : 'ارسال دوبارهٔ کد حذف',
            ),
          ),
          OutlinedButton(
            onPressed: busy ? null : _toggleDelete,
            child: const Text('انصراف از حذف'),
          ),
        ],
      ], maxWidth: 620),
    ),
  );
}
