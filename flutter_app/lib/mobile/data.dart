import 'dart:convert';
import 'dart:math';

enum Kind { task, goal, note, file }

extension Names on Kind {
  String get label => ['مهمة', 'هدف', 'ملاحظة', 'مستند'][index];
  bool get work => this == Kind.task || this == Kind.goal;
}

String newId() {
  final random = Random.secure();
  return List.generate(
    16,
    (_) => random.nextInt(256).toRadixString(16).padLeft(2, '0'),
  ).join();
}

String clip(String text, int n) {
  if (text.length <= n) return text;
  return text.substring(0, text.codeUnitAt(n - 1) >> 10 == 54 ? n - 1 : n);
}

String digits(String text) => text
    .replaceAllMapped(
      RegExp('[٠-٩۰-۹]'),
      (m) => (m[0]!.codeUnitAt(0) & 15).toString(),
    )
    .replaceAll('٫', '.');

String fold(String text) =>
    digits(text.toLowerCase())
        .replaceAll(RegExp('[أإآ]'), 'ا')
        .replaceAll('ى', 'ي')
        .replaceAll('ة', 'ه')
        .replaceAll(RegExp('[ًٌٍَُِّْـ]'), '')
        .replaceAll(RegExp(r'\s+'), ' ')
        .trim();

String dateLabel(DateTime when) {
  String pad(int n) => n.toString().padLeft(2, '0');
  return '${when.year}/${pad(when.month)}/${pad(when.day)}   ${pad(when.hour)}:${pad(when.minute)}';
}

class Entry {
  Entry(
    this.kind,
    this.title, {
    this.body = '',
    String? id,
    this.done = false,
    this.star = false,
    this.due,
    this.sent = false,
  }) : id = id ?? newId();
  final Kind kind;
  final String id, title, body;
  final DateTime? due;
  final bool done, star, sent;
  bool matches(String text) => fold('$title\n$body').contains(fold(text));
  Entry change({bool? done, bool? star, bool? sent}) => Entry(
    kind,
    title,
    body: body,
    id: id,
    due: due,
    done: done ?? this.done,
    star: star ?? this.star,
    sent: sent ?? this.sent,
  );
  Map<String, dynamic> toJson() => {
    'id': id,
    'kind': kind.name,
    'title': title,
    'body': body,
    'done': done,
    'star': star,
    'due': due?.millisecondsSinceEpoch,
    'sent': sent,
  };
  factory Entry.fromJson(Map m) {
    final item = Entry(
      Kind.values.byName(m['kind']),
      m['title'],
      id: m['id'] as String,
      body: m['body'],
      done: m['done'],
      star: m['star'],
      sent: m['sent'],
      due:
          m['due'] == null
              ? null
              : DateTime.fromMillisecondsSinceEpoch(m['due']),
    );
    item.validate();
    return item;
  }
  void validate() {
    final item = this;
    if (!RegExp(r'^[a-f0-9]{32}$').hasMatch(item.id) ||
        item.title.trim().isEmpty ||
        item.title.length > 200 ||
        item.body.length > 60000 ||
        (!item.kind.work && item.due != null)) {
      throw const FormatException();
    }
  }
}

int order(Entry a, Entry b) {
  if (a.done != b.done) return a.done ? 1 : -1;
  if (a.star != b.star) return a.star ? -1 : 1;
  if (a.due == null) return b.due == null ? 0 : 1;
  return b.due == null ? -1 : a.due!.compareTo(b.due!);
}

class Archive {
  const Archive({
    this.items = const [],
    this.chat = const [],
    this.desktop = const {},
    this.locale = 'ar-IQ',
  });
  final List<Entry> items;
  final List<(String, String)> chat;
  final Map<String, String> desktop;
  final String locale;
  Archive copy({
    List<Entry>? items,
    List<(String, String)>? chat,
    Map<String, String>? desktop,
    String? locale,
  }) => Archive(
    items: items ?? this.items,
    chat: chat ?? this.chat,
    desktop: desktop ?? this.desktop,
    locale: locale ?? this.locale,
  );
  Archive put(Entry entry) =>
      copy(items: [entry, ...items.where((x) => x.id != entry.id)]);
  Archive remove(String id) =>
      copy(items: items.where((e) => e.id != id).toList());
  Archive exchange(String question, String answer) => copy(
    chat: [
      ...chat.skip(max(0, chat.length - 149)),
      (question, clip(answer, 5000)),
    ],
  );
  String encode() {
    for (final entry in items) {
      entry.validate();
    }
    if (items.map((e) => e.id).toSet().length != items.length ||
        chat.length > 150 ||
        chat.any((r) => r.$1.length > 1500 || r.$2.length > 5000) ||
        !['ar-IQ', 'ar-SA', 'ar-EG', 'ar'].contains(locale))
      throw const FormatException();
    if (items.length > 1000 ||
        items.where((x) => x.due != null && !x.done).length > 120)
      throw const FormatException();
    final value = jsonEncode({
      'v': 1,
      'items': items,
      'chat': [
        for (final row in chat) [row.$1, row.$2],
      ],
      'desktop': desktop,
      'locale': locale,
    });
    if (utf8.encode(value).length > 8 * 1024 * 1024)
      throw const FormatException();
    return value;
  }

  factory Archive.decode(String json) {
    final data = jsonDecode(json) as Map;
    if (data['v'] != 1) throw const FormatException();
    final items = [
      for (final row in data['items'] as List) Entry.fromJson(row),
    ];
    final chat = [
      for (final row in data['chat'] as List)
        (row[0] as String, row[1] as String),
    ];
    final state = Archive(
      items: items,
      chat: chat,
      desktop: Map<String, String>.from(data['desktop']),
      locale: data['locale'],
    );
    state.encode();
    return state;
  }
}
