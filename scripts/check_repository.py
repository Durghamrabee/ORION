"""Validate local Markdown link targets and the organized test/launcher layout."""
import re
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def main():
    problems=[]
    docs=[ROOT/"README.md",*ROOT.glob("docs/**/*.md")]
    docs += [ROOT/folder/"README.md" for folder in ("orion","flutter_app","scripts","tests","benchmarks")]
    for path in docs:
        if not path.is_file():
            problems.append(f"Missing index: {path.relative_to(ROOT)}")
            continue
        for target in re.findall(r"\]\(([^)\s]+)\)",path.read_text(encoding="utf-8")):
            if "://" in target or target.startswith(("#","mailto:")):
                continue
            destination=target.split("#",1)[0]
            if destination and not (path.parent/destination).exists():
                problems.append(f"{path.relative_to(ROOT)}: missing {target}")
    suites=("suite_01_foundation","suite_02_intelligence","suite_03_runtime",
            "suite_04_integration","suite_05_release")
    for suite in suites:
        folder=ROOT/"tests"/suite
        if not (folder/"__init__.py").is_file() or not list(folder.glob("test_*.py")):
            problems.append(f"Incomplete test suite: {suite}")
    for name in ("Setup-ORION.cmd","Start-ORION.cmd","Start-ORION-Full.cmd",
                 "Start-ORION-Flutter.cmd","Check-ORION.cmd"):
        launcher=ROOT/name
        implementation=ROOT/"scripts"/"windows"/name
        if not launcher.is_file() or not implementation.is_file():
            problems.append(f"Missing launcher pair: {name}")
        elif "scripts\\windows\\"+name not in launcher.read_text(encoding="utf-8"):
            problems.append(f"Incorrect launcher delegate: {name}")
    if problems:
        print("\n".join(problems))
        return 1
    print("Repository structure and local documentation links: OK")
    return 0


if __name__=="__main__":
    raise SystemExit(main())
