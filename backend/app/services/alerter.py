from __future__ import annotations

import asyncio
import json
import logging
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone
from typing import Callable

from app.config import Settings
from app.models import MetricsSnapshot

logger = logging.getLogger("hryawatch.alerter")

RAM_CONSECUTIVE_REQUIRED = 3
THERMAL_CONSECUTIVE_REQUIRED = 3
NAS_CONSECUTIVE_REQUIRED = 2
RECOVERY_HYSTERESIS = 5.0
DOWN_CONTAINER_STATUSES = frozenset({"exited", "dead"})


def _format_uptime(seconds: int) -> str:
    total = max(0, int(seconds))
    days, rem = divmod(total, 86400)
    hours, rem = divmod(rem, 3600)
    minutes = rem // 60
    if days > 0:
        return f"{days}d {hours}h"
    if hours > 0:
        return f"{hours}h {minutes}m"
    return f"{minutes}m"


def _send_telegram_message(bot_token: str, chat_id: str, text: str) -> None:
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = json.dumps({"chat_id": chat_id, "text": text}).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            resp.read()
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        logger.warning("Telegram alert delivery failed: %s", exc)


class _ThresholdWatcher:
    """Debounced threshold watcher with cooldown and hysteresis recovery."""

    def __init__(self, consecutive_required: int, recovery_hysteresis: float) -> None:
        self.consecutive_required = consecutive_required
        self.recovery_hysteresis = recovery_hysteresis
        self.streak = 0
        self.active = False
        self.last_alert_at = 0.0

    def check(self, value: float, threshold: float, now: float, cooldown: int) -> str | None:
        if value >= threshold:
            self.streak += 1
            cooldown_elapsed = (now - self.last_alert_at) >= cooldown
            if self.streak >= self.consecutive_required and (not self.active or cooldown_elapsed):
                self.active = True
                self.last_alert_at = now
                return "trigger"
            return None

        self.streak = 0
        if self.active and value <= max(0.0, threshold - self.recovery_hysteresis):
            self.active = False
            return "recover"
        return None


class TelegramAlerter:
    def __init__(
        self,
        settings: Settings,
        sender: Callable[[str], None] | None = None,
        clock: Callable[[], float] | None = None,
        now_provider: Callable[[], datetime] | None = None,
    ) -> None:
        self.settings = settings
        self._sender = sender
        self._clock = clock or time.monotonic
        self._tz = timezone(timedelta(hours=settings.alert_tz_offset_hours))
        self._now_provider = now_provider or (lambda: datetime.now(self._tz))
        self._ram_watcher = _ThresholdWatcher(RAM_CONSECUTIVE_REQUIRED, RECOVERY_HYSTERESIS)
        self._cpu_temp_watcher = _ThresholdWatcher(THERMAL_CONSECUTIVE_REQUIRED, RECOVERY_HYSTERESIS)
        self._nas_watcher = _ThresholdWatcher(NAS_CONSECUTIVE_REQUIRED, RECOVERY_HYSTERESIS)
        self._down_containers: set[str] = set()
        self._last_digest_date: date | None = None
        self._digest_initialized = False

    @property
    def enabled(self) -> bool:
        return self._sender is not None or self.settings.telegram_enabled

    def _dispatch_sync(self, message: str) -> None:
        if self._sender is not None:
            self._sender(message)
            return
        if self.settings.telegram_enabled:
            _send_telegram_message(
                self.settings.telegram_bot_token,
                self.settings.telegram_chat_id,
                message,
            )

    def _format_daily_digest(self, snapshot: MetricsSnapshot, local_dt: datetime) -> str:
        server = self.settings.server_name
        mem = snapshot.host.memory
        used_gb = mem.used_bytes / (1024**3)
        total_gb = mem.total_bytes / (1024**3)
        temp_str = (
            f"{snapshot.host.cpu.temperature_c:.1f}°C"
            if snapshot.host.cpu.temperature_c is not None
            else "N/A"
        )
        nas = snapshot.storage
        nas_free_gb = nas.free_bytes / (1024**3)
        nas_total_gb = nas.total_bytes / (1024**3)
        nas_line = (
            f"NAS ({nas.host_path}): {nas.percent:.1f}% used ({nas_free_gb:.1f} GB free / {nas_total_gb:.1f} GB)"
            if nas.mounted and nas.total_bytes > 0
            else f"NAS ({nas.host_path}): unmounted"
        )

        docker_summary = snapshot.docker.summary
        ignored = self.settings.alert_ignore_containers
        stopped_names = [
            c.name
            for c in snapshot.docker.containers
            if c.status in DOWN_CONTAINER_STATUSES and c.name not in ignored
        ]
        docker_line = f"Docker: {docker_summary.running}/{docker_summary.total} running"
        if stopped_names:
            docker_line += f" (stopped: {', '.join(stopped_names)})"

        return (
            f"[{server}] Daily Digest ({local_dt.strftime('%Y-%m-%d %H:%M')})\n"
            f"Uptime: {_format_uptime(snapshot.host.uptime_seconds)}\n"
            f"CPU: {snapshot.host.cpu.percent:.1f}% | Temp: {temp_str}\n"
            f"RAM: {mem.percent:.1f}% ({used_gb:.2f} GB / {total_gb:.2f} GB)\n"
            f"{nas_line}\n"
            f"{docker_line}"
        )

    def _evaluate_daily_digest(self, snapshot: MetricsSnapshot) -> str | None:
        if not self.settings.alert_daily_digest_enabled:
            return None

        local_dt = self._now_provider()
        if local_dt.tzinfo is None:
            local_dt = local_dt.replace(tzinfo=self._tz)
        else:
            local_dt = local_dt.astimezone(self._tz)

        today = local_dt.date()
        target_hour = self.settings.alert_daily_digest_hour

        if not self._digest_initialized:
            self._digest_initialized = True
            # Avoid sending a duplicate digest immediately after a restart past the scheduled hour.
            if local_dt.hour > target_hour or (local_dt.hour == target_hour and local_dt.minute > 5):
                self._last_digest_date = today
                return None

        if local_dt.hour == target_hour and self._last_digest_date != today:
            self._last_digest_date = today
            return self._format_daily_digest(snapshot, local_dt)

        return None

    def evaluate_sync(self, snapshot: MetricsSnapshot) -> list[str]:
        if not self.enabled:
            return []

        messages: list[str] = []
        now = self._clock()
        server = self.settings.server_name
        cooldown = self.settings.alert_cooldown_seconds

        mem_pct = snapshot.host.memory.percent
        ram_state = self._ram_watcher.check(mem_pct, self.settings.alert_ram_threshold, now, cooldown)
        if ram_state == "trigger":
            used_mb = snapshot.host.memory.used_bytes // (1024 * 1024)
            total_mb = snapshot.host.memory.total_bytes // (1024 * 1024)
            messages.append(
                f"[{server}] High RAM usage: {mem_pct:.1f}% "
                f"({used_mb} MB / {total_mb} MB, threshold {self.settings.alert_ram_threshold:.0f}%)"
            )
        elif ram_state == "recover":
            messages.append(f"[{server}] RAM usage recovered: {mem_pct:.1f}%")

        cpu_temp = snapshot.host.cpu.temperature_c
        if cpu_temp is not None:
            temp_state = self._cpu_temp_watcher.check(
                cpu_temp, self.settings.alert_cpu_temp_threshold, now, cooldown
            )
            if temp_state == "trigger":
                messages.append(
                    f"[{server}] High CPU temperature: {cpu_temp:.1f}°C "
                    f"(threshold {self.settings.alert_cpu_temp_threshold:.0f}°C)"
                )
            elif temp_state == "recover":
                messages.append(f"[{server}] CPU temperature recovered: {cpu_temp:.1f}°C")

        if snapshot.storage.mounted and snapshot.storage.total_bytes > 0:
            nas_pct = snapshot.storage.percent
            nas_state = self._nas_watcher.check(
                nas_pct, self.settings.alert_nas_threshold, now, cooldown
            )
            if nas_state == "trigger":
                free_gb = snapshot.storage.free_bytes / (1024**3)
                messages.append(
                    f"[{server}] High NAS usage ({snapshot.storage.host_path}): {nas_pct:.1f}% "
                    f"({free_gb:.1f} GB free, threshold {self.settings.alert_nas_threshold:.0f}%)"
                )
            elif nas_state == "recover":
                messages.append(
                    f"[{server}] NAS usage recovered ({snapshot.storage.host_path}): {nas_pct:.1f}%"
                )

        if snapshot.docker.available:
            current_down: set[str] = set()
            for container in snapshot.docker.containers:
                if container.name in self.settings.alert_ignore_containers:
                    continue
                if container.status in DOWN_CONTAINER_STATUSES:
                    current_down.add(container.name)

            newly_down = sorted(current_down - self._down_containers)
            recovered = sorted(self._down_containers - current_down)

            if newly_down:
                names = ", ".join(newly_down)
                messages.append(f"[{server}] Container stopped/exited: {names}")

            if recovered:
                names = ", ".join(recovered)
                messages.append(f"[{server}] Container recovered: {names}")

            self._down_containers = current_down

        digest = self._evaluate_daily_digest(snapshot)
        if digest:
            messages.append(digest)

        for msg in messages:
            self._dispatch_sync(msg)

        return messages

    async def evaluate(self, snapshot: MetricsSnapshot) -> list[str]:
        if not self.enabled:
            return []
        return await asyncio.to_thread(self.evaluate_sync, snapshot)
