"""
Configuration du système de logging Kimosiris API
Logs structurés JSON pour production
"""

import logging
import sys
from pathlib import Path
from loguru import logger
from app.core.config import settings


def setup_logging():
    """Configure le système de logging"""
    
    # Retirer les handlers par défaut
    logger.remove()
    
    # Format pour développement (console colorée)
    if settings.is_development():
        logger.add(
            sys.stderr,
            format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
            level=settings.LOG_LEVEL,
            colorize=True,
        )
    
    # Format pour production (JSON structuré)
    else:
        logger.add(
            sys.stderr,
            format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} - {message}",
            level=settings.LOG_LEVEL,
            serialize=True,  # JSON
        )
    
    # Fichier de logs (rotation automatique)
    logger.add(
        settings.LOGS_DIR / "kimosiris-api.log",
        rotation="500 MB",  # Nouveau fichier à 500 MB
        retention="30 days",  # Garder 30 jours
        compression="zip",  # Compresser les anciens logs
        level=settings.LOG_LEVEL,
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} - {message}",
        enqueue=True,  # Thread-safe
    )
    
    # Fichier d'erreurs uniquement
    logger.add(
        settings.LOGS_DIR / "errors.log",
        rotation="100 MB",
        retention="60 days",
        compression="zip",
        level="ERROR",
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} - {message}",
        enqueue=True,
    )
    
    # Intercepter les logs standard Python
    class InterceptHandler(logging.Handler):
        def emit(self, record):
            # Obtenir le logger loguru correspondant
            try:
                level = logger.level(record.levelname).name
            except ValueError:
                level = record.levelno

            # Trouver l'appelant
            frame, depth = logging.currentframe(), 2
            while frame.f_code.co_filename == logging.__file__:
                frame = frame.f_back
                depth += 1

            logger.opt(depth=depth, exception=record.exc_info).log(level, record.getMessage())
    
    # Appliquer à tous les loggers Python
    logging.basicConfig(handlers=[InterceptHandler()], level=0)
    for _logger in [
        "uvicorn",
        "uvicorn.error",
        "uvicorn.access",
        "fastapi",
        "sqlalchemy",
    ]:
        logging.getLogger(_logger).handlers = [InterceptHandler()]
    
    logger.info("✅ Système de logging configuré")


def get_logger(name: str):
    """Retourne un logger pour un module spécifique"""
    return logger.bind(module=name)
