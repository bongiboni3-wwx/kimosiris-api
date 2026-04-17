"""
Document Service - Business logic documents
"""

from sqlalchemy.orm import Session
from datetime import date, timedelta

from app.models.document import Document, DocumentLigne
from app.models.client import Tiers
from app.core.logging import get_logger

logger = get_logger(__name__)


class DocumentService:
    """Service métier documents"""
    
    @staticmethod
    def calculer_date_echeance(
        date_document: date,
        delai_jours: int
    ) -> date:
        """Calculer date échéance"""
        return date_document + timedelta(days=delai_jours)
    
    @staticmethod
    def transformer_document(
        doc_source: Document,
        nouveau_type: int,
        db: Session
    ) -> Document:
        """Transformer document (Devis→Facture, etc.)"""
        nouveau_numero = f"DOC{nouveau_type}{date.today().strftime('%Y%m%d%H%M%S')}"
        
        nouveau_doc = Document(
            user_id=doc_source.user_id,
            type_document=nouveau_type,
            numero_piece=nouveau_numero,
            tiers_id=doc_source.tiers_id,
            code_tiers=doc_source.code_tiers,
            date_document=date.today(),
            statut="brouillon"
        )
        
        db.add(nouveau_doc)
        db.flush()
        
        # Copier lignes
        for ligne_source in doc_source.lignes:
            nouvelle_ligne = DocumentLigne(
                document_id=nouveau_doc.id,
                ligne_numero=ligne_source.ligne_numero,
                article_id=ligne_source.article_id,
                article_reference=ligne_source.article_reference,
                article_libelle=ligne_source.article_libelle,
                quantite=ligne_source.quantite,
                prix_unitaire_ht=ligne_source.prix_unitaire_ht,
                taux_remise=ligne_source.taux_remise,
                taux_tva=ligne_source.taux_tva
            )
            nouvelle_ligne.recalculer_montants()
            db.add(nouvelle_ligne)
        
        db.flush()
        nouveau_doc.recalculer_totaux()
        
        # Marquer source comme transformé
        doc_source.document_transfere = True
        
        return nouveau_doc
    
    @staticmethod
    def verifier_credit_client(
        client: Tiers,
        montant_nouveau: float
    ) -> bool:
        """Vérifier si crédit client autorise nouvelle vente"""
        if not client.encours_autorise or client.encours_autorise == 0:
            return True
        
        encours_futur = client.encours_actuel + montant_nouveau
        return encours_futur <= client.encours_autorise
    
    @staticmethod
    def calculer_totaux_document(document: Document):
        """Recalculer tous totaux document"""
        if not document.lignes:
            return
        
        document.total_ht = sum(l.montant_ht for l in document.lignes)
        document.total_remise = sum(l.montant_remise for l in document.lignes)
        
        if document.taux_remise_globale > 0:
            document.montant_remise_globale = document.total_ht * document.taux_remise_globale / 100
        
        document.total_net_ht = document.total_ht - document.total_remise - document.montant_remise_globale
        document.total_tva = sum(l.montant_tva for l in document.lignes)
        document.total_ttc = document.total_net_ht + document.total_tva
