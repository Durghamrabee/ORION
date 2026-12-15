import 'dart:async';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import '../companion.dart';
import 'data.dart';
import 'assistant.dart';
import 'lab.dart';

part 'organizer.dart';
part 'chat.dart';
part 'settings.dart';

const ice = Color(0xff72eed2),
    ink = Color(0xff081320),
    slate = Color(0xff132338),
    mist = Color(0xffabbfd4),
    gold = Color(0xffffd28b),
    lilac = Color(0xffbeb4ff);
const channel = MethodChannel('orion/mobile');
const section = TextStyle(fontWeight: FontWeight.bold, fontSize: 20);
const hint = TextStyle(color: mist, fontSize: 14, height: 1.55);

class MobileHome extends StatefulWidget {
  const MobileHome({super.key});
  @override
  State<MobileHome> createState() => _Home();
}

class _Home extends State<MobileHome> with WidgetsBindingObserver {
  var data = const Archive();
  bool loading = true,
      failed = false,
      alerts = false,
      llm = false,
      source = false;
  int tab = 0, model = 0;
  String work = '', search = '', filter = 'الكل';
  final input = TextEditingController();
  final pairing = TextEditingController();
  Pairing? link;
  Timer? expiry;
  Timer? clock;
  void update(VoidCallback change) {
    if (mounted) setState(change);
  }

  bool get busy => work.isNotEmpty;
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    clock = Timer.periodic(const Duration(minutes: 1), (_) {
      if (mounted) setState(() {});
    });
    load();
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    input.dispose();
    pairing.dispose();
    expiry?.cancel();
    clock?.cancel();
    super.dispose();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed && !loading && !failed && !busy)
      status(reset: !alerts);
  }

  Future<void> load() async {
    setState(() {
      loading = true;
      failed = false;
    });
    try {
      final raw = await channel.invokeMethod<String>('read');
      data = raw == null ? const Archive() : Archive.decode(raw);
      await status(reset: true);
    } catch (_) {
      failed = true;
    }
    if (mounted) setState(() => loading = false);
  }

  Future<void> status({bool reset = false}) async {
    try {
      final info = await channel.invokeMapMethod<String, dynamic>('status', {
        'reset': reset,
      });
      if (mounted && info != null)
        setState(() {
          alerts = info['alerts'] == true;
          model = info['model'] as int;
        });
    } catch (_) {
      if (mounted) setState(() => alerts = false);
    }
  }

  void notice(String message) {
    if (!mounted) return;
    ScaffoldMessenger.of(context)
      ..hideCurrentSnackBar()
      ..showSnackBar(SnackBar(content: Text(message)));
  }

  Future<void> run(
    String title,
    Future<void> Function() action,
    String error,
  ) async {
    if (busy || !mounted) return;
    setState(() => work = title);
    try {
      await action();
    } catch (_) {
      notice(error);
    } finally {
      if (mounted) setState(() => work = '');
    }
  }

  Future<bool> commit(Archive next) async {
    if (failed || loading || !mounted) return false;
    try {
      final enabled = await channel.invokeMethod<bool>('write', {
        'json': next.encode(),
      });
      if (!mounted) return false;
      setState(() {
        data = next;
        alerts = enabled == true;
      });
      return true;
    } catch (_) {
      notice('تعذّر الحفظ. تحقق من المساحة وحدود المكتبة ثم أعد المحاولة.');
      return false;
    }
  }

  Future<void> save(Archive next) => run('حفظ على الهاتف', () async {
    await commit(next);
  }, 'تعذّر الحفظ');

  Future<bool> confirm(
    String title,
    String message, {
    String yes = 'تأكيد',
  }) async {
    if (!mounted) return false;
    return (await showDialog<bool>(
          context: context,
          builder:
              (ctx) => AlertDialog(
                title: Text(title),
                content: SingleChildScrollView(child: Text(message)),
                actions: [
                  TextButton(
                    onPressed: () => Navigator.pop(ctx),
                    child: const Text('إلغاء'),
                  ),
                  FilledButton(
                    onPressed: () => Navigator.pop(ctx, true),
                    child: Text(yes),
                  ),
                ],
              ),
        )) ==
        true;
  }

  void navigate(int value) {
    FocusManager.instance.primaryFocus?.unfocus();
    setState(() {
      tab = value;
      filter = 'الكل';
      search = '';
    });
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Theme(
      data: theme.copyWith(
        scaffoldBackgroundColor: ink,
        colorScheme: theme.colorScheme.copyWith(
          primary: ice,
          secondary: gold,
          surface: slate,
          onPrimary: ink,
          secondaryContainer: ice.withAlpha(38),
          onSecondaryContainer: ice,
        ),
        appBarTheme: const AppBarTheme(
          backgroundColor: ink,
          scrolledUnderElevation: 0,
        ),
        navigationBarTheme: const NavigationBarThemeData(
          backgroundColor: Color(0xff0e1c2d),
          height: 68,
        ),
        inputDecorationTheme: InputDecorationTheme(
          filled: true,
          fillColor: slate,
          border: OutlineInputBorder(
            borderRadius: BorderRadius.circular(18),
            borderSide: BorderSide.none,
          ),
        ),
      ),
      child: Builder(
        builder:
            (ctx) => Scaffold(
              appBar: AppBar(
                titleSpacing: 18,
                title: const FittedBox(
                  fit: BoxFit.scaleDown,
                  child: Row(
                    children: [
                      Icon(Icons.auto_awesome_rounded, color: ice),
                      SizedBox(width: 10),
                      Text(
                        'ORION',
                        style: TextStyle(
                          fontSize: 19,
                          letterSpacing: 3,
                          fontWeight: FontWeight.w800,
                        ),
                      ),
                    ],
                  ),
                ),
                actions: [
                  if (!failed && !loading)
                    Padding(
                      padding: const EdgeInsetsDirectional.only(end: 18),
                      child: Row(
                        children: [
                          Icon(
                            link == null
                                ? Icons.phone_android_rounded
                                : Icons.link,
                            color: ice,
                            size: 16,
                          ),
                          const SizedBox(width: 5),
                          Text(
                            link == null ? 'على الهاتف' : 'مقترن',
                            style: hint,
                          ),
                        ],
                      ),
                    ),
                ],
              ),
              body: SafeArea(
                child: Center(
                  child: ConstrainedBox(
                    constraints: const BoxConstraints(maxWidth: 700),
                    child:
                        loading
                            ? const Center(child: CircularProgressIndicator())
                            : failed
                            ? Center(
                              child: Padding(
                                padding: const EdgeInsets.all(28),
                                child: Column(
                                  mainAxisSize: MainAxisSize.min,
                                  children: [
                                    const Text(
                                      'تعذّر فتح الخزنة. بقي الملف محفوظًا دون تعديل.',
                                      style: section,
                                    ),
                                    FilledButton(
                                      onPressed: load,
                                      child: const Text('إعادة المحاولة'),
                                    ),
                                  ],
                                ),
                              ),
                            )
                            : Column(
                              children: [
                                if (busy) ...[
                                  const LinearProgressIndicator(),
                                  Padding(
                                    padding: const EdgeInsets.all(6),
                                    child: Text(work, style: hint),
                                  ),
                                ],
                                Expanded(
                                  child: AbsorbPointer(
                                    absorbing: busy,
                                    child: KeyedSubtree(
                                      key: ValueKey(tab),
                                      child: switch (tab) {
                                        0 => organizer(false),
                                        1 => chat(),
                                        2 => organizer(true),
                                        3 => EngineeringLab(
                                          onSave:
                                              (value) => edit(
                                                Entry(
                                                  Kind.note,
                                                  'حساب هندسي',
                                                  body: value,
                                                ),
                                              ),
                                        ),
                                        _ => settings(),
                                      },
                                    ),
                                  ),
                                ),
                              ],
                            ),
                  ),
                ),
              ),
              bottomNavigationBar:
                  loading || failed
                      ? null
                      : NavigationBar(
                        selectedIndex: tab,
                        onDestinationSelected: busy ? null : navigate,
                        destinations: const [
                          NavigationDestination(
                            icon: Icon(Icons.today_outlined),
                            label: 'يومي',
                          ),
                          NavigationDestination(
                            icon: Icon(Icons.forum_outlined),
                            label: 'المساعد',
                          ),
                          NavigationDestination(
                            icon: Icon(Icons.auto_stories_outlined),
                            label: 'المكتبة',
                          ),
                          NavigationDestination(
                            icon: Icon(Icons.insights_rounded),
                            label: 'المختبر',
                          ),
                          NavigationDestination(
                            icon: Icon(Icons.tune_rounded),
                            label: 'المزيد',
                          ),
                        ],
                      ),
            ),
      ),
    );
  }
}

Widget panel(Widget child, {Color color = slate}) => Container(
  width: double.infinity,
  padding: const EdgeInsets.all(16),
  decoration: BoxDecoration(
    color: color,
    borderRadius: BorderRadius.circular(22),
  ),
  child: child,
);

Widget line(
  String text,
  IconData icon,
  VoidCallback tap, {
  String? note,
  Color color = ice,
}) => ListTile(
  contentPadding: const EdgeInsets.symmetric(horizontal: 6),
  leading: Icon(icon, color: color),
  title: Text(text),
  subtitle: note == null ? null : Text(note, style: hint),
  onTap: tap,
  trailing: const Icon(Icons.chevron_left, size: 19, color: mist),
);
