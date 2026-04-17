"""
Dépôts API Routes - Gestion entrepôts
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List, Optional

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.models.stock import Depot, Stock
from app.schemas.stock import DepotCreate, DepotUpdate, DepotResponse, StockResponse
from app.core.logging import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/depots", tags=["Dépôts"])


@router.post("/", response_model=DepotResponse, status_code=status.HTTP_201_CREATED)
async def create_depot(
    depot_data: DepotCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Créer dépôt"""
    existing = db.query(Depot).filter(
        Depot.code == depot_data.code,
        Depot.user_id == current_user.id
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="Code dépôt existe")
    
    if depot_data.depot_principal:
        db.query(Depot).filter(
            Depot.user_id == current_user.id,
            Depot.depot_principal == True
        ).update({"depot_principal": False})
    
    new_depot = Depot(
        user_id=current_user.id,
        **depot_data.dict()
    )
    
    db.add(new_depot)
    db.commit()
    db.refresh(new_depot)
    
    return new_depot


@router.get("/", response_model=List[DepotResponse])
async def list_depots(
    actifs_uniquement: bool = True,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Liste dépôts"""
    query = db.query(Depot).filter(Depot.user_id == current_user.id)
    
    if actifs_uniquement:
        query = query.filter(Depot.actif == True)
    
    return query.order_by(Depot.code).all()


@router.get("/{depot_id}", response_model=DepotResponse)
async def get_depot(
    depot_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Dépôt détails"""
    depot = db.query(Depot).filter(
        Depot.id == depot_id,
        Depot.user_id == current_user.id
    ).first()
    
    if not depot:
        raise HTTPException(status_code=404, detail="Dépôt non trouvé")
    
    return depot


@router.put("/{depot_id}", response_model=DepotResponse)
async def update_depot(
    depot_id: int,
    depot_update: DepotUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Modifier dépôt"""
    depot = db.query(Depot).filter(
        Depot.id == depot_id,
        Depot.user_id == current_user.id
    ).first()
    
    if not depot:
        raise HTTPException(status_code=404, detail="Dépôt non trouvé")
    
    if depot_update.depot_principal and not depot.depot_principal:
        db.query(Depot).filter(
            Depot.user_id == current_user.id,
            Depot.depot_principal == True
        ).update({"depot_principal": False})
    
    update_data = depot_update.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(depot, field, value)
    
    db.commit()
    db.refresh(depot)
    
    return depot


@router.delete("/{depot_id}")
async def delete_depot(
    depot_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Supprimer dépôt"""
    depot = db.query(Depot).filter(
        Depot.id == depot_id,
        Depot.user_id == current_user.id
    ).first()
    
    if not depot:
        raise HTTPException(status_code=404, detail="Dépôt non trouvé")
    
    nb_stocks = db.query(func.count(Stock.id)).filter(
        Stock.depot_id == depot_id,
        Stock.quantite_stock > 0
    ).scalar()
    
    if nb_stocks > 0:
        raise HTTPException(status_code=400, detail=f"Dépôt contient {nb_stocks} articles en stock")
    
    code = depot.code
    db.delete(depot)
    db.commit()
    
    return {"message": "Dépôt supprimé", "code": code}


@router.get("/{depot_id}/stock", response_model=List[StockResponse])
async def get_depot_stock(
    depot_id: int,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Stock complet dépôt"""
    depot = db.query(Depot).filter(
        Depot.id == depot_id,
        Depot.user_id == current_user.id
    ).first()
    
    if not depot:
        raise HTTPException(status_code=404, detail="Dépôt non trouvé")
    
    return db.query(Stock).filter(
        Stock.depot_id == depot_id,
        Stock.quantite_stock > 0
    ).offset(skip).limit(limit).all()
