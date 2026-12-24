"""Application factory and ASGI entry point (`foyer.main:app`)."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from foyer.api import (
    auth,
    backup,
    broker_import,
    budget,
    budget_import,
    errors,
    health,
    investments,
    members,
    setup,
)
from foyer.api.gate import GateMiddleware, RestoreGate
from foyer.api.middleware import SecurityMiddleware
from foyer.api.spa import spa_app
from foyer.api.upload import RestoreUploadMiddleware, UploadGuard
from foyer.auth import passwords
from foyer.backup import service as backup_service
from foyer.clock import Clock, utc_now
from foyer.config import Settings
from foyer.db import engine, migrate
from foyer.db.lock import data_lock
from foyer.services import auth as auth_service
from foyer.services import budget as budget_service
from foyer.services import demo
from foyer.services import investments as investment_service
from foyer.services.context import AppContext

# Routes reachable without a session. The SPA files are served by the router's
# default handler and are not routes.
UNAUTHENTICATED_ALLOWLIST = frozenset(
    {
        ("GET", "/health"),
        ("POST", "/api/auth/login"),
        ("GET", "/api/setup"),
        ("POST", "/api/setup"),
    }
)


def configure_logging() -> None:
    """Log to stderr; silence the server access log, which records query strings."""
    logger = logging.getLogger("foyer")
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(asctime)s %(name)s %(levelname)s %(message)s"))
        logger.addHandler(handler)
    logging.getLogger("uvicorn.access").disabled = True


def create_app(settings: Settings, clock: Clock = utc_now) -> FastAPI:
    """Build the app. Database and migrations are handled at startup."""

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        configure_logging()
        passwords.warm_up()
        # Held while serving: the host restore refuses to replace a database in use.
        with data_lock(settings.data_dir) as lock:
            backup_service.cleanup_leftovers(settings.database_path, lock)
            db_engine = engine.make_engine(settings.database_path)
            try:
                migrate.upgrade(db_engine)
                context = AppContext(settings, engine.make_sessionmaker(db_engine), clock)
                auth_service.startup_purge(context)
                budget_service.startup_purge(context)
                investment_service.startup_purge(context)
                if settings.demo:
                    demo.seed(context)
                else:
                    auth_service.refuse_demo_passwords(context)
                app.state.context = context
                app.state.engine = db_engine
                app.state.data_lock = lock
                async with backup.automatic_backups(app, context):
                    yield
            finally:
                db_engine.dispose()

    app = FastAPI(
        title="Foyer",
        version="0.1.0",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        redirect_slashes=False,
        lifespan=lifespan,
    )
    app.state.gate = RestoreGate()
    app.state.upload_guard = UploadGuard()
    errors.register(app)
    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(setup.router)
    app.include_router(members.router)
    app.include_router(budget.router)
    app.include_router(budget_import.router)
    app.include_router(broker_import.router)
    app.include_router(investments.router)
    app.include_router(investments.lines_router)
    app.include_router(investments.loans_router)
    app.include_router(backup.router)
    app.include_router(backup.status_router)
    app.router.default = spa_app(settings.static_dir)
    # Added first, hence innermost: the upload check reads the database, behind the gate.
    app.add_middleware(RestoreUploadMiddleware, guard=app.state.upload_guard)
    # Inside the security checks: rejected requests never wait at the gate.
    app.add_middleware(GateMiddleware, gate=app.state.gate)
    app.add_middleware(SecurityMiddleware)
    return app


app = create_app(Settings.from_env())
