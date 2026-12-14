# Engineering & AI Lab — phase 1

Three fixed advisory profiles share the existing loopback Ollama transport.
General, coding and engineering prompts are selected explicitly, not routed
by an unconstrained model. The UI requires consent to transmit each prompt to
the local service. No model tools, network destinations, files, secrets, or
database records are injected. Replies are explicitly unverified text and are
never passed to the execution queue. The existing rule/mission systems remain
separate. Deny lab in local config with denied_commands: ["lab"].

The lab calculator has five bounded SI formulas: DC Ohm/power, first-order RC
time constant and cutoff, ideal buck voltage, ideal LC resonance, and Nyquist
lower bound. These idealized calculations do not replace circuit simulation,
component selection or engineering acceptance. Python syntax checks parse
the submitted source via ast.parse; code is never executed. A successful parse
is not evidence of correctness or security.

See [lab work area](../../lab/README.md) for model downloads, project roadmap
and optional local sanity benchmark. No model binaries or scientific toolchain
dependencies are bundled yet. The Flutter Lab dialog supports explicit role
selection, JSON SI inputs for offline formulas and pasted Python source.


## Phase 2 — scientific and simulation extensions

The source engineering extra adds bounded exact polynomial roots and normalized
second-order control analysis. The Lab dialog also exposes a pure PLC trace and
offline ESP32 JSON validation. The base installer does not bundle scientific
packages; use the source installation for these optional functions.
The ngspice fixture, MATLAB/Simulink demo and Lean project are explicit developer
workstreams, not callable from an LLM. See [project workstreams](../../lab/projects/README.md).
Engineering CI exercises real SymPy, SciPy/python-control, ngspice and Lean.
MATLAB licensing/Simulink and ESP32 hardware remain owner-side acceptance tasks.
