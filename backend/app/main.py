"""
app/main.py — FastAPI application factory

Registers:
  - CORS middleware
  - Rate limiting (slowapi)
  - All API routers under /api/v1
  - Startup: DB table creation + RLS policies
  - Global exception handlers
"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from slowapi.util import get_remote_address

from app.config import get_settings
from app.database import create_tables, engine, AsyncSessionLocal, enable_rls_policies
from app.routers import auth, reservations, whatsapp, customers, analytics, settings as settings_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

app_settings = get_settings()

# ─── Rate limiter ─────────────────────────────────────────────────────────────
limiter = Limiter(
    key_func=get_remote_address,
    default_limits=[f"{app_settings.rate_limit_per_minute}/minute"],
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup: create DB tables and enable RLS policies."""
    logger.info("🚀 RestaurantOS starting up...")
    await create_tables()
    async with AsyncSessionLocal() as session:
        await enable_rls_policies(session)
    logger.info("✅ Database initialized, RLS policies active")
    yield
    logger.info("👋 RestaurantOS shutting down")
    await engine.dispose()


app = FastAPI(
    title="RestaurantOS API",
    version=app_settings.app_version,
    description="SaaS multi-tenant platform for restaurant automation",
    lifespan=lifespan,
    docs_url="/docs" if app_settings.environment != "production" else None,
    redoc_url="/redoc" if app_settings.environment != "production" else None,
)

# ─── CORS ─────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── Rate limiting ────────────────────────────────────────────────────────────
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)


# ─── Global exception handlers ───────────────────────────────────────────────
@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception):
    import traceback
    print("🔥 ERROR REAL:")
    traceback.print_exc()

    return JSONResponse(
        status_code=500,
        content={"detail": str(exc)},
    )


# ─── Health check ─────────────────────────────────────────────────────────────
@app.get("/health", tags=["system"])
async def health():
    return {
        "status": "ok",
        "version": app_settings.app_version,
        "environment": app_settings.environment,
    }


# ─── API Routers ──────────────────────────────────────────────────────────────
PREFIX = "/api/v1"

app.include_router(auth.router, prefix=PREFIX)
app.include_router(reservations.router, prefix=PREFIX)
app.include_router(whatsapp.router, prefix=PREFIX)
app.include_router(customers.router, prefix=PREFIX)
app.include_router(analytics.router, prefix=PREFIX)
app.include_router(settings_router.router, prefix=PREFIX)


# ─── Route summary on startup (dev only) ──────────────────────────────────────
if app_settings.environment == "development":
    @app.on_event("startup")
    async def print_routes():
        routes = [
            f"{list(r.methods)[0] if r.methods else 'ANY':6} {r.path}"
            for r in app.routes
            if hasattr(r, "methods")
        ]
        logger.info("Registered %d routes:\n%s", len(routes), "\n".join(sorted(routes)))
