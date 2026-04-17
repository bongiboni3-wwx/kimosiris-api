"""
Fournisseurs API Routes - Gestion achats
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import or_
from typing import List, Optional

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.models.client import Tiers
from app.schemas.client import (
    FournisseurCreate,
    FournisseurUpdate,
    FournisseurResponse,
    FournisseurWithDetails,
    FournisseurStats,
)
from app.core.logging import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/fournisseurs", tags=["Fournisseurs"])


@router.post("/", response_model=FournisseurResponse, status_code=status.HTTP_201_CREATED)
async def create_fournisseur(
    fournisseur_data: FournisseurCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Créer nouveau fournisseur"""
    logger.info(f"Création fournisseur: {fournisseur_data.code}")
    
    existing = db.query(Tiers).filter(
        Tiers.code == fournisseur_data.code,
        Tiers.user_id == current_user.id,
        Tiers.type_tiers == "fournisseur"
    ).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Fournisseur existe déjà")
    
    new_fournisseur = Tiers(
        user_id=current_user.id,
        type_tiers="fournisseur",
        **fournisseur_data.dict(exclude={"type_tiers"})
    )
    
    db.add(new_fournisseur)
    db.commit()
    db.refresh(new_fournisseur)
    
    return new_fournisseur


@router.get("/", response_model=List[FournisseurResponse])
async def list_fournisseurs(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    search: Optional[str] = None,
    ville: Optional[str] = None,
    actifs_uniquement: bool = True,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Lister fournisseurs"""
    query = db.query(Tiers).filter(
        Tiers.user_id == current_user.id,
        Tiers.type_tiers == "fournisseur"
    )
    
    if actifs_uniquement:
        query = query.filter(Tiers.tiers_actif == True)
    
    if search:
        pattern = f"%{search}%"
        query = query.filter(
            or_(
                Tiers.code.ilike(pattern),
                Tiers.raison_sociale.ilike(pattern),
                Tiers.telephone.ilike(pattern)
            )
        )
    
    if ville:
        query = query.filter(Tiers.ville.ilike(f"%{ville}%"))
    
    return query.order_by(Tiers.raison_sociale).offset(skip).limit(limit).all()


@router.get("/{fournisseur_id}", response_model=FournisseurWithDetails)
async def get_fournisseur(
    fournisseur_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Fournisseur détails"""
    fournisseur = db.query(Tiers).filter(
        Tiers.id == fournisseur_id,
        Tiers.user_id == current_user.id,
        Tiers.type_tiers == "fournisseur"
    ).first()
    
    if not fournisseur:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Fournisseur non trouvé")
    
    return fournisseur


@router.put("/{fournisseur_id}", response_model=FournisseurResponse)
async def update_fournisseur(
    fournisseur_id: int,
    fournisseur_update: FournisseurUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Mettre à jour fournisseur"""
    fournisseur = db.query(Tiers).filter(
        Tiers.id == fournisseur_id,
        Tiers.user_id == current_user.id,
        Tiers.type_tiers == "fournisseur"
    ).first()
    
    if not fournisseur:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Fournisseur non trouvé")
    
    update_data = fournisseur_update.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(fournisseur, field, value)
    
    db.commit()
    db.refresh(fournisseur)
    
    return fournisseur


@router.delete("/{fournisseur_id}")
async def delete_fournisseur(
    fournisseur_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Supprimer fournisseur"""
    fournisseur = db.query(Tiers).filter(
        Tiers.id == fournisseur_id,
        Tiers.user_id == current_user.id,
        Tiers.type_tiers == "fournisseur"
    ).first()
    
    if not fournisseur:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Fournisseur non trouvé")
    
    code = fournisseur.code
    db.delete(fournisseur)
    db.commit()
    
    return {"message": "Fournisseur supprimé", "code": code}


@router.get("/{fournisseur_id}/stats", response_model=FournisseurStats)
async def get_fournisseur_stats(
    fournisseur_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Statistiques fournisseur"""
    fournisseur = db.query(Tiers).filter(
        Tiers.id == fournisseur_id,
        Tiers.user_id == current_user.id,
        Tiers.type_tiers == "fournisseur"
    ).first()
    
    if not fournisseur:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Fournisseur non trouvé")
    
    return FournisseurStats(
        client_id=fournisseur.id,
        code=fournisseur.code,
        raison_sociale=fournisseur.raison_sociale,
        total_ca=fournisseur.total_ca,
        ca_mois=0.0,
        ca_annee=fournisseur.total_ca,
        nb_factures=fournisseur.nb_documents_total,
        nb_devis=0,
        nb_commandes=0,
        solde_compte=fournisseur.solde_compte,
        encours_actuel=fournisseur.encours_actuel,
        encours_autorise=fournisseur.encours_autorise,
        taux_utilisation_encours=0.0,
        retard_moyen_paiement_jours=0.0,
        delai_moyen_paiement_jours=float(fournisseur.delai_paiement_jours),
        taux_transformation_devis=0.0,
        panier_moyen=0.0,
        derniere_commande=fournisseur.date_dernier_achat,
        dernier_paiement=None
    )
