"""Explicit short-lived, read-only LAN companion. Pinned TLS and a session token."""

from datetime import datetime, timedelta, timezone
import hmac
import ipaddress
import json
from pathlib import Path
import secrets
import socket
import ssl
from tempfile import TemporaryDirectory
import time

VIEWS = frozenset({"tasks", "due", "goals", "health"})
LAN = tuple(map(ipaddress.ip_network, ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "127.0.0.0/8")))


def tls_context(host):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec

    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "ORION companion")])
    now = datetime.now(timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=1))
        .not_valid_after(now + timedelta(minutes=16))
        .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address(host))]), False)
        .sign(key, hashes.SHA256())
    )
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    with TemporaryDirectory() as folder:
        path = Path(folder) / "session.pem"
        pem = serialization.Encoding.PEM
        path.write_bytes(
            key.private_bytes(pem, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
            + cert.public_bytes(pem)
        )
        context.load_cert_chain(path)
    return context, cert.fingerprint(hashes.SHA256()).hex()


def view(core, request, token):
    if (
        not isinstance(request, dict)
        or set(request) != {"token", "view"}
        or not isinstance(request["token"], str)
        or not request["token"].isascii()
        or not hmac.compare_digest(request["token"], token)
        or not core.policy.allows("mobile", "read")
        or not isinstance(request["view"], str)
        or request["view"] not in VIEWS
    ):
        return {"ok": False, "text": "Denied"}
    result = core.execute(request["view"])
    return {"ok": result.ok, "text": result.text}


def serve(core, host, *, announce=print, duration=900, port=47473):
    address = ipaddress.IPv4Address(host)
    if not any(address in network for network in LAN) or not core.policy.allows("mobile", "read"):
        raise ValueError("Choose a local IPv4 address with read permission")
    reader = core.restricted(core.policy.restrict({"read"}))
    context, pin = tls_context(host)
    token = secrets.token_urlsafe(32)
    with socket.socket() as listener:
        listener.bind((host, port))
        listener.listen(4)
        listener.settimeout(1)
        deadline = time.monotonic() + duration
        announce(f"{host}:{listener.getsockname()[1]} {pin} {token}")
        while time.monotonic() < deadline:
            try:
                conn, peer = listener.accept()
                with conn:
                    if not any(ipaddress.ip_address(peer[0]) in net for net in LAN):
                        continue
                    conn.settimeout(4)
                    with context.wrap_socket(conn, server_side=True) as channel:
                        raw = b""
                        until = min(deadline, time.monotonic() + 4)
                        while len(raw) <= 512 and b"\n" not in raw and time.monotonic() < until:
                            channel.settimeout(max(0.001, until - time.monotonic()))
                            block = channel.recv(513 - len(raw))
                            if not block:
                                break
                            raw += block
                        if not raw.endswith(b"\n") or len(raw) > 512 or time.monotonic() >= until:
                            continue
                        reply = view(reader, json.loads(raw), token)
                        channel.sendall(json.dumps(reply).encode("ascii") + b"\n")
            except (OSError, ValueError, RecursionError):
                continue
