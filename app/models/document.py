"""
Document Models - Documents commerciaux (Devis, Factures, BL, Avoirs)
Tables SQL Server: F_DOCENTETE, F_DOCLIGNE
"""

from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, Text, ForeignKey, Date
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from datetime import datetime

from app.core.database import Base


class Document(Base):
    """
    Model Document - Entête documents commerciaux
    
    Mapping table Sage: F_DOCENTETE
    Types: 0=Devis, 1=BC, 3=BL, 4=BR, 6=Facture, 7=Avoir, 8=Proforma
    """
    __tablename__ = "documents"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("mobile_users.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Type et domaine
    type_document = Column(Integer, nullable=False, index=True)  # DO_Type
    domaine = Column(Integer, default=0)  # DO_Domaine (0=Vente, 1=Achat, 2=Stock)
    
    # Références
    numero_piece = Column(String(50), nullable=False, index=True)  # DO_Piece
    reference = Column(String(100))  # Référence libre
    
    # Tiers
    tiers_id = Column(Integer, ForeignKey("tiers.id", ondelete="SET NULL"), index=True)
    code_tiers = Column(String(50))  # DO_Tiers
    
    # Dates
    date_document = Column(Date, nullable=False, index=True)  # DO_Date
    date_livraison = Column(Date)  # DO_DateLivr
    date_echeance = Column(Date)  # DO_DateEch
    
    # Adresse livraison
    adresse_livraison_id = Column(Integer, ForeignKey("tiers_adresses.id", ondelete="SET NULL"))
    livraison_intitule = Column(String(255))
    livraison_adresse = Column(String(255))
    livraison_ville = Column(String(100))
    livraison_pays = Column(String(100))
    
    # Conditions
    conditions_paiement = Column(String(100))  # DO_Condition
    mode_paiement = Column(String(50))
    
    # Montants
    total_ht = Column(Float, default=0.0)  # DO_TotalHT
    total_remise = Column(Float, default=0.0)  # DO_TotalRemise
    total_net_ht = Column(Float, default=0.0)  # DO_NetHT
    total_tva = Column(Float, default=0.0)  # DO_TotalTTC - DO_NetHT
    total_ttc = Column(Float, default=0.0)  # DO_TotalTTC
    
    taux_remise_globale = Column(Float, default=0.0)  # DO_TauxRemGlo
    montant_remise_globale = Column(Float, default=0.0)
    
    # Poids et colis
    poids_net = Column(Float, default=0.0)  # DO_PoidsNet
    poids_brut = Column(Float, default=0.0)  # DO_PoidsBrut
    nombre_colis = Column(Integer, default=0)  # DO_NbColis
    
    # Statut
    statut = Column(String(50), default="brouillon")  # brouillon, valide, transmis, livre, facture, cloture
    document_transfere = Column(Boolean, default=False)  # DO_Trans (transformé)
    
    # Commercial
    commercial_nom = Column(String(255))
    
    # Textes
    notes = Column(Text)  # DO_Commentaire
    conditions_reglement = Column(Text)
    pied_page = Column(Text)
    
    # Timestamps
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    
    # Relations
    user = relationship("User", back_populates="documents")
    tiers = relationship("Tiers", back_populates="documents")
    lignes = relationship("DocumentLigne", back_populates="document", cascade="all, delete-orphan", order_by="DocumentLigne.ligne_numero")
    
    def __repr__(self):
        return f"<Document {self.numero_piece} - Type {self.type_document}>"
    
    @property
    def type_libelle(self):
        types = {
            0: "Devis",
            1: "Bon de commande",
            3: "Bon de livraison",
            4: "Bon de retour",
            6: "Facture",
            7: "Avoir",
            8: "Proforma"
        }
        return types.get(self.type_document, "Inconnu")
    
    def recalculer_totaux(self):
        """Recalculer totaux à partir des lignes"""
        if not self.lignes:
            return
        
        self.total_ht = sum(ligne.montant_ht or 0 for ligne in self.lignes)
        self.total_remise = sum(ligne.montant_remise or 0 for ligne in self.lignes)
        
        # Remise globale
        if self.taux_remise_globale > 0:
            self.montant_remise_globale = self.total_ht * self.taux_remise_globale / 100
        
        self.total_net_ht = self.total_ht - self.total_remise - self.montant_remise_globale
        self.total_tva = sum(ligne.montant_tva or 0 for ligne in self.lignes)
        self.total_ttc = self.total_net_ht + self.total_tva
        
        self.poids_net = sum(ligne.poids_net or 0 for ligne in self.lignes)
        self.poids_brut = sum(ligne.poids_brut or 0 for ligne in self.lignes)


class DocumentLigne(Base):
    """
    Model DocumentLigne - Lignes documents commerciaux
    
    Mapping table Sage: F_DOCLIGNE
    """
    __tablename__ = "document_lignes"
    
    id = Column(Integer, primary_key=True, index=True)
    document_id = Column(Integer, ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Numéro ligne
    ligne_numero = Column(Integer, nullable=False)  # DL_Ligne
    
    # Article
    article_id = Column(Integer, ForeignKey("articles.id", ondelete="SET NULL"))
    article_reference = Column(String(50))  # DL_Ref
    article_libelle = Column(String(255))  # DL_Design
    
    # Type ligne
    type_ligne = Column(Integer, default=0)  # DL_TNomencl (0=Article, 1=Texte, 2=Sous-total)
    
    # Quantités
    quantite = Column(Float, default=1.0)  # DL_Qte
    quantite_bl = Column(Float, default=0.0)  # DL_QteBL (livrée)
    quantite_bc = Column(Float, default=0.0)  # DL_QteBC (commandée)
    
    # Prix
    prix_unitaire_ht = Column(Float, default=0.0)  # DL_PrixUnitaire
    taux_remise = Column(Float, default=0.0)  # DL_Remise01REM_Valeur
    montant_remise = Column(Float, default=0.0)
    prix_net_ht = Column(Float, default=0.0)  # Après remise
    
    # Montants
    montant_ht = Column(Float, default=0.0)  # DL_MontantHT
    taux_tva = Column(Float, default=18.0)  # DL_TaxCode (18% CI)
    montant_tva = Column(Float, default=0.0)
    montant_ttc = Column(Float, default=0.0)  # DL_MontantTTC
    
    # Poids
    poids_net = Column(Float, default=0.0)  # DL_PoidsNet
    poids_brut = Column(Float, default=0.0)  # DL_PoidsBrut
    
    # Dépôt
    depot_code = Column(String(50))  # DE_No
    
    # Texte libre (si type_ligne = 1)
    texte_libre = Column(Text)
    
    # Timestamps
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    
    # Relations
    document = relationship("Document", back_populates="lignes")
    article = relationship("Article")
    
    def __repr__(self):
        return f"<DocumentLigne {self.ligne_numero} - {self.article_reference}>"
    
    def recalculer_montants(self):
        """Recalculer montants ligne"""
        if self.type_ligne == 0:  # Article
            self.montant_ht = self.quantite * self.prix_unitaire_ht
            
            if self.taux_remise > 0:
                self.montant_remise = self.montant_ht * self.taux_remise / 100
                self.prix_net_ht = self.prix_unitaire_ht * (1 - self.taux_remise / 100)
            else:
                self.montant_remise = 0.0
                self.prix_net_ht = self.prix_unitaire_ht
            
            montant_net = self.montant_ht - self.montant_remise
            self.montant_tva = montant_net * self.taux_tva / 100
            self.montant_ttc = montant_net + self.montant_tva


# Ajouter relations à User et Tiers
from app.models.user import User
from app.models.client import Tiers

User.documents = relationship("Document", back_populates="user", cascade="all, delete-orphan")
Tiers.documents = relationship("Document", back_populates="tiers")
