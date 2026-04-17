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
from starlette.exceptions import HTTPException as StarletteHTTPException
import time
import uvicorn

from app.core.config import settings
from app.core.logging import setup_logging, get_logger
from app.core.database import check_postgres_connection, check_sqlserver_connection
from app.core.cache import async_check_redis_connection

# Configuration logging
setup_logging()
logger = get_logger(__name__)

# Création app FastAPI
app = FastAPI(
    title=settings.API_TITLE,
    description=settings.API_DESCRIPTION,
    version=settings.API_VERSION,
    docs_url=f"{settings.API_PREFIX}/docs",
    redoc_url=f"{settings.API_PREFIX}/redoc",
    openapi_url=f"{settings.API_PREFIX}/openapi.json",
)

# ============================================
# MIDDLEWARE
# ============================================

# CORS - Cross-Origin Resource Sharing
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=settings.ALLOWED_METHODS,
    allow_headers=settings.ALLOWED_HEADERS,
    expose_headers=["X-Total-Count", "X-Page", "X-Per-Page"],
)

# GZip Compression
app.add_middleware(GZipMiddleware, minimum_size=1000)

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
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": True,
            "message": "Erreur interne du serveur",
            "details": str(exc) if settings.DEBUG else "Une erreur est survenue",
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
    
    # Vérifier Redis
    try:
        redis_ok = await async_check_redis_connection()
        if redis_ok:
            logger.info("✅ Connexion Redis OK")
        else:
            logger.warning("⚠️ Connexion Redis échouée")
    except Exception as e:
        logger.error(f"❌ Erreur connexion Redis: {e}")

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
