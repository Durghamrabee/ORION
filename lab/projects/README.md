# Engineering project workstreams

| Workstream | Implementation |
| --- | --- |
| Circuit calculations (DC, RC, LC) | Deterministic formulas |
| Power electronics (ideal buck) | Ideal duty-voltage formula |
| Communications (Nyquist bound) | Deterministic lower bound |
| Python coding review | Non-executing AST checker and advisory profile |
| Symbolic math | SymPy exact linear/quadratic roots and substitution check |
| Control systems | python-control/SciPy ideal second-order step response and poles |
| SPICE simulation | [Fixed divider operating-point fixture](spice/run_divider.py) |
| MATLAB/Simulink | [RC demo](../../orion/engineering/orion_rc_demo.m) and [local batch runner](matlab/run_demo.py) |
| Lean 4 | [Abstract interlock theorems](lean/OrionVerification.lean) |
| PLC | [Two-direction discrete simulation](plc/README.md) |
| ESP32 | [Read-only telemetry sketch and parser](esp32/README.md) |

## Verification commands

From the source checkout with Python 3.12:
`python -m pip install -e ".[engineering]"`.
Then `python -m unittest discover -s tests -p test_engineering_extensions.py -v`.
Install ngspice separately; run `python lab/projects/spice/run_divider.py`.
Licensed MATLAB and Simulink are required for `python lab/projects/matlab/run_demo.py`.
For Lean, install elan, enter lab/projects/lean and run `lake build`.
ESP32 sketch compilation/upload is an owner task with Arduino tooling.
The scientific packages are optional in the source installation; the base
Windows installer does not contain them. The Flutter lab reports missing
dependencies rather than attempting installation. The lab can start fixed external simulations after explicit confirmation.
Lean runs through developer commands and CI.
No PLC output control, ESP32 flashing, or physical-device validation.
