import 'package:flutter/material.dart';

import 'lessons.dart';
import 'strings.dart';
import 'persian.dart';

class SampleLessons extends StatefulWidget {
  const SampleLessons({super.key, this.load = loadLessons, this.onOpen});
  final ValueChanged<Lesson>? onOpen;
  final Future<LessonPage?> Function({String? cursor}) load;

  @override
  State<SampleLessons> createState() => _SampleLessonsState();
}

class _SampleLessonsState extends State<SampleLessons> {
  LessonPage? _page;
  bool _busy = false;
  bool _failed = false;

  Future<void> _read() async {
    setState(() {
      _busy = true;
      _failed = false;
    });
    final result = await widget.load(cursor: _page?.next);
    if (!mounted) return;
    setState(() {
      _busy = false;
      _failed = result == null;
      if (result != null) _page = result;
    });
  }

  @override
  Widget build(BuildContext context) {
    final page = _page;
    final t = Strings.of(context);
    final label = _busy
        ? t.loading
        : _failed
        ? t.retry
        : page == null
        ? t.viewSamples
        : page.next == null
        ? t.firstPage
        : t.nextPage;
    return Padding(
      padding: const EdgeInsets.only(top: 16),
      child: Column(
        children: [
          if (page != null) ...[
            Text(t.samples),
            if (page.items.isEmpty) Text(t.noLessons),
            for (final lesson in page.items)
              TextButton(
                onPressed: widget.onOpen == null
                    ? null
                    : () => widget.onOpen!(lesson),
                child: Text(
                  '${t.sport(lesson.sport)} · ${Persian.digits(lesson.title)}',
                  textAlign: TextAlign.center,
                ),
              ),
          ],
          if (_failed)
            Semantics(liveRegion: true, child: Text(t.lessonsFailed)),
          TextButton(onPressed: _busy ? null : _read, child: Text(label)),
        ],
      ),
    );
  }
}
