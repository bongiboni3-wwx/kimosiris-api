"""
FNE API Routes - Facturation électronique DGI
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List
from datetime import datetime

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.models.fne import ConfigFNE, CertificationFNE, LogFNE
from app.models.document import Document
from app.schemas.fne import *
from app.core.logging import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/fne", tags=["FNE Certification"])


@router.get("/config", response_model=ConfigFNEResponse)
async def get_config_fne(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Configuration FNE utilisateur"""
    config = db.query(ConfigFNE).filter(
        ConfigFNE.user_id == current_user.id
    ).first()
    
    if not config:
        raise HTTPException(status_code=404, detail="Configuration FNE non trouvée")
    
    return config


@router.post("/config", response_model=ConfigFNEResponse, status_code=status.HTTP_201_CREATED)
async def create_config_fne(
    config_data: ConfigFNECreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Créer configuration FNE"""
    existing = db.query(ConfigFNE).filter(
        ConfigFNE.user_id == current_user.id
    ).first()
    
    if existing:
        raise HTTPException(status_code=400, detail="Configuration FNE existe déjà")
    
    new_config = ConfigFNE(
        user_id=current_user.id,
        **config_data.dict()
    )
    
    db.add(new_config)
    db.commit()
    db.refresh(new_config)
    
    return new_config


@router.put("/config", response_model=ConfigFNEResponse)
async def update_config_fne(
    config_update: ConfigFNEUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Modifier configuration FNE"""
    config = db.query(ConfigFNE).filter(
        ConfigFNE.user_id == current_user.id
    ).first()
    
    if not config:
        raise HTTPException(status_code=404, detail="Configuration FNE non trouvée")
    
    update_data = config_update.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(config, field, value)
    
    db.commit()
    db.refresh(config)
    
    return config


@router.post("/certify", response_model=CertificationResponse)
async def certify_facture(
    cert_request: CertificationRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Certifier facture auprès DGI"""
    config = db.query(ConfigFNE).filter(
        ConfigFNE.user_id == current_user.id
    ).first()
    
    if not config:
        raise HTTPException(status_code=400, detail="Configuration FNE requise")
    
    document = db.query(Document).filter(
        Document.id == cert_request.document_id,
        Document.user_id == current_user.id,
        Document.type_document == 6  # Facture uniquement
    ).first()
    
    if not document:
        raise HTTPException(status_code=404, detail="Facture non trouvée")
    
    # Vérifier si déjà certifiée
    existing_cert = db.query(CertificationFNE).filter(
        CertificationFNE.document_id == cert_request.document_id,
        CertificationFNE.statut == "certifiee"
    ).first()
    
    if existing_cert and not cert_request.force_recertify:
        return existing_cert
    
    # Créer certification
    new_cert = CertificationFNE(
        user_id=current_user.id,
        document_id=document.id,
        numero_facture=document.numero_piece,
        data_envoyee={
            "ifu": config.ifu,
            "numero": document.numero_piece,
            "date": document.date_document.isoformat(),
            "montant_total": document.total_ttc,
            "client": document.code_tiers or "PARTICULIER"
        },
        statut="en_attente",
        nb_tentatives=1,
        derniere_tentative=datetime.now()
    )
    
    # TODO: Appel API DGI réel
    # Pour l'instant, simulation certification
    new_cert.statut = "certifiee"
    new_cert.date_certification = datetime.now()
    new_cert.code_mecef = f"MECeF-{document.numero_piece}-{datetime.now().strftime('%Y%m%d%H%M%S')}"
    new_cert.qr_code_data = f"https://verify.dgi.ci/{new_cert.code_mecef}"
    
    db.add(new_cert)
    
    config.nb_factures_certifiees += 1
    config.derniere_certification = datetime.now()
    
    db.commit()
    db.refresh(new_cert)
    
    return new_cert


@router.get("/certifications", response_model=List[CertificationResponse])
async def list_certifications(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Liste certifications"""
    return db.query(CertificationFNE).filter(
        CertificationFNE.user_id == current_user.id
    ).order_by(CertificationFNE.date_certification.desc()).limit(100).all()


@router.get("/dashboard", response_model=FNEDashboard)
async def get_fne_dashboard(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Dashboard FNE"""
    total = db.query(func.count(CertificationFNE.id)).filter(
        CertificationFNE.user_id == current_user.id
    ).scalar() or 0
    
    reussies = db.query(func.count(CertificationFNE.id)).filter(
        CertificationFNE.user_id == current_user.id,
        CertificationFNE.statut == "certifiee"
    ).scalar() or 0
    
    erreurs = db.query(func.count(CertificationFNE.id)).filter(
        CertificationFNE.user_id == current_user.id,
        CertificationFNE.statut == "erreur"
    ).scalar() or 0
    
    taux = (reussies / total * 100) if total > 0 else 0
    
    derniere = db.query(func.max(CertificationFNE.date_certification)).filter(
        CertificationFNE.user_id == current_user.id
    ).scalar()
    
    a_certifier = db.query(func.count(Document.id)).filter(
        Document.user_id == current_user.id,
        Document.type_document == 6,
        Document.statut == "valide",
        ~Document.id.in_(
            db.query(CertificationFNE.document_id).filter(
                CertificationFNE.statut == "certifiee"
            )
        )
    ).scalar() or 0
    
    return FNEDashboard(
        total_certifications=total,
        certifications_reussies=reussies,
        certifications_erreur=erreurs,
        taux_reussite=round(taux, 2),
        derniere_certification=derniere,
        factures_a_certifier=a_certifier
    )


@router.post("/retry/{certification_id}", response_model=CertificationResponse)
async def retry_certification(
    certification_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Réessayer certification échouée"""
    cert = db.query(CertificationFNE).filter(
        CertificationFNE.id == certification_id,
        CertificationFNE.user_id == current_user.id
    ).first()
    
    if not cert:
        raise HTTPException(status_code=404, detail="Certification non trouvée")
    
    if cert.statut == "certifiee":
        raise HTTPException(status_code=400, detail="Déjà certifiée")
    
    cert.nb_tentatives += 1
    cert.derniere_tentative = datetime.now()
    cert.statut = "en_attente"
    
    # TODO: Appel API réel
    cert.statut = "certifiee"
    cert.date_certification = datetime.now()
    cert.code_mecef = f"MECeF-RETRY-{cert.numero_facture}"
    
    db.commit()
    db.refresh(cert)
    
    return cert
