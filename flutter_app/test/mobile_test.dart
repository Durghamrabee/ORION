import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:orion_desktop/mobile/home.dart';
import 'package:orion_desktop/mobile/data.dart';
import 'package:orion_desktop/mobile/assistant.dart';
import 'package:orion_desktop/mobile/lab.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  test('Iraqi offline commands and relative notifications', () {
    final now = DateTime(2026, 12, 14, 23, 55);
    final entry = proposedEntry('ذكرني بعد ٢٠ دقيقة أراجع الدرس', now)!;
    expect(entry.due, DateTime(2026, 12, 15, 0, 15));
    expect(entry.title, 'أراجع الدرس');
    expect(proposedEntry('ذكرني بعد ٠ دقيقة شي', now), isNull);
    expect(proposedEntry('ضيفلي مهمة تجربة', now)!.title, 'تجربة');
    expect(proposedEntry('احفظ شغلي', now)!.kind, Kind.note);
    expect(assistant('احسب ١٢ × ٥', const Archive()), '60.0');
    expect(assistant('احسب ١ / ٠', const Archive()), contains('المقسوم'));
  });
  test(
    'Library matching, cache, history, unicode clipping and backup validation',
    () {
      final doc = Entry(Kind.file, 'ملخص', body: 'قيمة المُقاومة ٤٧٠ أوم');
      final note = Entry(Kind.task, 'مراجعة');
      var db = const Archive()
          .put(doc)
          .put(note)
          .copy(desktop: {'tasks': 'test'});
      for (int i = 0; i < 155; i++) {
        db = db.exchange('$i', 'response');
      }
      db = Archive.decode(db.encode());
      expect(db.chat.first.$1, '5');
      expect(db.desktop['tasks'], 'test');
      expect(assistant('وين المقاومة؟', db), contains('٤٧٠'));
      expect(assistant('شعندي مهام', db), contains('مراجعة'));
      expect(
        assistant('شعندي مهام', db.put(note.change(done: true))),
        isNot(contains('مراجعة')),
      );
      expect(db.remove(doc.id).items.length, 1);
      expect(
        () => Archive.decode(db.encode().replaceFirst('"v":1', '"v":3')),
        throwsFormatException,
      );
      expect(
        () => Archive.decode(db.copy(items: [doc, doc]).encode()),
        throwsFormatException,
      );
      expect(clip('🟢 abc', 1), '');
      expect(
        () => db.put(Entry(Kind.note, '🟢' * 110)).encode(),
        throwsFormatException,
      );
      expect(
        () => db.exchange('🟢' * 800, 'ok').encode(),
        throwsFormatException,
      );
      expect(
        Archive.decode(
          db.put(Entry(Kind.task, clip('🟢' * 110, 200))).encode(),
        ).items.first.title,
        '🟢' * 100,
      );
      expect(digest('واحد. اثنين. ثلاثة. أربعة. خمسة.').split('\n').length, 4);
    },
  );
  test('engineering samples and validation', () {
    expect(calculate(0, [12, 6]).result, contains('2.00000 A'));
    expect(
      calculate(2, [5, 1000, 100]).plot!['response'].last,
      closeTo(5, 0.01),
    );
    expect(calculate(4, [2, 4, 2, 0.5]).result, contains('1.25000'));
    for (final input in [
      [1.0, 0.0],
      [double.nan, 2.0],
      [double.infinity, 1.0],
    ]) {
      expect(() => calculate(0, input), throwsFormatException);
    }
    expect(() => calculate(5, [4096, 3.3]), throwsFormatException);
  });

  const home = MaterialApp(
    locale: Locale('ar'),
    supportedLocales: [Locale('ar')],
    localizationsDelegates: GlobalMaterialLocalizations.delegates,
    home: MobileHome(),
  );
  final messenger =
      TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger;
  Future<void> tap(WidgetTester tester, String title) async {
    await tester.tap(find.text(title).last);
    await tester.pumpAndSettle();
  }

  testWidgets(
    'Phone works offline, edits, persists and navigates on a small screen',
    (tester) async {
      tester.view.physicalSize = const Size(360, 760);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);
      String? json;
      messenger.setMockMethodCallHandler(channel, (call) async {
        if (call.method == 'read') return json;
        if (call.method == 'status') return {'alerts': false, 'model': 0};
        if (call.method == 'write') {
          json = call.arguments['json'];
          return false;
        }
        throw UnimplementedError(call.method);
      });
      await tester.pumpWidget(home);
      await tester.pumpAndSettle();
      expect(find.text('سطر الاقتران'), findsNothing);
      await tap(tester, 'مهمة');
      await tester.enterText(
        find
            .descendant(
              of: find.byType(Editor),
              matching: find.byType(TextField),
            )
            .first,
        'راجع التقرير',
      );
      await tap(tester, 'حفظ على الهاتف');
      expect(Archive.decode(json!).items.single.title, 'راجع التقرير');
      await tester.pumpWidget(const SizedBox());
      await tester.pumpWidget(home);
      await tester.pumpAndSettle();
      expect(find.text('راجع التقرير'), findsOneWidget);
      await tap(tester, 'المساعد');
      await tester.enterText(find.byType(TextField), 'شعندي مهام؟');
      await tester.tap(find.byTooltip('إرسال'));
      await tester.pumpAndSettle();
      expect(Archive.decode(json!).chat.single.$2, contains('راجع التقرير'));
      await tester.enterText(find.byType(TextField), 'ضيفلي مهمة ثانية');
      await tester.tap(find.byTooltip('إرسال'));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 500));
      expect(find.byType(Editor), findsOneWidget);
      expect(Archive.decode(json!).items.length, 1);
      await tap(tester, 'حفظ على الهاتف');
      expect(Archive.decode(json!).items.length, 2);
      await tap(tester, 'المكتبة');
      await tap(tester, 'المختبر');
      await tap(tester, 'احسب');
      expect(find.textContaining('0.012'), findsOneWidget);
      await tap(tester, 'المزيد');
      expect(find.text('تصدير نسخة مشفّرة'), findsOneWidget);
    },
  );
  testWidgets('Invalid archive stays locked without overwrites', (
    tester,
  ) async {
    final calls = <String>[];
    messenger.setMockMethodCallHandler(channel, (call) async {
      calls.add(call.method);
      return 'malformed';
    });
    await tester.pumpWidget(home);
    await tester.pumpAndSettle();
    expect(find.textContaining('تعذّر فتح الخزنة'), findsOneWidget);
    expect(calls, ['read']);
  });
}
