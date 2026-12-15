import 'dart:convert';
import 'dart:io';

import 'package:crypto/crypto.dart';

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
    if (address.length != 2 ||
        ip == null ||
        ip.type != InternetAddressType.IPv4) {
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

  bool matches(X509Certificate cert) =>
      sha256.convert(cert.der).toString() == pin;

  Future<String> read(String view) => _request({'view': view});
  Future<String> sendTask(String id, String title) =>
      _request({'view': 'import-task', 'id': id, 'title': title});

  Future<String> _request(Map<String, String> fields) async {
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
      socket.writeln(jsonEncode({'token': token, ...fields}));
      await socket.flush();
      final bytes = <int>[];
      await for (final chunk in socket.timeout(const Duration(seconds: 8))) {
        if (bytes.length + chunk.length > 512 * 1024)
          throw const FormatException();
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
