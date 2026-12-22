import 'package:flutter/material.dart';

import 'athlete_pages.dart';
import 'persian.dart';
import 'practice.dart';
import 'rokan_ui.dart';
import 'strings.dart';

class Dashboard extends StatefulWidget {
  const Dashboard({
    super.key,
    required this.content,
    required this.saved,
    required this.open,
  });
  final Practice content;
  final Saved saved;
  final ValueChanged<String?> open;
  @override
  State<Dashboard> createState() => _DashboardState();
}

class _DashboardState extends State<Dashboard> {
  final now = DateTime.now();
  late int day = Persian.weekIndex(now);
  int slide = 0;
  @override
  Widget build(BuildContext context) {
    final t = Strings.of(context);
    final guides = widget.content.guides;
    final current = guides[slide];
    final plan = widget.content.schedule(day);
    final large = MediaQuery.textScalerOf(context).scale(16) > 19;
    final featured = ArtCard(
      image: slide == 0 ? 'hero' : current.sport,
      banner: true,
      child: Container(
        constraints: const BoxConstraints(minHeight: 230),
        padding: const EdgeInsetsDirectional.fromSTEB(18, 18, 8, 0),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Row(
              children: [
                const Icon(Icons.bolt_rounded, color: lime, size: 18),
                const SizedBox(width: 5),
                Expanded(
                  child: Text(
                    t.featured,
                    style: const TextStyle(
                      fontSize: 14,
                      fontWeight: FontWeight.w700,
                      color: lime,
                    ),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 10),
            Semantics(
              liveRegion: true,
              child: Text(
                current.short,
                style: const TextStyle(
                  fontSize: 25,
                  fontWeight: FontWeight.w900,
                  shadows: [Shadow(blurRadius: 12, color: Colors.black)],
                ),
              ),
            ),
            const SizedBox(height: 5),
            Metadata(current),
            const SizedBox(height: 20),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              crossAxisAlignment: WrapCrossAlignment.center,
              children: [
                FilledButton.icon(
                  onPressed: () => openGuide(context, current, widget.saved),
                  label: Text(t.viewWorkout),
                  iconAlignment: IconAlignment.end,
                  icon: const Icon(Icons.arrow_forward_rounded, size: 19),
                ),
                Bookmark(current, widget.saved),
              ],
            ),
            Row(
              mainAxisAlignment: MainAxisAlignment.end,
              children: [
                for (final (index, guide) in guides.indexed)
                  Semantics(
                    selected: index == slide,
                    label: guide.short,
                    button: true,
                    child: InkWell(
                      borderRadius: BorderRadius.circular(10),
                      onTap: () => setState(() => slide = index),
                      child: SizedBox.square(
                        dimension: 48,
                        child: Center(
                          child: Container(
                            width: slide == index ? 26 : 8,
                            height: 7,
                            decoration: BoxDecoration(
                              borderRadius: BorderRadius.circular(9),
                              color: slide == index ? lime : Colors.white60,
                            ),
                          ),
                        ),
                      ),
                    ),
                  ),
              ],
            ),
          ],
        ),
      ),
    );

    final week = SurfaceBox(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            children: [
              Expanded(child: Text(t.week, style: headline)),
              Text(t.demo, style: subtitle),
            ],
          ),
          const SizedBox(height: 14),
          LayoutBuilder(
            builder: (context, box) {
              final days = [
                for (int i = 0; i < 7; i++)
                  _WeekDay(
                    date: now.toUtc().add(
                      Duration(days: i - Persian.weekIndex(now)),
                    ),
                    name: t.weekDays[i],
                    selected: day == i,
                    choose: () => setState(() => day = i),
                  ),
              ];
              if (box.maxWidth < 285 || large) {
                return Wrap(
                  spacing: 5,
                  runSpacing: 6,
                  children: [
                    for (final child in days) SizedBox(width: 58, child: child),
                  ],
                );
              }
              return Row(
                children: [for (final child in days) Expanded(child: child)],
              );
            },
          ),
          const SizedBox(height: 12),
          const Divider(color: stroke, height: 1),
          if (plan.isEmpty)
            Padding(
              padding: const EdgeInsets.all(16),
              child: Text(t.rest, style: subtitle, textAlign: TextAlign.center),
            ),
          for (final guide in plan)
            ListTile(
              contentPadding: EdgeInsets.zero,
              onTap: () => openGuide(context, guide, widget.saved),
              leading: Icon(
                switch (guide.sport) {
                  'boxing' => Icons.sports_mma_rounded,
                  'mma' => Icons.shield_outlined,
                  _ => Icons.fitness_center_rounded,
                },
                color: switch (guide.sport) {
                  'boxing' => const Color(0xffff9185),
                  'mma' => const Color(0xff9bbdff),
                  _ => const Color(0xffffbf65),
                },
              ),
              title: Text(guide.short, style: bold),
              subtitle: Text(
                '${t.sport(guide.sport)} · ${Persian.minutes(guide.minutes)}',
                style: subtitle,
              ),
              trailing: const Icon(
                Icons.arrow_forward_ios_rounded,
                size: 16,
                color: muted,
              ),
            ),
        ],
      ),
    );
    final sports = [...guides.map((guide) => guide.sport), 'arena'];
    final choices = Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Wrap(
          alignment: WrapAlignment.spaceBetween,
          crossAxisAlignment: WrapCrossAlignment.center,
          children: [
            Text(t.selectSport, style: headline),
            TextButton(
              onPressed: () => widget.open(null),
              child: Text(t.seeAll),
            ),
          ],
        ),
        const SizedBox(height: 6),
        LayoutBuilder(
          builder: (context, box) {
            final count = large
                ? (box.maxWidth < 410 ? 1 : 2)
                : box.maxWidth >= 735
                ? 4
                : 2;
            final w = (box.maxWidth - 12 * (count - 1)) / count;
            return Wrap(
              spacing: 12,
              runSpacing: 12,
              children: [
                for (final sport in sports)
                  SizedBox(
                    width: w,
                    child: MergeSemantics(
                      child: Semantics(
                        button: true,
                        child: ArtCard(
                          image: sport,
                          highlight: sport == 'arena',
                          onTap: () => widget.open(sport),
                          child: Container(
                            padding: const EdgeInsets.all(13),
                            alignment: AlignmentDirectional.bottomStart,
                            constraints: BoxConstraints(
                              minHeight: (w * .75).clamp(120.0, 200.0),
                            ),
                            child: Row(
                              children: [
                                Expanded(
                                  child: Text(
                                    t.sport(sport),
                                    style: const TextStyle(
                                      fontSize: 18,
                                      fontWeight: FontWeight.w800,
                                    ),
                                  ),
                                ),
                                const Icon(
                                  Icons.arrow_forward_rounded,
                                  size: 20,
                                ),
                              ],
                            ),
                          ),
                        ),
                      ),
                    ),
                  ),
              ],
            );
          },
        ),
      ],
    );
    return CenterColumn([
      Wrap(
        alignment: WrapAlignment.spaceBetween,
        spacing: 8,
        runSpacing: 3,
        crossAxisAlignment: WrapCrossAlignment.center,
        children: [
          Text(
            t.hello,
            style: const TextStyle(fontSize: 23, fontWeight: FontWeight.w900),
          ),
          Text(Persian.today(now), style: subtitle),
        ],
      ),
      const SizedBox(height: 17),
      LayoutBuilder(
        builder: (context, box) {
          if (box.maxWidth >= 810 && !large) {
            return Column(
              children: [
                Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Expanded(flex: 3, child: featured),
                    const SizedBox(width: 16),
                    Expanded(flex: 2, child: week),
                  ],
                ),
                const SizedBox(height: 18),
                choices,
              ],
            );
          }
          return Column(
            children: [
              featured,
              const SizedBox(height: 16),
              choices,
              const SizedBox(height: 20),
              week,
            ],
          );
        },
      ),
    ]);
  }
}

class _WeekDay extends StatelessWidget {
  const _WeekDay({
    required this.date,
    required this.selected,
    required this.choose,
    required this.name,
  });
  final DateTime date;
  final String name;
  final bool selected;
  final VoidCallback choose;
  @override
  Widget build(BuildContext context) => Semantics(
    selected: selected,
    button: true,
    label: Persian.today(date),
    child: Material(
      color: selected ? lime : Colors.transparent,
      borderRadius: BorderRadius.circular(11),
      child: InkWell(
        onTap: choose,
        borderRadius: BorderRadius.circular(11),
        child: ExcludeSemantics(
          child: Padding(
            padding: const EdgeInsets.symmetric(vertical: 7),
            child: Column(
              children: [
                Text(
                  name,
                  style: TextStyle(
                    fontSize: 13,
                    color: selected ? canvas : muted,
                  ),
                ),
                Text(
                  Persian.today(date, dayOnly: true),
                  style: bold.copyWith(color: selected ? canvas : Colors.white),
                ),
              ],
            ),
          ),
        ),
      ),
    ),
  );
}
