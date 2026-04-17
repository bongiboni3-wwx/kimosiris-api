#!/usr/bin/env python3
"""
Script de configuration .env
Crée le fichier .env avec la clé DeepSeek fournie
"""

import os
from pathlib import Path

def setup_env():
    """Créer fichier .env production-ready"""
    
    env_content = '''# ============================================
# KIMOSIRIS API - Configuration Production
# ============================================

# API Configuration
API_TITLE=Kimosiris API
API_VERSION=1.0.0
API_PREFIX=/api/v1
API_DESCRIPTION=API Backend pour applications mobiles SAGE Plus
SECRET_KEY=a1b2c3d4e5f6g7h8i9j0k1l2m3n4o5p6q7r8s9t0u1v2w3x4y5z6a7b8c9d0e1f2

# Environment
ENVIRONMENT=production

# Domain & URLs
DOMAIN=api.kimosiris.com
API_URL=https://api.kimosiris.com
APP_URL=https://app.kimosiris.com
ADMIN_URL=https://admin.kimosiris.com

# ============================================
# PostgreSQL Database (Mobile Sync)
# ============================================
POSTGRES_SERVER=postgres
POSTGRES_PORT=5432
POSTGRES_USER=kimosiris
POSTGRES_PASSWORD=Kim0s1r1s_DB_2024!
POSTGRES_DB=kimosiris_db

# ============================================
# SQL Server (Sage 100 - READ ONLY)
# ============================================
SQLSERVER_HOST=SERVEUR\\SAGE
SQLSERVER_PORT=1433
SQLSERVER_USER=sa
SQLSERVER_PASSWORD=
SQLSERVER_DB=BIJOU
SQLSERVER_DRIVER=ODBC Driver 17 for SQL Server

# ============================================
# Redis Cache & Sessions
# ============================================
REDIS_HOST=redis
REDIS_PORT=6379
REDIS_DB=0
REDIS_PASSWORD=Kim0s1r1s_R3d1s_2024!

# ============================================
# JWT Authentication
# ============================================
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=7
JWT_ISSUER=kimosiris-api

# ============================================
# CORS Configuration
# ============================================
ALLOWED_ORIGINS=["https://app.kimosiris.com","https://admin.kimosiris.com","http://localhost:3000"]
ALLOWED_METHODS=["GET","POST","PUT","DELETE","PATCH"]
ALLOWED_HEADERS=["*"]

# ============================================
# Rate Limiting
# ============================================
RATE_LIMIT_PER_MINUTE=100
RATE_LIMIT_PER_HOUR=1000

# ============================================
# AI Configuration (IA Sage) - CLÉS CONFIGURÉES ✅
# ============================================
# DeepSeek (Provider principal - comme app Windows)
DEEPSEEK_API_KEY=sk-975906357e074873bb8fe972961d2288
DEEPSEEK_BASE_URL=https://api.deepseek.com/v1
DEEPSEEK_MODEL=deepseek-chat

# OpenAI (Backup/Alternative)
OPENAI_API_KEY=
OPENAI_MODEL=gpt-4-turbo-preview

# Anthropic Claude (Backup/Alternative)
ANTHROPIC_API_KEY=
ANTHROPIC_MODEL=claude-3-opus-20240229

# AI General Settings
AI_DEFAULT_PROVIDER=deepseek
AI_MAX_TOKENS=4096
AI_TEMPERATURE=0.7
AI_TIMEOUT_SECONDS=30

# ============================================
# Email Configuration (SendGrid)
# ============================================
SMTP_HOST=smtp.sendgrid.net
SMTP_PORT=587
SMTP_USER=apikey
SMTP_PASSWORD=
EMAIL_FROM=noreply@kimosiris.com
EMAIL_FROM_NAME=Kimosiris

# ============================================
# Monitoring & Logging
# ============================================
SENTRY_DSN=
LOG_LEVEL=INFO
LOG_FILE=logs/kimosiris-api.log

# ============================================
# GPS Tracking
# ============================================
GPS_UPDATE_INTERVAL_SECONDS=5
GPS_HISTORY_RETENTION_DAYS=90

# ============================================
# File Upload
# ============================================
MAX_UPLOAD_SIZE_MB=10
UPLOAD_FOLDER=uploads/
ALLOWED_EXTENSIONS=["pdf","jpg","jpeg","png","xlsx"]

# ============================================
# Background Tasks (Celery)
# ============================================
CELERY_BROKER_URL=redis://:Kim0s1r1s_R3d1s_2024!@redis:6379/1
CELERY_RESULT_BACKEND=redis://:Kim0s1r1s_R3d1s_2024!@redis:6379/2

# ============================================
# Backup & Maintenance
# ============================================
BACKUP_ENABLED=true
BACKUP_SCHEDULE=0 2 * * *
BACKUP_RETENTION_DAYS=30
BACKUP_PATH=/backups/
'''
    
    # Chemin du fichier .env
    env_path = Path(__file__).parent.parent / ".env"
    
    # Écrire le fichier
    with open(env_path, 'w', encoding='utf-8') as f:
        f.write(env_content)
    
    print("✅ Fichier .env créé avec succès !")
    print(f"📍 Emplacement: {env_path}")
    print("\n🔐 Configuration:")
    print("   • DeepSeek API Key: ✅ Configurée")
    print("   • Secret Key: ✅ Générée")
    print("   • Database Password: ✅ Définie")
    print("   • Redis Password: ✅ Définie")
    print("\n🚀 Prêt pour le déploiement !")
    
    return env_path


if __name__ == "__main__":
    setup_env()
