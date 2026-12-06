from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import re
from typing import Any

import docker
from docker.errors import DockerException, NotFound

from app.models import ContainerInfo, ContainerLogsResponse, DockerMetrics, DockerSummary

_COOLIFY_TS_RE = re.compile(r"-\d{8}T\d{6}$")
_COOLIFY_ID_RE = re.compile(r"-[a-z0-9]{20,}$")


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


def _strip_coolify_suffix(name: str) -> str:
    cleaned = _COOLIFY_TS_RE.sub("", name.strip())
    cleaned = _COOLIFY_ID_RE.sub("", cleaned)
    return cleaned.strip("-") or name


def derive_display_name(raw_name: str, labels: dict[str, Any] | None = None) -> tuple[str, str | None]:
    """Produce a concise display name from Coolify/Compose labels or by stripping UUID suffixes."""
    lbl = labels or {}
    project_name = lbl.get("coolify.projectName") or lbl.get("com.docker.compose.project")
    if isinstance(project_name, str):
        project_name = project_name.strip() or None
    else:
        project_name = None

    for key in ("coolify.serviceName", "coolify.applicationName", "com.docker.compose.service"):
        val = lbl.get(key)
        if isinstance(val, str) and val.strip():
            candidate = val.strip().split(":", 1)[0]
            cleaned = _strip_coolify_suffix(candidate)
            if cleaned:
                return cleaned, project_name

    return _strip_coolify_suffix(raw_name), project_name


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

            attrs = getattr(container, "attrs", {}) or {}
            state = attrs.get("State") or {}
            started_raw = state.get("StartedAt")
            started_dt = parse_docker_timestamp(started_raw)
            uptime_seconds = (
                max(0, int((now - started_dt).total_seconds()))
                if is_running and started_dt is not None
                else None
            )

            raw_health = (state.get("Health") or {}).get("Status")
            health = str(raw_health).lower() if isinstance(raw_health, str) and raw_health else None
            restart_count = int(attrs.get("RestartCount") or 0)

            raw_name = str(container.name).lstrip("/")
            labels = (attrs.get("Config") or {}).get("Labels") or {}
            display_name, project_name = derive_display_name(raw_name, labels)

            mem_bytes, mem_limit = stats_map.get(container.id, (None, None))
            items.append(
                ContainerInfo(
                    id=str(container.short_id),
                    name=raw_name,
                    display_name=display_name,
                    project_name=project_name,
                    image=extract_image_name(container),
                    status=status,
                    health=health,
                    restart_count=restart_count,
                    memory_bytes=mem_bytes,
                    memory_limit_bytes=mem_limit,
                    uptime_seconds=uptime_seconds,
                    started_at=started_dt.isoformat().replace("+00:00", "Z") if started_dt else None,
                )
            )

        items.sort(
            key=lambda item: (
                0 if item.status == "running" else 1,
                (item.display_name or item.name).lower(),
            )
        )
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

    def get_container_logs(self, container_id: str, tail: int = 100) -> ContainerLogsResponse:
        client = self._get_client()
        try:
            container = client.containers.get(container_id)
            raw_bytes = container.logs(stdout=True, stderr=True, tail=tail, timestamps=True)
        except NotFound as exc:
            raise KeyError(f"Container {container_id} not found") from exc
        except DockerException as exc:
            self._reset_client()
            raise RuntimeError(str(exc)) from exc

        text = raw_bytes.decode("utf-8", errors="replace") if isinstance(raw_bytes, (bytes, bytearray)) else str(raw_bytes)
        lines = text.splitlines()

        attrs = getattr(container, "attrs", {}) or {}
        raw_name = str(container.name).lstrip("/")
        labels = (attrs.get("Config") or {}).get("Labels") or {}
        display_name, _ = derive_display_name(raw_name, labels)

        return ContainerLogsResponse(
            id=str(container.short_id),
            name=raw_name,
            display_name=display_name,
            tail=tail,
            lines=lines,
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
