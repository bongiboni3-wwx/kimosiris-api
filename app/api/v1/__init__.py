"""
API v1 - Routes principales
"""

# TODO: Importer les routers au fur et à mesure
from fastapi import APIRouter

# Importer les routes
from .auth import router as auth_router
from .companies import router as companies_router
from .users import router as users_router
from .vehicules import router as vehicules_router
from .conducteurs import router as conducteurs_router
from .missions import router as missions_router
from .gps import router as gps_router
from .articles import router as articles_router
from .familles import router as familles_router
from .clients import router as clients_router
from .fournisseurs import router as fournisseurs_router
from .documents import router as documents_router
from .stock import router as stock_router
from .depots import router as depots_router
from .dashboard import router as dashboard_router
from .pos import router as pos_router
from .cargo import router as cargo_router
from .fne import router as fne_router
from .rapports import router as rapports_router
from .parametres import router as parametres_router
from .ai_chat import router as ai_chat_router
from .chat_users import router as chat_users_router
from .fne_excel import router as fne_excel_router
from .ai_test import router as ai_test_router

# Créer router principal v1
router = APIRouter()

# Enregistrer les routes
router.include_router(auth_router)
router.include_router(companies_router)
router.include_router(users_router)
router.include_router(vehicules_router)
router.include_router(conducteurs_router)
router.include_router(missions_router)
router.include_router(gps_router)
router.include_router(articles_router)
router.include_router(familles_router)
router.include_router(clients_router)
router.include_router(fournisseurs_router)
router.include_router(documents_router)
router.include_router(stock_router)
router.include_router(depots_router)
router.include_router(dashboard_router)
router.include_router(pos_router)
router.include_router(cargo_router)
router.include_router(fne_router)
router.include_router(rapports_router)
router.include_router(parametres_router)
router.include_router(ai_chat_router)
router.include_router(chat_users_router)
router.include_router(fne_excel_router)
router.include_router(ai_test_router)

__all__ = [router]
