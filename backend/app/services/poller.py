from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone

from app.collectors.docker_stats import DockerCollector
from app.collectors.host import HostCollector
from app.collectors.storage import StorageCollector
from app.config import Settings
from app.models import MetricsSnapshot
from app.services.alerter import TelegramAlerter
from app.state import MetricsStore

logger = logging.getLogger("hryawatch.poller")


class MetricsPoller:
    def __init__(
        self,
        settings: Settings,
        store: MetricsStore,
        host_collector: HostCollector,
        storage_collector: StorageCollector,
        docker_collector: DockerCollector,
        alerter: TelegramAlerter,
    ) -> None:
        self.settings = settings
        self.store = store
        self.host_collector = host_collector
        self.storage_collector = storage_collector
        self.docker_collector = docker_collector
        self.alerter = alerter

    def _collect_sync(self) -> MetricsSnapshot:
        host = self.host_collector.collect()
        storage = self.storage_collector.collect()
        docker = self.docker_collector.collect()
        timestamp = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        return MetricsSnapshot(
            timestamp=timestamp,
            hostname=self.settings.server_name,
            poll_interval_seconds=self.settings.poll_interval_seconds,
            host=host,
            storage=storage,
            docker=docker,
        )

    async def collect_once(self) -> MetricsSnapshot:
        snapshot = await asyncio.to_thread(self._collect_sync)
        enriched = self.store.update(snapshot)
        try:
            await self.alerter.evaluate(enriched)
        except Exception as exc:
            logger.warning("Alert evaluation error: %s", exc)
        return enriched

    async def run_forever(self) -> None:
        while True:
            try:
                await self.collect_once()
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.exception("Metrics collection cycle failed: %s", exc)
            await asyncio.sleep(self.settings.poll_interval_seconds)
