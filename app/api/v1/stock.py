"""
Stock API Routes - Gestion stocks, mouvements, inventaires
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, or_
from typing import List, Optional
from datetime import datetime, date

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.models.stock import Stock, MouvementStock, Depot, Inventaire, InventaireLigne
from app.models.article import Article
from app.schemas.stock import *
from app.core.logging import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/stock", tags=["Stock"])


@router.get("/mouvements", response_model=List[MouvementStockResponse])
async def list_mouvements(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    article_id: Optional[int] = None,
    depot_id: Optional[int] = None,
    type_mouvement: Optional[str] = None,
    date_debut: Optional[date] = None,
    date_fin: Optional[date] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Liste mouvements stock"""
    query = db.query(MouvementStock).filter(MouvementStock.user_id == current_user.id)
    
    if article_id:
        query = query.filter(MouvementStock.article_id == article_id)
    if depot_id:
        query = query.filter(MouvementStock.depot_id == depot_id)
    if type_mouvement:
        query = query.filter(MouvementStock.type_mouvement == type_mouvement)
    if date_debut:
        query = query.filter(MouvementStock.date_mouvement >= datetime.combine(date_debut, datetime.min.time()))
    if date_fin:
        query = query.filter(MouvementStock.date_mouvement <= datetime.combine(date_fin, datetime.max.time()))
    
    return query.order_by(MouvementStock.date_mouvement.desc()).offset(skip).limit(limit).all()


@router.post("/mouvements", response_model=MouvementStockResponse, status_code=status.HTTP_201_CREATED)
async def create_mouvement(
    mouvement_data: MouvementStockCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Créer mouvement stock"""
    article = db.query(Article).filter(
        Article.id == mouvement_data.article_id,
        Article.user_id == current_user.id
    ).first()
    if not article:
        raise HTTPException(status_code=404, detail="Article non trouvé")
    
    depot = db.query(Depot).filter(
        Depot.id == mouvement_data.depot_id,
        Depot.user_id == current_user.id
    ).first()
    if not depot:
        raise HTTPException(status_code=404, detail="Dépôt non trouvé")
    
    stock = db.query(Stock).filter(
        Stock.article_id == mouvement_data.article_id,
        Stock.depot_id == mouvement_data.depot_id
    ).first()
    
    if not stock:
        stock = Stock(
            article_id=mouvement_data.article_id,
            depot_id=mouvement_data.depot_id,
            quantite_stock=0.0
        )
        db.add(stock)
    
    new_mvt = MouvementStock(
        user_id=current_user.id,
        user_saisi=current_user.email,
        **mouvement_data.dict()
    )
    new_mvt.valeur_mouvement = mouvement_data.quantite * mouvement_data.cout_unitaire
    
    db.add(new_mvt)
    
    stock.quantite_stock += mouvement_data.quantite
    stock.dernier_mouvement = mouvement_data.date_mouvement
    stock.recalculer_disponible()
    
    db.commit()
    db.refresh(new_mvt)
    
    return new_mvt


@router.post("/transfert", response_model=List[MouvementStockResponse])
async def transfert_stock(
    transfert_data: TransfertStockRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Transfert entre dépôts"""
    if transfert_data.depot_source_id == transfert_data.depot_destination_id:
        raise HTTPException(status_code=400, detail="Dépôts source et destination identiques")
    
    stock_source = db.query(Stock).filter(
        Stock.article_id == transfert_data.article_id,
        Stock.depot_id == transfert_data.depot_source_id
    ).first()
    
    if not stock_source or stock_source.quantite_disponible < transfert_data.quantite:
        raise HTTPException(status_code=400, detail="Stock source insuffisant")
    
    stock_dest = db.query(Stock).filter(
        Stock.article_id == transfert_data.article_id,
        Stock.depot_id == transfert_data.depot_destination_id
    ).first()
    
    if not stock_dest:
        stock_dest = Stock(
            article_id=transfert_data.article_id,
            depot_id=transfert_data.depot_destination_id,
            quantite_stock=0.0
        )
        db.add(stock_dest)
    
    mvt_sortie = MouvementStock(
        user_id=current_user.id,
        article_id=transfert_data.article_id,
        depot_id=transfert_data.depot_source_id,
        type_mouvement="transfert",
        date_mouvement=datetime.now(),
        quantite=-transfert_data.quantite,
        depot_destination_id=transfert_data.depot_destination_id,
        motif=transfert_data.motif,
        notes=transfert_data.notes,
        user_saisi=current_user.email
    )
    
    mvt_entree = MouvementStock(
        user_id=current_user.id,
        article_id=transfert_data.article_id,
        depot_id=transfert_data.depot_destination_id,
        type_mouvement="transfert",
        date_mouvement=datetime.now(),
        quantite=transfert_data.quantite,
        motif=transfert_data.motif,
        notes=transfert_data.notes,
        user_saisi=current_user.email
    )
    
    db.add(mvt_sortie)
    db.add(mvt_entree)
    
    stock_source.quantite_stock -= transfert_data.quantite
    stock_dest.quantite_stock += transfert_data.quantite
    
    db.commit()
    
    return [mvt_sortie, mvt_entree]


@router.get("/inventaires", response_model=List[InventaireResponse])
async def list_inventaires(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Liste inventaires"""
    return db.query(Inventaire).filter(
        Inventaire.user_id == current_user.id
    ).order_by(Inventaire.date_inventaire.desc()).all()


@router.post("/inventaires", response_model=InventaireResponse, status_code=status.HTTP_201_CREATED)
async def create_inventaire(
    inv_data: InventaireCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Créer session inventaire"""
    existing = db.query(Inventaire).filter(
        Inventaire.numero == inv_data.numero,
        Inventaire.user_id == current_user.id
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="Numéro inventaire existe")
    
    new_inv = Inventaire(
        user_id=current_user.id,
        **inv_data.dict()
    )
    
    db.add(new_inv)
    db.commit()
    db.refresh(new_inv)
    
    return new_inv


@router.get("/inventaires/{inventaire_id}", response_model=InventaireWithLignes)
async def get_inventaire(
    inventaire_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Inventaire avec lignes"""
    inv = db.query(Inventaire).filter(
        Inventaire.id == inventaire_id,
        Inventaire.user_id == current_user.id
    ).first()
    
    if not inv:
        raise HTTPException(status_code=404, detail="Inventaire non trouvé")
    
    return inv


@router.post("/inventaires/{inventaire_id}/lignes", response_model=InventaireLigneResponse)
async def add_inventaire_ligne(
    inventaire_id: int,
    ligne_data: InventaireLigneCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Ajouter comptage"""
    inv = db.query(Inventaire).filter(
        Inventaire.id == inventaire_id,
        Inventaire.user_id == current_user.id,
        Inventaire.statut == "en_cours"
    ).first()
    
    if not inv:
        raise HTTPException(status_code=404, detail="Inventaire non trouvé ou clos")
    
    new_ligne = InventaireLigne(
        inventaire_id=inventaire_id,
        date_comptage=datetime.now(),
        statut="compte",
        **ligne_data.dict()
    )
    
    new_ligne.calculer_ecart()
    
    db.add(new_ligne)
    inv.nb_lignes += 1
    if new_ligne.quantite_ecart != 0:
        inv.nb_ecarts += 1
        inv.valeur_ecart += new_ligne.valeur_ecart
    
    db.commit()
    db.refresh(new_ligne)
    
    return new_ligne


@router.post("/inventaires/{inventaire_id}/validate")
async def validate_inventaire(
    inventaire_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Valider inventaire et créer mouvements"""
    inv = db.query(Inventaire).filter(
        Inventaire.id == inventaire_id,
        Inventaire.user_id == current_user.id,
        Inventaire.statut == "en_cours"
    ).first()
    
    if not inv:
        raise HTTPException(status_code=404, detail="Inventaire non trouvé")
    
    for ligne in inv.lignes:
        if ligne.quantite_ecart != 0:
            mvt = MouvementStock(
                user_id=current_user.id,
                article_id=ligne.article_id,
                depot_id=inv.depot_id,
                type_mouvement="inventaire",
                date_mouvement=datetime.now(),
                quantite=ligne.quantite_ecart,
                cout_unitaire=ligne.cout_unitaire,
                valeur_mouvement=ligne.valeur_ecart,
                reference_document=inv.numero,
                motif="Ajustement inventaire",
                user_saisi=current_user.email
            )
            db.add(mvt)
            
            stock = db.query(Stock).filter(
                Stock.article_id == ligne.article_id,
                Stock.depot_id == inv.depot_id
            ).first()
            
            if stock:
                stock.quantite_stock = ligne.quantite_comptee
                stock.recalculer_disponible()
    
    inv.statut = "valide"
    inv.date_cloture = datetime.now()
    
    db.commit()
    
    return {"message": "Inventaire validé", "mouvements_crees": inv.nb_ecarts}
