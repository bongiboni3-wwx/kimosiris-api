"""
POS API Routes - Point de vente caisse
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List
from datetime import datetime, date

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.models.pos import VentePOS, VentePOSLigne, PaiementPOS, ClotureCaisse
from app.models.article import Article
from app.schemas.pos import *
from app.core.logging import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/pos", tags=["POS Caisse"])


@router.post("/ventes", response_model=VentePOSResponse, status_code=status.HTTP_201_CREATED)
async def create_vente_pos(
    vente_data: VentePOSCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Créer vente POS"""
    max_ticket = db.query(func.max(VentePOS.numero_ticket)).filter(
        VentePOS.user_id == current_user.id
    ).scalar()
    
    numero = f"TK{int(max_ticket[2:]) + 1:08d}" if max_ticket else "TK00000001"
    
    new_vente = VentePOS(
        user_id=current_user.id,
        numero_ticket=numero,
        vendeur_nom=vente_data.vendeur_nom or current_user.email,
        client_id=vente_data.client_id
    )
    
    db.add(new_vente)
    db.flush()
    
    for ligne_data in vente_data.lignes:
        article = db.query(Article).filter(
            Article.id == ligne_data.article_id,
            Article.user_id == current_user.id
        ).first()
        
        if not article:
            raise HTTPException(status_code=404, detail=f"Article {ligne_data.article_id} non trouvé")
        
        ligne = VentePOSLigne(
            vente_id=new_vente.id,
            article_id=article.id,
            article_reference=article.reference,
            article_libelle=article.libelle,
            quantite=ligne_data.quantite,
            prix_unitaire=ligne_data.prix_unitaire,
            taux_tva=article.taux_tva,
            taux_remise=ligne_data.taux_remise
        )
        
        ligne.montant_ht = ligne.quantite * ligne.prix_unitaire
        montant_net = ligne.montant_ht * (1 - ligne.taux_remise / 100)
        ligne.montant_tva = montant_net * ligne.taux_tva / 100
        ligne.montant_ttc = montant_net + ligne.montant_tva
        
        db.add(ligne)
    
    db.flush()
    
    new_vente.total_ht = sum(l.montant_ht for l in new_vente.lignes)
    new_vente.total_tva = sum(l.montant_tva for l in new_vente.lignes)
    new_vente.total_ttc = sum(l.montant_ttc for l in new_vente.lignes)
    
    db.commit()
    db.refresh(new_vente)
    
    return new_vente


@router.post("/ventes/{vente_id}/paiements", response_model=PaiementPOSResponse)
async def add_paiement(
    vente_id: int,
    paiement_data: PaiementPOSCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Ajouter paiement"""
    vente = db.query(VentePOS).filter(
        VentePOS.id == vente_id,
        VentePOS.user_id == current_user.id
    ).first()
    
    if not vente:
        raise HTTPException(status_code=404, detail="Vente non trouvée")
    
    new_paiement = PaiementPOS(
        vente_id=vente_id,
        **paiement_data.dict()
    )
    
    db.add(new_paiement)
    
    total_paye = sum(p.montant for p in vente.paiements) + paiement_data.montant
    
    if total_paye >= vente.total_ttc:
        vente.statut = "paye"
    
    db.commit()
    db.refresh(new_paiement)
    
    return new_paiement


@router.post("/clotures", response_model=ClotureResponse)
async def create_cloture(
    cloture_data: ClotureCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Clôturer caisse"""
    existing = db.query(ClotureCaisse).filter(
        ClotureCaisse.user_id == current_user.id,
        ClotureCaisse.date_cloture == cloture_data.date_cloture
    ).first()
    
    if existing:
        raise HTTPException(status_code=400, detail="Clôture existe déjà")
    
    ventes_jour = db.query(VentePOS).filter(
        VentePOS.user_id == current_user.id,
        func.date(VentePOS.date_vente) == cloture_data.date_cloture
    ).all()
    
    total_ventes = sum(v.total_ttc for v in ventes_jour)
    nb_ventes = len(ventes_jour)
    
    especes = sum(
        p.montant for v in ventes_jour for p in v.paiements
        if p.mode_paiement == "especes"
    )
    
    carte = sum(
        p.montant for v in ventes_jour for p in v.paiements
        if p.mode_paiement == "carte"
    )
    
    numero = f"CLO{cloture_data.date_cloture.strftime('%Y%m%d')}"
    
    new_cloture = ClotureCaisse(
        user_id=current_user.id,
        numero_cloture=numero,
        date_cloture=cloture_data.date_cloture,
        date_heure_cloture=datetime.now(),
        fonds_caisse_ouverture=cloture_data.fonds_caisse_ouverture,
        fonds_caisse_fermeture=cloture_data.especes_reel,
        nb_ventes=nb_ventes,
        total_ventes=total_ventes,
        especes_attendu=especes,
        especes_reel=cloture_data.especes_reel,
        ecart_especes=cloture_data.especes_reel - especes,
        carte_bancaire=carte,
        statut="cloturee",
        responsable=current_user.email,
        notes=cloture_data.notes
    )
    
    db.add(new_cloture)
    db.commit()
    db.refresh(new_cloture)
    
    return new_cloture


@router.get("/clotures", response_model=List[ClotureResponse])
async def list_clotures(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Liste clôtures"""
    return db.query(ClotureCaisse).filter(
        ClotureCaisse.user_id == current_user.id
    ).order_by(ClotureCaisse.date_cloture.desc()).limit(30).all()
