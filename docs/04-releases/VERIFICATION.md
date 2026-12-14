# Verified repository baseline — 1.0.0 RC1

The reorganized source commit [79958ba17a304e044cfe69a5b9d23e8c97353fe6](https://github.com/Durghamrabee/ORION/commit/79958ba17a304e044cfe69a5b9d23e8c97353fe6)
passed all automated jobs on 14 December 2026.

| Gate | Recorded result |
| --- | --- |
| Repository structure and local documentation links | Passed |
| Python 3.10 and 3.12, Windows and Linux | All four jobs passed |
| Python regression inventory | 205 test cases per environment; platform-specific skips |
| Core/cognitive benchmarks | Passed |
| Python wheel/sdist build and fresh wheel install | Passed |
| Flutter analysis, widget tests and Python IPC | Passed |
| Windows x64 release build and runtime file verification | Passed |

## Published baseline artifacts

These links point to that exact verified commit, not automatically to later edits.
GitHub authentication is required and artifacts expire on 14 March 2027.

| Artifact | Size in bytes | Download |
| --- | ---: | --- |
| ORION-Flutter-Windows | 11256951 | [Windows ZIP](https://github.com/Durghamrabee/ORION/actions/runs/49263248938/artifacts/16738942830) |
| ORION-1.0.0rc1-python-packages | 169182 | [Python packages](https://github.com/Durghamrabee/ORION/actions/runs/49263249255/artifacts/16738802800) |

Windows ZIP SHA-256 reported by GitHub:
`d1c12a62ae8ab32030bcf75ca31cb08066c6a197dfea25315c4d3182eb30268e`

Python packages ZIP SHA-256 reported by GitHub:
`f864d708c8320e8fbcb8459edd46d25926994d7429c076c4d2dd0b4841f0b71c`

[Core run](https://github.com/Durghamrabee/ORION/actions/runs/49263249255) /
[Flutter run](https://github.com/Durghamrabee/ORION/actions/runs/49263248938).

## Pending owner acceptance

The automated build does not verify a physical microphone, speakers, screen,
Arabic speech model, Tesseract language packs or real application launches
on the owner's PC. Follow the [acceptance checklist](RELEASE_CHECKLIST.md).
Flutter requires the separately installed Python core. No remote mobile
transport or physical device control is included. The release remains RC1.

Subsequent documentation and packaging changes require their own CI evidence.
