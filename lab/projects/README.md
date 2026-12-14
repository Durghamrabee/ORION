# Engineering project workstreams

| Workstream | Status |
| --- | --- |
| Circuit calculations (DC, RC, LC) | Implemented deterministic first-pass formulas |
| Power electronics (ideal buck) | Implemented ideal duty-voltage calculation |
| Communications (Nyquist bound) | Implemented first-pass formula |
| Python coding review | Implemented non-executing AST syntax check and advisory coding profile |
| Symbolic math (SymPy) | Planned, not installed |
| Control systems (SciPy / python-control) | Planned |
| Circuit simulation (ngspice) | Planned |
| MATLAB/Simulink integration | Planned; requires owner installation |
| Lean 4 formal verification | Planned |
| PLC/ESP32 integration | Planned; simulation-first, no physical output control |

Each integration will require explicit input schema, bounded execution,
verification fixtures and separate approval for state-changing actions.
No model-generated code is executed by the lab.
