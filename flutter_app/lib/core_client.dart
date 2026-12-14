import 'dart:convert';
import 'dart:io';
import 'dart:math';

abstract class CoreClient {
  bool get connected;
  bool get full;
  Future<Map<String, dynamic>> call(String method,
      [Map<String, dynamic> fields = const {}]);
}

class LocalCoreClient implements CoreClient {
  LocalCoreClient({String? python, this.database, this.config, this.enableFull = false})
      : python = python ?? resolvePython();
  final String python;
  final String? database;
  final String? config;
  final bool enableFull;

  static String resolvePython({String? executable, Map<String,String>? environment}) {
    final env = environment ?? Platform.environment;
    if (Platform.isWindows) {
      final root = File(executable ?? Platform.resolvedExecutable).parent.path;
      final bundled = File(root + r'\runtime\python.exe');
      if (bundled.existsSync()) return bundled.path;
    }
    return env['ORION_PYTHON'] ?? (Platform.isWindows ? 'python.exe' : 'python3');
  }

  @override
  bool get connected => Platform.isWindows || Platform.isLinux || Platform.isMacOS;
  @override
  bool get full => connected && (enableFull || Platform.environment['ORION_FULL'] == '1');

  @override
  Future<Map<String, dynamic>> call(String method,
      [Map<String, dynamic> fields = const {}]) async {
    if (!connected) throw StateError('Mobile connection is not configured.');
    final request = utf8.encode(jsonEncode({
      ...fields, 'protocol': 1, 'method': method,
    }));
    if (request.length > 65536) throw StateError('Request exceeds 64 KiB.');
    final model = Platform.environment['ORION_SPEECH_MODEL'];
    final workspace = Platform.environment['ORION_WORKSPACE'];
    final db = database ?? Platform.environment['ORION_DB'];
    final settings = config ?? Platform.environment['ORION_CONFIG'];
    final args = <String>[
      '-m', 'orion', '--rpc', '--system',
      if (db != null) ...['--db', db],
      if (workspace != null && workspace.isNotEmpty) ...['--workspace', workspace],
      if (settings != null) ...['--config', settings],
      if (full) ...['--desktop', '--voice', '--vision'],
      if (full && model != null && model.isNotEmpty) ...['--speech-model', model],
    ];
    final process = await Process.start(python, args, runInShell: false);
    Future<List<int>> collect(Stream<List<int>> stream, int limit) async {
      final output = <int>[];
      await for (final chunk in stream) {
        if (output.length + chunk.length > limit) {
          process.kill();
          throw StateError('Core response exceeds limit.');
        }
        output.addAll(chunk);
      }
      return output;
    }
    try {
      final stdout = collect(process.stdout, 2 * 1024 * 1024);
      final stderr = process.stderr.drain<void>();
      process.stdin.add(request);
      final inputClosed = process.stdin.close();
      final values = await Future.wait<dynamic>([
        stdout, stderr, process.exitCode, inputClosed,
      ]).timeout(Duration(seconds: method=='engineering-analysis'||method=='team-answer'||method.startsWith('voice-')?210:90));
      final decoded = jsonDecode(utf8.decode(values[0] as List<int>));
      if (decoded is! Map<String, dynamic> ||
          decoded['protocol'] != 1 || decoded['ok'] is! bool ||
          decoded['code'] is! String) {
        throw const FormatException('Invalid core response.');
      }
      return decoded;
    } catch (_) {
      process.kill();
      rethrow;
    }
  }
}

String requestId() {
  final random = Random.secure();
  return List.generate(24, (_) => random.nextInt(256)
      .toRadixString(16).padLeft(2, '0')).join();
}

String planDescription(Map<String, dynamic> plan) {
  final steps = plan['steps'] as List;
  return [
    'Intent: ' + plan['intent'].toString(),
    for (var i = 0; i < steps.length; i++)
      (i+1).toString() + '. ' + steps[i]['tool'].toString() + ' ' + jsonEncode(steps[i]['args']),
    'Fingerprint: ' + plan['fingerprint'].toString(),
  ].join('\n');
}
