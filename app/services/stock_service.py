"""
Stock Service - Business logic stock
"""

from sqlalchemy.orm import Session
from datetime import datetime

from app.models.stock import Stock, MouvementStock
from app.models.article import Article
from app.core.logging import get_logger

logger = get_logger(__name__)


class StockService:
    """Service métier stock"""
    
    @staticmethod
    def enregistrer_mouvement(
        user_id: int,
        article_id: int,
        depot_id: int,
        type_mouvement: str,
        quantite: float,
        cout_unitaire: float,
        db: Session,
        reference: str = None,
        motif: str = None
    ) -> MouvementStock:
        """Enregistrer mouvement stock et mettre à jour"""
        
        # Créer mouvement
        mouvement = MouvementStock(
            user_id=user_id,
            article_id=article_id,
            depot_id=depot_id,
            type_mouvement=type_mouvement,
            date_mouvement=datetime.now(),
            quantite=quantite,
            cout_unitaire=cout_unitaire,
            valeur_mouvement=quantite * cout_unitaire,
            reference_document=reference,
            motif=motif
        )
        
        db.add(mouvement)
        
        # Mettre à jour stock
        stock = db.query(Stock).filter(
            Stock.article_id == article_id,
            Stock.depot_id == depot_id
        ).first()
        
        if not stock:
            stock = Stock(
                article_id=article_id,
                depot_id=depot_id,
                quantite_stock=0
            )
            db.add(stock)
        
        stock.quantite_stock += quantite
        stock.dernier_mouvement = datetime.now()
        stock.recalculer_disponible()
        
        # Mettre à jour stock article
        article = db.query(Article).filter(Article.id == article_id).first()
        if article:
            article.stock_actuel = db.query(
                func.sum(Stock.quantite_stock)
            ).filter(Stock.article_id == article_id).scalar() or 0
        
        return mouvement
    
    @staticmethod
    def transferer_stock(
        user_id: int,
        article_id: int,
        depot_source_id: int,
        depot_destination_id: int,
        quantite: float,
        db: Session
    ) -> tuple:
        """Transférer stock entre dépôts"""
        
        # Vérifier stock source
        stock_source = db.query(Stock).filter(
            Stock.article_id == article_id,
            Stock.depot_id == depot_source_id
        ).first()
        
        if not stock_source or stock_source.quantite_disponible < quantite:
            raise ValueError("Stock source insuffisant")
        
        # Mouvement sortie
        mvt_sortie = StockService.enregistrer_mouvement(
            user_id=user_id,
            article_id=article_id,
            depot_id=depot_source_id,
            type_mouvement="transfert",
            quantite=-quantite,
            cout_unitaire=0,
            db=db,
            motif=f"Transfert vers dépôt {depot_destination_id}"
        )
        
        # Mouvement entrée
        mvt_entree = StockService.enregistrer_mouvement(
            user_id=user_id,
            article_id=article_id,
            depot_id=depot_destination_id,
            type_mouvement="transfert",
            quantite=quantite,
            cout_unitaire=0,
            db=db,
            motif=f"Transfert depuis dépôt {depot_source_id}"
        )
        
        return mvt_sortie, mvt_entree
    
    @staticmethod
    def valoriser_stock(stock: Stock, article: Article) -> float:
        """Calculer valorisation stock"""
        if article.prix_achat_ht:
            return stock.quantite_stock * article.prix_achat_ht
        return 0.0
