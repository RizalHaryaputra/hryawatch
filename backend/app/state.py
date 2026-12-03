from __future__ import annotations

import asyncio
from collections import deque

from app.models import HistoryPoint, MetricsSnapshot


class MetricsStore:
    """In-memory latest snapshot, short sparkline history, and bounded SSE fan-out."""

    def __init__(self, history_maxlen: int = 30) -> None:
        self._latest: MetricsSnapshot | None = None
        self._history: deque[HistoryPoint] = deque(maxlen=history_maxlen)
        self._subscribers: set[asyncio.Queue[str]] = set()

    @property
    def latest(self) -> MetricsSnapshot | None:
        return self._latest

    @property
    def subscriber_count(self) -> int:
        return len(self._subscribers)

    def update(self, snapshot: MetricsSnapshot) -> MetricsSnapshot:
        self._history.append(
            HistoryPoint(
                timestamp=snapshot.timestamp,
                cpu_percent=snapshot.host.cpu.percent,
                memory_percent=snapshot.host.memory.percent,
            )
        )
        enriched = snapshot.model_copy(update={"history": list(self._history)})
        self._latest = enriched
        payload = enriched.model_dump_json(by_alias=True)

        # Drop stale frame if a slow client queue is full to keep container RAM bounded.
        for queue in tuple(self._subscribers):
            if queue.full():
                try:
                    queue.get_nowait()
                except asyncio.QueueEmpty:
                    pass
            try:
                queue.put_nowait(payload)
            except asyncio.QueueFull:
                pass
        return enriched

    def latest_json(self) -> str | None:
        if self._latest is None:
            return None
        return self._latest.model_dump_json(by_alias=True)

    def subscribe(self) -> asyncio.Queue[str]:
        queue: asyncio.Queue[str] = asyncio.Queue(maxsize=2)
        self._subscribers.add(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue[str]) -> None:
        self._subscribers.discard(queue)
