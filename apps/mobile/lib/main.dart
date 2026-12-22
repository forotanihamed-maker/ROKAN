import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_localizations/flutter_localizations.dart';

import 'account_api.dart';
import 'athlete_pages.dart';
import 'dashboard.dart';
import 'health.dart';
import 'practice.dart';
import 'rokan_ui.dart';
import 'strings.dart';

void main() {
  LicenseRegistry.addLicense(() async* {
    yield LicenseEntryWithLineBreaks([
      'Vazirmatn',
    ], await rootBundle.loadString('assets/OFL.txt'));
  });
  runApp(const RokanApp());
}

class RokanApp extends StatelessWidget {
  const RokanApp({
    super.key,
    this.probe = checkHealth,
    this.load = Practice.load,
  });
  final Future<bool> Function() probe;
  final Future<Practice> Function() load;

  @override
  Widget build(BuildContext context) => MaterialApp(
    debugShowCheckedModeBanner: false,
    onGenerateTitle: (context) => Strings.of(context).app,
    locale: const Locale('fa'),
    supportedLocales: const [Locale('fa')],
    localizationsDelegates: const [
      Strings.delegate,
      ...GlobalMaterialLocalizations.delegates,
    ],
    theme: appTheme,
    home: _Entry(probe: probe, load: load),
  );
}

class _Entry extends StatefulWidget {
  const _Entry({required this.probe, required this.load});
  final Future<bool> Function() probe;
  final Future<Practice> Function() load;
  @override
  State<_Entry> createState() => _EntryState();
}

class _EntryState extends State<_Entry> {
  late Future<Practice> ready = widget.load();
  final saved = Saved();
  final account = AccountApi();

  @override
  void dispose() {
    saved.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final t = Strings.of(context);
    return FutureBuilder<Practice>(
      future: ready,
      builder: (context, snapshot) {
        if (snapshot.hasData) {
          return _Shell(
            content: snapshot.requireData,
            probe: widget.probe,
            saved: saved,
            account: account,
          );
        }
        return Scaffold(
          body: Center(
            child: Semantics(
              liveRegion: true,
              child: snapshot.hasError
                  ? Column(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Text(t.unavailable),
                        FilledButton(
                          onPressed: () => setState(() {
                            ready = widget.load();
                          }),
                          child: Text(t.retry),
                        ),
                      ],
                    )
                  : Text(t.loading),
            ),
          ),
        );
      },
    );
  }
}

class _Shell extends StatelessWidget {
  const _Shell({
    required this.content,
    required this.probe,
    required this.saved,
    required this.account,
    this.index = 0,
    this.sport,
  });
  final Practice content;
  final Future<bool> Function() probe;
  final Saved saved;
  final AccountApi account;
  final int index;
  final String? sport;

  @override
  Widget build(BuildContext context) {
    final s = Strings.of(context);
    final titles = [s.home, s.training, s.arena, s.bookmarks];
    final nav = Navigator.of(context);
    void navigate(int next, [String? selection]) {
      if (index == next) return;
      if (next == 0) {
        nav.popUntil((route) => route.isFirst);
        return;
      }
      final route = MaterialPageRoute<void>(
        builder: (_) => _Shell(
          content: content,
          probe: probe,
          saved: saved,
          account: account,
          index: next,
          sport: selection,
        ),
      );
      if (index == 0) {
        nav.push(route);
      } else {
        nav.pushReplacement(route);
      }
    }

    void profile() => nav.push(
      MaterialPageRoute<void>(
        builder: (_) => ProfilePage(
          probe: probe,
          content: content,
          saved: saved,
          account: account,
        ),
      ),
    );
    return Scaffold(
      appBar: AppBar(
        titleSpacing: index == 0 ? 18 : 0,
        title: index == 0
            ? const FittedBox(fit: BoxFit.scaleDown, child: _Brand())
            : Text(titles[index]),
        actions: [
          IconButton(
            tooltip: s.inbox,
            onPressed: () => nav.push(
              MaterialPageRoute<void>(
                builder: (_) => Scaffold(
                  appBar: AppBar(title: Text(s.inbox)),
                  body: CenterColumn([
                    const SizedBox(height: 80),
                    const Icon(
                      Icons.notifications_none_rounded,
                      color: lime,
                      size: 48,
                    ),
                    const SizedBox(height: 18),
                    Text(
                      s.noMessages,
                      style: headline,
                      textAlign: TextAlign.center,
                    ),
                  ]),
                ),
              ),
            ),
            icon: const Icon(Icons.notifications_outlined),
          ),
          IconButton(
            tooltip: s.profile,
            onPressed: profile,
            icon: const GuestAvatar(),
          ),
          const SizedBox(width: 8),
        ],
      ),
      body: switch (index) {
        1 => GuideLibrary(content: content, saved: saved, initialSport: sport),
        2 => ArenaPage(content: content),
        3 => SavedList(
          content: content,
          saved: saved,
          browse: () => navigate(1),
        ),
        _ => Dashboard(
          content: content,
          saved: saved,
          open: (sport) => navigate(sport == 'arena' ? 2 : 1, sport),
        ),
      },
      bottomNavigationBar: NavigationBar(
        height: 74,
        selectedIndex: index,
        onDestinationSelected: (i) => navigate(i),
        destinations: [
          NavigationDestination(
            icon: const Icon(Icons.home_outlined),
            label: s.home,
          ),
          NavigationDestination(
            icon: const Icon(Icons.menu_book_rounded),
            label: s.training,
          ),
          NavigationDestination(
            icon: const Icon(Icons.sports_mma_outlined),
            label: s.arena,
          ),
          NavigationDestination(
            icon: const Icon(Icons.bookmark_outline_rounded),
            label: s.bookmarks,
          ),
        ],
      ),
    );
  }
}

class _Brand extends StatelessWidget {
  const _Brand();
  @override
  Widget build(BuildContext context) => Directionality(
    textDirection: TextDirection.ltr,
    child: Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        CustomPaint(size: const Size(29, 27), painter: _Logo()),
        const SizedBox(width: 7),
        const Text(
          'ROKAN',
          style: TextStyle(
            fontWeight: FontWeight.w900,
            fontSize: 23,
            fontStyle: FontStyle.italic,
            letterSpacing: -.9,
          ),
        ),
      ],
    ),
  );
}

class _Logo extends CustomPainter {
  @override
  void paint(Canvas canvas, Size size) {
    canvas.scale(size.width / 35, size.height / 32);
    final mark = Path()
      ..moveTo(10, 1)
      ..lineTo(26, 1)
      ..cubicTo(37, 1, 36, 15, 26, 19)
      ..lineTo(32, 31)
      ..lineTo(21, 31)
      ..lineTo(15, 16)
      ..lineTo(23, 13)
      ..lineTo(24, 9)
      ..lineTo(7, 9)
      ..close()
      ..moveTo(6, 13)
      ..lineTo(15, 13)
      ..lineTo(9, 31)
      ..lineTo(0, 31)
      ..close();
    canvas.drawPath(mark, Paint()..color = lime);
  }

  @override
  bool shouldRepaint(_Logo oldDelegate) => false;
}
