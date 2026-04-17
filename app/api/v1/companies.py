"""
Companies API Routes - Gestion multi-tenant des entreprises et config SAGE
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field
from typing import Optional

from app.core.database import get_db
from app.core.security import get_current_user
from app.core.encryption import encrypt
from app.core.logging import get_logger
from app.models.user import User
from app.models.company import Company
from app.services.sage_engine_manager import sage_manager

logger = get_logger(__name__)
router = APIRouter(prefix="/companies", tags=["Companies (Multi-tenant)"])


# ============================================
# Schemas Pydantic
# ============================================

class CompanyCreate(BaseModel):
    """Création d'une nouvelle entreprise"""
    name: str = Field(..., min_length=2, max_length=255)
    slug: str = Field(..., min_length=2, max_length=100, pattern="^[a-z0-9-]+$")
    siret: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    country: str = "Côte d'Ivoire"


class SageConfigUpdate(BaseModel):
    """Mise à jour config SAGE d'une company"""
    sqlserver_host: str = Field(..., description="Ex: SERVEUR\\SAGE ou 192.168.1.10")
    sqlserver_port: int = 1433
    sqlserver_database: str = Field(..., description="Ex: BIJOU")
    sqlserver_user: str
    sqlserver_password: str = Field(..., description="Password en clair - sera chiffré")
    sqlserver_driver: str = "ODBC Driver 17 for SQL Server"


class SageTestRequest(BaseModel):
    """Test de connexion SAGE (sans sauvegarder)"""
    sqlserver_host: str
    sqlserver_port: int = 1433
    sqlserver_database: str
    sqlserver_user: str
    sqlserver_password: str
    sqlserver_driver: str = "ODBC Driver 17 for SQL Server"


class CompanyResponse(BaseModel):
    id: int
    name: str
    slug: str
    email: Optional[str]
    has_sage_config: bool
    sqlserver_host: Optional[str]
    sqlserver_database: Optional[str]
    is_active: bool
    subscription_plan: str
    
    class Config:
        from_attributes = True


# ============================================
# Routes
# ============================================

@router.post("", response_model=CompanyResponse, status_code=status.HTTP_201_CREATED)
async def create_company(
    data: CompanyCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Créer une nouvelle entreprise (l'utilisateur devient membre)"""
    # Vérifier unicité du slug
    if db.query(Company).filter(Company.slug == data.slug).first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Slug '{data.slug}' déjà utilisé",
        )
    
    company = Company(**data.model_dump())
    db.add(company)
    db.flush()
    
    # Attacher l'utilisateur créateur
    current_user.company_id = company.id
    db.commit()
    db.refresh(company)
    
    logger.info(f"✅ Company créée: {company.name} (user {current_user.id})")
    return CompanyResponse(
        id=company.id,
        name=company.name,
        slug=company.slug,
        email=company.email,
        has_sage_config=company.has_sage_config(),
        sqlserver_host=company.sqlserver_host,
        sqlserver_database=company.sqlserver_database,
        is_active=company.is_active,
        subscription_plan=company.subscription_plan,
    )


@router.get("/me", response_model=CompanyResponse)
async def get_my_company(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Récupérer l'entreprise de l'utilisateur connecté"""
    if not current_user.company_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Utilisateur non rattaché à une entreprise",
        )
    
    company = db.query(Company).get(current_user.company_id)
    if not company:
        raise HTTPException(status_code=404, detail="Company introuvable")
    
    return CompanyResponse(
        id=company.id,
        name=company.name,
        slug=company.slug,
        email=company.email,
        has_sage_config=company.has_sage_config(),
        sqlserver_host=company.sqlserver_host,
        sqlserver_database=company.sqlserver_database,
        is_active=company.is_active,
        subscription_plan=company.subscription_plan,
    )


@router.put("/me/sage", status_code=status.HTTP_200_OK)
async def update_company_sage_config(
    config: SageConfigUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Met à jour la config SAGE de l'entreprise.
    Le password est chiffré avec Fernet avant sauvegarde.
    """
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Seuls les admins peuvent modifier la config SAGE de l'entreprise",
        )
    
    if not current_user.company_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Utilisateur non rattaché à une entreprise",
        )
    
    company = db.query(Company).get(current_user.company_id)
    if not company:
        raise HTTPException(status_code=404, detail="Company introuvable")
    
    # Invalider l'ancien engine en cache si existant
    if company.has_sage_config():
        sage_manager.invalidate({
            "sqlserver_host": company.sqlserver_host,
            "sqlserver_port": company.sqlserver_port,
            "sqlserver_database": company.sqlserver_database,
            "sqlserver_user": company.sqlserver_user,
        })
    
    # Mettre à jour
    company.sqlserver_host = config.sqlserver_host
    company.sqlserver_port = config.sqlserver_port
    company.sqlserver_database = config.sqlserver_database
    company.sqlserver_user = config.sqlserver_user
    company.sqlserver_password = encrypt(config.sqlserver_password)  # Chiffrer
    company.sqlserver_driver = config.sqlserver_driver
    
    db.commit()
    
    logger.info(f"✅ Config SAGE mise à jour pour company {company.id}")
    return {"message": "Configuration SAGE mise à jour", "company_id": company.id}


@router.post("/sage/test")
async def test_sage_connection(
    config: SageTestRequest,
    current_user: User = Depends(get_current_user),
):
    """
    Teste une connexion SAGE sans la sauvegarder.
    Utile pour valider la config avant de l'enregistrer.
    """
    success, message = sage_manager.test_connection({
        "sqlserver_host": config.sqlserver_host,
        "sqlserver_port": config.sqlserver_port,
        "sqlserver_database": config.sqlserver_database,
        "sqlserver_user": config.sqlserver_user,
        "sqlserver_password_plaintext": config.sqlserver_password,
        "sqlserver_driver": config.sqlserver_driver,
    })
    
    return {
        "success": success,
        "message": message,
        "tested_host": config.sqlserver_host,
        "tested_database": config.sqlserver_database,
    }


@router.get("/sage/stats")
async def get_sage_cache_stats(
    current_user: User = Depends(get_current_user),
):
    """Statistiques du cache d'engines SAGE (debug admin)"""
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin requis")
    return sage_manager.stats()


@router.post("/sage/test-my-connection")
async def test_my_sage_connection(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Teste la connexion SAGE effective de l'utilisateur courant
    (utilise sa config hybride: override perso ou company).
    """
    # Recharger user avec relation company
    user = db.query(User).filter(User.id == current_user.id).first()
    config = user.get_effective_sage_config()
    
    if not config:
        return {
            "success": False,
            "message": "Aucune config SAGE disponible (ni sur user, ni sur company)",
            "source": None,
        }
    
    engine = sage_manager.get_engine(config)
    if engine is None:
        return {
            "success": False,
            "message": "Impossible de créer l'engine SAGE (vérifiez credentials)",
            "source": config["source"],
        }
    
    try:
        from sqlalchemy import text
        with engine.connect() as conn:
            result = conn.execute(text("SELECT @@VERSION AS version"))
            version = result.scalar()
        return {
            "success": True,
            "message": "Connexion SAGE OK",
            "source": config["source"],
            "database": config["sqlserver_database"],
            "host": config["sqlserver_host"],
            "sqlserver_version": str(version)[:100] if version else None,
        }
    except Exception as e:
        return {
            "success": False,
            "message": f"Erreur connexion: {e}",
            "source": config["source"],
        }
