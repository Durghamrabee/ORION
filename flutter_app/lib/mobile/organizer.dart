part of 'home.dart';

extension Organizer on _Home {
  Future<bool> permission() async {
    try {
      final ok = await channel.invokeMethod<bool>('alerts') == true;
      if (mounted) update(() => alerts = ok);
      if (!ok)
        notice('فعّل إشعارات أوريون من إعدادات الهاتف حتى تصلك التنبيهات.');
      return ok;
    } catch (_) {
      notice('تعذّر تشغيل التنبيهات.');
      return false;
    }
  }

  Future<bool> edit(Entry item) async {
    if (!mounted) return false;
    final next = await showModalBottomSheet<Entry>(
      context: context,
      isScrollControlled: true,
      useSafeArea: true,
      showDragHandle: true,
      builder: (ctx) => Editor(item),
    );
    if (next == null || !mounted) return false;
    if (next.due != null && !next.done && !alerts) await permission();
    if (busy) return commit(data.put(next));
    var saved = false;
    await run('حفظ على الهاتف', () async {
      saved = await commit(data.put(next));
    }, 'تعذّر الحفظ');
    return saved;
  }

  Future<void> importFile() async {
    if (!await confirm(
      'قراءة مستند أو صورة',
      'اختر صورة واضحة أو ملف PDF نصي أو DOCX أو TXT أو CSV أو MD. الحد ١٢ ميغابايت و٨٠ صفحة و٦٠ ألف حرف. راجع النص قبل الحفظ. قد يخطئ التعرّف على الصور.',
      yes: 'اختيار ملف',
    ))
      return;
    await run(
      'استخراج النص على الهاتف',
      () async {
        final value = await channel.invokeMapMethod<String, String>('document');
        if (value == null || !mounted) return;
        await edit(
          Entry(Kind.file, clip(value['title']!, 200), body: value['body']!),
        );
      },
      'تعذّرت القراءة. افحص نوع الملف وحجمه أو جرّب صورة أوضح.',
    );
  }

  Widget organizer(bool library) {
    final now = DateTime.now();
    final workItems = data.items.where((e) => e.kind.work);
    final done = workItems.where((e) => e.done).length;
    final active = workItems.length - done;
    final urgent =
        workItems
            .where((e) => !e.done && e.due != null && e.due!.isBefore(now))
            .length;
    final visible =
        data.items
            .where(
              (e) =>
                  e.kind.work != library &&
                  (search.isEmpty || e.matches(search)) &&
                  switch (filter) {
                    'مهام' => e.kind == Kind.task && !e.done,
                    'أهداف' => e.kind == Kind.goal && !e.done,
                    'تذكيرات' => e.due != null && !e.done,
                    'منجز' => e.done,
                    'مميزة' => e.star,
                    'ملاحظات' => e.kind == Kind.note,
                    'ملفات' => e.kind == Kind.file,
                    _ => true,
                  },
            )
            .toList();
    // Retain most recently edited first for entries with equal priority.
    final positions = {for (final (i, e) in visible.indexed) e.id: i};
    visible.sort(
      (a, b) =>
          order(a, b) != 0
              ? order(a, b)
              : positions[a.id]!.compareTo(positions[b.id]!),
    );
    final header = Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (!library)
          Container(
            padding: const EdgeInsets.all(20),
            decoration: BoxDecoration(
              borderRadius: BorderRadius.circular(26),
              gradient: const LinearGradient(
                begin: Alignment.topRight,
                end: Alignment.bottomLeft,
                colors: [Color(0xff104943), Color(0xff162841)],
              ),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  '${['الاثنين', 'الثلاثاء', 'الأربعاء', 'الخميس', 'الجمعة', 'السبت', 'الأحد'][now.weekday - 1]}   ·   ${now.day} / ${now.month}',
                  style: const TextStyle(color: ice),
                ),
                const SizedBox(height: 8),
                Text(
                  active > 0
                      ? 'باقي لك $active'
                      : done > 0
                      ? 'أكملت كل مهامك'
                      : 'شلون نبدأ يومك؟',
                  style: const TextStyle(
                    fontSize: 26,
                    fontWeight: FontWeight.bold,
                  ),
                ),
                const SizedBox(height: 14),
                LinearProgressIndicator(
                  value: done == 0 ? 0 : done / workItems.length,
                  minHeight: 7,
                  borderRadius: BorderRadius.circular(8),
                  backgroundColor: Colors.white12,
                ),
                const SizedBox(height: 10),
                Text(
                  'المنجز $done من ${workItems.length}    ·    المتأخر $urgent',
                  style: TextStyle(color: urgent > 0 ? gold : Colors.white70),
                ),
              ],
            ),
          )
        else ...[
          const Text('مكتبتي', style: section),
          const Text(
            'نصوص ملاحظاتك ومستنداتك محفوظة ومشفّرة على الهاتف.',
            style: hint,
          ),
        ],
        const SizedBox(height: 16),
        Wrap(
          spacing: 10,
          runSpacing: 6,
          children: [
            FilledButton.icon(
              icon: const Icon(Icons.add),
              label: Text(library ? 'ملاحظة' : 'مهمة'),
              onPressed: () => edit(Entry(library ? Kind.note : Kind.task, '')),
            ),
            if (library)
              OutlinedButton.icon(
                onPressed: importFile,
                icon: const Icon(Icons.upload_file),
                label: const Text('ملف أو صورة'),
              )
            else ...[
              OutlinedButton.icon(
                onPressed: () => edit(Entry(Kind.goal, '')),
                icon: const Icon(Icons.flag_outlined),
                label: const Text('هدف'),
              ),
              IconButton.outlined(
                onPressed:
                    () => edit(
                      Entry(
                        Kind.task,
                        '',
                        due: now.add(const Duration(hours: 1)),
                      ),
                    ),
                tooltip: 'إضافة تذكير',
                icon: const Icon(Icons.alarm_add),
              ),
            ],
          ],
        ),
        if (!library &&
            !alerts &&
            workItems.any((e) => !e.done && e.due != null))
          line(
            'التنبيهات غير مفعّلة',
            Icons.notifications_off_outlined,
            permission,
            color: gold,
          ),
        const SizedBox(height: 12),
        TextField(
          onChanged: (v) => update(() => search = v),
          maxLength: 100,
          decoration: InputDecoration(
            hintText: library ? 'بحث داخل النصوص' : 'بحث في المهام والأهداف',
            counterText: '',
            prefixIcon: const Icon(Icons.search),
          ),
        ),
        const SizedBox(height: 10),
        SingleChildScrollView(
          scrollDirection: Axis.horizontal,
          child: Row(
            children: [
              for (final name
                  in library
                      ? ['الكل', 'ملاحظات', 'ملفات', 'مميزة']
                      : ['الكل', 'مهام', 'أهداف', 'تذكيرات', 'منجز', 'مميزة'])
                Padding(
                  padding: const EdgeInsetsDirectional.only(end: 7),
                  child: ChoiceChip(
                    label: Text(name),
                    selected: filter == name,
                    showCheckmark: false,
                    onSelected: (_) => update(() => filter = name),
                  ),
                ),
            ],
          ),
        ),
        const SizedBox(height: 12),
        if (visible.isEmpty)
          panel(
            Column(
              children: [
                Icon(
                  library
                      ? Icons.menu_book_outlined
                      : Icons.check_circle_outline,
                  size: 32,
                  color: ice,
                ),
                const SizedBox(height: 10),
                Text(
                  search.isNotEmpty || filter != 'الكل'
                      ? 'لا توجد نتائج'
                      : library
                      ? 'أضف ملاحظة أو استخرج النص من صورة.'
                      : 'أضف مهمة أو جرّب «ذكرني بعد ١٠ دقائق أراجع الدرس» في المساعد.',
                  style: hint,
                  textAlign: TextAlign.center,
                ),
              ],
            ),
          ),
      ],
    );
    return ListView.builder(
      padding: const EdgeInsets.fromLTRB(16, 6, 16, 40),
      itemCount: visible.length + 1,
      itemBuilder: (_, i) => i == 0 ? header : entryRow(visible[i - 1], now),
    );
  }

  Widget entryRow(Entry e, DateTime now) {
    final late = !e.done && e.due != null && e.due!.isBefore(now);
    return Card(
      margin: const EdgeInsets.only(bottom: 10),
      color: slate,
      child: ListTile(
        onTap: () => edit(e),
        contentPadding: const EdgeInsetsDirectional.only(
          start: 6,
          end: 4,
          top: 6,
          bottom: 6,
        ),
        leading:
            e.kind.work
                ? Checkbox(
                  value: e.done,
                  onChanged: (v) => save(data.put(e.change(done: v))),
                )
                : Padding(
                  padding: const EdgeInsets.all(10),
                  child: Icon(
                    e.kind == Kind.note
                        ? Icons.notes
                        : Icons.description_outlined,
                    color: lilac,
                  ),
                ),
        title: Text(
          e.title,
          maxLines: 2,
          overflow: TextOverflow.ellipsis,
          style: TextStyle(
            decoration: e.done ? TextDecoration.lineThrough : null,
            color: e.done ? mist : Colors.white,
          ),
        ),
        subtitle: Text(
          [
            e.kind.label,
            if (e.sent) 'أُرسلت',
            if (e.due != null) dateLabel(e.due!),
            if (!e.kind.work && e.body.isNotEmpty) clip(e.body, 80),
          ].join('  ·  '),
          style: TextStyle(color: late ? gold : mist),
          maxLines: 2,
          overflow: TextOverflow.ellipsis,
        ),
        trailing: PopupMenuButton<String>(
          icon: Icon(
            e.star ? Icons.star : Icons.more_vert,
            color: e.star ? gold : mist,
          ),
          itemBuilder:
              (_) => [
                for (final op in [
                  'تعديل',
                  e.star ? 'إلغاء التمييز' : 'تمييز',
                  if (!e.kind.work && e.body.isNotEmpty) 'تلخيص',
                  'حذف',
                ])
                  PopupMenuItem(value: op, child: Text(op)),
              ],
          onSelected: (op) async {
            if (op == 'تعديل') {
              await edit(e);
            } else if (op == 'حذف') {
              if (await confirm('حذف من الهاتف؟', e.title, yes: 'حذف'))
                await save(data.remove(e.id));
            } else if (op == 'تلخيص') {
              await showDialog<void>(
                context: context,
                builder:
                    (c) => AlertDialog(
                      title: const Text('جمل مختارة من النص'),
                      content: SingleChildScrollView(
                        child: SelectableText(digest(e.body)),
                      ),
                      actions: [
                        TextButton(
                          onPressed: () => Navigator.pop(c),
                          child: const Text('إغلاق'),
                        ),
                      ],
                    ),
              );
            } else {
              await save(data.put(e.change(star: !e.star)));
            }
          },
        ),
      ),
    );
  }
}

class Editor extends StatefulWidget {
  const Editor(this.item, {super.key});
  final Entry item;
  @override
  State<Editor> createState() => _Editor();
}

class _Editor extends State<Editor> {
  late final title = TextEditingController(text: widget.item.title);
  late final body = TextEditingController(text: widget.item.body);
  late DateTime? due = widget.item.due;
  String? warning;
  @override
  void dispose() {
    title.dispose();
    body.dispose();
    super.dispose();
  }

  Future<void> pick() async {
    final now = DateTime.now();
    final start =
        due != null && due!.isAfter(now)
            ? due!
            : now.add(const Duration(hours: 1));
    final date = await showDatePicker(
      context: context,
      initialDate: start,
      firstDate: now,
      lastDate: DateTime(now.year + 20),
    );
    if (date == null || !mounted) return;
    final time = await showTimePicker(
      context: context,
      initialTime: TimeOfDay.fromDateTime(start),
    );
    if (time == null || !mounted) return;
    setState(() {
      due = DateTime(date.year, date.month, date.day, time.hour, time.minute);
      warning = null;
    });
  }

  @override
  Widget build(BuildContext context) {
    final item = widget.item;
    return SingleChildScrollView(
      padding: EdgeInsets.fromLTRB(
        22,
        0,
        22,
        MediaQuery.viewInsetsOf(context).bottom + 32,
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(item.kind.label, style: section),
          const SizedBox(height: 16),
          TextField(
            controller: title,
            autofocus: title.text.isEmpty,
            maxLength: 200,
            decoration: const InputDecoration(labelText: 'العنوان'),
          ),
          TextField(
            controller: body,
            minLines: 3,
            maxLines: 10,
            maxLength: 60000,
            decoration: InputDecoration(
              labelText: item.kind.work ? 'التفاصيل' : 'النص',
            ),
          ),
          if (item.kind.work)
            Row(
              children: [
                Expanded(
                  child: TextButton.icon(
                    icon: const Icon(Icons.alarm),
                    onPressed: pick,
                    label: Text(
                      due == null ? 'تحديد موعد التذكير' : dateLabel(due!),
                    ),
                  ),
                ),
                if (due != null)
                  IconButton(
                    onPressed: () => setState(() => due = null),
                    tooltip: 'إزالة الموعد',
                    icon: const Icon(Icons.close),
                  ),
              ],
            ),
          if (item.sent)
            const Text('لن تتغير النسخة المرسلة إلى الحاسوب.', style: hint),
          if (warning != null)
            Text(warning!, style: const TextStyle(color: gold)),
          FilledButton(
            onPressed: () {
              if (title.text.length > 200 || body.text.length > 60000) {
                setState(
                  () =>
                      warning =
                          'اختصر النص قليلًا. بعض الرموز تحتاج مساحة إضافية.',
                );
                return;
              }
              if (title.text.trim().isEmpty) {
                setState(() => warning = 'أدخل عنوانًا');
                return;
              }
              if (due != null &&
                  due != item.due &&
                  !due!.isAfter(DateTime.now())) {
                setState(() => warning = 'اختر موعدًا قادمًا');
                return;
              }
              Navigator.pop(
                context,
                Entry(
                  item.kind,
                  title.text.trim(),
                  id: item.id,
                  body: body.text,
                  star: item.star,
                  due: due,
                  done: item.done,
                  sent: item.sent,
                ),
              );
            },
            child: const Text('حفظ على الهاتف'),
          ),
        ],
      ),
    );
  }
}
