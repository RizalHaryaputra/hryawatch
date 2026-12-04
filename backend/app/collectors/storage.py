from __future__ import annotations

import os
import shutil
from pathlib import Path

from app.models import DriveTemperature, RootfsMetrics, StorageMetrics

DRIVE_HWMON_NAMES = ("drivetemp", "nvme")


def _read_text(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8", errors="ignore").strip()
    except OSError:
        return None


def read_drive_temperatures(sys_path: str) -> list[DriveTemperature]:
    """Read drive temperatures from /host/sys/class/hwmon (drivetemp / nvme)."""
    hwmon_root = Path(sys_path) / "class" / "hwmon"
    if not hwmon_root.is_dir():
        return []

    results: list[DriveTemperature] = []
    for device in sorted(hwmon_root.iterdir()):
        name = (_read_text(device / "name") or "").lower()
        if not name or not any(name.startswith(prefix) for prefix in DRIVE_HWMON_NAMES):
            continue

        model = _read_text(device / "device" / "model")
        for temp_input in sorted(device.glob("temp*_input")):
            raw = _read_text(temp_input)
            if not raw:
                continue
            try:
                value = float(raw)
            except ValueError:
                continue
            celsius = round(value / 1000.0 if value > 200.0 else value, 1)
            if celsius <= 0.0 or celsius > 120.0:
                continue

            prefix = temp_input.name.removesuffix("_input")
            label_text = _read_text(device / f"{prefix}_label")
            label = model or label_text or name
            results.append(DriveTemperature(label=label, temperature_c=celsius))
            break
    return results


def read_rootfs_usage(root_path: str = "/") -> RootfsMetrics | None:
    try:
        usage = shutil.disk_usage(root_path)
    except OSError:
        return None
    percent = round((usage.used / usage.total) * 100.0, 1) if usage.total > 0 else 0.0
    return RootfsMetrics(
        mount_point="/",
        total_bytes=int(usage.total),
        used_bytes=int(usage.used),
        free_bytes=int(usage.free),
        percent=percent,
    )


def is_path_mounted(target_path: str, mountinfo_path: str = "/proc/self/mountinfo") -> bool:
    """Verify mount_path is a real mount in Linux containers, even when sharing the host's root disk."""
    target = Path(target_path)
    if not target.exists():
        return False

    if os.name != "posix":
        return target.is_dir()

    resolved = os.path.normpath(str(target))
    mountinfo = Path(mountinfo_path)
    if mountinfo.is_file():
        try:
            for line in mountinfo.read_text(encoding="utf-8", errors="ignore").splitlines():
                fields = line.split()
                if len(fields) >= 5:
                    mount_point = fields[4].replace("\\040", " ")
                    if os.path.normpath(mount_point) == resolved:
                        return True
            return False
        except OSError:
            pass

    try:
        return target.stat().st_dev != Path("/").stat().st_dev
    except OSError:
        return False


class StorageCollector:
    def __init__(
        self,
        mount_path: str,
        host_label: str,
        sys_path: str = "/host/sys",
        mountinfo_path: str = "/proc/self/mountinfo",
    ) -> None:
        self.mount_path = mount_path
        self.host_label = host_label
        self.sys_path = sys_path
        self.mountinfo_path = mountinfo_path

    def collect(self) -> StorageMetrics:
        rootfs = read_rootfs_usage("/")
        drive_temps = read_drive_temperatures(self.sys_path)
        target = Path(self.mount_path)
        if not target.exists():
            return StorageMetrics(
                mount_point=self.mount_path,
                host_path=self.host_label,
                mounted=False,
                total_bytes=0,
                used_bytes=0,
                free_bytes=0,
                percent=0.0,
                error=f"Mount path {self.mount_path} not found",
                rootfs=rootfs,
                drive_temps=drive_temps,
            )

        mounted = is_path_mounted(self.mount_path, self.mountinfo_path)
        try:
            usage = shutil.disk_usage(self.mount_path)
        except OSError as exc:
            return StorageMetrics(
                mount_point=self.mount_path,
                host_path=self.host_label,
                mounted=False,
                total_bytes=0,
                used_bytes=0,
                free_bytes=0,
                percent=0.0,
                error=str(exc),
                rootfs=rootfs,
                drive_temps=drive_temps,
            )

        percent = round((usage.used / usage.total) * 100.0, 1) if usage.total > 0 else 0.0
        return StorageMetrics(
            mount_point=self.mount_path,
            host_path=self.host_label,
            mounted=mounted,
            total_bytes=int(usage.total),
            used_bytes=int(usage.used),
            free_bytes=int(usage.free),
            percent=percent,
            error=None if mounted else f"{self.host_label} is not mounted into {self.mount_path}",
            rootfs=rootfs,
            drive_temps=drive_temps,
        )
