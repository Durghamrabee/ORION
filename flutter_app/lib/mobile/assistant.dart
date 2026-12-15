import 'dart:math';
import 'data.dart';

Entry? proposedEntry(String input, DateTime now) {
  final text = digits(input.trim());
  for (final pair in <(Kind, String)>[
    (Kind.task, r'^(?:ضيفلي|ضيف|أضف|اضف|سجل|حط)\s+مهم[ةه]\s+'),
    (Kind.goal, r'^(?:ضيفلي|ضيف|أضف|اضف|سجل)\s+هدف\s+'),
    (Kind.note, r'^(?:تذكر|احفظ|سجل ملاحظ[ةه]|ملاحظ[ةه])\s+'),
  ]) {
    final match = RegExp(pair.$2).firstMatch(text);
    if (match != null && match.end < text.length)
      return Entry(
        pair.$1,
        clip(text.substring(match.end).trim(), 200),
        body:
            text.substring(match.end).length > 200
                ? text.substring(match.end)
                : '',
      );
  }
  final remind = RegExp(
    r'^ذكرني\s+بعد\s+(\d{1,4})\s*(دقيقة|دقيقه|دقائق|دقايق|ساعة|ساعه|ساعات|يوم|أيام|ايام)\s+(.+)$',
  ).firstMatch(text);
  if (remind != null) {
    final n = int.parse(remind[1]!);
    final factor =
        remind[2]!.startsWith('د')
            ? 1
            : remind[2]!.startsWith('س')
            ? 60
            : 1440;
    if (n > 0 && n * factor <= 525600)
      return Entry(
        Kind.task,
        clip(remind[3]!, 200),
        due: now.add(Duration(minutes: n * factor)),
      );
  }
  return null;
}

String digest(String body) {
  final lines =
      body
          .split(RegExp(r'[\n.!؟؛]+'))
          .map((s) => s.trim())
          .where((s) => s.isNotEmpty)
          .toList();
  final freq = <String, int>{};
  Set<String> words(String s) =>
      fold(s).split(' ').where((w) => w.length > 3).toSet();
  for (final line in lines) {
    for (final w in words(line)) {
      freq[w] = (freq[w] ?? 0) + 1;
    }
  }
  final scores = [
    for (final line in lines)
      words(line).fold<int>(0, (n, w) => n + freq[w]!) /
          sqrt(max(1, line.length)),
  ];
  final indices = List.generate(lines.length, (i) => i)
    ..sort((a, b) => scores[b].compareTo(scores[a]));
  final best = indices.take(4).toList()..sort();
  return best.map((i) => '• ' + clip(lines[i], 220)).join('\n');
}

String evidence(String query, List<Entry> items) {
  final keys =
      fold(query)
          .split(RegExp(r'[\s،؟,.!]+'))
          .where(
            (k) =>
                k.length >= 2 &&
                !{
                  'عن',
                  'في',
                  'ما',
                  'شنو',
                  'وين',
                  'ابحث',
                  'هو',
                  'هي',
                  'من',
                  'على',
                  'عندي',
                  'لي',
                  'كم',
                }.contains(k),
          )
          .take(20)
          .toSet();
  if (keys.isEmpty) return '';
  final hits = <(int, String)>[];
  for (final item in items.where((e) => !e.kind.work)) {
    final title = fold(item.title);
    final raw = item.body;
    var best = 0;
    String sample = '';
    for (int start = 0; start <= raw.length; start += 300) {
      final chunk = raw.substring(start, min(raw.length, start + 380));
      final part = fold(chunk);
      final n = keys.fold<int>(
        0,
        (s, k) => s + (title.contains(k) ? 2 : 0) + (part.contains(k) ? 1 : 0),
      );
      if (n > best) {
        best = n;
        sample = chunk;
      }
    }
    if (best > 0) hits.add((best, '${item.title}\n$sample'));
  }
  hits.sort((a, b) => b.$1.compareTo(a.$1));
  return hits.take(3).map((hit) => hit.$2.trim()).join('\n\n');
}

String assistant(String query, Archive archive) {
  final text = fold(query);
  if (text.contains('مهام') ||
      text.contains('شعندي') ||
      text.contains('اهداف') ||
      text.contains('تذكيرات') ||
      text.contains('ملخص اليوم')) {
    final list =
        archive.items
            .where(
              (e) =>
                  e.kind.work &&
                  !e.done &&
                  (!text.contains('اهداف') || e.kind == Kind.goal) &&
                  (!text.contains('تذكيرات') || e.due != null),
            )
            .toList()
          ..sort(order);
    if (list.isEmpty) return 'ما عندك شي معلّق بهالقائمة.';
    return [
      'المتبقي ${list.length}',
      for (final e in list.take(20))
        '• ${e.title}${e.due == null ? '' : '  ·  ${dateLabel(e.due!)}'}',
    ].join('\n');
  }
  final calc = RegExp(
    r'^(?:احسب\s*)?(-?\d+(?:\.\d+)?)\s*([+*/×÷-])\s*(-?\d+(?:\.\d+)?)$',
  ).firstMatch(text);
  if (calc != null) {
    final a = double.parse(calc[1]!), b = double.parse(calc[3]!);
    final result = switch (calc[2]) {
      '+' => a + b,
      '-' => a - b,
      '*' || '×' => a * b,
      _ => a / b,
    };
    return result.isFinite
        ? result.toString()
        : 'تحقّق من الأرقام والمقسوم عليه.';
  }
  final notes = evidence(text, archive.items);
  if (notes.isNotEmpty) return 'من مكتبتك\n\n$notes';
  if (text.startsWith('ذكرني'))
    return 'اكتب مثلًا «ذكرني بعد ٢٠ دقيقة أراجع المحاضرة» أو اختَر الوقت من شاشة اليوم.';
  return 'أگدر أرتّب يومك وأبحث بمكتبتك وأحسب لك. جرّب\n\nضيفلي مهمة مراجعة الدرس\nذكرني بعد ١٠ دقائق أرتاح\nاحفظ مكان المفتاح بالدرج\nابحث عن المفتاح\nاحسب ١٢ × ٥\n\nللأسئلة المفتوحة استورد نموذجًا محليًا من الإعدادات.';
}
