"""Central Monitoring Server FastAPI application entrypoint."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import httpx

from server.api import computers, events, ws
from server.config import Settings, load_settings
from server.db.database import Database
from server.db.repository import Repository
from server.models import ComputerCreate
from server.services.anomaly_detector import AnomalyDetector
from server.services.poller import PollerService
from server.services.ws_manager import ConnectionManager


def create_app(
    settings: Settings | None = None,
    http_client: httpx.AsyncClient | None = None,
) -> FastAPI:
    """Build the FastAPI Central Server application (supports injected settings/client for tests)."""
    cfg = settings or load_settings()

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        db = Database(cfg.db_path)
        db.initialize()
        repo = Repository(db)

        if cfg.seed_computers and not repo.list_computers():
            for name, host, port in cfg.seed_computers:
                repo.create_computer(ComputerCreate(name=name, host=host, port=port))

        detector = AnomalyDetector(repo)
        detector.load_active_episodes()
        ws_manager = ConnectionManager()
        poller = PollerService(
            repo=repo,
            detector=detector,
            ws_manager=ws_manager,
            settings=cfg,
            http_client=http_client,
        )

        application.state.settings = cfg
        application.state.db = db
        application.state.repo = repo
        application.state.detector = detector
        application.state.ws_manager = ws_manager
        application.state.poller = poller

        await poller.start()
        try:
            yield
        finally:
            await poller.stop()
            db.close()

    application = FastAPI(
        title="Computer Resource Monitoring Server",
        version="1.0.0",
        lifespan=lifespan,
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    application.include_router(computers.router)
    application.include_router(events.router)
    application.include_router(ws.router)

    @application.get("/api/health")
    def api_health() -> dict[str, object]:
        return {
            "status": "ok",
            "monitored_computers": len(application.state.repo.list_computers()),
            "ws_clients": application.state.ws_manager.client_count,
        }

    return application


app = create_app()
