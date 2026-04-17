"""
Cargo API Routes - Gestion conteneurs transit
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import date

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.models.cargo import Cargaison, CargaisonProduit
from app.models.article import Article
from app.schemas.cargo import *
from app.core.logging import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/cargo", tags=["Cargo Transit"])


@router.post("/", response_model=CargaisonResponse, status_code=status.HTTP_201_CREATED)
async def create_cargaison(
    cargo_data: CargaisonCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Créer cargaison/conteneur"""
    existing = db.query(Cargaison).filter(
        Cargaison.numero_cargaison == cargo_data.numero_cargaison,
        Cargaison.user_id == current_user.id
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="Numéro cargaison existe")
    
    new_cargo = Cargaison(
        user_id=current_user.id,
        **cargo_data.dict(exclude={"produits"})
    )
    
    db.add(new_cargo)
    db.flush()
    
    poids_total = 0.0
    volume_total = 0.0
    valeur_totale = 0.0
    
    for prod_data in cargo_data.produits:
        if prod_data.article_id:
            article = db.query(Article).filter(
                Article.id == prod_data.article_id,
                Article.user_id == current_user.id
            ).first()
            if article:
                prod_data.article_reference = article.reference
        
        produit = CargaisonProduit(
            cargaison_id=new_cargo.id,
            article_reference=prod_data.article_reference if hasattr(prod_data, 'article_reference') else None,
            **prod_data.dict()
        )
        
        produit.calculer_totaux()
        poids_total += produit.poids_total_kg
        volume_total += produit.volume_m3
        valeur_totale += produit.valeur_totale
        
        db.add(produit)
    
    new_cargo.poids_brut_kg = poids_total
    new_cargo.volume_m3 = volume_total
    new_cargo.valeur_declaree = valeur_totale
    
    db.commit()
    db.refresh(new_cargo)
    
    return new_cargo


@router.get("/", response_model=List[CargaisonResponse])
async def list_cargaisons(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    statut: Optional[str] = None,
    search: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Liste cargaisons"""
    query = db.query(Cargaison).filter(Cargaison.user_id == current_user.id)
    
    if statut:
        query = query.filter(Cargaison.statut == statut)
    
    if search:
        pattern = f"%{search}%"
        query = query.filter(
            (Cargaison.numero_cargaison.ilike(pattern)) |
            (Cargaison.numero_conteneur.ilike(pattern)) |
            (Cargaison.client_nom.ilike(pattern))
        )
    
    return query.order_by(Cargaison.date_chargement.desc()).offset(skip).limit(limit).all()


@router.get("/{cargo_id}", response_model=CargaisonWithProduits)
async def get_cargaison(
    cargo_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Cargaison avec produits"""
    cargo = db.query(Cargaison).filter(
        Cargaison.id == cargo_id,
        Cargaison.user_id == current_user.id
    ).first()
    
    if not cargo:
        raise HTTPException(status_code=404, detail="Cargaison non trouvée")
    
    return cargo


@router.put("/{cargo_id}", response_model=CargaisonResponse)
async def update_cargaison(
    cargo_id: int,
    cargo_update: CargaisonUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Modifier cargaison"""
    cargo = db.query(Cargaison).filter(
        Cargaison.id == cargo_id,
        Cargaison.user_id == current_user.id
    ).first()
    
    if not cargo:
        raise HTTPException(status_code=404, detail="Cargaison non trouvée")
    
    update_data = cargo_update.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(cargo, field, value)
    
    db.commit()
    db.refresh(cargo)
    
    return cargo


@router.delete("/{cargo_id}")
async def delete_cargaison(
    cargo_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Supprimer cargaison"""
    cargo = db.query(Cargaison).filter(
        Cargaison.id == cargo_id,
        Cargaison.user_id == current_user.id
    ).first()
    
    if not cargo:
        raise HTTPException(status_code=404, detail="Cargaison non trouvée")
    
    numero = cargo.numero_cargaison
    db.delete(cargo)
    db.commit()
    
    return {"message": "Cargaison supprimée", "numero": numero}


@router.post("/{cargo_id}/produits", response_model=CargaisonProduitResponse)
async def add_produit(
    cargo_id: int,
    produit_data: CargaisonProduitCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Ajouter produit à cargaison"""
    cargo = db.query(Cargaison).filter(
        Cargaison.id == cargo_id,
        Cargaison.user_id == current_user.id
    ).first()
    
    if not cargo:
        raise HTTPException(status_code=404, detail="Cargaison non trouvée")
    
    new_produit = CargaisonProduit(
        cargaison_id=cargo_id,
        **produit_data.dict()
    )
    
    new_produit.calculer_totaux()
    
    db.add(new_produit)
    
    cargo.poids_brut_kg += new_produit.poids_total_kg
    cargo.volume_m3 += new_produit.volume_m3
    cargo.valeur_declaree += new_produit.valeur_totale
    
    db.commit()
    db.refresh(new_produit)
    
    return new_produit
