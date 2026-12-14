# System integration v0.2.1

The system layer is opt-in and read-only. The operator selects --system at startup.
It also requires the existing read capability and respects individual deny rules
and the system-wide deny rule ("denied_commands": ["system"]). Restricted sessions
cannot elevate it. System commands are not available to model proposals, direct
workflows, autonomous queue jobs or the JSON RPC adapter.

## Operating system and resources

    python -m pip install -e ".[system]"
    python -m orion --system --command system-info
    python -m orion --system --command hardware-info
    python -m orion --system --command system-metrics
    python -m orion --system --command network-status

Cross-platform OS and architecture information; Windows release/version when on
Windows. Hardware info reports CPU counts, volume size and optional physical cores
and total RAM. psutil supplies actual CPU (100 ms sample), available RAM and
interface-state counts. Network diagnostics are passive: no scan, packet transmission,
DNS query or assertion of internet access. No GPU/serial/USB enumeration.
The default installation remains dependency-free. psutil reference:
https://psutil.readthedocs.io/stable/

## Application catalog

applications and app-check NAME inspect a fixed catalog of executable names on PATH.
Not an installed-program inventory, and never launch an executable. A missing
PATH entry does not prove an application is uninstalled.

## Workspace

    python -m orion --system --workspace "C:/Users/YourName/ORION-Workspace"

Use an existing dedicated, absolute directory containing only documents intended
for ORION. files [PAGE], file-info NAME and file-read NAME support flat ASCII
filenames with spaces and .txt/.md/.csv only. No subdirectories, absolute paths,
traversal, NTFS alternate streams, reserved DOS names, symlinks, reparse points
or hardlinks. Listing scans up to 2000 entries; reads at most 16 KiB UTF-8 text.
Read-only: no creation, modification, deletion or execution. Metadata-only audit.
POSIX no-follow flag where available, file identity recheck and regular-file check.
This is not a sandbox against a malicious OS user concurrently replacing directory
components; use a dedicated trusted local directory, not network or shared storage.
Do not place secrets in the workspace.

## Notification and hardware adapter

notifications shows due reminders in the local console without acknowledging them.
Existing foreground reminder service remains usable. No native Windows toast,
background service or mobile push notification yet.

hardware-check NAME uses the read-only HardwareAdapter status contract and
SimulatedAdapter over existing device declarations. It explicitly reports
mode=simulation and connected=false. No real Modbus/MQTT/serial traffic,
sensor readings, PLC writes or ESP32 actuation. Live adapters need separate
hardware verification and an explicit permission model.

Schema v9 is unchanged. CI installs the optional system dependency and tests
Windows/Linux inspection, file restrictions, real metrics, policy and CLI.

Unavailable OS measurements return probe_error; missing optional dependencies return dependency_missing for resource and interface metrics.
