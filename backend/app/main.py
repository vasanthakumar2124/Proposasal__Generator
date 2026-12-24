from contextlib import asynccontextmanager
from fastapi.middleware.cors import CORSMiddleware
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.config.settings import settings
from app.config.logging_config import setup_logging
from app.infrastructure.database.mongodb import connect_to_mongodb, close_mongodb_connection, ensure_indexes
from app.infrastructure.database.redis import connect_to_redis, close_redis_connection
from app.api.v1.api import api_router
from app.api.v2.api import api_v2_router
from app.domain.exceptions import (
    DomainError,
    EntityNotFoundError,
    DuplicateEntityError,
    ValidationError,
    AuthenticationError,
    AuthorizationError,
    PlanLimitExceededError,
    MultiTenantViolationError,
    InvalidStateTransitionError,
)
from app.api.errors import register_error_handlers
from app.middleware import RateLimitMiddleware, SecurityHeadersMiddleware

setup_logging()


@asynccontextmanager
async def lifespan(app: FastAPI):
    await connect_to_mongodb()
    await ensure_indexes()
    await _seed_builtin_templates()
    await connect_to_redis()
    yield
    await close_mongodb_connection()
    await close_redis_connection()


async def _seed_builtin_templates():
    """Insert system templates on startup if none exist."""
    from datetime import datetime, timezone
    from app.infrastructure.database.mongodb import get_database
    from app.services.template_service import BUILTIN_TEMPLATES
    from app.schemas.proposal_document import default_section_order, SectionConfig
    from app.templates.section_rules import SECTION_RULES

    db = await get_database()
    existing = await db.templates.count_documents({"is_system": True})
    if existing >= len(BUILTIN_TEMPLATES):
        return

    now = datetime.now(timezone.utc)
    for tmpl in BUILTIN_TEMPLATES:
        existing_doc = await db.templates.find_one({"name": tmpl["name"], "is_system": True})
        if existing_doc:
            continue
        section_config = {
            k: {"visible": True, "locked": False, "page_break": False, "generated_by": rule.get("generated_by", ""), "note": ""}
            for k, rule in SECTION_RULES.items()
        }
        await db.templates.insert_one({
            "organization_id": "",
            "name": tmpl["name"],
            "description": tmpl["description"],
            "category": tmpl["category"],
            "status": "active",
            "version": 1,
            "is_default": False,
            "is_system": True,
            "section_order": tmpl.get("section_order", default_section_order()),
            "section_config": section_config,
            "theme": "default",
            "branding": {},
            "cover": {},
            "header": {},
            "footer": {},
            "page_settings": {},
            "created_by": "system",
            "updated_by": "system",
            "created_at": now,
            "updated_at": now,
        })


app = FastAPI(
    title=settings.APP_NAME,
    description="AI-Powered Proposal Generation SaaS Platform",
    version="3.0.0",
    lifespan=lifespan,
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url="/redoc" if settings.DEBUG else None,
    openapi_url="/openapi.json" if settings.DEBUG else None,
)

origins = [o.strip() for o in settings.CORS_ORIGINS.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-Requested-With"],
    expose_headers=["X-Total-Count", "X-RateLimit-Remaining"],
)


@app.get("/health", include_in_schema=False)
async def health_check():
    return {"status": "ok"}


@app.exception_handler(DomainError)
async def domain_error_handler(request: Request, exc: DomainError):
    if isinstance(exc, AuthenticationError):
        status_code = 401
    elif isinstance(exc, AuthorizationError):
        status_code = 403
    elif isinstance(exc, EntityNotFoundError):
        status_code = 404
    elif isinstance(exc, DuplicateEntityError):
        status_code = 409
    elif isinstance(exc, PlanLimitExceededError):
        status_code = 429
    elif isinstance(exc, (MultiTenantViolationError, InvalidStateTransitionError)):
        status_code = 409
    elif isinstance(exc, ValidationError):
        status_code = 422
    else:
        status_code = 400
    return JSONResponse(status_code=status_code, content={"detail": str(exc)})


register_error_handlers(app)


app.add_middleware(RateLimitMiddleware)
app.add_middleware(SecurityHeadersMiddleware)

app.include_router(api_router)
app.include_router(api_v2_router)


from app.infrastructure.events.bus import event_bus
from app.notifications.handlers import register_notification_handlers
register_notification_handlers(event_bus)


@app.get("/")
async def root():
    return {"message": f"Welcome to {settings.APP_NAME} API", "version": "3.0.0"}


@app.get("/health")
async def health():
    return {"status": "healthy", "app": settings.APP_NAME, "version": "3.0.0"}
