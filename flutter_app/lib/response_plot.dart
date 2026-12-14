import 'dart:math';
import 'package:flutter/material.dart';

class ResponsePlot extends StatefulWidget {
  const ResponsePlot({super.key, required this.data});
  final Map<String, dynamic> data;
  @override
  State<ResponsePlot> createState() => _ResponsePlotState();
}

class _ResponsePlotState extends State<ResponsePlot> {
  int selected = 0;
  @override
  Widget build(BuildContext context) {
    final times = (widget.data['time_s'] as List).cast<num>();
    final values = (widget.data['response'] as List).cast<num>();
    final i = min(selected, times.length - 1);
    final low = values.reduce(min), high = values.reduce(max);
    final start = times.reduce(min), end = times.reduce(max);
    final points = [
      for (int j = 0; j < times.length; j++)
        Offset(
          (times[j] - start) / (end == start ? 1 : end - start),
          1 - (values[j] - low) / (high == low ? 1 : high - low),
        ),
    ];
    return Directionality(
      textDirection: TextDirection.ltr,
      child: Column(
        children: [
          Text(
            't = ' + times[i].toStringAsPrecision(5) + ' s    y = ' + values[i].toStringAsPrecision(5),
          ),
          SizedBox(
            height: 180,
            width: double.infinity,
            child: InteractiveViewer(
              minScale: 1,
              maxScale: 8,
              child: CustomPaint(painter: _Plot(points, i)),
            ),
          ),
          Text('min ' + low.toStringAsPrecision(5) + '   ·   max ' + high.toStringAsPrecision(5)),
          if (times.length > 1)
            Slider(
              value: i.toDouble(),
              max: (times.length - 1).toDouble(),
              divisions: times.length - 1,
              onChanged: (v) => setState(() => selected = v.round()),
            ),
        ],
      ),
    );
  }
}

class _Plot extends CustomPainter {
  _Plot(this.points, this.index);
  final List<Offset> points;
  final int index;
  @override
  void paint(Canvas canvas, Size size) {
    Offset at(Offset p) => Offset(6 + (size.width - 12) * p.dx, 6 + (size.height - 12) * p.dy);
    final grid = Paint()..color = const Color(0xff365265);
    for (int n = 0; n <= 4; n++) {
      canvas.drawLine(at(Offset(0, n / 4)), at(Offset(1, n / 4)), grid);
      canvas.drawLine(at(Offset(n / 4, 0)), at(Offset(n / 4, 1)), grid);
    }
    final curve = Path()..addPolygon(points.map(at).toList(), false);
    canvas.drawPath(
      curve,
      Paint()
        ..color = Colors.cyanAccent
        ..style = PaintingStyle.stroke
        ..strokeWidth = 2,
    );
    canvas.drawCircle(at(points[index]), 4, Paint()..color = Colors.amber);
  }

  @override
  bool shouldRepaint(_Plot old) => old.index != index || old.points != points;
}
