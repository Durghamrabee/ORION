"""Optional authenticated encryption for a separate note namespace.

Keys remain outside SQLite. Names and access metadata are not encrypted.
"""
import argparse
import os
from pathlib import Path


class VaultError(ValueError):
    pass


def _fernet():
    try:
        from cryptography.fernet import Fernet, InvalidToken
    except ImportError as exc:
        raise VaultError("Install the optional vault dependency.") from exc
    return Fernet, InvalidToken


class Vault:
    def __init__(self, key):
        Fernet, self.invalid_token = _fernet()
        try:
            self.cipher = Fernet(key)
        except (ValueError, TypeError) as exc:
            raise VaultError("Invalid vault key.") from exc

    @classmethod
    def from_file(cls, path):
        with Path(path).open("rb") as stream:
            key = stream.read(129).strip()
        if len(key) != 44:
            raise VaultError("Invalid vault key file.")
        return cls(key)

    def seal(self, name, value):
        # Bind ciphertext to the exact name to detect swapped records.
        return self.cipher.encrypt((name + "\x00" + value).encode("utf-8"))

    def unseal(self, name, token):
        try:
            value = self.cipher.decrypt(token).decode("utf-8")
            prefix = name + "\x00"
            if not value.startswith(prefix):
                raise VaultError("Vault record mismatch.")
            return value[len(prefix):]
        except (self.invalid_token, UnicodeError, TypeError) as exc:
            raise VaultError("Cannot decrypt vault record.") from exc


def generate_key(path):
    Fernet, _ = _fernet()
    fd = os.open(Path(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(Fernet.generate_key() + b"\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Create a new ORION vault key file")
    parser.add_argument("path", type=Path)
    args = parser.parse_args(argv)
    try:
        generate_key(args.path)
    except (OSError, VaultError):
        parser.exit(1, "Cannot create key file. Check dependency, path and permissions.\n")
    print("Key created. Keep it private and back it up separately.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
