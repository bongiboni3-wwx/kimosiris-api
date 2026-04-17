"""
Rapports API Routes - Génération 33 types rapports
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import func, and_, or_
from typing import Dict, Any
from datetime import datetime
import uuid

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.models.client import Tiers
from app.models.article import Article, Famille
from app.models.document import Document, DocumentLigne
from app.models.stock import Stock, MouvementStock, Depot
from app.models.pos import VentePOS, ClotureCaisse
from app.models.vehicule import Vehicule
from app.models.mission import Mission
from app.schemas.rapport import *
from app.core.logging import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/rapports", tags=["Rapports"])


@router.post("/generate", response_model=RapportResponse)
async def generate_rapport(
    rapport_request: RapportRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Générer rapport selon type"""
    logger.info(f"Génération rapport {rapport_request.type_rapport} pour user {current_user.id}")
    
    rapport_id = str(uuid.uuid4())
    
    # Router selon type
    if rapport_request.type_rapport == TypeRapport.CA_PAR_CLIENT:
        lignes, totaux = _rapport_ca_par_client(db, current_user.id, rapport_request)
    
    elif rapport_request.type_rapport == TypeRapport.CA_PAR_ARTICLE:
        lignes, totaux = _rapport_ca_par_article(db, current_user.id, rapport_request)
    
    elif rapport_request.type_rapport == TypeRapport.EVOLUTION_CA:
        lignes, totaux = _rapport_evolution_ca(db, current_user.id, rapport_request)
    
    elif rapport_request.type_rapport == TypeRapport.TOP_CLIENTS:
        lignes, totaux = _rapport_top_clients(db, current_user.id, rapport_request)
    
    elif rapport_request.type_rapport == TypeRapport.ETAT_STOCK:
        lignes, totaux = _rapport_etat_stock(db, current_user.id, rapport_request)
    
    elif rapport_request.type_rapport == TypeRapport.MOUVEMENTS_STOCK:
        lignes, totaux = _rapport_mouvements_stock(db, current_user.id, rapport_request)
    
    elif rapport_request.type_rapport == TypeRapport.LISTE_FACTURES:
        lignes, totaux = _rapport_liste_factures(db, current_user.id, rapport_request)
    
    elif rapport_request.type_rapport == TypeRapport.FACTURES_IMPAYEES:
        lignes, totaux = _rapport_factures_impayees(db, current_user.id, rapport_request)
    
    elif rapport_request.type_rapport == TypeRapport.TVA_COLLECTEE:
        lignes, totaux = _rapport_tva_collectee(db, current_user.id, rapport_request)
    
    elif rapport_request.type_rapport == TypeRapport.JOURNAL_CAISSE:
        lignes, totaux = _rapport_journal_caisse(db, current_user.id, rapport_request)
    
    elif rapport_request.type_rapport == TypeRapport.MISSIONS_PAR_VEHICULE:
        lignes, totaux = _rapport_missions_vehicule(db, current_user.id, rapport_request)
    
    else:
        # Rapport générique pour types non implémentés
        lignes, totaux = _rapport_generique(db, current_user.id, rapport_request)
    
    return RapportResponse(
        id=rapport_id,
        type_rapport=rapport_request.type_rapport.value,
        format_export=rapport_request.format_export.value,
        date_debut=rapport_request.date_debut,
        date_fin=rapport_request.date_fin,
        date_generation=datetime.now().isoformat(),
        lignes=lignes,
        totaux=totaux,
        filename=f"rapport_{rapport_request.type_rapport.value}_{datetime.now().strftime('%Y%m%d')}.{rapport_request.format_export.value}"
    )


def _rapport_ca_par_client(db: Session, user_id: int, req: RapportRequest) -> tuple:
    """CA par client"""
    query = db.query(
        Tiers.code,
        Tiers.raison_sociale,
        func.count(Document.id).label('nb_factures'),
        func.sum(Document.total_ttc).label('ca_total')
    ).join(Document, Document.tiers_id == Tiers.id).filter(
        Tiers.user_id == user_id,
        Tiers.type_tiers == "client",
        Document.type_document == 6,
        Document.date_document >= req.date_debut,
        Document.date_document <= req.date_fin
    ).group_by(Tiers.id, Tiers.code, Tiers.raison_sociale).order_by(
        func.sum(Document.total_ttc).desc()
    )
    
    results = query.all()
    
    lignes = [
        {
            "code_client": r.code,
            "raison_sociale": r.raison_sociale,
            "nb_factures": r.nb_factures,
            "ca_total": float(r.ca_total or 0)
        }
        for r in results
    ]
    
    totaux = {
        "nb_clients": len(lignes),
        "nb_factures_total": sum(l['nb_factures'] for l in lignes),
        "ca_total": sum(l['ca_total'] for l in lignes)
    }
    
    return lignes, totaux


def _rapport_ca_par_article(db: Session, user_id: int, req: RapportRequest) -> tuple:
    """CA par article"""
    query = db.query(
        Article.reference,
        Article.libelle,
        func.sum(DocumentLigne.quantite).label('qte_vendue'),
        func.sum(DocumentLigne.montant_ttc).label('ca_total')
    ).join(DocumentLigne.document).filter(
        Article.user_id == user_id,
        Document.type_document == 6,
        Document.date_document >= req.date_debut,
        Document.date_document <= req.date_fin
    ).group_by(Article.id, Article.reference, Article.libelle).order_by(
        func.sum(DocumentLigne.montant_ttc).desc()
    )
    
    results = query.all()
    
    lignes = [
        {
            "reference": r.reference,
            "libelle": r.libelle,
            "quantite_vendue": float(r.qte_vendue or 0),
            "ca_total": float(r.ca_total or 0)
        }
        for r in results
    ]
    
    totaux = {
        "nb_articles": len(lignes),
        "qte_totale": sum(l['quantite_vendue'] for l in lignes),
        "ca_total": sum(l['ca_total'] for l in lignes)
    }
    
    return lignes, totaux


def _rapport_evolution_ca(db: Session, user_id: int, req: RapportRequest) -> tuple:
    """Évolution CA"""
    query = db.query(
        func.date_trunc('month', Document.date_document).label('mois'),
        func.count(Document.id).label('nb_factures'),
        func.sum(Document.total_ttc).label('ca')
    ).filter(
        Document.user_id == user_id,
        Document.type_document == 6,
        Document.date_document >= req.date_debut,
        Document.date_document <= req.date_fin
    ).group_by(func.date_trunc('month', Document.date_document)).order_by('mois')
    
    results = query.all()
    
    lignes = [
        {
            "periode": r.mois.strftime('%Y-%m') if r.mois else '',
            "nb_factures": r.nb_factures,
            "ca": float(r.ca or 0)
        }
        for r in results
    ]
    
    totaux = {
        "nb_periodes": len(lignes),
        "ca_total": sum(l['ca'] for l in lignes)
    }
    
    return lignes, totaux


def _rapport_top_clients(db: Session, user_id: int, req: RapportRequest) -> tuple:
    """Top 10 clients"""
    query = db.query(
        Tiers.code,
        Tiers.raison_sociale,
        func.sum(Document.total_ttc).label('ca_total')
    ).join(Document).filter(
        Tiers.user_id == user_id,
        Tiers.type_tiers == "client",
        Document.type_document == 6,
        Document.date_document >= req.date_debut,
        Document.date_document <= req.date_fin
    ).group_by(Tiers.id, Tiers.code, Tiers.raison_sociale).order_by(
        func.sum(Document.total_ttc).desc()
    ).limit(10)
    
    results = query.all()
    
    lignes = [
        {
            "rang": idx + 1,
            "code": r.code,
            "raison_sociale": r.raison_sociale,
            "ca_total": float(r.ca_total or 0)
        }
        for idx, r in enumerate(results)
    ]
    
    totaux = {"ca_total": sum(l['ca_total'] for l in lignes)}
    
    return lignes, totaux


def _rapport_etat_stock(db: Session, user_id: int, req: RapportRequest) -> tuple:
    """État stock par dépôt"""
    query = db.query(
        Article.reference,
        Article.libelle,
        Depot.code.label('depot_code'),
        Stock.quantite_stock,
        Stock.quantite_disponible,
        Stock.valeur_stock
    ).join(Stock.article).join(Stock.depot).filter(
        Article.user_id == user_id
    ).order_by(Article.reference)
    
    if req.depot_id:
        query = query.filter(Stock.depot_id == req.depot_id)
    
    results = query.all()
    
    lignes = [
        {
            "reference": r.reference,
            "libelle": r.libelle,
            "depot": r.depot_code,
            "quantite_stock": float(r.quantite_stock),
            "quantite_disponible": float(r.quantite_disponible),
            "valeur_stock": float(r.valeur_stock)
        }
        for r in results
    ]
    
    totaux = {
        "nb_articles": len(lignes),
        "valeur_totale": sum(l['valeur_stock'] for l in lignes)
    }
    
    return lignes, totaux


def _rapport_mouvements_stock(db: Session, user_id: int, req: RapportRequest) -> tuple:
    """Mouvements stock"""
    query = db.query(MouvementStock).filter(
        MouvementStock.user_id == user_id,
        MouvementStock.date_mouvement >= datetime.combine(req.date_debut, datetime.min.time()),
        MouvementStock.date_mouvement <= datetime.combine(req.date_fin, datetime.max.time())
    ).order_by(MouvementStock.date_mouvement.desc())
    
    results = query.all()
    
    lignes = [
        {
            "date": r.date_mouvement.isoformat(),
            "type": r.type_mouvement,
            "article_id": r.article_id,
            "quantite": float(r.quantite),
            "valeur": float(r.valeur_mouvement)
        }
        for r in results
    ]
    
    totaux = {"nb_mouvements": len(lignes)}
    
    return lignes, totaux


def _rapport_liste_factures(db: Session, user_id: int, req: RapportRequest) -> tuple:
    """Liste factures"""
    query = db.query(Document).filter(
        Document.user_id == user_id,
        Document.type_document == 6,
        Document.date_document >= req.date_debut,
        Document.date_document <= req.date_fin
    ).order_by(Document.date_document.desc())
    
    results = query.all()
    
    lignes = [
        {
            "numero": r.numero_piece,
            "date": r.date_document.isoformat(),
            "client": r.code_tiers,
            "total_ht": float(r.total_ht),
            "total_ttc": float(r.total_ttc),
            "statut": r.statut
        }
        for r in results
    ]
    
    totaux = {
        "nb_factures": len(lignes),
        "total_ht": sum(l['total_ht'] for l in lignes),
        "total_ttc": sum(l['total_ttc'] for l in lignes)
    }
    
    return lignes, totaux


def _rapport_factures_impayees(db: Session, user_id: int, req: RapportRequest) -> tuple:
    """Factures impayées"""
    query = db.query(Document).filter(
        Document.user_id == user_id,
        Document.type_document == 6,
        Document.statut == "valide"
    ).order_by(Document.date_document)
    
    results = query.all()
    
    lignes = [
        {
            "numero": r.numero_piece,
            "date": r.date_document.isoformat(),
            "date_echeance": r.date_echeance.isoformat() if r.date_echeance else None,
            "client": r.code_tiers,
            "total_ttc": float(r.total_ttc),
            "retard_jours": (datetime.now().date() - r.date_echeance).days if r.date_echeance else 0
        }
        for r in results
    ]
    
    totaux = {
        "nb_factures": len(lignes),
        "montant_total": sum(l['total_ttc'] for l in lignes)
    }
    
    return lignes, totaux


def _rapport_tva_collectee(db: Session, user_id: int, req: RapportRequest) -> tuple:
    """TVA collectée"""
    query = db.query(
        Document.date_document,
        Document.numero_piece,
        Document.code_tiers,
        Document.total_ht,
        Document.total_tva,
        Document.total_ttc
    ).filter(
        Document.user_id == user_id,
        Document.type_document == 6,
        Document.date_document >= req.date_debut,
        Document.date_document <= req.date_fin
    ).order_by(Document.date_document)
    
    results = query.all()
    
    lignes = [
        {
            "date": r.date_document.isoformat(),
            "numero": r.numero_piece,
            "client": r.code_tiers,
            "base_ht": float(r.total_ht),
            "tva": float(r.total_tva),
            "ttc": float(r.total_ttc)
        }
        for r in results
    ]
    
    totaux = {
        "base_ht": sum(l['base_ht'] for l in lignes),
        "tva_collectee": sum(l['tva'] for l in lignes),
        "total_ttc": sum(l['ttc'] for l in lignes)
    }
    
    return lignes, totaux


def _rapport_journal_caisse(db: Session, user_id: int, req: RapportRequest) -> tuple:
    """Journal caisse"""
    query = db.query(VentePOS).filter(
        VentePOS.user_id == user_id,
        func.date(VentePOS.date_vente) >= req.date_debut,
        func.date(VentePOS.date_vente) <= req.date_fin
    ).order_by(VentePOS.date_vente)
    
    results = query.all()
    
    lignes = [
        {
            "numero_ticket": r.numero_ticket,
            "date": r.date_vente.isoformat(),
            "client": r.client_nom or "PARTICULIER",
            "total_ttc": float(r.total_ttc),
            "statut": r.statut
        }
        for r in results
    ]
    
    totaux = {
        "nb_ventes": len(lignes),
        "total": sum(l['total_ttc'] for l in lignes)
    }
    
    return lignes, totaux


def _rapport_missions_vehicule(db: Session, user_id: int, req: RapportRequest) -> tuple:
    """Missions par véhicule"""
    query = db.query(Mission).filter(
        Mission.user_id == user_id,
        Mission.date_depart_prevue >= datetime.combine(req.date_debut, datetime.min.time()),
        Mission.date_depart_prevue <= datetime.combine(req.date_fin, datetime.max.time())
    ).order_by(Mission.date_depart_prevue)
    
    if req.vehicule_id:
        query = query.filter(Mission.vehicule_id == req.vehicule_id)
    
    results = query.all()
    
    lignes = [
        {
            "reference": r.reference,
            "vehicule_id": r.vehicule_id,
            "conducteur_id": r.conducteur_id,
            "date_depart": r.date_depart_prevue.isoformat() if r.date_depart_prevue else None,
            "depart": r.depart_lieu,
            "destination": r.destination_lieu,
            "statut": r.statut
        }
        for r in results
    ]
    
    totaux = {"nb_missions": len(lignes)}
    
    return lignes, totaux


def _rapport_generique(db: Session, user_id: int, req: RapportRequest) -> tuple:
    """Rapport générique pour types non implémentés"""
    return [{"message": f"Rapport {req.type_rapport.value} en développement"}], {}
