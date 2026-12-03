from __future__ import annotations

import os
import shutil
from pathlib import Path

from app.models import StorageMetrics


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
        mountinfo_path: str = "/proc/self/mountinfo",
    ) -> None:
        self.mount_path = mount_path
        self.host_label = host_label
        self.mountinfo_path = mountinfo_path

    def collect(self) -> StorageMetrics:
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
        )
