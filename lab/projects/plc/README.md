# PLC simulation

The two-direction traffic phase model uses A green → A yellow → all-red →
B green → B yellow → all-red. Disabled simulation produces both red. Timing is
integer seconds; no hardware addresses, download, Modbus writes or actuator I/O.
In the Flutter Lab, choose PLC traffic simulation and enter the bounded JSON
parameters. The Python tests check transitions and mutual exclusion over cycles.
The Lean model proves an abstract phase-output invariant, not deployment safety.
Hardware implementation in Zelio or Delta PLC requires separate wiring,
interlocks and acceptance testing.
