from __future__ import annotations

import asyncio
import json
import logging
import time
import urllib.error
import urllib.request
from typing import Callable

from app.config import Settings
from app.models import MetricsSnapshot

logger = logging.getLogger("hryawatch.alerter")

RAM_CONSECUTIVE_REQUIRED = 3
RAM_RECOVERY_HYSTERESIS = 5.0
DOWN_CONTAINER_STATUSES = frozenset({"exited", "dead"})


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


class TelegramAlerter:
    def __init__(
        self,
        settings: Settings,
        sender: Callable[[str], None] | None = None,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self.settings = settings
        self._sender = sender
        self._clock = clock or time.monotonic
        self._ram_high_streak = 0
        self._ram_alert_active = False
        self._last_ram_alert_at = 0.0
        self._down_containers: set[str] = set()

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

    def evaluate_sync(self, snapshot: MetricsSnapshot) -> list[str]:
        if not self.enabled:
            return []

        messages: list[str] = []
        now = self._clock()
        server = self.settings.server_name

        mem_pct = snapshot.host.memory.percent
        threshold = self.settings.alert_ram_threshold
        if mem_pct >= threshold:
            self._ram_high_streak += 1
            cooldown_elapsed = (now - self._last_ram_alert_at) >= self.settings.alert_cooldown_seconds
            if self._ram_high_streak >= RAM_CONSECUTIVE_REQUIRED and (
                not self._ram_alert_active or cooldown_elapsed
            ):
                self._ram_alert_active = True
                self._last_ram_alert_at = now
                used_mb = snapshot.host.memory.used_bytes // (1024 * 1024)
                total_mb = snapshot.host.memory.total_bytes // (1024 * 1024)
                messages.append(
                    f"[{server}] High RAM usage: {mem_pct:.1f}% "
                    f"({used_mb} MB / {total_mb} MB, threshold {threshold:.0f}%)"
                )
        else:
            self._ram_high_streak = 0
            if self._ram_alert_active and mem_pct <= max(0.0, threshold - RAM_RECOVERY_HYSTERESIS):
                self._ram_alert_active = False
                messages.append(f"[{server}] RAM usage recovered: {mem_pct:.1f}%")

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

        for msg in messages:
            self._dispatch_sync(msg)

        return messages

    async def evaluate(self, snapshot: MetricsSnapshot) -> list[str]:
        if not self.enabled:
            return []
        return await asyncio.to_thread(self.evaluate_sync, snapshot)
