"""
Document Schemas - Documents commerciaux complets
"""

from pydantic import BaseModel, Field, validator
from typing import Optional, List
from datetime import datetime, date


# ============================================
# DOCUMENT LIGNE SCHEMAS
# ============================================

class DocumentLigneBase(BaseModel):
    """Base ligne document"""
    article_id: Optional[int] = None
    article_reference: Optional[str] = Field(None, max_length=50)
    article_libelle: Optional[str] = Field(None, max_length=255)
    type_ligne: int = Field(0, ge=0, le=2)  # 0=Article, 1=Texte, 2=Sous-total
    quantite: float = Field(1.0, gt=0)
    prix_unitaire_ht: float = Field(0.0, ge=0)
    taux_remise: float = Field(0.0, ge=0, le=100)
    taux_tva: float = Field(18.0, ge=0, le=100)
    depot_code: Optional[str] = Field(None, max_length=50)
    texte_libre: Optional[str] = None


class DocumentLigneCreate(DocumentLigneBase):
    """Création ligne"""
    pass


class DocumentLigneUpdate(BaseModel):
    """Mise à jour ligne"""
    article_id: Optional[int] = None
    article_reference: Optional[str] = Field(None, max_length=50)
    article_libelle: Optional[str] = Field(None, max_length=255)
    type_ligne: Optional[int] = Field(None, ge=0, le=2)
    quantite: Optional[float] = Field(None, gt=0)
    prix_unitaire_ht: Optional[float] = Field(None, ge=0)
    taux_remise: Optional[float] = Field(None, ge=0, le=100)
    taux_tva: Optional[float] = Field(None, ge=0, le=100)
    depot_code: Optional[str] = Field(None, max_length=50)
    texte_libre: Optional[str] = None


class DocumentLigneResponse(DocumentLigneBase):
    """Réponse ligne"""
    id: int
    document_id: int
    ligne_numero: int
    montant_ht: float
    montant_remise: float
    prix_net_ht: float
    montant_tva: float
    montant_ttc: float
    poids_net: float
    poids_brut: float
    quantite_bl: float
    quantite_bc: float
    created_at: datetime
    
    class Config:
        from_attributes = True


# ============================================
# DOCUMENT SCHEMAS
# ============================================

class DocumentBase(BaseModel):
    """Base document"""
    type_document: int = Field(..., ge=0, le=8)  # 0=Devis, 6=Facture, etc.
    domaine: int = Field(0, ge=0, le=2)  # 0=Vente, 1=Achat, 2=Stock
    numero_piece: str = Field(..., min_length=1, max_length=50)
    reference: Optional[str] = Field(None, max_length=100)
    tiers_id: Optional[int] = None
    code_tiers: Optional[str] = Field(None, max_length=50)
    date_document: date
    date_livraison: Optional[date] = None
    date_echeance: Optional[date] = None
    adresse_livraison_id: Optional[int] = None
    livraison_intitule: Optional[str] = Field(None, max_length=255)
    livraison_adresse: Optional[str] = Field(None, max_length=255)
    livraison_ville: Optional[str] = Field(None, max_length=100)
    livraison_pays: Optional[str] = Field(None, max_length=100)
    conditions_paiement: Optional[str] = Field(None, max_length=100)
    mode_paiement: Optional[str] = Field(None, max_length=50)
    taux_remise_globale: float = Field(0.0, ge=0, le=100)
    commercial_nom: Optional[str] = Field(None, max_length=255)
    notes: Optional[str] = None
    conditions_reglement: Optional[str] = None
    pied_page: Optional[str] = None
    statut: str = Field("brouillon", max_length=50)


class DocumentCreate(DocumentBase):
    """Création document"""
    lignes: Optional[List[DocumentLigneCreate]] = []


class DocumentUpdate(BaseModel):
    """Mise à jour document"""
    type_document: Optional[int] = Field(None, ge=0, le=8)
    numero_piece: Optional[str] = Field(None, min_length=1, max_length=50)
    reference: Optional[str] = Field(None, max_length=100)
    tiers_id: Optional[int] = None
    date_document: Optional[date] = None
    date_livraison: Optional[date] = None
    date_echeance: Optional[date] = None
    livraison_intitule: Optional[str] = Field(None, max_length=255)
    livraison_adresse: Optional[str] = Field(None, max_length=255)
    livraison_ville: Optional[str] = Field(None, max_length=100)
    conditions_paiement: Optional[str] = Field(None, max_length=100)
    mode_paiement: Optional[str] = Field(None, max_length=50)
    taux_remise_globale: Optional[float] = Field(None, ge=0, le=100)
    commercial_nom: Optional[str] = Field(None, max_length=255)
    notes: Optional[str] = None
    statut: Optional[str] = Field(None, max_length=50)


class DocumentResponse(DocumentBase):
    """Réponse document"""
    id: int
    user_id: int
    type_libelle: Optional[str] = None
    total_ht: float
    total_remise: float
    total_net_ht: float
    total_tva: float
    total_ttc: float
    montant_remise_globale: float
    poids_net: float
    poids_brut: float
    nombre_colis: int
    document_transfere: bool
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class DocumentWithLignes(DocumentResponse):
    """Document avec lignes"""
    lignes: List[DocumentLigneResponse] = []
    
    class Config:
        from_attributes = True


class DocumentTransform(BaseModel):
    """Transformation document"""
    nouveau_type: int = Field(..., ge=0, le=8)
    copier_lignes: bool = True
    nouvelle_date: Optional[date] = None


class DocumentQuickCreate(BaseModel):
    """Création rapide devis/facture"""
    type_document: int = Field(..., ge=0, le=8)
    tiers_id: int
    lignes: List[DocumentLigneCreate]
    date_document: Optional[date] = None
    notes: Optional[str] = None


class DocumentStats(BaseModel):
    """Statistiques documents"""
    total_documents: int
    total_devis: int
    total_bc: int
    total_bl: int
    total_factures: int
    total_avoirs: int
    ca_total: float
    ca_mois: float
    ca_annee: float
    devis_en_attente: int
    factures_impayees: int
    taux_transformation: float  # Devis -> Factures %
