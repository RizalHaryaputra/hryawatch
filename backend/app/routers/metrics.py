from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse

from app.auth import require_auth
from app.collectors.docker_stats import DockerCollector
from app.config import Settings
from app.models import ContainerLogsResponse, HealthResponse, MetricsSnapshot
from app.services.poller import MetricsPoller
from app.state import MetricsStore

router = APIRouter(prefix="/api", tags=["metrics"])


@router.get("/health", response_model=HealthResponse)
async def health(request: Request) -> HealthResponse:
    settings: Settings = request.app.state.settings
    return HealthResponse(status="ok", server_name=settings.server_name)


@router.get("/metrics", response_model=MetricsSnapshot)
async def get_metrics(request: Request, _user: str = Depends(require_auth)) -> MetricsSnapshot:
    store: MetricsStore = request.app.state.store
    snapshot = store.latest
    if snapshot is None:
        poller: MetricsPoller = request.app.state.poller
        snapshot = await poller.collect_once()
    return snapshot


@router.get("/stream")
async def stream_metrics(request: Request, _user: str = Depends(require_auth)) -> StreamingResponse:
    store: MetricsStore = request.app.state.store
    poller: MetricsPoller = request.app.state.poller
    settings: Settings = request.app.state.settings

    if store.latest is None:
        await poller.collect_once()

    async def event_generator() -> AsyncIterator[str]:
        queue = store.subscribe()
        try:
            initial = store.latest_json()
            if initial is not None:
                yield f"retry: {int(settings.poll_interval_seconds * 1000)}\nevent: metrics\ndata: {initial}\n\n"

            keepalive_timeout = max(15.0, settings.poll_interval_seconds * 4)
            while True:
                if await request.is_disconnected():
                    break
                try:
                    payload = await asyncio.wait_for(queue.get(), timeout=keepalive_timeout)
                    yield f"event: metrics\ndata: {payload}\n\n"
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        except asyncio.CancelledError:
            return
        finally:
            store.unsubscribe(queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/containers/{container_id}/logs", response_model=ContainerLogsResponse)
async def get_container_logs(
    container_id: str,
    request: Request,
    tail: int = Query(default=100, ge=10, le=500),
    _user: str = Depends(require_auth),
) -> ContainerLogsResponse:
    collector: DockerCollector = request.app.state.docker_collector
    try:
        return await asyncio.to_thread(collector.get_container_logs, container_id, tail)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
