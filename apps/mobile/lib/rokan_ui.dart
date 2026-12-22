import 'package:flutter/material.dart';

import 'persian.dart';
import 'practice.dart';
import 'strings.dart';

const canvas = Color(0xff0e1015);
const panel = Color(0xff191c23);
const lime = Color(0xffd0fa47);
const stroke = Color(0xff2b2f38);
const muted = Color(0xffb4baca);
const lilac = Color(0xffd3baff);

const headline = TextStyle(fontSize: 21, fontWeight: FontWeight.w800);
const subtitle = TextStyle(fontSize: 14, color: muted, height: 1.75);
const bold = TextStyle(fontSize: 16, fontWeight: FontWeight.w700);

ThemeData get appTheme => ThemeData(
  brightness: Brightness.dark,
  fontFamily: 'Vazirmatn',
  colorScheme: const ColorScheme.dark(
    primary: lime,
    onPrimary: canvas,
    surface: canvas,
    onSurface: Colors.white,
    secondary: lilac,
    outline: stroke,
    surfaceContainer: panel,
  ),
  scaffoldBackgroundColor: canvas,
  appBarTheme: const AppBarTheme(
    backgroundColor: canvas,
    centerTitle: false,
    titleTextStyle: TextStyle(
      fontFamily: 'Vazirmatn',
      fontSize: 21,
      fontWeight: FontWeight.w800,
    ),
  ),
  filledButtonTheme: FilledButtonThemeData(
    style: FilledButton.styleFrom(
      minimumSize: const Size(48, 48),
      padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 10),
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(13)),
      textStyle: const TextStyle(
        fontFamily: 'Vazirmatn',
        fontWeight: FontWeight.w800,
        fontSize: 15,
      ),
    ),
  ),
  navigationBarTheme: NavigationBarThemeData(
    indicatorColor: lime.withValues(alpha: .12),
    backgroundColor: const Color(0xff14171f),
    iconTheme: WidgetStateProperty.resolveWith(
      (s) =>
          IconThemeData(color: s.contains(WidgetState.selected) ? lime : muted),
    ),
    labelTextStyle: WidgetStateProperty.resolveWith(
      (s) => TextStyle(
        fontFamily: 'Vazirmatn',
        fontWeight: FontWeight.w600,
        fontSize: 12,
        color: s.contains(WidgetState.selected) ? lime : muted,
      ),
    ),
  ),
  textButtonTheme: TextButtonThemeData(
    style: TextButton.styleFrom(minimumSize: const Size(48, 48)),
  ),
  inputDecorationTheme: InputDecorationTheme(
    filled: true,
    fillColor: panel,
    border: OutlineInputBorder(borderRadius: BorderRadius.circular(14)),
  ),
);

class Saved extends ValueNotifier<Set<String>> {
  Saved() : super(<String>{});
  void toggle(String code) {
    final next = {...value};
    if (!next.add(code)) next.remove(code);
    value = next;
  }
}

class Bookmark extends StatelessWidget {
  const Bookmark(this.guide, this.saved, {super.key});
  final Guide guide;
  final Saved saved;
  @override
  Widget build(BuildContext context) {
    final s = Strings.of(context);
    return ValueListenableBuilder(
      valueListenable: saved,
      builder: (context, items, child) {
        final active = items.contains(guide.code);
        return IconButton(
          tooltip: active ? s.remove : s.save,
          style: IconButton.styleFrom(
            minimumSize: const Size(48, 48),
            backgroundColor: const Color(0xba171920),
            shape: RoundedRectangleBorder(
              borderRadius: BorderRadius.circular(13),
              side: BorderSide(color: active ? lime : Colors.white24),
            ),
          ),
          onPressed: () {
            saved.toggle(guide.code);
            ScaffoldMessenger.of(context)
              ..hideCurrentSnackBar()
              ..showSnackBar(
                SnackBar(
                  duration: const Duration(seconds: 2),
                  content: Text(active ? s.removed : s.savedOk),
                ),
              );
          },
          icon: Icon(
            active ? Icons.bookmark_rounded : Icons.bookmark_border_rounded,
            color: active ? lime : Colors.white,
          ),
        );
      },
    );
  }
}

class ArtCard extends StatelessWidget {
  const ArtCard({
    super.key,
    required this.image,
    required this.child,
    this.onTap,
    this.banner = false,
    this.highlight = false,
  });
  final String image;
  final Widget child;
  final bool banner, highlight;
  final VoidCallback? onTap;
  @override
  Widget build(BuildContext context) {
    final radius = BorderRadius.circular(18);
    return Material(
      color: panel,
      clipBehavior: Clip.antiAlias,
      shape: RoundedRectangleBorder(
        borderRadius: radius,
        side: BorderSide(color: highlight ? const Color(0xff8863bf) : stroke),
      ),
      child: Stack(
        children: [
          Positioned.fill(
            child: Image.asset(
              photo(image),
              fit: BoxFit.cover,
              excludeFromSemantics: true,
              alignment: highlight
                  ? Alignment.center
                  : const Alignment(-.63, -.5),
            ),
          ),
          Positioned.fill(
            child: DecoratedBox(
              decoration: BoxDecoration(
                gradient: LinearGradient(
                  begin: banner
                      ? Alignment.centerRight
                      : Alignment.bottomCenter,
                  end: banner ? Alignment.centerLeft : Alignment.topCenter,
                  colors: banner
                      ? const [
                          Color(0xfa111318),
                          Color(0xbd111318),
                          Color(0x000e1015),
                        ]
                      : [
                          highlight
                              ? const Color(0xff2b104d)
                              : const Color(0xf0090b10),
                          const Color(0x48090b10),
                          Colors.transparent,
                        ],
                  stops: banner ? const [0, .43, .92] : const [0, .38, .88],
                ),
              ),
            ),
          ),
          child,
          if (onTap != null)
            Positioned.fill(
              child: Material(
                color: Colors.transparent,
                child: InkWell(
                  focusColor: lime.withValues(alpha: .3),
                  onTap: onTap,
                ),
              ),
            ),
        ],
      ),
    );
  }
}

class CenterColumn extends StatelessWidget {
  const CenterColumn(this.children, {super.key, this.maxWidth = 960});
  final List<Widget> children;
  final double maxWidth;
  @override
  Widget build(BuildContext context) => SafeArea(
    child: SingleChildScrollView(
      padding: const EdgeInsetsDirectional.fromSTEB(16, 10, 16, 32),
      child: Center(
        child: ConstrainedBox(
          constraints: BoxConstraints(maxWidth: maxWidth),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: children,
          ),
        ),
      ),
    ),
  );
}

class SurfaceBox extends StatelessWidget {
  const SurfaceBox({super.key, required this.child});
  final Widget child;
  @override
  Widget build(BuildContext context) => Container(
    padding: const EdgeInsets.all(16),
    decoration: BoxDecoration(
      color: panel,
      border: Border.all(color: stroke),
      borderRadius: BorderRadius.circular(18),
    ),
    child: child,
  );
}

class Metadata extends StatelessWidget {
  const Metadata(this.guide, {super.key});
  final Guide guide;
  @override
  Widget build(BuildContext context) => Wrap(
    spacing: 11,
    runSpacing: 5,
    children: [
      Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          const Icon(Icons.access_time_rounded, size: 16, color: muted),
          const SizedBox(width: 5),
          Text(Persian.minutes(guide.minutes)),
        ],
      ),
      Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          const Icon(Icons.signal_cellular_alt_rounded, size: 17, color: muted),
          const SizedBox(width: 4),
          Text(Strings.of(context).difficulty),
        ],
      ),
    ],
  );
}

class GuestAvatar extends StatelessWidget {
  const GuestAvatar({super.key, this.radius = 18});
  final double radius;
  @override
  Widget build(BuildContext context) => Container(
    padding: const EdgeInsets.all(2),
    decoration: BoxDecoration(
      shape: BoxShape.circle,
      border: Border.all(color: lime),
    ),
    child: ClipOval(
      child: Image.asset(
        photo('hero'),
        width: radius * 2,
        height: radius * 2,
        fit: BoxFit.cover,
        alignment: const Alignment(-.56, -.4),
        excludeFromSemantics: true,
      ),
    ),
  );
}
