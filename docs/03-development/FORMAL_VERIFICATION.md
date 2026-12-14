# Formal verification scope

Lean models policy restriction, risk classification, approval gates, mission
states, rollback, replay, integer engineering formulas and traffic interlocks.
These models assume correct cryptographic checks, OS and database behavior.
They are not a semantic proof of Python, Dart, SQLite or native hardware.

The formal CI job classifies and hashes every tracked file, checks Python AST,
JSON and TOML, rejects incomplete proof declarations, initializes Lake and
compiles the Lean model. It generates decidable Lean examples from real Python
policy, risk, PLC and selected calculation outputs. Finite conformance samples
do not establish whole-program equivalence. Other files require their respective
runtime, build or physical acceptance tests.

The inventory and generated obligations are published as CI artifacts after
successful verification. MATLAB licensing, ESP32, real models and native devices
remain separate acceptance work.

The general PLC engine adds independent reference models for reset-dominant latches, rising edges, timer and counter reset semantics, plus Boolean laws and generated conformance checks. The traffic model remains a fixture.
