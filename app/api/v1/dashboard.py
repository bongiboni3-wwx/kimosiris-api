"""
Dashboard API Routes - KPIs et statistiques temps réel
"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, and_, or_
from typing import List, Dict, Any
from datetime import datetime, date, timedelta

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.models.client import Tiers
from app.models.article import Article
from app.models.document import Document
from app.models.stock import Stock, MouvementStock
from app.models.vehicule import Vehicule
from app.models.mission import Mission
from app.core.logging import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/kpis")
async def get_dashboard_kpis(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """KPIs principaux dashboard"""
    today = date.today()
    debut_mois = today.replace(day=1)
    debut_annee = today.replace(month=1, day=1)
    
    ca_jour = db.query(func.sum(Document.total_ttc)).filter(
        Document.user_id == current_user.id,
        Document.type_document == 6,
        Document.statut == "valide",
        Document.date_document == today
    ).scalar() or 0.0
    
    ca_mois = db.query(func.sum(Document.total_ttc)).filter(
        Document.user_id == current_user.id,
        Document.type_document == 6,
        Document.statut == "valide",
        Document.date_document >= debut_mois
    ).scalar() or 0.0
    
    ca_annee = db.query(func.sum(Document.total_ttc)).filter(
        Document.user_id == current_user.id,
        Document.type_document == 6,
        Document.statut == "valide",
        Document.date_document >= debut_annee
    ).scalar() or 0.0
    
    nb_clients_actifs = db.query(func.count(Tiers.id)).filter(
        Tiers.user_id == current_user.id,
        Tiers.type_tiers == "client",
        Tiers.tiers_actif == True
    ).scalar() or 0
    
    nb_articles = db.query(func.count(Article.id)).filter(
        Article.user_id == current_user.id,
        Article.article_actif == True
    ).scalar() or 0
    
    stock_valorise = db.query(func.sum(Stock.valeur_stock)).join(Article).filter(
        Article.user_id == current_user.id
    ).scalar() or 0.0
    
    encours_clients = db.query(func.sum(Tiers.encours_actuel)).filter(
        Tiers.user_id == current_user.id,
        Tiers.type_tiers == "client"
    ).scalar() or 0.0
    
    nb_devis_attente = db.query(func.count(Document.id)).filter(
        Document.user_id == current_user.id,
        Document.type_document == 0,
        Document.statut == "valide",
        Document.document_transfere == False
    ).scalar() or 0
    
    nb_factures_impayees = db.query(func.count(Document.id)).filter(
        Document.user_id == current_user.id,
        Document.type_document == 6,
        Document.statut == "valide"
    ).scalar() or 0
    
    nb_articles_alerte = db.query(func.count(Article.id)).filter(
        Article.user_id == current_user.id,
        Article.article_actif == True,
        Article.suivi_stock == True,
        Article.stock_actuel < Article.stock_mini
    ).scalar() or 0
    
    nb_missions_en_cours = db.query(func.count(Mission.id)).filter(
        Mission.user_id == current_user.id,
        Mission.statut == "en_cours"
    ).scalar() or 0
    
    nb_vehicules_actifs = db.query(func.count(Vehicule.id)).filter(
        Vehicule.user_id == current_user.id,
        Vehicule.is_active == True
    ).scalar() or 0
    
    return {
        "ca": {
            "jour": round(ca_jour, 2),
            "mois": round(ca_mois, 2),
            "annee": round(ca_annee, 2)
        },
        "clients": {
            "actifs": nb_clients_actifs,
            "encours_total": round(encours_clients, 2)
        },
        "stock": {
            "nb_articles": nb_articles,
            "valeur_totale": round(stock_valorise, 2),
            "alertes_rupture": nb_articles_alerte
        },
        "documents": {
            "devis_attente": nb_devis_attente,
            "factures_impayees": nb_factures_impayees
        },
        "flotte": {
            "vehicules_actifs": nb_vehicules_actifs,
            "missions_en_cours": nb_missions_en_cours
        },
        "date_maj": datetime.now().isoformat()
    }


@router.get("/charts/ca_mensuel")
async def get_ca_mensuel(
    nb_mois: int = Query(12, ge=1, le=24),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """CA par mois (12 derniers mois)"""
    result = []
    today = date.today()
    
    for i in range(nb_mois):
        mois_debut = (today - timedelta(days=30 * i)).replace(day=1)
        if i == 0:
            mois_fin = today
        else:
            mois_fin = mois_debut.replace(day=28) + timedelta(days=4)
            mois_fin = mois_fin.replace(day=1) - timedelta(days=1)
        
        ca = db.query(func.sum(Document.total_ttc)).filter(
            Document.user_id == current_user.id,
            Document.type_document == 6,
            Document.statut == "valide",
            Document.date_document >= mois_debut,
            Document.date_document <= mois_fin
        ).scalar() or 0.0
        
        result.insert(0, {
            "mois": mois_debut.strftime("%Y-%m"),
            "libelle": mois_debut.strftime("%B %Y"),
            "ca": round(ca, 2)
        })
    
    return result


@router.get("/charts/top_clients")
async def get_top_clients(
    limit: int = Query(5, ge=1, le=20),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Top clients par CA"""
    top = db.query(
        Tiers.id,
        Tiers.code,
        Tiers.raison_sociale,
        Tiers.total_ca
    ).filter(
        Tiers.user_id == current_user.id,
        Tiers.type_tiers == "client",
        Tiers.tiers_actif == True
    ).order_by(Tiers.total_ca.desc()).limit(limit).all()
    
    return [
        {
            "id": t.id,
            "code": t.code,
            "raison_sociale": t.raison_sociale,
            "ca_total": round(t.total_ca, 2)
        }
        for t in top
    ]


@router.get("/charts/top_articles")
async def get_top_articles(
    limit: int = Query(5, ge=1, le=20),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Top articles par CA"""
    top = db.query(
        Article.id,
        Article.reference,
        Article.libelle,
        Article.ca_total,
        Article.quantite_vendue_total
    ).filter(
        Article.user_id == current_user.id,
        Article.article_actif == True
    ).order_by(Article.ca_total.desc()).limit(limit).all()
    
    return [
        {
            "id": a.id,
            "reference": a.reference,
            "libelle": a.libelle,
            "ca_total": round(a.ca_total, 2),
            "quantite_vendue": a.quantite_vendue_total
        }
        for a in top
    ]


@router.get("/activities/recent")
async def get_recent_activities(
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Activités récentes"""
    factures_recentes = db.query(Document).filter(
        Document.user_id == current_user.id,
        Document.type_document == 6,
        Document.statut == "valide"
    ).order_by(Document.date_document.desc()).limit(10).all()
    
    mouvements_stock = db.query(MouvementStock).filter(
        MouvementStock.user_id == current_user.id
    ).order_by(MouvementStock.date_mouvement.desc()).limit(10).all()
    
    missions_recentes = db.query(Mission).filter(
        Mission.user_id == current_user.id
    ).order_by(Mission.date_depart_prevue.desc()).limit(10).all()
    
    activities = []
    
    for doc in factures_recentes:
        activities.append({
            "type": "facture",
            "date": doc.date_document.isoformat(),
            "titre": f"Facture {doc.numero_piece}",
            "montant": doc.total_ttc,
            "details": doc.code_tiers
        })
    
    for mvt in mouvements_stock:
        activities.append({
            "type": "stock",
            "date": mvt.date_mouvement.isoformat(),
            "titre": f"Mouvement {mvt.type_mouvement}",
            "quantite": mvt.quantite,
            "details": f"Article {mvt.article_id}"
        })
    
    for mission in missions_recentes:
        activities.append({
            "type": "mission",
            "date": mission.date_depart_prevue.isoformat() if mission.date_depart_prevue else None,
            "titre": f"Mission {mission.reference}",
            "statut": mission.statut,
            "details": mission.depart_lieu
        })
    
    activities.sort(key=lambda x: x["date"] if x["date"] else "", reverse=True)
    
    return activities[:limit]


@router.get("/alertes")
async def get_dashboard_alertes(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Alertes dashboard"""
    alertes = []
    
    articles_rupture = db.query(Article).filter(
        Article.user_id == current_user.id,
        Article.article_actif == True,
        Article.suivi_stock == True,
        Article.stock_actuel < Article.stock_mini
    ).limit(10).all()
    
    for article in articles_rupture:
        alertes.append({
            "type": "stock",
            "severite": "high" if article.stock_actuel == 0 else "medium",
            "titre": "Stock faible",
            "message": f"{article.reference} - {article.libelle}",
            "valeur": article.stock_actuel
        })
    
    devis_expire_30j = db.query(Document).filter(
        Document.user_id == current_user.id,
        Document.type_document == 0,
        Document.statut == "valide",
        Document.document_transfere == False,
        Document.date_document < date.today() - timedelta(days=30)
    ).limit(5).all()
    
    for devis in devis_expire_30j:
        alertes.append({
            "type": "devis",
            "severite": "medium",
            "titre": "Devis ancien",
            "message": f"Devis {devis.numero_piece} non transformé depuis {(date.today() - devis.date_document).days} jours",
            "id": devis.id
        })
    
    return alertes
