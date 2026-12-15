"""Fetch the Android OCR runtime and offline language packs, verifying pinned hashes."""
from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1] / "flutter_app/android/app"
LANG = "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/4.1.0/"
FILES = {
    "src/main/assets/ara.traineddata": (LANG + "ara.traineddata",
        "e3206d3dc87fd50c24a0fb9f01838615911d25168f4e64415244b67d2bb3e729"),
    "src/main/assets/eng.traineddata": (LANG + "eng.traineddata",
        "7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2"),
    "libs/ocr.aar": (
        "https://jitpack.io/cz/adaptech/tesseract4android/tesseract4android/4.8.0/tesseract4android-4.8.0.aar",
        "5bcff63c12baf46bfad9776292c93df62421cec3fe52eb62f03202f49bda8c34"),
}


def main():
    for name, (url, expected) in FILES.items():
        path = ROOT / name
        if path.is_file() and sha256(path.read_bytes()).hexdigest() == expected:
            continue
        with urlopen(url, timeout=90) as response:
            data = response.read(32 * 1024 * 1024)
        if sha256(data).hexdigest() != expected:
            raise ValueError(f"Unexpected contents for {name}")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


if __name__ == "__main__":
    main()
