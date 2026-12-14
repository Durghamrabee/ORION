# General-purpose engineering framework

Design rule: a project is a consumer or a fixture, never the scope of an engine.
The packaged engines are in [orion/engineering/engines](../../orion/engineering/engines/).

| Engine | Implemented generic contract | Limits |
| --- | --- | --- |
| PLC | Named Boolean inputs, ordered FBD-style blocks, scan traces, TON, CTU, reset-dominant latch, edge detector, declared mutual exclusion checks | No IEC 61131-3 parser, vendor project import, download or hardware actuation |
| Numerical | Exact square integer-coefficient linear systems; one-sided DFT | Bounded matrix/sample sizes; not a MATLAB language interpreter |
| Circuits | Arbitrary bounded resistor networks with fixed node voltages, exact nodal solve and KCL check | DC only; no transistor, AC, transient or arbitrary SPICE netlist |
| Control | User-defined proper continuous-time SISO transfer functions; poles and sampled step response | Optional scientific extra; no nonlinear, MIMO or controller synthesis yet |
| Embedded | User-defined typed telemetry schema, numeric bounds and Boolean fields | Offline JSON; no serial, network or firmware upload |
| Formal | Exhaustive equivalence of combinational Boolean block graphs and a counterexample | Up to eight inputs; Lean checks reference semantics in developer CI |
| MATLAB / Simulink | Reusable numerical linear-system and transfer-model functions in source work area | Licensed operator-side execution, not yet runtime verified |

## Interface

Existing trusted local RPC policy applies; invoke method engineering-engine with
operation and inputs. The lab-catalog reply exposes engine IDs and field names.
Flutter includes editable input templates for all seven operations. The
engines never evaluate submitted expressions or scripts, execute model-generated
code or control real hardware. The old traffic, RC, divider and ESP32 examples
remain for regression and compatibility; they are not the general engine API.

PLC is an educational discrete scan interpreter: blocks must be declared in
topological order, references are named, state is initialized at each new
simulation, and stateful blocks retain state during that simulation. Interlock
violations are reported, not suppressed. This is not certified safety logic.
All numerical and circuit assumptions must be checked before physical design.

## Development and verification

The general engine suite uses diverse motor/latch, pump/counter, resistor
bridge, signal, algebra and equivalence fixtures. Engineering CI installs
scientific dependencies and checks the general regression suite. Lean
reference models cover generic latch/edge, timer/reset, counter/reset and
Boolean properties; generated examples compare actual Python traces against
Lean. These do not prove arbitrary Python source or vendor hardware.

The installer still omits optional scientific dependencies. Licensed MATLAB,
Simulink and vendor PLC/embedded toolchains require separate installation and
acceptance. Future engine work: standard LD/FBD/ST import/export, SPICE
netlist generation for allowlisted typed components and external analysis,
MIMO/discrete systems, general symbolic algebra and device protocol adapters
with explicit permission gates.
