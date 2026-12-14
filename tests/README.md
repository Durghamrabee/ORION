# Python test suites

The suite order follows the software layers. Optional integrations run when their extras are installed.

| Directory | Coverage |
| --- | --- |
| suite_01_foundation | Commands, persistence, platform and reliability |
| suite_02_intelligence | Cognition, strategy and executive planning |
| suite_03_runtime | Queue, scheduling, expansion, runtime and supervisor |
| suite_04_integration | System, workspace, Tk and desktop RPC |
| suite_05_release | Dependency doctor and release readiness |

Run all suites from the root:

    python -m unittest discover -s tests -v

Run a single suite:

    python -m unittest discover -s tests/suite_02_intelligence -v

The CI virtual display check discovers test_interface.py recursively.
Flutter tests remain in flutter_app/test.
