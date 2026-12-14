import 'package:flutter/material.dart';
import 'core_client.dart';

class KnowledgeDesk extends StatefulWidget {
  const KnowledgeDesk({super.key, required this.client, required this.transcript});
  final CoreClient client;
  final List<List<String>> transcript;
  @override
  State<KnowledgeDesk> createState() => _KnowledgeDeskState();
}

class _KnowledgeDeskState extends State<KnowledgeDesk> {
  final input = TextEditingController();
  final file = TextEditingController();
  int tab = 0;
  String output = '', stage = '', role = 'auto', evidence = '';
  bool semantic = false, sources = false, review = true;
  bool get busy => stage.isNotEmpty;
  String tr(String en, String ar) => Directionality.of(context) == TextDirection.rtl ? ar : en;
  @override
  void dispose() {
    input.dispose();
    file.dispose();
    super.dispose();
  }

  Future<bool> confirm(String message) async =>
      await showDialog<bool>(
        context: context,
        builder:
            (ctx) => AlertDialog(
              title: Text(tr('Review local action', 'تأكيد الإجراء المحلي')),
              content: SingleChildScrollView(child: SelectableText(message)),
              actions: [
                TextButton(
                  onPressed: () => Navigator.pop(ctx, false),
                  child: Text(tr('Cancel', 'إلغاء')),
                ),
                FilledButton(
                  onPressed: () => Navigator.pop(ctx, true),
                  child: Text(tr('Confirm', 'تأكيد')),
                ),
              ],
            ),
      ) ??
      false;

  Future<void> request(String method, Map<String, dynamic> fields, {String? consent}) async {
    if (busy) return;
    if (consent != null && (!await confirm(consent) || !mounted)) return;
    final team = method == 'team-answer';
    setState(() {
      output = '';
      evidence = '';
      stage = team ? tr('Supervisor → specialist', 'المشرف ← المختص') : tr('Memory', 'الذاكرة');
    });
    try {
      if (team) {
        final route = await widget.client.call('team-route', {
          'text': fields['text'],
          'role': fields['role'],
        });
        if (!mounted) return;
        if (route['ok'] != true) {
          setState(() => output = route['text'].toString());
          return;
        }
        setState(
          () =>
              stage =
                  tr('Active · ', 'قيد العمل · ') +
                  route['text'].toString() +
                  ' / ' +
                  route['model'].toString(),
        );
      }
      final result = await widget.client.call(method, fields);
      if (!mounted) return;
      final answer = (result['text'] ?? result['code']).toString();
      if (!team || result['ok'] != true) {
        final names = result['names'];
        if (names is List && names.isNotEmpty) {
          final picked = await showDialog<String>(
            context: context,
            builder:
                (ctx) => SimpleDialog(
                  title: Text(tr('Select file', 'اختيار ملف')),
                  children: [
                    for (final name in names)
                      SimpleDialogOption(
                        onPressed: () => Navigator.pop(ctx, name.toString()),
                        child: Text(name.toString()),
                      ),
                  ],
                ),
          );
          if (!mounted) return;
          if (picked != null) file.text = picked;
        }
        setState(() => output = answer);
        return;
      }
      final agent = result['agent'] as Map;
      setState(() {
        evidence = result['sources'] as String;
        output =
            tr('Advisory · ', 'رأي غير موثّق · ') +
            agent['role'].toString() +
            ' / ' +
            agent['model'].toString() +
            '\n\n' +
            answer;
      });
      if (review) {
        setState(() => stage = tr('Critic · checking excerpts', 'الناقد · مراجعة المقتطفات'));
        final critique = await widget.client.call('team-review', {
          'text': fields['text'],
          'answer': String.fromCharCodes(answer.runes.take(1800)),
          'sources': String.fromCharCodes(evidence.runes.take(1200)),
          'confirmed': true,
        });
        if (!mounted) return;
        setState(
          () =>
              output +=
                  '\n\n' +
                  tr('Critic · excerpt review', 'الناقد · مراجعة مقتطفات') +
                  '\n' +
                  (critique['text'] ?? critique['code']).toString(),
        );
      }
    } catch (_) {
      if (mounted)
        setState(() => output += '\n' + tr('Local request interrupted.', 'تعذر إكمال الطلب المحلي.'));
    } finally {
      if (mounted) setState(() => stage = '');
    }
  }

  Widget button(String title, VoidCallback action) =>
      OutlinedButton(onPressed: busy ? null : action, child: Text(title));
  Widget get query => TextField(
    controller: input,
    enabled: !busy,
    maxLength: 1024,
    minLines: 1,
    maxLines: 4,
    decoration: InputDecoration(labelText: tr('Question or search terms', 'سؤال أو كلمات البحث')),
  );
  Widget get vectors => SwitchListTile(
    contentPadding: EdgeInsets.zero,
    value: semantic,
    onChanged: busy ? null : (v) => setState(() => semantic = v),
    title: Text(tr('Semantic search · local Ollama + FAISS', 'بحث دلالي · Ollama المحلي وFAISS')),
    subtitle: Text(tr('Uses bge-m3 for indexing and queries.', 'يستخدم bge-m3 للفهرسة والاستعلام.')),
  );

  List<Widget> library() => [
    Text(
      tr(
        'Choose a file from ORION_WORKSPACE. Indexing stores a searchable copy.',
        'اختر ملفًا من ORION_WORKSPACE. تحفظ الفهرسة نسخة قابلة للبحث.',
      ),
    ),
    const SizedBox(height: 12),
    TextField(
      controller: file,
      enabled: !busy,
      decoration: InputDecoration(labelText: tr('File name with extension', 'اسم الملف مع الامتداد')),
    ),
    vectors,
    Wrap(
      spacing: 8,
      children: [
        button(tr('Files', 'الملفات'), () => request('library-files', {})),
        button(tr('Indexed', 'المفهرسة'), () => request('library-list', {})),
        button(
          tr('Index or refresh', 'فهرسة أو تحديث'),
          () => request(
            'library-index',
            {'name': file.text.trim(), 'semantic': semantic, 'confirmed': true},
            consent:
                tr('Replace the indexed copy of ', 'تحديث النسخة المفهرسة من ') +
                file.text.trim() +
                (semantic
                    ? tr(
                      '\nSend extracted text to local Ollama.',
                      '\nإرسال النص المستخرج إلى Ollama المحلي.',
                    )
                    : ''),
          ),
        ),
        button(
          tr('Remove index', 'حذف الفهرس'),
          () => request(
            'library-remove',
            {'name': file.text.trim(), 'confirmed': true},
            consent: tr('Remove indexed copy only? ', 'حذف النسخة المفهرسة فقط؟ ') + file.text.trim(),
          ),
        ),
      ],
    ),
    const SizedBox(height: 16),
    query,
    button(
      tr('Find sources', 'البحث في المصادر'),
      () => request(
        'library-search',
        {'text': input.text.trim(), 'semantic': semantic, 'confirmed': true},
        consent: semantic ? tr('Send query to local Ollama?', 'إرسال السؤال إلى Ollama المحلي؟') : null,
      ),
    ),
  ];

  List<Widget> team() => [
    DropdownButtonFormField<String>(
      value: role,
      decoration: InputDecoration(labelText: tr('Routing', 'توجيه السؤال')),
      items: [
        for (final entry
            in {
              'auto': 'تلقائي',
              'planner': 'المخطط',
              'engineering': 'المهندس',
              'coding': 'المبرمج',
              'researcher': 'الباحث',
              'memory': 'الذاكرة',
              'critic': 'الناقد',
              'supervisor': 'المشرف',
              'general': 'عام',
            }.entries)
          DropdownMenuItem(value: entry.key, child: Text(tr(entry.key, entry.value))),
      ],
      onChanged: busy ? null : (v) => setState(() => role = v!),
    ),
    const SizedBox(height: 14),
    query,
    SwitchListTile(
      contentPadding: EdgeInsets.zero,
      value: sources,
      title: Text(tr('Use indexed sources', 'الاستعانة بالملفات المفهرسة')),
      onChanged: busy ? null : (v) => setState(() => sources = v),
    ),
    if (sources) vectors,
    SwitchListTile(
      contentPadding: EdgeInsets.zero,
      value: review,
      title: Text(tr('Ask the critic to check excerpts', 'مراجعة المقتطفات بواسطة الناقد')),
      onChanged: busy ? null : (v) => setState(() => review = v),
    ),
    button(
      tr('Ask team', 'اسأل الفريق'),
      () => request(
        'team-answer',
        {
          'text': input.text.trim(),
          'role': role,
          'sources': sources,
          'semantic': sources && semantic,
          'confirmed': true,
        },
        consent:
            tr('Send the question to local Ollama.', 'إرسال السؤال إلى Ollama المحلي.') +
            (sources ? tr(' Include matching excerpts.', ' مع مقتطفات من الملفات المطابقة.') : '') +
            (review
                ? tr(' Share excerpts with the local critic.', ' ومشاركة مقتطفات مع الناقد المحلي.')
                : '') +
            '\n\n' +
            input.text,
      ),
    ),
  ];

  List<Widget> history() => [
    Text(
      tr(
        'History is saved only on request. Clearing history also removes saved conversations.',
        'الحفظ يدوي. مسح السجل يحذف كل المحادثات المحفوظة.',
      ),
    ),
    const SizedBox(height: 14),
    query,
    Wrap(
      spacing: 8,
      children: [
        button(
          tr('Search history', 'بحث في السجل'),
          () => request('history-search', {'text': input.text.trim()}),
        ),
        if (widget.transcript.isNotEmpty)
          button(
            tr('Save chat', 'حفظ المحادثة'),
            () => request(
              'history-save',
              {'messages': widget.transcript, 'confirmed': true},
              consent:
                  tr('Save these messages in your database?', 'حفظ هذه الرسائل في قاعدة البيانات؟') +
                  '\n\n' +
                  widget.transcript.map((m) => m.join('\n')).join('\n\n'),
            ),
          ),
        button(
          tr('Delete history', 'مسح السجل'),
          () => request(
            'history-clear',
            {'confirmed': true},
            consent: tr(
              'Permanently delete all saved conversations?',
              'حذف جميع المحادثات المحفوظة نهائيًا؟',
            ),
          ),
        ),
        button(tr('Recent errors', 'الأخطاء الأخيرة'), () => request('diagnostic-errors', {})),
      ],
    ),
  ];

  @override
  Widget build(BuildContext context) {
    final labels = [tr('Library', 'المكتبة'), tr('Agent team', 'فريق الوكلاء'), tr('History', 'السجل')];
    return Scaffold(
      appBar: AppBar(title: Text(labels[tab])),
      bottomNavigationBar: NavigationBar(
        selectedIndex: tab,
        onDestinationSelected:
            busy
                ? null
                : (v) => setState(() {
                  tab = v;
                  output = '';
                  evidence = '';
                  input.clear();
                }),
        destinations: [
          for (int i = 0; i < 3; i++)
            NavigationDestination(
              icon: Icon([Icons.menu_book, Icons.groups, Icons.history][i]),
              label: labels[i],
            ),
        ],
      ),
      body: Align(
        alignment: Alignment.topCenter,
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 820),
          child: ListView(
            padding: const EdgeInsets.all(22),
            children: [
              ...[library, team, history][tab](),
              const Divider(height: 32),
              if (busy) ...[Text(stage), const LinearProgressIndicator(), const SizedBox(height: 12)],
              SelectableText(output),
              if (evidence.isNotEmpty) ...[
                const Divider(),
                Text(tr('Sources', 'المصادر')),
                SelectableText(evidence),
              ],
            ],
          ),
        ),
      ),
    );
  }
}
