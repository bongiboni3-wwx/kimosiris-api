"""
Celery worker pour tâches asynchrones Kimosiris
- Sync SAGE (PostgreSQL <-> SQL Server)
- Envoi d'emails
- Génération PDF/Excel
- Backup planifié
"""

from celery import Celery
from app.core.config import settings

# Instance Celery
celery_app = Celery(
    "kimosiris",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=[
        # "app.tasks.sync",       # À créer plus tard
        # "app.tasks.email",      # À créer plus tard
        # "app.tasks.reports",    # À créer plus tard
    ],
)

# Configuration
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=30 * 60,  # 30 minutes max
    task_soft_time_limit=25 * 60,
    worker_prefetch_multiplier=1,
    worker_max_tasks_per_child=1000,
)

# Tâches planifiées (Celery Beat)
celery_app.conf.beat_schedule = {
    # Exemple: sync SAGE toutes les heures
    # "sync-sage-hourly": {
    #     "task": "app.tasks.sync.sync_sage_data",
    #     "schedule": 3600.0,
    # },
}


@celery_app.task(name="health_check")
def health_check():
    """Tâche de test pour vérifier que Celery fonctionne"""
    return {"status": "ok", "worker": "kimosiris"}


if __name__ == "__main__":
    celery_app.start()
