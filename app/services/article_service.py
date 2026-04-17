"""
Article Service - Business logic articles
"""

from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List, Optional

from app.models.article import Article, Tarif
from app.models.stock import Stock
from app.core.logging import get_logger

logger = get_logger(__name__)


class ArticleService:
    """Service métier articles"""
    
    @staticmethod
    def calculer_prix_avec_tarif(
        article: Article,
        quantite: float,
        tarif_id: Optional[int] = None,
        db: Session = None
    ) -> float:
        """Calculer prix selon tarif et quantité"""
        if tarif_id and db:
            tarif = db.query(Tarif).filter(
                Tarif.id == tarif_id,
                Tarif.article_id == article.id
            ).first()
            
            if tarif:
                if tarif.type_tarif == "remise":
                    return article.prix_vente_ht * (1 - tarif.valeur / 100)
                elif tarif.type_tarif == "prix_fixe":
                    return tarif.valeur
        
        # Prix standard
        return article.prix_vente_ht
    
    @staticmethod
    def verifier_stock_disponible(
        article_id: int,
        quantite: float,
        depot_id: Optional[int],
        db: Session
    ) -> bool:
        """Vérifier disponibilité stock"""
        query = db.query(func.sum(Stock.quantite_disponible)).filter(
            Stock.article_id == article_id
        )
        
        if depot_id:
            query = query.filter(Stock.depot_id == depot_id)
        
        stock_total = query.scalar() or 0
        return stock_total >= quantite
    
    @staticmethod
    def calculer_marge(article: Article) -> float:
        """Calculer marge article"""
        if article.prix_achat_ht and article.prix_vente_ht:
            return ((article.prix_vente_ht - article.prix_achat_ht) / article.prix_achat_ht) * 100
        return 0.0
    
    @staticmethod
    def verifier_alerte_rupture(article: Article, db: Session) -> bool:
        """Vérifier si article en alerte rupture"""
        if not article.suivi_stock:
            return False
        
        stock_total = db.query(func.sum(Stock.quantite_stock)).filter(
            Stock.article_id == article.id
        ).scalar() or 0
        
        return stock_total < article.stock_mini
