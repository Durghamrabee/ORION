part of 'home.dart';

extension Settings on _Home {
  Future<void> backup(bool restore) async {
    final password = await showDialog<String>(
      context: context,
      builder: (_) => Passphrase(restore),
    );
    if (password == null) return;
    await run(
      restore ? 'قراءة النسخة' : 'تشفير نسخة مستقلة',
      () async {
        if (!restore) {
          if (data.items.isEmpty && data.chat.isEmpty && data.desktop.isEmpty) {
            notice('الخزنة فارغة');
            return;
          }
          final saved = await channel.invokeMethod<bool>('backup', {
            'password': password,
          });
          if (saved == true)
            notice('حُفظت النسخة المشفّرة. احتفظ بكلمة المرور بمكان آمن.');
          return;
        }
        final raw = await channel.invokeMethod<String>('restore', {
          'password': password,
        });
        if (raw == null) return;
        final restored = Archive.decode(raw);
        if (await confirm(
          'استبدال بيانات الهاتف؟',
          'تحتوي النسخة على ${restored.items.length} عنصر و${restored.chat.length} محادثة قصيرة. ستستبدل المهام والملاحظات والسجل المحفوظ على هذا الهاتف. خذ نسخة من بياناتك الحالية أولًا.',
          yes: 'استعادة',
        )) {
          if (await commit(restored)) {
            disconnect();
            await status(reset: true);
            notice('اكتملت الاستعادة');
          }
        }
      },
      'تعذّر إكمال العملية. تحقق من كلمة المرور وسلامة الملف ومساحة التخزين.',
    );
  }

  Future<void> installModel() async {
    if (!await confirm(
      'نموذج يعمل على الهاتف',
      'اختر ملف MediaPipe موثوقًا بصيغة .task مثل Gemma 3 1B المتوافق مع معالج الهاتف. لا تعمل ملفات GGUF هنا. سيُنسخ الملف داخل التطبيق ويستبدل أي نموذج سابق. قد يفشل التشغيل إن لم تكفِ الذاكرة.',
      yes: 'اختيار نموذج',
    ))
      return;
    await run(
      'نسخ النموذج…',
      () async {
        final size = await channel.invokeMethod<int>('model');
        if (size != null) {
          update(() {
            model = size;
            llm = true;
          });
          notice('تم النسخ. اختبر توافق النموذج بسؤال في المساعد.');
        }
      },
      'تعذّر النسخ. تحقق من الصيغة والمساحة وحجم الملف حتى ٤ جيجابايت.',
    );
  }

  Future<void> connect() => run('التحقق من شهادة الحاسوب', () async {
    final session = Pairing.parse(pairing.text);
    await session.read('health');
    if (!mounted) return;
    pairing.clear();
    update(() => link = session);
    expiry?.cancel();
    expiry = Timer(const Duration(minutes: 15), disconnect);
  }, 'تحقّق من سطر الاقتران والشبكة ومدة الجلسة.');
  void disconnect() {
    expiry?.cancel();
    if (mounted) {
      pairing.clear();
      update(() => link = null);
    }
  }

  Future<void> pull() async {
    final session = link;
    if (session == null ||
        !await confirm(
          'تحديث نسخة الحاسوب؟',
          'تُحفظ عروض المهام والأهداف والمستحقات في خزنة الهاتف بدل النسخة السابقة. لن تتغيّر قوائم الهاتف المحلية.',
        ))
      return;
    await run('تحديث نسخة الحاسوب', () async {
      final copy = <String, String>{};
      for (final name in ['tasks', 'goals', 'due']) {
        copy[name] = await session.read(name);
      }
      copy['time'] = dateLabel(DateTime.now());
      if (await commit(data.copy(desktop: copy)))
        notice('تم التحديث. يمكنك فصل الاتصال الآن.');
    }, 'تعذر التحديث. بقيت النسخة السابقة كما هي.');
  }

  Future<void> push() async {
    final session = link;
    if (session == null) return;
    final tasks =
        data.items
            .where((e) => e.kind == Kind.task && !e.done && !e.sent)
            .toList();
    if (tasks.isEmpty) {
      notice('ما عندك مهام مفتوحة بانتظار الإرسال.');
      return;
    }
    final item = await showDialog<Entry>(
      context: context,
      builder:
          (ctx) => SimpleDialog(
            title: const Text('اختر مهمة لإرسالها'),
            children: [
              for (final e in tasks)
                SimpleDialogOption(
                  onPressed: () => Navigator.pop(ctx, e),
                  child: Text(e.title),
                ),
            ],
          ),
    );
    if (item == null ||
        !await confirm(
          'إضافة مهمة على الحاسوب؟',
          'سيُرسل العنوان فقط إلى ${session.host}. التعديلات والحذف محلية.\n\n${item.title}',
          yes: 'إرسال المهمة',
        ))
      return;
    await run(
      'إضافة المهمة',
      () async {
        await session.sendTask(item.id, item.title);
        if (await commit(data.put(item.change(sent: true))))
          notice('حُفظت على الحاسوب');
      },
      'لم نتلقَّ تأكيدًا. تحقق من تفعيل --accept-mobile-tasks وأعد المحاولة بنفس المهمة.',
    );
  }

  Widget settings() => ListView(
    padding: const EdgeInsets.fromLTRB(16, 6, 16, 42),
    children: [
      const Text('الهاتف والخصوصية', style: section),
      const SizedBox(height: 12),
      panel(
        Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'الخزنة مشفّرة على هذا الجهاز',
              style: TextStyle(color: ice, fontWeight: FontWeight.bold),
            ),
            Text(
              '${data.items.length} عنصر   ·   آخر ١٥٠ سؤالًا وجوابًا\nخذ نسخة قبل إزالة التطبيق أو تثبيت بناء بتوقيع مختلف. النموذج منفصل عن النسخة.',
              style: hint,
            ),
            line('تصدير نسخة مشفّرة', Icons.lock_outline, () => backup(false)),
            line('استعادة من ملف', Icons.restore, () => backup(true)),
          ],
        ),
      ),
      const SizedBox(height: 20),
      const Text('الذكاء والصوت', style: section),
      line(
        model == 0
            ? 'استيراد نموذج محلي'
            : 'استبدال النموذج  ·  ${(model / 1048576).round()} MB',
        Icons.memory_rounded,
        installModel,
        note: 'اختياري للأسئلة المفتوحة. الأوامر والبحث يعملان مباشرة.',
      ),
      if (model == 0)
        ExpansionTile(
          title: const Text('من أين أحصل على نموذج؟'),
          children: [
            const Text(
              'يمكنك تجربة Gemma 3 1B IT. راجع شروط الوصول والترخيص وحمّل ملف الهاتف من صفحة النموذج. تأكد من وجود مساحة لنسختين من الملف. التوافق يعتمد على ذاكرة الهاتف ومعالجه.',
              style: hint,
            ),
            const SelectableText(
              'Gemma3-1B-IT_multi-prefill-seq_q4_ekv2048.task',
              textDirection: TextDirection.ltr,
            ),
            TextButton.icon(
              icon: const Icon(Icons.content_copy_rounded),
              onPressed: () async {
                await Clipboard.setData(
                  const ClipboardData(
                    text:
                        'https://huggingface.co/litert-community/Gemma3-1B-IT/tree/main',
                  ),
                );
                notice('نُسخ رابط صفحة النموذج. افتحه في المتصفح.');
              },
              label: const Text('نسخ رابط صفحة النموذج'),
            ),
          ],
        ),
      if (model > 0)
        line('إزالة ملف النموذج', Icons.delete_outline, () async {
          if (await confirm(
            'إزالة ملف النموذج؟',
            'تبقى المحادثات والملف الأصلي خارج التطبيق.',
            yes: 'إزالة',
          )) {
            await run('إزالة النموذج', () async {
              await channel.invokeMethod('forgetModel');
              update(() {
                model = 0;
                llm = false;
                source = false;
              });
            }, 'تعذّر حذف النموذج.');
          }
        }, color: gold),
      DropdownButtonFormField<String>(
        isExpanded: true,
        value: data.locale,
        decoration: const InputDecoration(labelText: 'لغة الإملاء على الجهاز'),
        items: [
          for (final pair
              in const {
                'ar-IQ': 'العربية · العراق',
                'ar-SA': 'العربية · السعودية',
                'ar-EG': 'العربية · مصر',
                'ar': 'العربية',
              }.entries)
            DropdownMenuItem(value: pair.key, child: Text(pair.value)),
        ],
        onChanged: (value) {
          if (value != null) save(data.copy(locale: value));
        },
      ),
      line(
        alerts ? 'التنبيهات مفعّلة' : 'تفعيل التنبيهات',
        Icons.notifications_outlined,
        permission,
        note: 'قد يؤخّر وضع توفير الطاقة بعض التذكيرات.',
      ),
      const Divider(height: 32),
      const Text('ربط اللابتوب', style: section),
      const SizedBox(height: 8),
      const Text(
        'اختياري عبر شبكة خاصة. شغّل الأمر على الحاسوب بعنوانه المحلي. الجلسة ١٥ دقيقة. لا تشارك رمزك.',
        style: hint,
      ),
      const SizedBox(height: 10),
      const SelectableText(
        'python -m orion --mobile LAN_IP',
        textDirection: TextDirection.ltr,
        style: TextStyle(color: ice),
      ),
      const SizedBox(height: 8),
      const Text(
        'السماح بإضافة المهام يحتاج نسخة الحاسوب المحدّثة مع الخيار ‎--accept-mobile-tasks',
        style: hint,
      ),
      const SizedBox(height: 12),
      if (link == null) ...[
        TextField(
          controller: pairing,
          obscureText: true,
          autocorrect: false,
          enableSuggestions: false,
          textDirection: TextDirection.ltr,
          decoration: const InputDecoration(labelText: 'سطر الاقتران'),
        ),
        FilledButton(onPressed: connect, child: const Text('اتصال مشفّر')),
      ] else ...[
        line('تحديث من الحاسوب', Icons.sync, pull),
        line('إرسال مهمة إلى الحاسوب', Icons.send_outlined, push),
        TextButton(onPressed: disconnect, child: const Text('قطع الاتصال')),
      ],
      if (data.desktop.isNotEmpty) ...[
        const SizedBox(height: 16),
        Text('آخر تحديث  ${data.desktop['time']}', style: hint),
        for (final pair
            in const {
              'tasks': 'المهام',
              'goals': 'الأهداف',
              'due': 'المستحقات',
            }.entries)
          ExpansionTile(
            title: Text(pair.value),
            children: [SelectableText(data.desktop[pair.key] ?? '')],
          ),
        TextButton(
          onPressed: () async {
            if (await confirm(
              'حذف نسخة الحاسوب من الهاتف؟',
              'ستبقى بيانات الحاسوب الأصلية.',
            ))
              await save(data.copy(desktop: {}));
          },
          child: const Text('مسح النسخة المحلية'),
        ),
      ],
      const SizedBox(height: 20),
      TextButton(
        onPressed:
            () => showLicensePage(
              context: context,
              applicationName: 'ORION Mobile',
              applicationVersion: '1.1 Alpha 2',
            ),
        child: const Text('التراخيص'),
      ),
    ],
  );
}

class Passphrase extends StatefulWidget {
  final bool restore;
  const Passphrase(this.restore, {super.key});
  @override
  State<Passphrase> createState() => _Passphrase();
}

class _Passphrase extends State<Passphrase> {
  final one = TextEditingController(), two = TextEditingController();
  bool wrong = false;
  @override
  void dispose() {
    one.dispose();
    two.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => AlertDialog(
    title: const Text('كلمة مرور النسخة'),
    content: SingleChildScrollView(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          const Text(
            '١٠ أحرف على الأقل. لا يمكن استعادة نسخة فقدت كلمة مرورها.',
          ),
          for (final ctrl in [one, if (!widget.restore) two])
            Padding(
              padding: const EdgeInsets.only(top: 12),
              child: TextField(
                controller: ctrl,
                obscureText: true,
                autocorrect: false,
                enableSuggestions: false,
                maxLength: 256,
                decoration: InputDecoration(
                  labelText: ctrl == one ? 'كلمة المرور' : 'إعادة الكتابة',
                  counterText: '',
                ),
              ),
            ),
          if (wrong)
            const Text(
              'تحقّق من الطول وتطابق الكلمتين.',
              style: TextStyle(color: gold),
            ),
        ],
      ),
    ),
    actions: [
      TextButton(
        onPressed: () => Navigator.pop(context),
        child: const Text('إلغاء'),
      ),
      FilledButton(
        onPressed: () {
          if (one.text.trim().length < 10 ||
              (!widget.restore && one.text != two.text)) {
            setState(() => wrong = true);
            return;
          }
          Navigator.pop(context, one.text);
        },
        child: const Text('متابعة'),
      ),
    ],
  );
}
