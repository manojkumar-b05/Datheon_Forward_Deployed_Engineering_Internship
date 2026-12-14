import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import analytics, auth, benchmark, documents, health, pipeline, search, users
from app.container import container
from app.core.config import get_settings
from app.core.exceptions import VexoraError
from app.core.logging import setup_logging

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    s = get_settings()
    setup_logging()
    for d in (s.data_dir, s.upload_dir, s.chroma_dir):
        d.mkdir(parents=True, exist_ok=True)
    container.db, container.store  # initialise SQLite + ChromaDB (model stays lazy)
    # documents left mid-flight by a previous crash can never finish: mark them failed
    container.db.execute("UPDATE documents SET status='failed', error='Interrupted by server restart' "
                         "WHERE status IN ('queued','processing')")
    _seed_admin()
    logger.info("%s v%s ready (data dir: %s)", s.app_name, s.version, s.data_dir)
    yield
    container.shutdown()


def _seed_admin() -> None:
    import uuid

    from app.core.passwords import hash_password, validate_password_strength
    from app.metadata.models import utc_now_iso

    s = get_settings()
    if not (s.admin_email and s.admin_password):
        return
    email = s.admin_email.strip().lower()
    if container.db.users.get_by_email(email):
        return  # never overwrite an existing account
    validate_password_strength(s.admin_password)
    container.db.users.create({"id": uuid.uuid4().hex, "email": email, "full_name": "Administrator",
                               "password_hash": hash_password(s.admin_password), "tier": 4, "is_active": 1,
                               "created_at": utc_now_iso()})
    logger.info("Seeded admin account %s", email)


def create_app() -> FastAPI:
    s = get_settings()
    app = FastAPI(title=s.app_name, version=s.version, lifespan=lifespan,
                  description="Enterprise Document Intelligence & Vector Data Pipeline. "
                              "Authenticate with the X-API-Key header; the key determines your access-tier clearance.")
    app.add_middleware(CORSMiddleware, allow_origins=s.cors_origins, allow_methods=["*"], allow_headers=["*"])

    @app.exception_handler(VexoraError)
    async def vexora_error_handler(_: Request, exc: VexoraError):
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

    @app.exception_handler(Exception)
    async def unhandled(_: Request, exc: Exception):
        logger.exception("Unhandled error")
        return JSONResponse(status_code=500, content={"detail": "Internal server error"})

    for r in (health, auth, users, documents, search, pipeline, benchmark, analytics):
        app.include_router(r.router, prefix="/api/v1")
    return app


app = create_app()
