from __future__ import annotations

import os
import time
from pathlib import Path

import psutil

from app.models import CpuMetrics, HostMetrics, LoadAverage, MemoryMetrics, SwapMetrics

PREFERRED_HWMON_NAMES = ("coretemp", "k10temp", "zenpower", "cpu_thermal", "acpitz")
PREFERRED_THERMAL_TYPES = ("x86_pkg_temp", "coretemp", "cpu-thermal", "acpitz")


def _read_text(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8", errors="ignore").strip()
    except OSError:
        return None


def _parse_temp_millideg(raw: str | None) -> float | None:
    if not raw:
        return None
    try:
        value = float(raw)
    except ValueError:
        return None
    celsius = value / 1000.0 if value > 200.0 else value
    if celsius <= 0.0 or celsius > 130.0:
        return None
    return round(celsius, 1)


def read_cpu_temperature(sys_path: str) -> tuple[float | None, str | None]:
    """Read host CPU temperature directly from /host/sys since psutil ignores PROCFS_PATH for /sys."""
    base = Path(sys_path)
    if not base.is_dir():
        return None, None

    hwmon_candidates: list[tuple[int, float, str]] = []
    hwmon_root = base / "class" / "hwmon"
    if hwmon_root.is_dir():
        for device in sorted(hwmon_root.iterdir()):
            name = (_read_text(device / "name") or device.name).lower()
            priority = (
                PREFERRED_HWMON_NAMES.index(name)
                if name in PREFERRED_HWMON_NAMES
                else len(PREFERRED_HWMON_NAMES)
            )
            temps: list[float] = []
            for temp_input in sorted(device.glob("temp*_input")):
                temp = _parse_temp_millideg(_read_text(temp_input))
                if temp is not None:
                    temps.append(temp)
            if temps:
                # Use highest package/core reading so thermal throttling risk is never understated.
                hwmon_candidates.append((priority, max(temps), name))

    if hwmon_candidates:
        hwmon_candidates.sort(key=lambda item: item[0])
        _, temp_c, source = hwmon_candidates[0]
        return temp_c, source

    thermal_candidates: list[tuple[int, float, str]] = []
    thermal_root = base / "class" / "thermal"
    if thermal_root.is_dir():
        for zone in sorted(thermal_root.glob("thermal_zone*")):
            zone_type = (_read_text(zone / "type") or zone.name).lower()
            temp = _parse_temp_millideg(_read_text(zone / "temp"))
            if temp is None:
                continue
            priority = (
                PREFERRED_THERMAL_TYPES.index(zone_type)
                if zone_type in PREFERRED_THERMAL_TYPES
                else len(PREFERRED_THERMAL_TYPES)
            )
            thermal_candidates.append((priority, temp, zone_type))

    if thermal_candidates:
        thermal_candidates.sort(key=lambda item: item[0])
        _, temp_c, source = thermal_candidates[0]
        return temp_c, source

    return None, None


def read_host_uptime(proc_path: str) -> int:
    raw = _read_text(Path(proc_path) / "uptime")
    if raw:
        try:
            return max(0, int(float(raw.split()[0])))
        except (ValueError, IndexError):
            pass
    return max(0, int(time.time() - psutil.boot_time()))


def read_load_average(proc_path: str) -> LoadAverage:
    raw = _read_text(Path(proc_path) / "loadavg")
    if raw:
        parts = raw.split()
        if len(parts) >= 3:
            try:
                return LoadAverage(
                    **{
                        "1m": round(float(parts[0]), 2),
                        "5m": round(float(parts[1]), 2),
                        "15m": round(float(parts[2]), 2),
                    }
                )
            except ValueError:
                pass
    try:
        m1, m5, m15 = os.getloadavg()
        return LoadAverage(**{"1m": round(m1, 2), "5m": round(m5, 2), "15m": round(m15, 2)})
    except (AttributeError, OSError):
        return LoadAverage(**{"1m": 0.0, "5m": 0.0, "15m": 0.0})


class HostCollector:
    def __init__(self, proc_path: str, sys_path: str) -> None:
        self.proc_path = proc_path
        self.sys_path = sys_path
        self._configure_procfs()
        # Prime psutil's non-blocking CPU delta counter.
        psutil.cpu_percent(interval=None)

    def _configure_procfs(self) -> None:
        if os.name == "posix" and (Path(self.proc_path) / "stat").is_file():
            psutil.PROCFS_PATH = self.proc_path

    def collect(self) -> HostMetrics:
        cpu_percent = round(float(psutil.cpu_percent(interval=None)), 1)
        cores = psutil.cpu_count(logical=True) or 1
        temp_c, temp_source = read_cpu_temperature(self.sys_path)
        load_avg = read_load_average(self.proc_path)

        vm = psutil.virtual_memory()
        used_mem = max(0, int(vm.total - vm.available))
        mem_percent = round((used_mem / vm.total) * 100.0, 1) if vm.total > 0 else 0.0

        try:
            sm = psutil.swap_memory()
            swap_total = int(sm.total)
            swap_used = int(sm.used)
            swap_percent = round(float(sm.percent), 1) if sm.total > 0 else 0.0
        except (RuntimeError, OSError):
            swap_total = 0
            swap_used = 0
            swap_percent = 0.0

        return HostMetrics(
            cpu=CpuMetrics(
                percent=cpu_percent,
                cores=cores,
                temperature_c=temp_c,
                temp_source=temp_source,
                load_avg=load_avg,
            ),
            memory=MemoryMetrics(
                total_bytes=int(vm.total),
                used_bytes=used_mem,
                available_bytes=int(vm.available),
                percent=mem_percent,
            ),
            swap=SwapMetrics(
                total_bytes=swap_total,
                used_bytes=swap_used,
                percent=swap_percent,
            ),
            uptime_seconds=read_host_uptime(self.proc_path),
        )
