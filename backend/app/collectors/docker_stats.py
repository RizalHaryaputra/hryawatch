from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Any

import docker
from docker.errors import DockerException

from app.models import ContainerInfo, DockerMetrics, DockerSummary


def parse_docker_timestamp(raw: str | None) -> datetime | None:
    if not raw or raw.startswith("0001-01-01"):
        return None
    normalized = raw.rstrip("Z")
    if "." in normalized:
        head, frac = normalized.split(".", 1)
        normalized = f"{head}.{frac[:6]}"
    try:
        dt = datetime.fromisoformat(normalized)
        return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)
    except ValueError:
        return None


def compute_memory_bytes(stats: dict[str, Any]) -> tuple[int | None, int | None]:
    mem = stats.get("memory_stats") or {}
    usage = mem.get("usage")
    limit = mem.get("limit")
    if usage is None:
        return None, int(limit) if isinstance(limit, (int, float)) else None

    detail = mem.get("stats") or {}
    # Match docker stats CLI: subtract inactive_file (cgroup v2) or cache (cgroup v1).
    reclaimable = detail.get("inactive_file")
    if reclaimable is None:
        reclaimable = detail.get("cache", 0)

    effective_usage = max(0, int(usage) - int(reclaimable or 0))
    limit_val = int(limit) if isinstance(limit, (int, float)) and limit > 0 else None
    return effective_usage, limit_val


def extract_image_name(container: Any) -> str:
    attrs = getattr(container, "attrs", {}) or {}
    config_image = (attrs.get("Config") or {}).get("Image")
    if isinstance(config_image, str) and config_image:
        return config_image
    try:
        tags = container.image.tags
        if tags:
            return str(tags[0])
    except Exception:
        pass
    return "unknown"


class DockerCollector:
    def __init__(self, base_url: str, max_workers: int = 4) -> None:
        self.base_url = base_url
        self._client: docker.DockerClient | None = None
        self._executor = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="docker-stats")

    def _get_client(self) -> docker.DockerClient:
        if self._client is None:
            self._client = docker.DockerClient(base_url=self.base_url, timeout=4)
        return self._client

    def _read_single_stats(self, container: Any) -> tuple[int | None, int | None]:
        try:
            # one_shot=True skips Docker's 1-second CPU delta wait, keeping polling fast on Celeron N3350.
            stats = container.stats(stream=False, one_shot=True)
        except TypeError:
            stats = container.stats(stream=False)
        except DockerException:
            return None, None

        if isinstance(stats, dict):
            return compute_memory_bytes(stats)
        return None, None

    def collect(self) -> DockerMetrics:
        try:
            client = self._get_client()
            raw_containers = client.containers.list(all=True)
        except DockerException as exc:
            self._reset_client()
            return DockerMetrics(
                available=False,
                error=str(exc),
                summary=DockerSummary(total=0, running=0, stopped=0),
                containers=[],
            )
        except Exception as exc:
            self._reset_client()
            return DockerMetrics(
                available=False,
                error=str(exc),
                summary=DockerSummary(total=0, running=0, stopped=0),
                containers=[],
            )

        now = datetime.now(timezone.utc)
        running_containers = [c for c in raw_containers if (c.status or "").lower() == "running"]

        stats_map: dict[str, tuple[int | None, int | None]] = {}
        if running_containers:
            futures = {self._executor.submit(self._read_single_stats, c): c.id for c in running_containers}
            for future, cid in futures.items():
                try:
                    stats_map[cid] = future.result(timeout=4)
                except Exception:
                    stats_map[cid] = (None, None)

        items: list[ContainerInfo] = []
        running_count = 0

        for container in raw_containers:
            status = (container.status or "unknown").lower()
            is_running = status == "running"
            if is_running:
                running_count += 1

            state = (getattr(container, "attrs", {}) or {}).get("State") or {}
            started_raw = state.get("StartedAt")
            started_dt = parse_docker_timestamp(started_raw)
            uptime_seconds = (
                max(0, int((now - started_dt).total_seconds()))
                if is_running and started_dt is not None
                else None
            )

            mem_bytes, mem_limit = stats_map.get(container.id, (None, None))
            items.append(
                ContainerInfo(
                    id=str(container.short_id),
                    name=str(container.name).lstrip("/"),
                    image=extract_image_name(container),
                    status=status,
                    memory_bytes=mem_bytes,
                    memory_limit_bytes=mem_limit,
                    uptime_seconds=uptime_seconds,
                    started_at=started_dt.isoformat().replace("+00:00", "Z") if started_dt else None,
                )
            )

        items.sort(key=lambda item: (0 if item.status == "running" else 1, item.name.lower()))
        total = len(items)
        return DockerMetrics(
            available=True,
            error=None,
            summary=DockerSummary(
                total=total,
                running=running_count,
                stopped=total - running_count,
            ),
            containers=items,
        )

    def _reset_client(self) -> None:
        if self._client is not None:
            try:
                self._client.close()
            except Exception:
                pass
            self._client = None

    def close(self) -> None:
        self._reset_client()
        self._executor.shutdown(wait=False, cancel_futures=True)
