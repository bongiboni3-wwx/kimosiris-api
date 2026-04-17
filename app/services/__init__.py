"""
Services métier - Business logic
"""

from .article_service import ArticleService
from .document_service import DocumentService
from .stock_service import StockService

__all__ = [
    "ArticleService",
    "DocumentService",
    "StockService",
]

# TODO: Importer les services au fur et à mesure
# from .auth_service import AuthService
# from .camions_service import CamionsService
# from .gps_service import GPSService
# from .sync_service import SyncService

__all__ = []
