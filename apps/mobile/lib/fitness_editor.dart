import 'dart:typed_data';

import 'package:flutter/material.dart';

import 'account_api.dart';
import 'persian.dart';
import 'profile_photo.dart';
import 'rokan_ui.dart';

const _metrics = {
  'age': ('سن', 'سال', 1, 120),
  'height_cm': ('قد', 'سانتی‌متر', 50, 250),
  'weight_kg': ('وزن', 'کیلوگرم', 10, 400),
  'experience_months': ('سابقهٔ تمرین', 'ماه', 0, 1440),
};
const _groups = {
  'goal': 'هدف تمرین',
  'level': 'سطح تمرین',
  'days': 'روزهای تمرین',
  'location': 'محل تمرین',
  'equipment': 'تجهیزات در دسترس',
};

Map<String, String> metricErrors(Map<String, String> values) {
  final errors = <String, String>{};
  for (final entry in _metrics.entries) {
    final (label, _, low, high) = entry.value;
    final value = values[entry.key] ?? '';
    final pattern = entry.key == 'weight_kg'
        ? r'^\d{1,3}(\.\d)?$'
        : r'^\d{1,4}$';
    if (!RegExp(pattern).hasMatch(value) ||
        num.parse(value) < low ||
        num.parse(value) > high) {
      errors[entry.key] =
          '$label را بین ${Persian.number(low)} و ${Persian.number(high)} وارد کن.';
    }
  }
  if (!errors.containsKey('age') &&
      !errors.containsKey('experience_months') &&
      int.parse(values['experience_months']!) >
          int.parse(values['age']!) * 12) {
    errors['experience_months'] = 'سابقهٔ تمرین را متناسب با سن بنویس.';
  }
  return errors;
}

class FitnessEditor extends StatefulWidget {
  const FitnessEditor({
    super.key,
    required this.api,
    required this.initial,
    required this.options,
    required this.saved,
    required this.expire,
    required this.refresh,
    required this.busy,
  });
  final AccountApi api;
  final FitnessSnapshot initial;
  final JsonMap options;
  final ValueChanged<FitnessSnapshot> saved;
  final ValueChanged<String> expire;
  final VoidCallback refresh;
  final ValueChanged<bool> busy;
  @override
  State<FitnessEditor> createState() => _FitnessEditorState();
}

class _FitnessEditorState extends State<FitnessEditor> {
  late final fields = {
    for (final key in _metrics.keys)
      key: TextEditingController(
        text: Persian.digits(
          (widget.initial.profile?[key] ?? '').toString().replaceAll('.', '٫'),
        ),
      ),
  };
  late final JsonMap choices = {
    for (final key in _groups.keys)
      key: (key == 'days' || key == 'equipment')
          ? List<String>.from(
              (widget.initial.profile?[key] as List?) ?? const [],
            )
          : widget.initial.profile?[key] ?? '',
  };
  late Uint8List? picture = widget.initial.picture;
  String? photo = 'keep';
  Map<String, String> errors = {};
  bool working = false, conflict = false;

  @override
  void dispose() {
    for (final field in fields.values) {
      field.dispose();
    }
    super.dispose();
  }

  void _busy(bool busy) {
    setState(() => working = busy);
    widget.busy(busy);
  }

  Future<void> _pick() async {
    _busy(true);
    try {
      final result = await pickProfilePhoto();
      if (!mounted || result == null) return;
      errors.remove('photo');
      photo = result.pixels;
      picture = result.preview;
    } catch (_) {
      if (mounted)
        errors['photo'] = 'عکس سالم با حجم حداکثر ۶ مگابایت انتخاب کن.';
    } finally {
      if (mounted) _busy(false);
    }
  }

  Future<void> _save() async {
    if (working || conflict) return;
    FocusScope.of(context).unfocus();
    final numbers = fields.map(
      (key, controller) => MapEntry(key, asciiNumber(controller.text)),
    );
    final invalid = metricErrors(numbers);
    for (final key in ['days', 'goal', 'location', 'level']) {
      final choice = choices[key];
      if (choice is List ? choice.isEmpty : choice == '')
        invalid[key] = 'یک گزینه انتخاب کن.';
    }
    if (invalid.isNotEmpty) {
      final first = invalid.keys.first;
      invalid['form'] =
          'بخش «${_groups[first] ?? _metrics[first]?.$1}» را بررسی کن.';
      setState(() => errors = invalid);
      return;
    }
    errors = {};
    _busy(true);
    try {
      final snapshot = await widget.api.save(widget.initial.revision, {
        ...choices,
        for (final entry in numbers.entries)
          entry.key: entry.key == 'weight_kg'
              ? entry.value
              : int.parse(entry.value),
      }, photo);
      if (mounted) widget.saved(snapshot);
    } on AccountError catch (e) {
      if (!mounted) return;
      if (e.status == 401) {
        widget.expire(e.message);
        return;
      }
      conflict = e.status == 409;
      errors = {...e.fields, 'form': e.message};
    } finally {
      if (mounted) _busy(false);
    }
  }

  Widget _error(String key) => Semantics(
    liveRegion: true,
    child: Text(
      errors[key]!,
      style: const TextStyle(color: Colors.orangeAccent, height: 1.8),
    ),
  );

  Widget _group(String name, String title) {
    final values = (widget.options[name] as JsonMap).cast<String, String>();
    final selected = choices[name];
    return Padding(
      padding: const EdgeInsets.only(top: 18),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(title, style: bold),
          const SizedBox(height: 5),
          Wrap(
            spacing: 8,
            runSpacing: 4,
            children: [
              for (final e in values.entries)
                FilterChip(
                  key: ValueKey('$name-${e.key}'),
                  label: Text(e.value),
                  selected: selected is List
                      ? selected.contains(e.key)
                      : selected == e.key,
                  selectedColor: lime.withValues(alpha: .12),
                  checkmarkColor: lime,
                  onSelected: (active) => setState(() {
                    if (selected is List) {
                      if (active) {
                        selected.add(e.key);
                      } else {
                        selected.remove(e.key);
                      }
                    } else {
                      choices[name] = e.key;
                    }
                    errors.remove(name);
                  }),
                ),
            ],
          ),
          if (name == 'equipment')
            const Text(
              'برای تمرین بدون وسیله هیچ گزینه‌ای را انتخاب نکن.',
              style: subtitle,
            ),
          if (errors.containsKey(name)) _error(name),
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) => AbsorbPointer(
    absorbing: working,
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        SurfaceBox(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Wrap(
                crossAxisAlignment: WrapCrossAlignment.center,
                spacing: 10,
                children: [
                  CircleAvatar(
                    radius: 34,
                    backgroundColor: stroke,
                    backgroundImage: picture == null
                        ? null
                        : MemoryImage(picture!),
                    child: picture == null
                        ? const Icon(
                            Icons.person_outline_rounded,
                            color: lilac,
                            size: 34,
                          )
                        : null,
                  ),
                  TextButton(
                    onPressed: _pick,
                    child: Text(picture == null ? 'انتخاب عکس' : 'تغییر عکس'),
                  ),
                  if (picture != null)
                    TextButton(
                      onPressed: () => setState(() {
                        picture = null;
                        photo = null;
                        errors.remove('photo');
                      }),
                      child: const Text('حذف عکس'),
                    ),
                ],
              ),
              if (errors.containsKey('photo')) _error('photo'),
              const SizedBox(height: 12),
              const Text(
                'اطلاعات با همین حساب در وب و گوشی قابل مشاهده است.',
                style: subtitle,
              ),
              for (final e in _metrics.entries)
                Padding(
                  padding: const EdgeInsets.only(top: 16),
                  child: TextField(
                    key: ValueKey(e.key),
                    controller: fields[e.key],
                    maxLength: 6,
                    textDirection: TextDirection.ltr,
                    keyboardType: TextInputType.numberWithOptions(
                      decimal: e.key == 'weight_kg',
                    ),
                    decoration: InputDecoration(
                      labelText: e.value.$1,
                      suffixText: e.value.$2,
                      border: const OutlineInputBorder(),
                      errorText: errors[e.key],
                      errorMaxLines: 3,
                      counterText: '',
                    ),
                    onChanged: (_) {
                      if (errors.containsKey(e.key))
                        setState(() => errors.remove(e.key));
                    },
                  ),
                ),
            ],
          ),
        ),
        for (final e in _groups.entries) _group(e.key, e.value),
        const SizedBox(height: 16),
        if (errors.containsKey('form')) _error('form'),
        if (conflict)
          FilledButton(
            onPressed: widget.refresh,
            child: const Text('کنار گذاشتن تغییرات و دریافت نسخهٔ جدید'),
          )
        else
          FilledButton(
            onPressed: _save,
            child: Text(working ? 'در حال پردازش…' : 'ذخیرهٔ پروفایل'),
          ),
      ],
    ),
  );
}
