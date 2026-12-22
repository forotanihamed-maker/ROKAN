import 'dart:convert';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import 'account_api.dart';
import 'persian.dart';
import 'privacy_page.dart';
import 'rokan_ui.dart';

class MemberPage extends StatefulWidget {
  const MemberPage({super.key, required this.api});
  final AccountApi api;

  @override
  State<MemberPage> createState() => _MemberPageState();
}

class _MemberPageState extends State<MemberPage> {
  final name = TextEditingController(),
      code = TextEditingController(),
      description = TextEditingController();
  MemberSettings? current;
  Map<String, bool> options = {};
  List<JsonMap> entries = [];
  String category = 'abuse', error = '', notice = '', pending = '', retry = '';
  int tab = 0;
  bool busy = false, conflict = false;

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    name.dispose();
    code.dispose();
    description.dispose();
    super.dispose();
  }

  Future<void> _run(Future<void> Function() task, {bool saving = false}) async {
    if (busy) return;
    setState(() {
      busy = true;
      notice = '';
      error = '';
    });
    try {
      await task();
    } on AccountError catch (e) {
      if (!mounted) return;
      if (e.status == 401) {
        Navigator.of(context).pop();
        return;
      }
      error = e.message;
      if (saving && e.status == 409) conflict = true;
    } on Exception {
      error = 'انجام درخواست ممکن نشد. دوباره تلاش کن.';
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  void _display(MemberSettings next) {
    current = next;
    name.text = next.name;
    options = Map.of(next.options);
    conflict = false;
  }

  Future<void> _load() => _run(() async {
    final result = await widget.api.settings();
    if (mounted) _display(result);
  });

  Future<void> _save() => _run(() async {
    if (name.text.trim().length < 2)
      throw const AccountError('نام نمایشی را کامل کن.');
    final result = await widget.api.saveSettings(
      current!.revision,
      name.text.trim(),
      options,
    );
    if (!mounted) return;
    _display(result);
    notice = 'تنظیمات ذخیره شد.';
  }, saving: true);

  Future<void> _switch(int next) => _run(() async {
    tab = next;
    entries = [];
    if (next == 1) entries = await widget.api.sessions();
    if (next == 2) entries = await widget.api.reports();
  });

  Future<void> _revoke(String id) async {
    final yes = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('نشست بسته شود؟'),
        content: const Text('برای استفاده در آن دستگاه باید دوباره وارد شوی.'),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: const Text('انصراف'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(context, true),
            child: const Text('تأیید خروج'),
          ),
        ],
      ),
    );
    if (!mounted || yes != true) return;
    await _run(() async {
      await widget.api.revoke(id);
      entries = entries.where((s) => s['id'] != id).toList();
      notice = 'نشست بسته شد.';
    });
  }

  Future<void> _submit() => _run(() async {
    final target = asciiNumber(code.text).toLowerCase();
    final text = description.text.trim();
    if (!memberId.hasMatch(target) || target == current!.code)
      throw const AccountError('شناسهٔ ورزشکار دیگری را وارد کن.');
    if (text.length < 5)
      throw const AccountError('شرح گزارش باید دست‌کم پنج نویسه باشد.');
    final signature = jsonEncode([target, category, text]);
    if (signature != pending) {
      pending = signature;
      retry = reportKey();
    }
    final id = await widget.api.report(target, category, text, retry);
    if (!mounted) return;
    pending = '';
    description.clear();
    code.clear();
    notice = 'گزارش ثبت شد. شناسهٔ پیگیری $id';
    entries = await widget.api.reports();
  });

  Widget _message() {
    return Semantics(
      liveRegion: true,
      child: SelectableText(
        error.isNotEmpty ? error : notice,
        style: TextStyle(
          color: error.isNotEmpty ? Colors.orangeAccent : lime,
          height: 1.75,
        ),
      ),
    );
  }

  List<Widget> _preferences() => [
    OutlinedButton.icon(
      icon: const Icon(Icons.privacy_tip_outlined),
      label: const Text('مجوزهای تصویر و حذف حساب'),
      onPressed: busy
          ? null
          : () async {
              final result = await Navigator.of(context).push<String>(
                MaterialPageRoute(builder: (_) => PrivacyPage(api: widget.api)),
              );
              if (mounted && !widget.api.signedIn)
                Navigator.of(context).pop(result);
            },
    ),
    const SizedBox(height: 12),
    TextField(
      key: const ValueKey('member-name'),
      controller: name,
      maxLength: 60,
      decoration: const InputDecoration(labelText: 'نام نمایشی'),
      onChanged: (_) => setState(() => notice = ''),
    ),
    for (final entry in preferenceLabels.entries) ...[
      if (entry.key == 'show_name') const Text('حریم خصوصی', style: bold),
      if (entry.key == 'motivation') ...[
        const SizedBox(height: 14),
        const Text('اعلان‌ها', style: bold),
        const Text(
          'انتخاب‌ها روی حساب ذخیره می‌شوند. ارسال اعلان و دعوت دوئل هنوز فعال نیست.',
          style: subtitle,
        ),
      ],
      SwitchListTile.adaptive(
        key: ValueKey('preference-${entry.key}'),
        contentPadding: EdgeInsets.zero,
        title: Text(entry.value, style: const TextStyle(fontSize: 14)),
        value: options[entry.key]!,
        onChanged: (v) => setState(() {
          options[entry.key] = v;
          notice = '';
        }),
      ),
    ],
    if (notice.isNotEmpty || error.isNotEmpty) _message(),
    const SizedBox(height: 10),
    if (conflict)
      OutlinedButton(
        onPressed: _load,
        child: const Text('کنار گذاشتن تغییرات و دریافت نسخهٔ جدید'),
      )
    else
      FilledButton(onPressed: _save, child: const Text('ذخیرهٔ تنظیمات')),
  ];

  List<Widget> _sessions() => [
    const Text('دستگاه‌های فعال', style: bold),
    for (final session in entries) ...[
      const Divider(),
      Text(session['client'] == 'android' ? 'اندروید' : 'وب', style: bold),
      Text(
        Persian.today(DateTime.parse(session['created_at'] as String)),
        style: subtitle,
      ),
      if (session['current'] == true)
        const Text('همین دستگاه', style: TextStyle(color: lime))
      else
        Align(
          alignment: AlignmentDirectional.centerStart,
          child: TextButton(
            onPressed: () => _revoke(session['id'] as String),
            child: const Text('بستن نشست'),
          ),
        ),
    ],
    if (notice.isNotEmpty || error.isNotEmpty) _message(),
    TextButton(onPressed: () => _switch(1), child: const Text('به‌روزرسانی')),
  ];

  List<Widget> _reports() => [
    TextField(
      key: const ValueKey('report-code'),
      controller: code,
      textDirection: TextDirection.ltr,
      maxLength: 36,
      decoration: const InputDecoration(labelText: 'شناسهٔ ورزشکار دیگر'),
    ),
    DropdownButtonFormField<String>(
      initialValue: category,
      decoration: const InputDecoration(labelText: 'موضوع گزارش'),
      isExpanded: true,
      items: [
        for (final option in reportCategories.entries)
          DropdownMenuItem(value: option.key, child: Text(option.value)),
      ],
      onChanged: (v) {
        if (v != null) setState(() => category = v);
      },
    ),
    const SizedBox(height: 16),
    TextField(
      key: const ValueKey('report-description'),
      controller: description,
      maxLength: 500,
      decoration: const InputDecoration(
        labelText: 'شرح گزارش',
        hintText: 'بدون اطلاعات شخصی',
      ),
    ),
    FilledButton(onPressed: _submit, child: const Text('ثبت گزارش')),
    if (notice.isNotEmpty || error.isNotEmpty) _message(),
    const SizedBox(height: 16),
    const Text('گزارش‌های اخیر من', style: bold),
    if (!busy && error.isEmpty && entries.isEmpty)
      const Text('هنوز گزارشی ثبت نکرده‌ای.', style: subtitle),
    for (final row in entries) ...[
      const Divider(),
      Text(
        '${reportCategories[row['category']]} · ${reportStatuses[row['status']]}',
      ),
      if (row['name'] != null) Text(row['name'] as String, style: subtitle),
      SelectableText(
        row['id'] as String,
        textDirection: TextDirection.ltr,
        style: subtitle,
      ),
    ],
    TextButton(onPressed: () => _switch(2), child: const Text('به‌روزرسانی')),
  ];

  @override
  Widget build(BuildContext context) {
    const labels = ['تنظیمات', 'نشست‌ها', 'گزارش تخلف'];
    return Scaffold(
      appBar: AppBar(title: const Text('حریم خصوصی و حساب')),
      body: CenterColumn([
        if (busy) const LinearProgressIndicator(),
        if (current == null && error.isNotEmpty) ...[
          _message(),
          TextButton(onPressed: _load, child: const Text('تلاش دوباره')),
        ],
        if (current != null) ...[
          SurfaceBox(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                const Text(
                  'شناسهٔ ورزشکار برای پیگیری و گزارش',
                  style: subtitle,
                ),
                SelectableText(current!.code, textDirection: TextDirection.ltr),
                TextButton.icon(
                  icon: const Icon(Icons.copy_rounded, size: 18),
                  label: const Text('کپی شناسه'),
                  onPressed: busy
                      ? null
                      : () => _run(() async {
                          await Clipboard.setData(
                            ClipboardData(text: current!.code),
                          );
                          notice = 'شناسه کپی شد.';
                        }),
                ),
              ],
            ),
          ),
          const SizedBox(height: 12),
          Wrap(
            spacing: 8,
            runSpacing: 4,
            children: [
              for (var i = 0; i < labels.length; i++)
                ChoiceChip(
                  showCheckmark: false,
                  selected: tab == i,
                  label: Text(labels[i]),
                  onSelected: busy ? null : (_) => _switch(i),
                ),
            ],
          ),
          const SizedBox(height: 16),
          AbsorbPointer(
            absorbing: busy,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: tab == 0
                  ? _preferences()
                  : tab == 1
                  ? _sessions()
                  : _reports(),
            ),
          ),
        ],
      ], maxWidth: 620),
    );
  }
}
