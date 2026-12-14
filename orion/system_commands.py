"""System commands are opt-in, read-only and excluded from model/workflow tools."""
from .contracts import Result, failure, page, offset_for
from .registry import name_ok
from .system import (APP_CATALOG, SystemUnavailable, SystemProbeError, system_info, hardware_info,
                     metrics, network_status, app_status)
from .hardware import SimulatedAdapter


def formatted(values):
    return Result(True,"\n".join(f"{key}={value}" for key,value in values.items()))


class SystemCommands:
    def _system_info(self,store,arg,usage):
        return failure(usage) if arg else formatted(system_info())

    def _hardware_info(self,store,arg,usage):
        if arg:
            return failure(usage)
        try:
            return formatted(hardware_info(self.memory.path.parent))
        except (SystemProbeError,OSError):
            return failure("Hardware measurement unavailable.","probe_error")

    def _system_metrics(self,store,arg,usage):
        if arg:
            return failure(usage)
        try:
            return formatted(metrics())
        except SystemUnavailable as exc:
            return failure(str(exc),"dependency_missing")
        except SystemProbeError as exc:
            return failure(str(exc),"probe_error")

    def _network_status(self,store,arg,usage):
        if arg:
            return failure(usage)
        try:
            return formatted(network_status())
        except SystemUnavailable as exc:
            return failure(str(exc),"dependency_missing")
        except SystemProbeError as exc:
            return failure(str(exc),"probe_error")

    def _applications(self,store,arg,usage):
        if arg:
            return failure(usage)
        return Result(True,"\n".join(f"{n}: {'found_on_path' if app_status(n) else 'not_found_on_path'}" for n in sorted(APP_CATALOG)))

    def _app_check(self,store,arg,usage):
        if arg not in APP_CATALOG:
            return failure(usage)
        return formatted({"application":arg,"found_on_path":str(app_status(arg)).lower(),"launched":"false"})

    def _files(self,store,arg,usage):
        if self.workspace is None:
            return failure("Select a workspace explicitly.","workspace_required")
        offset=offset_for(arg)
        if offset is None:
            return failure(usage)
        try:
            return Result(True,page(self.workspace.listing(offset)))
        except (OSError,ValueError):
            return failure("Workspace scan failed or exceeded its limit.","file_error")

    def _file_info(self,store,arg,usage):
        if self.workspace is None:
            return failure("Select a workspace explicitly.","workspace_required")
        try:
            return formatted({"name":arg,"bytes":self.workspace.info(arg)})
        except (OSError,ValueError):
            return failure("File unavailable or unsupported.","file_error")

    def _file_read(self,store,arg,usage):
        if self.workspace is None:
            return failure("Select a workspace explicitly.","workspace_required")
        try:
            return Result(True,self.workspace.read(arg))
        except (OSError,ValueError):
            return failure("File unavailable, non-UTF-8 or outside supported limits.","file_error")

    def _notifications(self,store,arg,usage):
        if arg:
            return failure(usage)
        if not self.allowed("due"):
            return failure("Reminder access denied.","permission_denied")
        result=self._due(store,"","due")
        return Result(result.ok,"Local console notifications:\n"+result.text,result.code)

    def _hardware_check(self,store,arg,usage):
        if not name_ok(arg):
            return failure(usage)
        if not self.allowed("device-show"):
            return failure("Device access denied.","permission_denied")
        row=store.db.execute("SELECT capabilities FROM devices WHERE name=?",(arg,)).fetchone()
        if not row:
            return failure("Device not found.","not_found")
        status=SimulatedAdapter().status(arg,tuple(row[0].split(",")))
        return formatted({"name":status.name,"mode":status.mode,"connected":str(status.connected).lower(),
                          "declared_capabilities":",".join(status.capabilities)})
