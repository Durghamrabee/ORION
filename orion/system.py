"""Opt-in local system inspection. No process launch, network requests or OS changes."""
import os
import platform
import shutil
from types import MappingProxyType

APP_CATALOG=MappingProxyType({
    "python":("python","python3"),
    "git":("git",),
    "vscode":("code",),
    "ollama":("ollama",),
    "notepad":("notepad.exe",),
    "powershell":("pwsh","powershell.exe"),
})
SYSTEM_COMMANDS=frozenset({"system-info","hardware-info","system-metrics","network-status",
                          "applications","app-check","files","file-info","file-read",
                          "notifications","hardware-check"})


class SystemUnavailable(ValueError):
    pass


class SystemProbeError(ValueError):
    pass


def psutil_backend():
    try:
        import psutil
    except ImportError as exc:
        raise SystemUnavailable("Install the optional system dependency: pip install -e '.[system]'") from exc
    return psutil


def system_info():
    data={"os":platform.system(),"release":platform.release(),"machine":platform.machine(),
          "python":platform.python_version()}
    if data["os"]=="Windows":
        release,version,service_pack,kind=platform.win32_ver()
        data.update({"windows_release":release,"windows_version":version})
    return data


def hardware_info(root):
    disk=shutil.disk_usage(root)
    result={"logical_cpus":os.cpu_count() or 0,"architecture":platform.machine(),
            "volume_total_bytes":disk.total,"volume_free_bytes":disk.free}
    try:
        ps=psutil_backend()
    except SystemUnavailable:
        return result
    try:
        result["physical_cores"]=ps.cpu_count(logical=False)
        result["ram_total_bytes"]=ps.virtual_memory().total
    except (ps.Error,OSError):
        raise SystemProbeError("Hardware measurement unavailable.") from None
    return result


def gpu_usage():
    # NVML only. Leave unavailable sensors unknown.
    try:
        import pynvml as nv
    except ImportError:
        return {}
    try:
        nv.nvmlInit()
        try:
            loads=[nv.nvmlDeviceGetUtilizationRates(nv.nvmlDeviceGetHandleByIndex(i)).gpu
                   for i in range(nv.nvmlDeviceGetCount())]
            return {"gpu_percent":max(loads)} if loads else {}
        finally:
            nv.nvmlShutdown()
    except (nv.NVMLError, OSError):
        return {}


def metrics():
    ps=psutil_backend()
    # A short measured interval avoids the meaningless first nonblocking sample.
    try:
        cpu=ps.cpu_percent(interval=0.1)
        ram=ps.virtual_memory()
    except (ps.Error,OSError):
        raise SystemProbeError("Resource measurement unavailable.") from None
    return {"cpu_percent":cpu,"ram_percent":ram.percent,"ram_total_bytes":ram.total,
            "ram_available_bytes":ram.available, **gpu_usage()}


def network_status():
    ps=psutil_backend()
    try:
        states=ps.net_if_stats()
    except (ps.Error,OSError):
        raise SystemProbeError("Interface state unavailable.") from None
    # Passive local interface inventory; does not prove internet reachability.
    return {"interfaces":len(states),"interfaces_up":sum(bool(s.isup) for s in states.values()),
            "internet_reachability":"not_tested"}


def app_status(name):
    if name not in APP_CATALOG:
        raise ValueError("Unknown catalog application")
    return any(shutil.which(exe) is not None for exe in APP_CATALOG[name])
