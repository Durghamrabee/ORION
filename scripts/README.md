# Operational scripts

Windows implementation files are under windows/. The root .cmd entry points
delegate to these scripts for backward compatibility.

| Order | Script | Purpose |
| --- | --- | --- |
| 01 | [Setup](windows/Setup-ORION.cmd) | Create venv and install Python package |
| 02 | [Check](windows/Check-ORION.cmd) | Inspect dependency readiness |
| 03 | [Start](windows/Start-ORION.cmd) | Run Tk interface |
| 04 | [Full](windows/Start-ORION-Full.cmd) | Enable optional voice/desktop/vision |
| 05 | [Flutter](windows/Start-ORION-Flutter.cmd) | Generate runner and run Flutter development |
| 06 | [Launch](windows/Launch-ORION.cmd) | Run compiled Flutter artifact; copied to distribution by CI |

The last launcher is intended for the extracted build, not the source directory.
See [installation guide](../docs/01-getting-started/START_AR.md) and
[Flutter guide](../docs/01-getting-started/FLUTTER.md).
