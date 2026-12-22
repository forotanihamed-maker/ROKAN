import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import 'account_api.dart';
import 'fitness_editor.dart';
import 'member_page.dart';
import 'persian.dart';
import 'rokan_ui.dart';

class AccountPage extends StatefulWidget {
  const AccountPage({super.key, required this.api});
  final AccountApi api;

  @override
  State<AccountPage> createState() => _AccountPageState();
}

class _AccountPageState extends State<AccountPage> {
  FitnessSnapshot? saved;
  JsonMap? options;
  String notice = '';
  int generation = 0;
  bool waiting = false, saving = false;

  @override
  void initState() {
    super.initState();
    if (widget.api.signedIn) _load();
  }

  void _expired(String message) {
    setState(() {
      saved = null;
      notice = message;
      saving = false;
    });
  }

  Future<void> _load() async {
    if (waiting || saving) return;
    setState(() {
      waiting = true;
      notice = '';
    });
    try {
      options ??=
          jsonDecode(await rootBundle.loadString('assets/fitness.fa.json'))
              as JsonMap;
      final next = await widget.api.profile();
      if (mounted)
        setState(() {
          saved = next;
          generation++;
        });
    } on AccountError catch (e) {
      if (!mounted) return;
      if (e.status == 401) {
        _expired(e.message);
      } else {
        setState(() => notice = e.message);
      }
    } on Exception {
      if (mounted) setState(() => notice = 'اطلاعات تمرین بارگذاری نشد.');
    } finally {
      if (mounted) setState(() => waiting = false);
    }
  }

  Future<void> _logout() async {
    if (waiting || saving) return;
    setState(() => waiting = true);
    try {
      await widget.api.logout();
      if (mounted) _expired('از حساب خارج شدی.');
    } on AccountError catch (e) {
      if (!mounted) return;
      if (e.status == 401) {
        _expired(e.message);
      } else {
        setState(() => notice = 'خروج در سرور تأیید نشد. دوباره تلاش کن.');
      }
    } finally {
      if (mounted) setState(() => waiting = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final active = widget.api.signedIn;
    return Scaffold(
      appBar: AppBar(
        title: Text(active ? 'مشخصات ورزشی' : 'حساب ورزشکار'),
        actions: [
          if (active) ...[
            IconButton(
              tooltip: 'دریافت از سرور',
              onPressed: waiting || saving ? null : _load,
              icon: const Icon(Icons.refresh_rounded),
            ),
            IconButton(
              tooltip: 'خروج از حساب',
              onPressed: waiting || saving ? null : _logout,
              icon: const Icon(Icons.logout_rounded),
            ),
          ],
        ],
      ),
      body: CenterColumn([
        if (!active)
          _SignIn(api: widget.api, notice: notice, enter: _load)
        else ...[
          OutlinedButton.icon(
            icon: const Icon(Icons.shield_outlined),
            label: const Text('تنظیمات و گزارش تخلف'),
            onPressed: waiting || saving
                ? null
                : () async {
                    final result = await Navigator.of(context).push<String>(
                      MaterialPageRoute(
                        builder: (_) => MemberPage(api: widget.api),
                      ),
                    );
                    if (mounted && !widget.api.signedIn)
                      _expired(result ?? 'نشستت پایان یافت. دوباره وارد شو.');
                  },
          ),
          const SizedBox(height: 12),
          if (waiting) const LinearProgressIndicator(),
          if (notice.isNotEmpty) ...[
            Semantics(
              liveRegion: true,
              child: Text(
                notice,
                style: const TextStyle(color: Colors.orangeAccent),
              ),
            ),
            TextButton(
              onPressed: waiting ? null : _load,
              child: const Text('تلاش دوباره'),
            ),
          ],
          if (saved != null)
            AbsorbPointer(
              absorbing: waiting,
              child: FitnessEditor(
                key: ValueKey(generation),
                api: widget.api,
                options: options!,
                initial: saved!,
                refresh: _load,
                expire: _expired,
                busy: (value) => setState(() => saving = value),
                saved: (next) {
                  setState(() {
                    saved = next;
                    generation++;
                    notice = '';
                    saving = false;
                  });
                  ScaffoldMessenger.of(context).showSnackBar(
                    const SnackBar(content: Text('پروفایل ذخیره شد.')),
                  );
                },
              ),
            ),
        ],
      ], maxWidth: 620),
    );
  }
}

class _SignIn extends StatefulWidget {
  const _SignIn({required this.api, required this.notice, required this.enter});
  final AccountApi api;
  final String notice;
  final VoidCallback enter;
  @override
  State<_SignIn> createState() => _SignInState();
}

class _SignInState extends State<_SignIn> {
  final phone = TextEditingController(), code = TextEditingController();
  String purpose = 'login';
  String? challenge;
  late String message = widget.notice;
  bool busy = false;
  int wait = 0;
  Timer? timer;

  @override
  void dispose() {
    timer?.cancel();
    phone.dispose();
    code.dispose();
    super.dispose();
  }

  void _cooldown(int seconds) {
    timer?.cancel();
    wait = seconds;
    if (wait <= 0) return;
    timer = Timer.periodic(const Duration(seconds: 1), (t) {
      setState(() => wait--);
      if (wait == 0) t.cancel();
    });
  }

  Future<void> _submit({bool resend = false}) async {
    final number = asciiNumber(phone.text);
    final otp = asciiNumber(code.text);
    final verifying = challenge != null && !resend;
    if (busy || (!verifying && wait > 0)) return;
    if (!RegExp(r'^(?:0|\+98|0098)9\d{9}$').hasMatch(number)) {
      setState(() => message = 'شمارهٔ همراه را کامل وارد کن.');
      return;
    }
    if (verifying && !RegExp(r'^\d{6}$').hasMatch(otp)) {
      setState(() => message = 'کد شش‌رقمی را وارد کن.');
      return;
    }
    FocusScope.of(context).unfocus();
    setState(() {
      busy = true;
      message = '';
    });
    try {
      if (verifying) {
        await widget.api.verify(number, challenge!, otp);
        if (mounted) widget.enter();
      } else {
        final data = await widget.api.challenge(number, purpose);
        if (!mounted) return;
        code.clear();
        challenge = data['challenge_id'] as String;
        _cooldown(data['resend_after'] as int);
      }
    } on AccountError catch (e) {
      if (!mounted) return;
      message = e.message;
      if (e.wait > 0) _cooldown(e.wait);
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final verifying = challenge != null;
    final seconds = Persian.number(wait);
    const tabs = {
      'login': 'ورود',
      'register': 'ثبت‌نام',
      'recovery': 'بازیابی',
    };
    return SurfaceBox(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          const Align(
            alignment: AlignmentDirectional.centerStart,
            child: Icon(Icons.verified_user_outlined, color: lime, size: 32),
          ),
          const SizedBox(height: 14),
          Text(
            verifying ? 'تأیید شمارهٔ همراه' : 'تمرین‌هایت را همراهت داشته باش',
            style: headline,
          ),
          Text(
            verifying
                ? 'کد یک‌بارمصرف تا دو دقیقه معتبر است.'
                : 'با یک شماره در گوشی و وب، پروفایل ورزشی‌ات را به‌روز کن.',
            style: subtitle,
          ),
          if (!verifying) ...[
            const SizedBox(height: 14),
            Wrap(
              spacing: 6,
              children: [
                for (final entry in tabs.entries)
                  ChoiceChip(
                    label: Text(entry.value),
                    selected: entry.key == purpose,
                    showCheckmark: false,
                    onSelected: busy
                        ? null
                        : (_) => setState(() {
                            purpose = entry.key;
                            message = '';
                          }),
                  ),
              ],
            ),
          ] else
            Text(
              Persian.digits(phone.text),
              textDirection: TextDirection.ltr,
              textAlign: TextAlign.center,
            ),
          if (purpose == 'recovery')
            const Text(
              'پس از بازیابی، از دستگاه‌های دیگر خارج می‌شوی.',
              style: subtitle,
            ),
          const SizedBox(height: 18),
          TextField(
            key: ValueKey(verifying ? 'code' : 'phone'),
            controller: verifying ? code : phone,
            textDirection: TextDirection.ltr,
            enabled: !busy,
            keyboardType: verifying
                ? TextInputType.number
                : TextInputType.phone,
            maxLength: verifying ? 6 : 14,
            enableSuggestions: false,
            autocorrect: false,
            autofillHints: [
              verifying
                  ? AutofillHints.oneTimeCode
                  : AutofillHints.telephoneNumber,
            ],
            decoration: InputDecoration(
              labelText: verifying ? 'کد شش‌رقمی' : 'شمارهٔ همراه',
              border: const OutlineInputBorder(),
              counterText: '',
            ),
            onSubmitted: (_) => _submit(),
          ),
          if (message.isNotEmpty)
            Semantics(
              liveRegion: true,
              child: SelectableText(
                message,
                style: TextStyle(
                  color: message.startsWith('حساب حذف شد')
                      ? lime
                      : Colors.orangeAccent,
                ),
              ),
            ),
          const SizedBox(height: 16),
          FilledButton(
            onPressed: busy || (!verifying && wait > 0)
                ? null
                : () => _submit(),
            child: Text(
              busy
                  ? 'لطفاً صبر کن…'
                  : verifying
                  ? 'تأیید و ادامه'
                  : wait > 0
                  ? 'تلاش دوباره در $seconds ثانیه'
                  : 'دریافت کد',
            ),
          ),
          if (verifying)
            Wrap(
              alignment: WrapAlignment.spaceBetween,
              children: [
                TextButton(
                  onPressed: busy
                      ? null
                      : () => setState(() {
                          challenge = null;
                          code.clear();
                          message = '';
                        }),
                  child: const Text('تغییر شماره'),
                ),
                TextButton(
                  onPressed: busy || wait > 0
                      ? null
                      : () => _submit(resend: true),
                  child: Text(
                    wait > 0 ? 'ارسال مجدد تا $seconds ثانیه' : 'ارسال مجدد کد',
                  ),
                ),
              ],
            ),
          const Divider(height: 28),
          Text(
            verifying
                ? 'شناسهٔ صندوق محلی برای دریافت کد'
                : 'محیط آزمایشی است. برای اولین بار «ثبت‌نام» را با شمارهٔ نمونهٔ ۰۹۰۰۰۰۰۰۰۰۱ امتحان کن. کد در صندوق محلی است.',
            style: subtitle,
          ),
          if (verifying)
            SelectableText(
              challenge!,
              textDirection: TextDirection.ltr,
              style: subtitle,
            ),
        ],
      ),
    );
  }
}
