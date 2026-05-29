"""
Kimosiris API - Entry Point
API Backend pour applications mobiles SAGE Plus

Domaine: kimosiris.com
API: api.kimosiris.com
"""

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
import os
import time
import uvicorn
import threading
from collections import OrderedDict

from app.core.config import settings
from app.core.logging import setup_logging, get_logger
from app.core.database import check_postgres_connection, check_sqlserver_connection, create_postgres_tables
from app.core.cache import async_check_redis_connection
from app.core.security_middleware import CompanySecurityMiddleware

# Configuration logging
setup_logging()
logger = get_logger(__name__)

# Création app FastAPI — docs désactivés en production
_is_prod = settings.ENVIRONMENT == "production"
app = FastAPI(
    title=settings.API_TITLE,
    description=settings.API_DESCRIPTION,
    version=settings.API_VERSION,
    docs_url=None if _is_prod else f"{settings.API_PREFIX}/docs",
    redoc_url=None if _is_prod else f"{settings.API_PREFIX}/redoc",
    openapi_url=None if _is_prod else f"{settings.API_PREFIX}/openapi.json",
)

# ============================================
# MIDDLEWARE
# ============================================

# CORS - Cross-Origin Resource Sharing
# En production on restreint aux origines connues; en dev on accepte tout
_cors_origins = settings.ALLOWED_ORIGINS if _is_prod else ["*"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=False,
    allow_methods=settings.ALLOWED_METHODS,
    allow_headers=settings.ALLOWED_HEADERS,
    expose_headers=["X-Total-Count", "X-Page", "X-Per-Page"],
)

# GZip Compression
app.add_middleware(GZipMiddleware, minimum_size=1000)

# ── Sécurité multi-tenant : détection/log tentatives cross-company ────────────
app.add_middleware(CompanySecurityMiddleware)

# Trusted Host (production)
if settings.ENVIRONMENT == "production":
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=[
            "api.kimosiris.com",
            "*.kimosiris.com",
            settings.DOMAIN,
            "213.156.133.48",  # VPS IP (temporaire pour tests)
            "localhost",
            "127.0.0.1",
        ]
    )

# ============================================
# RATE LIMITING — Token Bucket in-process
# ============================================
_RL_LIMIT     = settings.RATE_LIMIT_PER_MINUTE   # ex: 100
_RL_WINDOW    = 60.0                              # 1 minute
_RL_MAX_IPS   = 10_000                            # LRU max size
_rl_buckets: OrderedDict = OrderedDict()
_rl_lock = threading.Lock()

def _check_rate_limit(client_ip: str) -> tuple[bool, int]:
    """Token Bucket : retourne (allowed, remaining_tokens)"""
    now = time.time()
    with _rl_lock:
        if client_ip in _rl_buckets:
            bucket = _rl_buckets.pop(client_ip)          # LRU move-to-end
        else:
            bucket = {"tokens": float(_RL_LIMIT), "last": now}
        # Refill
        elapsed = now - bucket["last"]
        bucket["tokens"] = min(
            float(_RL_LIMIT),
            bucket["tokens"] + elapsed * (_RL_LIMIT / _RL_WINDOW),
        )
        bucket["last"] = now
        if len(_rl_buckets) >= _RL_MAX_IPS:
            _rl_buckets.popitem(last=False)              # évict LRU
        _rl_buckets[client_ip] = bucket
        if bucket["tokens"] < 1:
            return False, 0
        bucket["tokens"] -= 1
        return True, int(bucket["tokens"])

@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    """Rate limiting par IP — exempte /health et /ping"""
    if request.url.path in ("/health", "/ping", "/"):
        return await call_next(request)
    client_ip = request.client.host if request.client else "unknown"
    allowed, remaining = _check_rate_limit(client_ip)
    if not allowed:
        return JSONResponse(
            status_code=429,
            content={"error": True, "message": "Trop de requêtes — réessayez dans un moment."},
            headers={"Retry-After": "60", "X-RateLimit-Limit": str(_RL_LIMIT)},
        )
    response = await call_next(request)
    response.headers["X-RateLimit-Limit"]     = str(_RL_LIMIT)
    response.headers["X-RateLimit-Remaining"] = str(remaining)
    return response

# Security Headers Middleware
@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    """Ajoute les headers de sécurité sur toutes les réponses"""
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    if _is_prod:
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response

# Request Timing Middleware
@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    """Ajoute le temps de traitement dans les headers"""
    start_time = time.time()
    response = await call_next(request)
    process_time = time.time() - start_time
    response.headers["X-Process-Time"] = str(process_time)
    response.headers["X-API-Version"] = settings.API_VERSION
    return response

# Request Logging Middleware
@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Log toutes les requêtes"""
    logger.info(
        f"Request: {request.method} {request.url.path}",
        extra={
            "method": request.method,
            "path": request.url.path,
            "client": request.client.host if request.client else None,
        }
    )
    response = await call_next(request)
    logger.info(
        f"Response: {response.status_code}",
        extra={"status_code": response.status_code}
    )
    return response

# ============================================
# EXCEPTION HANDLERS
# ============================================

@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    """Gestion des erreurs HTTP"""
    logger.error(f"HTTP Error: {exc.status_code} - {exc.detail}")
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": True,
            "message": exc.detail,
            "detail": exc.detail,
            "status_code": exc.status_code,
            "path": str(request.url.path),
        },
    )

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Gestion des erreurs de validation"""
    logger.error(f"Validation Error: {exc.errors()}")
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "error": True,
            "message": "Erreur de validation des données",
            "details": exc.errors(),
            "path": str(request.url.path),
        },
    )

@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """Gestion des erreurs générales"""
    logger.exception(f"Unhandled Exception: {str(exc)}")
    detail_msg = str(exc) if settings.DEBUG else "Erreur interne du serveur"
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": True,
            "message": "Erreur interne du serveur",
            "detail": detail_msg,
            "details": detail_msg,
            "path": str(request.url.path),
        },
    )

# ============================================
# EVENTS
# ============================================

@app.on_event("startup")
async def startup_event():
    """Actions au démarrage de l'API"""
    logger.info("=" * 60)
    logger.info(f"🚀 Kimosiris API v{settings.API_VERSION} démarrée")
    logger.info(f"🌐 Environnement: {settings.ENVIRONMENT}")
    logger.info(f"🔗 Domaine: {settings.DOMAIN}")
    logger.info(f"📡 API URL: {settings.API_URL}")
    logger.info(f"📚 Documentation: {settings.API_URL}{settings.API_PREFIX}/docs")
    logger.info("=" * 60)
    
    # Vérifier connexions PostgreSQL
    try:
        postgres_ok = await check_postgres_connection()
        if postgres_ok:
            logger.info("✅ Connexion PostgreSQL OK")
        else:
            logger.warning("⚠️ Connexion PostgreSQL échouée")
    except Exception as e:
        logger.error(f"❌ Erreur connexion PostgreSQL: {e}")
    
    # Vérifier connexions SQL Server (Sage)
    try:
        sqlserver_ok = check_sqlserver_connection()
        if sqlserver_ok:
            logger.info("✅ Connexion SQL Server (Sage) OK")
        else:
            logger.warning("⚠️ Connexion SQL Server (Sage) échouée")
    except Exception as e:
        logger.error(f"❌ Erreur connexion SQL Server: {e}")
    
    # Créer tables manquantes (idempotent)
    try:
        create_postgres_tables()
        logger.info("✅ Tables DB vérifiées / créées")
    except Exception as e:
        logger.error(f"❌ Erreur create_all: {e}")

    # Migration colonnes manquantes dans f_article des schemas company existants
    try:
        from app.core.database import SessionLocal
        from sqlalchemy import text as _text
        _db = SessionLocal()
        try:
            schemas = _db.execute(_text(
                "SELECT schema_name FROM information_schema.schemata WHERE schema_name LIKE 'co_%'"
            )).fetchall()
            _missing_cols = [
                ("ar_unite_ven", "VARCHAR(9)"),
                ("ar_codebarre", "VARCHAR(50)"),
                ("ar_sommeil",   "SMALLINT DEFAULT 0"),
            ]
            for (sch,) in schemas:
                for col, col_type in _missing_cols:
                    try:
                        _db.execute(_text(
                            f"ALTER TABLE {sch}.f_article ADD COLUMN IF NOT EXISTS {col} {col_type}"
                        ))
                        _db.commit()
                    except Exception:
                        _db.rollback()
            logger.info(f"✅ Migration f_article colonnes ({len(schemas)} schemas)")
        finally:
            _db.close()
    except Exception as e:
        logger.warning(f"⚠️ Migration f_article ignorée: {e}")

    # Vérifier Redis
    try:
        redis_ok = await async_check_redis_connection()
        if redis_ok:
            logger.info("✅ Connexion Redis OK")
        else:
            logger.warning("⚠️ Connexion Redis échouée")
    except Exception as e:
        logger.error(f"❌ Erreur connexion Redis: {e}")

    # Démarrer le subscriber Redis pour la livraison WS cross-worker (chat temps réel)
    try:
        from app.api.v1.chat_users import launch_redis_chat_subscriber
        await launch_redis_chat_subscriber()
        logger.info("✅ Redis chat subscriber démarré")
    except Exception as e:
        logger.error(f"❌ Erreur démarrage Redis chat subscriber: {e}")

    # Démarrer le subscriber Redis pour les notifications cross-worker
    try:
        from app.api.v1.notifications import launch_notif_redis_subscriber
        await launch_notif_redis_subscriber()
        logger.info("✅ Redis notifications subscriber démarré")
    except Exception as e:
        logger.error(f"❌ Erreur démarrage Redis notifications subscriber: {e}")

@app.on_event("shutdown")
async def shutdown_event():
    """Actions à l'arrêt de l'API"""
    logger.info("🛑 Kimosiris API arrêtée")

# ============================================
# ROUTES RACINE
# ============================================

# Importer et enregistrer routes API
from app.api.v1 import router as api_v1_router
app.include_router(api_v1_router, prefix=settings.API_PREFIX)

# Serve static uploads (logos, etc.) — mounted AFTER API routes
_uploads_dir = "/app/uploads"
os.makedirs(_uploads_dir, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=_uploads_dir), name="uploads")

# Routes
@app.get("/", tags=["Root"])
async def root():
    """Route racine de l'API"""
    return {
        "name": settings.API_TITLE,
        "version": settings.API_VERSION,
        "description": settings.API_DESCRIPTION,
        "environment": settings.ENVIRONMENT,
        "docs": "/docs",
        "redoc": "/redoc",
    }

@app.get("/health", tags=["Health"])
async def health_check():
    """Vérification santé de l'API"""
    health_status = {
        "status": "healthy",
        "version": settings.API_VERSION,
        "environment": settings.ENVIRONMENT,
        "checks": {
            "api": True,
            "postgres": False,
            "sqlserver": False,
            "redis": False,
        }
    }
    
    # Check PostgreSQL
    try:
        postgres_ok = await check_postgres_connection()
        health_status["checks"]["postgres"] = postgres_ok
    except Exception as e:
        logger.error(f"Health check PostgreSQL failed: {e}")
        health_status["status"] = "unhealthy"
    
    # Check SQL Server (optionnel - peut être down si serveur Sage éteint)
    try:
        sqlserver_ok = check_sqlserver_connection()
        health_status["checks"]["sqlserver"] = sqlserver_ok
    except Exception as e:
        logger.warning(f"Health check SQL Server failed: {e}")
        # Ne pas marquer API comme unhealthy si Sage est down
    
    # Check Redis
    try:
        redis_ok = await async_check_redis_connection()
        health_status["checks"]["redis"] = redis_ok
        if not redis_ok:
            health_status["status"] = "degraded"
    except Exception as e:
        logger.error(f"Health check Redis failed: {e}")
        health_status["status"] = "degraded"
    
    # API est healthy si au moins PostgreSQL et Redis OK
    if not health_status["checks"]["postgres"]:
        health_status["status"] = "unhealthy"
    
    status_code = 200 if health_status["status"] in ["healthy", "degraded"] else 503
    # En production : ne pas exposer version/environnement publiquement
    if _is_prod:
        return JSONResponse(
            content={"status": health_status["status"]},
            status_code=status_code,
        )
    return JSONResponse(content=health_status, status_code=status_code)

@app.get("/ping", tags=["Health"])
async def ping():
    """Simple ping pour vérifier que l'API répond"""
    return {"ping": "pong", "timestamp": time.time()}

# ============================================
# ROUTERS API v1
# ============================================

# TODO: Décommenter au fur et à mesure de l'implémentation des modules

# # Authentification
# app.include_router(
#     auth.router,
#     prefix=f"{settings.API_PREFIX}/auth",
#     tags=["🔐 Authentication"]
# )

# # Camions & GPS
# app.include_router(
#     camions.router,
#     prefix=f"{settings.API_PREFIX}/camions",
#     tags=["🚛 Camions"]
# )

# app.include_router(
#     gps.router,
#     prefix=f"{settings.API_PREFIX}/gps",
#     tags=["📍 GPS Tracking"]
# )

# # Transit
# app.include_router(
#     transit.router,
#     prefix=f"{settings.API_PREFIX}/transit",
#     tags=["🚢 Transit"]
# )

# # FNE (Facturation Électronique)
# app.include_router(
#     fne.router,
#     prefix=f"{settings.API_PREFIX}/fne",
#     tags=["📄 FNE"]
# )

# # Sage (Read-Only)
# app.include_router(
#     sage.router,
#     prefix=f"{settings.API_PREFIX}/sage",
#     tags=["💼 Sage 100"]
# )

# ============================================
# MAIN (Development)
# ============================================

if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.RELOAD,
        log_level=settings.LOG_LEVEL.lower(),
        access_log=True,
    )
