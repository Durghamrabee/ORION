"""Read-only adapter contract and clearly labelled simulated hardware status."""
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class HardwareStatus:
    name: str
    mode: str
    connected: bool
    capabilities: tuple[str,...]


class HardwareAdapter(Protocol):
    def status(self,name: str,capabilities: tuple[str,...]) -> HardwareStatus: ...


class SimulatedAdapter:
    """No sockets, serial ports, device writes or real sensor data."""
    def status(self,name,capabilities):
        return HardwareStatus(name,"simulation",False,tuple(sorted(capabilities)))
