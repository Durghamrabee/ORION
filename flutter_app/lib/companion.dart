import 'dart:convert';
import 'dart:io';

import 'package:crypto/crypto.dart';
import 'package:flutter/material.dart';

class Pairing {
  Pairing(this.host, this.port, this.pin, this.token);
  final String host, pin, token;
  final int port;

  factory Pairing.parse(String value) {
    final parts = value.trim().split(RegExp(r'\s+'));
    if (parts.length != 3 ||
        !RegExp(r'^[a-f0-9]{64}$').hasMatch(parts[1]) ||
        !RegExp(r'^[a-zA-Z0-9_-]{43}$').hasMatch(parts[2])) {
      throw const FormatException();
    }
    final address = parts[0].split(':');
    final ip = InternetAddress.tryParse(address.first);
    if (address.length != 2 || ip == null || ip.type != InternetAddressType.IPv4) {
      throw const FormatException();
    }
    final octets = ip.rawAddress;
    if (!(ip.isLoopback ||
        octets.first == 10 ||
        (octets.first == 172 && octets[1] >= 16 && octets[1] <= 31) ||
        (octets.first == 192 && octets[1] == 168))) {
      throw const FormatException();
    }
    final port = int.parse(address.last);
    if (port < 1 || port > 65535) throw const FormatException();
    return Pairing(ip.address, port, parts[1], parts[2]);
  }

  bool matches(X509Certificate cert) => sha256.convert(cert.der).toString() == pin;

  Future<String> read(String view) async {
    final socket = await SecureSocket.connect(
      host,
      port,
      context: SecurityContext(withTrustedRoots: false),
      onBadCertificate: matches,
      timeout: const Duration(seconds: 6),
    );
    try {
      final cert = socket.peerCertificate;
      if (cert == null || !matches(cert)) throw const FormatException();
      socket.writeln(jsonEncode({'token': token, 'view': view}));
      await socket.flush();
      final bytes = <int>[];
      await for (final chunk in socket.timeout(const Duration(seconds: 8))) {
        if (bytes.length + chunk.length > 512 * 1024) throw const FormatException();
        bytes.addAll(chunk);
        if (bytes.last == 10) break;
      }
      final reply = jsonDecode(utf8.decode(bytes)) as Map<String, dynamic>;
      if (reply['ok'] != true) throw const FormatException();
      return reply['text'] as String;
    } finally {
      socket.destroy();
    }
  }
}

class Companion extends StatefulWidget {
  const Companion({super.key});
  @override
  State<Companion> createState() => _CompanionState();
}

class _CompanionState extends State<Companion> {
  final input = TextEditingController();
  Pairing? pairing;
  String output = '';
  bool busy = false;
  @override
  void dispose() {
    input.dispose();
    super.dispose();
  }

  Future<void> read(String view) async {
    setState(() {
      busy = true;
      output = '…';
    });
    try {
      final session = pairing ?? Pairing.parse(input.text);
      final result = await session.read(view);
      if (!mounted) return;
      input.clear();
      setState(() {
        pairing = session;
        output = result;
      });
    } catch (_) {
      if (mounted)
        setState(() {
          pairing = null;
          output = 'تحقق من رمز الاقتران والشبكة / Check pairing and network';
        });
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('ORION  /  الهاتف')),
    body: SafeArea(
      child: ListView(
        padding: const EdgeInsets.all(20),
        children: [
          const Text('اتصال محلي مشفّر للقراءة فقط • Read only'),
          const SizedBox(height: 20),
          if (pairing == null) ...[
            const Text('شغّل على الحاسوب مع عنوانه المحلي، ثم الصق سطر الاقتران الخاص بك.'),
            const SelectableText('python -m orion --mobile LAN_IP', textDirection: TextDirection.ltr),
            TextField(
              controller: input,
              obscureText: true,
              autocorrect: false,
              enableSuggestions: false,
              textDirection: TextDirection.ltr,
              decoration: const InputDecoration(labelText: 'Pairing / الاقتران'),
            ),
            FilledButton(
              onPressed: busy ? null : () => read('health'),
              child: const Text('اتصال / Connect'),
            ),
          ] else ...[
            Wrap(
              spacing: 8,
              children: [
                for (final entry
                    in const {
                      'tasks': 'المهام',
                      'due': 'المستحق',
                      'goals': 'الأهداف',
                      'health': 'الحالة',
                    }.entries)
                  OutlinedButton(
                    onPressed: busy ? null : () => read(entry.key),
                    child: Text(entry.value),
                  ),
              ],
            ),
            TextButton(
              onPressed:
                  busy
                      ? null
                      : () => setState(() {
                        pairing = null;
                        output = '';
                      }),
              child: const Text('قطع الاتصال / Disconnect'),
            ),
          ],
          const Divider(),
          SelectableText(output),
        ],
      ),
    ),
  );
}
