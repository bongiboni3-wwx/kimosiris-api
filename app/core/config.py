"""
Configuration centrale Kimosiris API
Gestion de tous les paramètres via variables d'environnement
"""

from pydantic_settings import BaseSettings
from typing import List, Optional
import os
from pathlib import Path


class Settings(BaseSettings):
    """Configuration de l'application"""
    
    # ============================================
    # API Configuration
    # ============================================
    API_TITLE: str = "Kimosiris API"
    API_VERSION: str = "1.0.0"
    API_DESCRIPTION: str = "API Backend pour applications mobiles SAGE Plus"
    API_PREFIX: str = "/api/v1"
    
    # Environment
    ENVIRONMENT: str = "development"  # development | staging | production
    DEBUG: bool = False
    RELOAD: bool = False
    
    # Domain & URLs
    DOMAIN: str = "kimosiris.com"
    API_URL: str = "https://api.kimosiris.com"
    APP_URL: str = "https://app.kimosiris.com"
    ADMIN_URL: str = "https://admin.kimosiris.com"
    GPS_URL: str = "https://gps.kimosiris.com"
    
    # ============================================
    # Security
    # ============================================
    SECRET_KEY: str = "CHANGEZ-MOI-clé-secrète-ultra-longue-minimum-256-bits"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    JWT_ISSUER: str = "kimosiris-api"
    
    # ============================================
    # Database PostgreSQL (Mobile Sync)
    # ============================================
    POSTGRES_SERVER: str = "localhost"
    POSTGRES_PORT: int = 5432
    POSTGRES_USER: str = "kimosiris_user"
    POSTGRES_PASSWORD: str = ""
    POSTGRES_DB: str = "kimosiris_mobile"
    
    @property
    def POSTGRES_URL(self) -> str:
        """URL de connexion PostgreSQL (sync) - priorité à DATABASE_URL env var"""
        import os
        env_url = os.getenv("DATABASE_URL")
        if env_url:
            return env_url
        return f"postgresql://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}@{self.POSTGRES_SERVER}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
    
    @property
    def ASYNC_POSTGRES_URL(self) -> str:
        """URL de connexion PostgreSQL asynchrone - dérivée de DATABASE_URL"""
        import os
        env_url = os.getenv("DATABASE_URL")
        if env_url:
            # Convertir postgresql:// en postgresql+asyncpg://
            return env_url.replace("postgresql://", "postgresql+asyncpg://", 1)
        return f"postgresql+asyncpg://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}@{self.POSTGRES_SERVER}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
    
    # ============================================
    # Database SQL Server (Sage 100 - READ ONLY)
    # ============================================
    SQLSERVER_HOST: str = ""
    SQLSERVER_PORT: int = 1433
    SQLSERVER_USER: str = ""
    SQLSERVER_PASSWORD: str = ""
    SQLSERVER_DB: str = "BIJOU"
    SQLSERVER_DRIVER: str = "ODBC Driver 17 for SQL Server"
    
    @property
    def SQLSERVER_URL(self) -> str:
        """URL de connexion SQL Server"""
        return (
            f"mssql+pyodbc://{self.SQLSERVER_USER}:{self.SQLSERVER_PASSWORD}"
            f"@{self.SQLSERVER_HOST}:{self.SQLSERVER_PORT}/{self.SQLSERVER_DB}"
            f"?driver={self.SQLSERVER_DRIVER.replace(' ', '+')}"
        )
    
    # ============================================
    # Redis Cache & Sessions
    # ============================================
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_DB: int = 0
    REDIS_PASSWORD: Optional[str] = None
    REDIS_URL_OVERRIDE: Optional[str] = None  # Si défini, a priorité (utile Docker)
    
    @property
    def REDIS_URL(self) -> str:
        """URL de connexion Redis - utilise REDIS_URL_OVERRIDE si défini"""
        import os
        # Priorité 1: variable d'env REDIS_URL (passée par docker-compose)
        env_url = os.getenv("REDIS_URL")
        if env_url:
            return env_url
        # Priorité 2: construction depuis REDIS_HOST/PASSWORD
        if self.REDIS_PASSWORD:
            return f"redis://:{self.REDIS_PASSWORD}@{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"
        return f"redis://{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"
    
    # ============================================
    # CORS Configuration
    # ============================================
    ALLOWED_ORIGINS: List[str] = [
        "https://app.kimosiris.com",
        "https://admin.kimosiris.com",
        "https://gps.kimosiris.com",
        "http://localhost:3000",
        "http://localhost:8080",
    ]
    ALLOWED_METHODS: List[str] = ["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"]
    ALLOWED_HEADERS: List[str] = ["*"]
    
    # ============================================
    # Rate Limiting
    # ============================================
    RATE_LIMIT_PER_MINUTE: int = 100
    RATE_LIMIT_PER_HOUR: int = 1000
    
    # ============================================
    # Email Configuration
    # ============================================
    SMTP_HOST: str = "smtp.sendgrid.net"
    SMTP_PORT: int = 587
    SMTP_USER: str = "apikey"
    SMTP_PASSWORD: str = ""
    EMAIL_FROM: str = "noreply@kimosiris.com"
    EMAIL_FROM_NAME: str = "Kimosiris"
    
    # ============================================
    # Monitoring & Logging
    # ============================================
    SENTRY_DSN: Optional[str] = None
    LOG_LEVEL: str = "INFO"  # DEBUG | INFO | WARNING | ERROR | CRITICAL
    LOG_FILE: str = "logs/kimosiris-api.log"
    
    # ============================================
    # AI Configuration
    # ============================================
    # DeepSeek (Provider principal - comme app Windows)
    DEEPSEEK_API_KEY: Optional[str] = None
    DEEPSEEK_BASE_URL: str = "https://api.deepseek.com/v1"
    DEEPSEEK_MODEL: str = "deepseek-chat"  # ou deepseek-coder
    
    # OpenAI (Backup/Alternative)
    OPENAI_API_KEY: Optional[str] = None
    OPENAI_MODEL: str = "gpt-4-turbo-preview"
    
    # Anthropic Claude (Backup/Alternative)
    ANTHROPIC_API_KEY: Optional[str] = None
    ANTHROPIC_MODEL: str = "claude-3-opus-20240229"
    
    # AI General Settings
    AI_DEFAULT_PROVIDER: str = "deepseek"  # deepseek | openai | anthropic
    AI_MAX_TOKENS: int = 4096
    AI_TEMPERATURE: float = 0.7
    AI_TIMEOUT_SECONDS: int = 30
    
    # ============================================
    # GPS Tracking
    # ============================================
    GPS_UPDATE_INTERVAL_SECONDS: int = 5
    GPS_HISTORY_RETENTION_DAYS: int = 90
    GPS_MAX_SPEED_KMH: int = 200  # Alerte si dépassement
    
    # ============================================
    # File Upload
    # ============================================
    MAX_UPLOAD_SIZE_MB: int = 10
    UPLOAD_FOLDER: str = "uploads/"
    ALLOWED_EXTENSIONS: List[str] = ["pdf", "jpg", "jpeg", "png", "xlsx", "docx"]
    
    # ============================================
    # Background Tasks (Celery)
    # ============================================
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/2"
    
    # ============================================
    # Backup & Maintenance
    # ============================================
    BACKUP_ENABLED: bool = True
    BACKUP_SCHEDULE: str = "0 2 * * *"  # Cron: tous les jours à 2h
    BACKUP_RETENTION_DAYS: int = 30
    BACKUP_PATH: str = "/backups/"
    
    # ============================================
    # Project Paths
    # ============================================
    @property
    def PROJECT_ROOT(self) -> Path:
        """Racine du projet"""
        return Path(__file__).parent.parent.parent
    
    @property
    def LOGS_DIR(self) -> Path:
        """Dossier des logs"""
        logs_dir = self.PROJECT_ROOT / "logs"
        logs_dir.mkdir(exist_ok=True)
        return logs_dir
    
    @property
    def UPLOAD_DIR(self) -> Path:
        """Dossier des uploads"""
        upload_dir = self.PROJECT_ROOT / self.UPLOAD_FOLDER
        upload_dir.mkdir(exist_ok=True)
        return upload_dir
    
    # ============================================
    # Validators
    # ============================================
    def is_production(self) -> bool:
        """Vérifie si on est en production"""
        return self.ENVIRONMENT == "production"
    
    def is_development(self) -> bool:
        """Vérifie si on est en développement"""
        return self.ENVIRONMENT == "development"
    
    class Config:
        """Configuration Pydantic"""
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True
        extra = "ignore"  # Ignorer les variables env supplémentaires (évite extra_forbidden)


# Instance globale des settings
settings = Settings()


def get_settings() -> Settings:
    """Retourne l'instance singleton des settings (pour compatibilité)"""
    return settings


# Validation au chargement
if settings.SECRET_KEY == "CHANGEZ-MOI-clé-secrète-ultra-longue-minimum-256-bits":
    if settings.is_production():
        raise ValueError("⚠️ SECRET_KEY doit être changée en production !")
    print("⚠️ WARNING: Utilisation de la SECRET_KEY par défaut (développement uniquement)")

if not settings.POSTGRES_PASSWORD and settings.is_production():
    raise ValueError("⚠️ POSTGRES_PASSWORD est requis en production !")

if not settings.SQLSERVER_HOST and settings.is_production():
    print("⚠️ WARNING: SQLSERVER_HOST non configuré - Sage 100 inaccessible")
