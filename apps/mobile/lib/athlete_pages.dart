import 'package:flutter/material.dart';

import 'account_api.dart';
import 'account_page.dart';
import 'persian.dart';
import 'practice.dart';
import 'rokan_ui.dart';
import 'sample_lessons.dart';
import 'strings.dart';

void openGuide(BuildContext context, Guide guide, Saved saved) {
  Navigator.of(context).push(
    MaterialPageRoute<void>(
      builder: (_) => _Detail(guide: guide, saved: saved),
    ),
  );
}

class _Detail extends StatefulWidget {
  const _Detail({required this.guide, required this.saved});
  final Guide guide;
  final Saved saved;
  @override
  State<_Detail> createState() => _DetailState();
}

class _DetailState extends State<_Detail> {
  int index = 0;
  @override
  Widget build(BuildContext context) {
    final s = Strings.of(context);
    final guide = widget.guide;
    final step = guide.steps[index];
    return Scaffold(
      appBar: AppBar(title: Text(s.lessonGuide)),
      body: CenterColumn([
        ArtCard(
          image: guide.sport,
          child: Padding(
            padding: const EdgeInsets.all(18),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Bookmark(guide, widget.saved),
                const SizedBox(height: 110),
                Text(guide.title, style: headline),
                const SizedBox(height: 8),
                Metadata(guide),
              ],
            ),
          ),
        ),
        const SizedBox(height: 16),
        SurfaceBox(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text(
                s.step(index + 1, guide.steps.length),
                style: bold.copyWith(color: lime),
              ),
              const SizedBox(height: 10),
              LinearProgressIndicator(
                value: (index + 1) / guide.steps.length,
                backgroundColor: stroke,
                borderRadius: BorderRadius.circular(4),
                minHeight: 5,
              ),
              const SizedBox(height: 22),
              Semantics(
                liveRegion: true,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(step.first, style: headline),
                    const SizedBox(height: 7),
                    Text(
                      step.last,
                      style: const TextStyle(fontSize: 17, height: 2),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 22),
              Wrap(
                spacing: 10,
                runSpacing: 10,
                children: [
                  FilledButton(
                    onPressed: () => setState(
                      () => index = (index + 1) % guide.steps.length,
                    ),
                    child: Text(
                      index == guide.steps.length - 1
                          ? s.startOver
                          : s.nextStep,
                    ),
                  ),
                  if (index > 0)
                    TextButton(
                      onPressed: () => setState(() => index--),
                      child: Text(s.previousStep),
                    ),
                ],
              ),
              const SizedBox(height: 12),
              Text(s.note, style: subtitle),
            ],
          ),
        ),
      ], maxWidth: 660),
    );
  }
}

class GuideLibrary extends StatefulWidget {
  const GuideLibrary({
    super.key,
    required this.content,
    required this.saved,
    this.initialSport,
  });
  final Practice content;
  final Saved saved;
  final String? initialSport;
  @override
  State<GuideLibrary> createState() => _GuideLibraryState();
}

class _GuideLibraryState extends State<GuideLibrary> {
  late String? sport = widget.initialSport;
  final search = TextEditingController();
  @override
  void dispose() {
    search.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final t = Strings.of(context);
    final guides = widget.content.guides;
    final filtered = guides
        .where(
          (item) =>
              (sport == null || item.sport == sport) &&
              normalizeForSearch(
                '${item.short} ${item.title} ${t.sport(item.sport)}',
              ).contains(normalizeForSearch(search.text)),
        )
        .toList();
    return CenterColumn([
      TextField(
        controller: search,
        onChanged: (_) => setState(() {}),
        maxLength: 100,
        decoration: InputDecoration(
          hintText: t.exerciseSearch,
          counterText: '',
          prefixIcon: const Icon(Icons.search_rounded),
        ),
      ),
      const SizedBox(height: 12),
      Wrap(
        spacing: 8,
        children: [
          for (final key in <String?>[
            null,
            ...guides.map((item) => item.sport),
          ])
            ChoiceChip(
              label: Text(key == null ? t.all : t.sport(key)),
              onSelected: (_) => setState(() => sport = key),
              selected: sport == key,
              selectedColor: lime,
              labelStyle: TextStyle(
                color: sport == key ? canvas : Colors.white,
              ),
              showCheckmark: false,
            ),
        ],
      ),
      const SizedBox(height: 12),
      if (filtered.isEmpty)
        SurfaceBox(
          child: Column(
            children: [
              Text(t.noLessons, style: bold),
              TextButton(
                onPressed: () => setState(() {
                  sport = null;
                  search.clear();
                }),
                child: Text(t.reset),
              ),
            ],
          ),
        ),
      _GuideList(filtered, widget.saved),
    ]);
  }
}

class _GuideList extends StatelessWidget {
  const _GuideList(this.guides, this.saved);
  final List<Guide> guides;
  final Saved saved;
  @override
  Widget build(BuildContext context) {
    final s = Strings.of(context);
    return LayoutBuilder(
      builder: (context, box) {
        final count = box.maxWidth >= 740 ? 2 : 1;
        return Wrap(
          spacing: 16,
          runSpacing: 16,
          children: [
            for (final guide in guides)
              SizedBox(
                width: (box.maxWidth - 16 * (count - 1)) / count,
                child: SurfaceBox(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      MergeSemantics(
                        child: Semantics(
                          button: true,
                          child: ArtCard(
                            image: guide.sport,
                            onTap: () => openGuide(context, guide, saved),
                            child: Container(
                              padding: const EdgeInsets.all(16),
                              constraints: const BoxConstraints(minHeight: 165),
                              alignment: AlignmentDirectional.bottomStart,
                              child: Text(guide.title, style: headline),
                            ),
                          ),
                        ),
                      ),
                      const SizedBox(height: 12),
                      Text(
                        '${s.sport(guide.sport)} · ${Persian.minutes(guide.minutes)}',
                        style: subtitle,
                      ),
                      const SizedBox(height: 6),
                      Wrap(
                        alignment: WrapAlignment.spaceBetween,
                        runSpacing: 8,
                        children: [
                          TextButton.icon(
                            onPressed: () => openGuide(context, guide, saved),
                            label: Text(s.viewWorkout),
                            iconAlignment: IconAlignment.end,
                            icon: const Icon(Icons.arrow_forward_rounded),
                          ),
                          Bookmark(guide, saved),
                        ],
                      ),
                    ],
                  ),
                ),
              ),
          ],
        );
      },
    );
  }
}

class SavedList extends StatelessWidget {
  const SavedList({
    super.key,
    required this.content,
    required this.saved,
    required this.browse,
  });
  final Practice content;
  final Saved saved;
  final VoidCallback browse;
  @override
  Widget build(BuildContext context) {
    final s = Strings.of(context);
    return ValueListenableBuilder(
      valueListenable: saved,
      builder: (context, ids, child) => CenterColumn([
        Text(s.savedHint, style: subtitle),
        const SizedBox(height: 16),
        if (ids.isEmpty)
          SurfaceBox(
            child: Column(
              children: [
                const Icon(
                  Icons.bookmark_border_rounded,
                  color: lime,
                  size: 36,
                ),
                const SizedBox(height: 12),
                Text(s.noSaved, style: bold),
                const SizedBox(height: 16),
                FilledButton(onPressed: browse, child: Text(s.browse)),
              ],
            ),
          )
        else
          _GuideList(
            content.guides.where((guide) => ids.contains(guide.code)).toList(),
            saved,
          ),
      ]),
    );
  }
}

class ProfilePage extends StatefulWidget {
  const ProfilePage({
    super.key,
    required this.account,
    required this.probe,
    required this.content,
    required this.saved,
  });
  final Future<bool> Function() probe;
  final AccountApi account;
  final Practice content;
  final Saved saved;
  @override
  State<ProfilePage> createState() => _ProfilePageState();
}

class _ProfilePageState extends State<ProfilePage> {
  late Future<bool> health = widget.probe();
  late bool editing = widget.account.signedIn;
  @override
  Widget build(BuildContext context) {
    if (editing) return AccountPage(api: widget.account);
    final s = Strings.of(context);
    return Scaffold(
      appBar: AppBar(title: Text(s.profile)),
      body: CenterColumn([
        const GuestAvatar(radius: 44),
        const SizedBox(height: 12),
        Text(s.guest, style: headline, textAlign: TextAlign.center),
        Text(s.sample, style: subtitle, textAlign: TextAlign.center),
        const SizedBox(height: 12),
        FilledButton.icon(
          onPressed: () => setState(() => editing = true),
          icon: const Icon(Icons.person_outline_rounded),
          label: const Text('ورود و ثبت‌نام'),
        ),
        const SizedBox(height: 18),
        SurfaceBox(
          child: FutureBuilder<bool>(
            future: health,
            builder: (context, snapshot) {
              final checking = snapshot.connectionState != ConnectionState.done;
              final online = snapshot.data == true;
              return Column(
                children: [
                  Text(s.service, style: bold),
                  const SizedBox(height: 8),
                  Semantics(
                    liveRegion: true,
                    child: Text(
                      checking
                          ? s.checking
                          : online
                          ? s.connected
                          : s.offline,
                      style: TextStyle(
                        color: checking
                            ? muted
                            : online
                            ? lime
                            : Colors.orangeAccent,
                      ),
                    ),
                  ),
                  TextButton.icon(
                    onPressed: checking
                        ? null
                        : () => setState(() {
                            health = widget.probe();
                          }),
                    icon: const Icon(Icons.refresh_rounded),
                    label: Text(s.retryProbe),
                  ),
                  if (!checking && online)
                    SampleLessons(
                      onOpen: (item) {
                        final matching = widget.content.guides.where(
                          (g) => g.sport == item.sport && g.code == item.code,
                        );
                        if (matching.isNotEmpty) {
                          openGuide(context, matching.first, widget.saved);
                        } else {
                          ScaffoldMessenger.of(
                            context,
                          ).showSnackBar(SnackBar(content: Text(s.noGuide)));
                        }
                      },
                    ),
                ],
              );
            },
          ),
        ),
        const SizedBox(height: 10),
        TextButton(
          onPressed: () =>
              showLicensePage(context: context, applicationName: s.app),
          child: Text(s.licences),
        ),
      ], maxWidth: 630),
    );
  }
}

class ArenaPage extends StatefulWidget {
  const ArenaPage({super.key, required this.content});
  final Practice content;
  @override
  State<ArenaPage> createState() => _ArenaPageState();
}

class _ArenaPageState extends State<ArenaPage> {
  int selected = 0;
  @override
  Widget build(BuildContext context) {
    final t = Strings.of(context);
    final moves = widget.content.moves;
    final current = moves[selected];
    return CenterColumn([
      ArtCard(
        image: 'arena',
        highlight: true,
        child: Container(
          padding: const EdgeInsets.all(16),
          constraints: const BoxConstraints(minHeight: 155),
          alignment: AlignmentDirectional.bottomStart,
          child: Text(t.preview, style: bold.copyWith(color: lilac)),
        ),
      ),
      const SizedBox(height: 14),
      Text(t.chooseMove, style: headline),
      const SizedBox(height: 8),
      Wrap(
        spacing: 8,
        runSpacing: 3,
        children: [
          for (final (i, move) in moves.indexed)
            ChoiceChip(
              label: Text(move.title),
              selected: selected == i,
              selectedColor: lilac,
              showCheckmark: false,
              labelStyle: TextStyle(
                color: selected == i ? canvas : Colors.white,
              ),
              onSelected: (_) => setState(() => selected = i),
            ),
        ],
      ),
      const SizedBox(height: 15),
      Semantics(
        liveRegion: true,
        child: SurfaceBox(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text(current.title, style: headline.copyWith(color: lilac)),
              const SizedBox(height: 6),
              Text(
                '${t.score} · ${current.timed ? t.seconds : t.rep}',
                style: bold,
              ),
              Text('${t.frame} · ${current.view}', style: subtitle),
              const Divider(color: stroke, height: 25),
              Text(t.rule, style: bold),
              Text(
                current.rule,
                style: const TextStyle(fontSize: 16, height: 1.9),
              ),
            ],
          ),
        ),
      ),
      const SizedBox(height: 15),
      Text(t.arenaHint, style: subtitle),
    ], maxWidth: 680);
  }
}
