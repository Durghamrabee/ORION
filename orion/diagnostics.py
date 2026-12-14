"""Portable, dependency-free resource and runtime diagnostics."""
import os
import platform
import shutil
import time


def resources(path):
    disk = shutil.disk_usage(path.parent)
    return {
        "platform": platform.system(),
        "python": platform.python_version(),
        "logical_cpus": os.cpu_count() or 0,
        "disk_total_bytes": disk.total,
        "disk_free_bytes": disk.free,
        "process_cpu_seconds": round(time.process_time(), 3),
    }
