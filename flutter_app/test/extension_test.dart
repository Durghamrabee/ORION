import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:orion_desktop/companion.dart';
import 'package:orion_desktop/main.dart';
import 'package:orion_desktop/response_plot.dart';
import 'widget_test.dart' show FakeCore;

void main() {
  test('pairing accepts only a full LAN session', () {
    final line = '192.168.1.8:47473 ' + ('a' * 64) + ' ' + ('b' * 43);
    expect(Pairing.parse(line).port, 47473);
    for (final bad in [
      line.replaceAll('192.168.1.8', '0.0.0.0'),
      line.replaceAll('192.168.1.8', 'example.org'),
      line.substring(0, line.length - 1),
      line + ' extra',
    ]) {
      expect(() => Pairing.parse(bad), throwsFormatException);
    }
  });
  testWidgets('RTL switches the command center and the library without sending requests', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(1400, 900);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    final fake = FakeCore();
    await tester.pumpWidget(OrionApp(client: fake));
    await tester.tap(find.text('العربية'));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 600));
    expect(Directionality.of(tester.element(find.text('إرسال'))), TextDirection.rtl);
    await tester.tap(find.text('المكتبة والوكلاء'));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 600));
    expect(find.text('البحث في المصادر'), findsOneWidget);
    await tester.tap(find.text('فريق الوكلاء'));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 600));
    await tester.tap(find.text('اسأل الفريق'));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 400));
    expect(find.text('تأكيد الإجراء المحلي'), findsOneWidget);
    expect(fake.calls, isEmpty);
    expect(tester.takeException(), isNull);
  });
  testWidgets('interactive plot exposes values and handles constant data', (tester) async {
    await tester.pumpWidget(
      const MaterialApp(
        home: Scaffold(
          body: ResponsePlot(
            data: {
              'response': [5, 5, 5],
              'time_s': [0, 1, 2],
            },
          ),
        ),
      ),
    );
    expect(find.byType(Slider), findsOneWidget);
    final slider = tester.widget<Slider>(find.byType(Slider));
    slider.onChanged!(2);
    await tester.pump();
    expect(find.textContaining('2.0000 s'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });
}
