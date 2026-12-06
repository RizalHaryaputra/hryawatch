from __future__ import annotations

import asyncio
import mimetypes
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

mimetypes.add_type("application/manifest+json", ".webmanifest")

from app.collectors.docker_stats import DockerCollector
from app.collectors.host import HostCollector
from app.collectors.storage import StorageCollector
from app.config import Settings, load_settings
from app.routers import auth, metrics
from app.services.alerter import TelegramAlerter
from app.services.poller import MetricsPoller
from app.state import MetricsStore


def create_app(settings: Settings | None = None, start_poller: bool = True) -> FastAPI:
    cfg = settings or load_settings()
    store = MetricsStore(history_maxlen=30)
    host_collector = HostCollector(cfg.host_proc_path, cfg.host_sys_path)
    storage_collector = StorageCollector(cfg.nas_mount_path, cfg.nas_host_label, sys_path=cfg.host_sys_path)
    docker_collector = DockerCollector(cfg.docker_base_url)
    alerter = TelegramAlerter(cfg)
    poller = MetricsPoller(
        settings=cfg,
        store=store,
        host_collector=host_collector,
        storage_collector=storage_collector,
        docker_collector=docker_collector,
        alerter=alerter,
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        poller_task: asyncio.Task[None] | None = None
        if start_poller:
            await poller.collect_once()
            poller_task = asyncio.create_task(poller.run_forever())
        try:
            yield
        finally:
            if poller_task is not None:
                poller_task.cancel()
                try:
                    await poller_task
                except asyncio.CancelledError:
                    pass
            docker_collector.close()

    app = FastAPI(
        title="hryawatch",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        lifespan=lifespan,
    )
    app.state.settings = cfg
    app.state.store = store
    app.state.poller = poller
    app.state.alerter = alerter
    app.state.docker_collector = docker_collector

    app.include_router(auth.router)
    app.include_router(metrics.router)

    static_dir: Path = cfg.static_dir
    index_file = static_dir / "index.html"
    assets_dir = static_dir / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_spa(full_path: str):
        if full_path.startswith("api/") or full_path == "api":
            raise HTTPException(status_code=404, detail="Not found")

        if static_dir.is_dir():
            resolved_root = static_dir.resolve()
            candidate = (static_dir / full_path).resolve()
            if full_path and candidate.is_file() and resolved_root in candidate.parents:
                headers = (
                    {"Cache-Control": "no-cache"}
                    if candidate.name in {"sw.js", "manifest.webmanifest"}
                    else None
                )
                return FileResponse(candidate, headers=headers)
            if index_file.is_file():
                return FileResponse(index_file)

        raise HTTPException(status_code=404, detail="Frontend bundle not built")

    return app


app = create_app()
