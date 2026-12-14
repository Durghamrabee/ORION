# Engineering examples and operator workstreams

These are fixtures and examples, not restrictions on the [general-purpose engines](../../docs/02-architecture/general-engineering.md).

| Workstream | Implementation |
| --- | --- |
| Circuit calculations (DC, RC, LC) | Deterministic formulas |
| Power electronics (ideal buck) | Ideal duty-voltage formula |
| Communications (Nyquist bound) | Deterministic lower bound |
| Python coding review | Non-executing AST checker and advisory profile |
| Symbolic math | SymPy exact linear/quadratic roots and substitution check |
| Control systems | python-control/SciPy ideal second-order step response and poles |
| SPICE simulation | [Fixed divider operating-point fixture](spice/run_divider.py) |
| MATLAB/Simulink | [RC demo](matlab/orion_rc_demo.m) and [local batch runner](matlab/run_demo.py) |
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
dependencies rather than attempting installation. External simulations and
Lean run only via explicit developer commands, not model-generated code.
No PLC output control, ESP32 flashing, or physical-device validation.

Reusable licensed MATLAB functions: `orion_linear_system(A,b)` and `orion_transfer_model(num,den,stopTime)` in the matlab directory. They require local acceptance.
