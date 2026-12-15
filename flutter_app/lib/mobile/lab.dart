import 'dart:math';
import 'package:flutter/material.dart';
import '../response_plot.dart';
import 'data.dart';

const formulas = [
  ('قانون أوم', ['الجهد V', 'المقاومة Ω'], ['12', '1000']),
  ('مقسّم الجهد', ['جهد الدخل V', 'R₁ Ω', 'R₂ Ω'], ['12', '1000', '2000']),
  ('شحن مكثف RC', ['الجهد V', 'المقاومة Ω', 'السعة µF'], ['5', '1000', '100']),
  ('رنين LC', ['المحاثة mH', 'السعة µF'], ['10', '1']),
  (
    'تصميم PID',
    ['الكسب K', 'ثابت الزمن s', 'زمن الاستجابة المستهدف s', 'المشتقة Kd'],
    ['1', '2', '0.8', '0.2'],
  ),
  (
    'قراءة ESP32',
    ['قراءة ADC من 0 إلى 4095', 'الجهد المرجعي V'],
    ['2048', '3.3'],
  ),
];

typedef Calculation = ({String result, Map<String, dynamic>? plot});

Calculation calculate(int i, List<double> v) {
  if (v.length != formulas[i].$2.length ||
      v.any((n) => !n.isFinite || n < 0 || n > 1e9 || (n > 0 && n < 1e-9))) {
    throw const FormatException();
  }
  final x = v[0], y = v[1];
  String fmt(double n) => n.toStringAsPrecision(6);
  String result;
  Map<String, dynamic>? plot;
  if (y <= 0) throw const FormatException();
  switch (i) {
    case 0:
      result = 'I = ${fmt(x / y)} A\nP = ${fmt(x * x / y)} W';
    case 1:
      if (v[2] <= 0) throw const FormatException();
      result = 'Vout = ${fmt(x * v[2] / (y + v[2]))} V';
    case 2:
      if (v[2] <= 0) throw const FormatException();
      final tau = y * v[2] * 1e-6;
      result = 'τ = ${fmt(tau)} s\nfc = ${fmt(1 / (2 * pi * tau))} Hz';
      plot = curve(tau, x);
    case 3:
      if (x <= 0) throw const FormatException();
      result = 'f = ${fmt(1 / (2 * pi * sqrt(x * y * 1e-9)))} Hz';
    case 4:
      if (x <= 0 || v[2] <= 0) throw const FormatException();
      result =
          'Kp = ${fmt((y + x * v[3]) / (x * v[2]))}\nKi = ${fmt(1 / (x * v[2]))}\nKd = ${v[3]}';
      plot = curve(v[2], 1);
    case 5:
      if (x > 4095 || x != x.round()) throw const FormatException();
      result = 'V ≈ ${fmt(x * y / 4095)} V';
    default:
      throw const FormatException();
  }
  return (result: result, plot: plot);
}

Map<String, dynamic> curve(double tau, double amplitude) => {
  'time_s': [for (int j = 0; j <= 160; j++) tau * j / 20],
  'response': [for (int j = 0; j <= 160; j++) amplitude * (1 - exp(-j / 20))],
};

class EngineeringLab extends StatefulWidget {
  final ValueChanged<String> onSave;
  const EngineeringLab({super.key, required this.onSave});
  @override
  State<EngineeringLab> createState() => _LabState();
}

class _LabState extends State<EngineeringLab> {
  int index = 0;
  late List<String> inputs = formulas.first.$3.toList();
  Calculation? answer;
  String? error;
  @override
  Widget build(BuildContext context) {
    final f = formulas[index];
    return ListView(
      padding: const EdgeInsets.all(18),
      children: [
        Text(
          'المختبر الهندسي',
          style: Theme.of(context).textTheme.headlineSmall,
        ),
        const SizedBox(height: 8),
        const Text('حسابات مثالية للتعلّم دون اتصال بالمعدات.'),
        const SizedBox(height: 18),
        DropdownButtonFormField<int>(
          value: index,
          isExpanded: true,
          items: [
            for (final (i, row) in formulas.indexed)
              DropdownMenuItem(value: i, child: Text(row.$1)),
          ],
          onChanged: (i) {
            if (i != null)
              setState(() {
                index = i;
                inputs = formulas[i].$3.toList();
                answer = null;
                error = null;
              });
          },
        ),
        if (index == 4)
          const Padding(
            padding: EdgeInsets.all(12),
            child: Text(
              'لنظام من الرتبة الأولى بتغذية راجعة أحادية ومشتقة على القياس، دون تأخير أو تشبّع.',
            ),
          ),
        for (final (i, title) in f.$2.indexed)
          Padding(
            padding: const EdgeInsets.only(top: 16),
            child: TextFormField(
              key: ValueKey('$index-$i'),
              initialValue: inputs[i],
              textDirection: TextDirection.ltr,
              keyboardType: const TextInputType.numberWithOptions(
                decimal: true,
              ),
              decoration: InputDecoration(labelText: title),
              onChanged:
                  (s) => setState(() {
                    inputs[i] = s;
                    answer = null;
                    error = null;
                  }),
            ),
          ),
        const SizedBox(height: 18),
        FilledButton(
          onPressed: () {
            FocusManager.instance.primaryFocus?.unfocus();
            setState(() {
              try {
                answer = calculate(
                  index,
                  inputs
                      .map((s) => double.parse(digits(s).replaceAll(',', '.')))
                      .toList(),
                );
                error = null;
              } on FormatException {
                answer = null;
                error = 'تحقّق من القيم والوحدات وأدخل أعدادًا ضمن النطاق.';
              }
            });
          },
          child: const Text('احسب'),
        ),
        if (error != null) Text(error!),
        if (answer != null) ...[
          Padding(
            padding: const EdgeInsets.all(14),
            child: SelectableText(
              answer!.result,
              textDirection: TextDirection.ltr,
              style: const TextStyle(fontSize: 20, color: Color(0xff72eed2)),
            ),
          ),
          if (answer!.plot != null) ResponsePlot(data: answer!.plot!),
          OutlinedButton.icon(
            icon: const Icon(Icons.bookmark_outline),
            onPressed:
                () => widget.onSave(
                  [
                    f.$1,
                    for (final (i, name) in f.$2.indexed)
                      '$name = ${inputs[i]}',
                    answer!.result,
                  ].join('\n'),
                ),
            label: const Text('حفظ في المكتبة'),
          ),
        ],
      ],
    );
  }
}
