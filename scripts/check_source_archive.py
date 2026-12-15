"""Verify that a freshly built sdist preserves the organized source tree."""
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    archives = list((ROOT / "dist").glob("*.tar.gz"))
    if len(archives) != 1:
        raise SystemExit("Expected exactly one freshly built source archive.")
    expected = {"README.md", "MANIFEST.in", "pyproject.toml", "config.example.json"}
    expected.update(p.relative_to(ROOT).as_posix() for p in ROOT.glob("*.cmd"))
    for folder, patterns in (
        ("docs", ("*.md",)),
        ("tests", ("*.py", "*.md")),
        ("benchmarks", ("*.py", "*.md")),
        ("scripts", ("*.py", "*.cmd", "*.md")),
        ("installer", ("*.iss", "*.ps1", "*.py", "*.md")),
        ("orion", ("*.py", "*.m", "README.md")),
        ("lab", ("*.py", "*.md", "*.ps1", "*.m", "*.lean", "*.toml", "*.ino", "lean-toolchain")),
        ("flutter_app/android/app", ("build.gradle.kts","src/main/assets/LICENSE","src/main/assets/NOTICE","src/androidTest/java/local/orion/orion_desktop/*.java","src/main/AndroidManifest.xml","src/main/java/local/orion/orion_desktop/*.java","src/main/res/drawable/orion.xml")),
        ("flutter_app/lib", ("*.dart",)),
        ("flutter_app/test", ("*.dart",)),
        (".github/workflows", ("*.yml",)),
    ):
        for pattern in patterns:
            expected.update(p.relative_to(ROOT).as_posix()
                            for p in (ROOT / folder).rglob(pattern) if p.is_file())
    expected.update("flutter_app/" + name for name in
                    ("README.md", "pubspec.lock", "pubspec.yaml", "analysis_options.yaml", ".gitignore"))
    with tarfile.open(archives[0], "r:gz") as archive:
        actual = {m.name.split("/", 1)[1] for m in archive.getmembers()
                  if m.isfile() and "/" in m.name}
    missing = sorted(expected - actual)
    if missing:
        raise SystemExit("Source archive missing:\n" + "\n".join(missing))
    print(f"Source archive completeness: OK ({len(expected)} required files).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
