"""
Client & Tiers Schemas - CRM
"""

from __future__ import annotations

from pydantic import BaseModel, EmailStr, Field, validator
from typing import Optional, List, TYPE_CHECKING
from datetime import datetime, date

if TYPE_CHECKING:
    pass  # Types will be evaluated lazily


# ============================================
# TIERS (CLIENT/FOURNISSEUR) SCHEMAS
# ============================================

class TiersBase(BaseModel):
    """Base tiers"""
    code: str = Field(..., min_length=1, max_length=50)
    raison_sociale: str = Field(..., min_length=1, max_length=255)
    raison_sociale_2: Optional[str] = Field(None, max_length=255)
    categorie: Optional[str] = Field(None, max_length=100)
    contact_principal: Optional[str] = Field(None, max_length=255)
    telephone: Optional[str] = Field(None, max_length=20)
    telecopie: Optional[str] = Field(None, max_length=20)
    email: Optional[EmailStr] = None
    site_web: Optional[str] = Field(None, max_length=255)
    adresse_1: Optional[str] = Field(None, max_length=255)
    adresse_2: Optional[str] = Field(None, max_length=255)
    code_postal: Optional[str] = Field(None, max_length=20)
    ville: Optional[str] = Field(None, max_length=100)
    region: Optional[str] = Field(None, max_length=100)
    pays: str = Field("Côte d'Ivoire", max_length=100)
    siret: Optional[str] = Field(None, max_length=50)
    nif: Optional[str] = Field(None, max_length=50)
    numero_tva: Optional[str] = Field(None, max_length=50)
    code_naf: Optional[str] = Field(None, max_length=20)
    conditions_paiement: Optional[str] = Field(None, max_length=100)
    delai_paiement_jours: int = Field(30, ge=0, le=365)
    mode_paiement: Optional[str] = Field(None, max_length=50)
    banque_nom: Optional[str] = Field(None, max_length=255)
    banque_iban: Optional[str] = Field(None, max_length=100)
    banque_swift: Optional[str] = Field(None, max_length=20)
    encours_autorise: float = Field(0.0, ge=0)
    taux_remise: float = Field(0.0, ge=0, le=100)
    taux_escompte: float = Field(0.0, ge=0, le=100)
    commercial_nom: Optional[str] = Field(None, max_length=255)
    tiers_actif: bool = True
    bloque: bool = False
    notes: Optional[str] = None


class ClientCreate(TiersBase):
    """Création client"""
    type_tiers: str = Field("client", pattern="^client$")
    date_creation_compte: Optional[date] = None


class ClientUpdate(BaseModel):
    """Mise à jour client (tous champs optionnels)"""
    code: Optional[str] = Field(None, min_length=1, max_length=50)
    raison_sociale: Optional[str] = Field(None, min_length=1, max_length=255)
    raison_sociale_2: Optional[str] = Field(None, max_length=255)
    categorie: Optional[str] = Field(None, max_length=100)
    contact_principal: Optional[str] = Field(None, max_length=255)
    telephone: Optional[str] = Field(None, max_length=20)
    telecopie: Optional[str] = Field(None, max_length=20)
    email: Optional[EmailStr] = None
    site_web: Optional[str] = Field(None, max_length=255)
    adresse_1: Optional[str] = Field(None, max_length=255)
    adresse_2: Optional[str] = Field(None, max_length=255)
    code_postal: Optional[str] = Field(None, max_length=20)
    ville: Optional[str] = Field(None, max_length=100)
    region: Optional[str] = Field(None, max_length=100)
    pays: Optional[str] = Field(None, max_length=100)
    siret: Optional[str] = Field(None, max_length=50)
    nif: Optional[str] = Field(None, max_length=50)
    numero_tva: Optional[str] = Field(None, max_length=50)
    code_naf: Optional[str] = Field(None, max_length=20)
    conditions_paiement: Optional[str] = Field(None, max_length=100)
    delai_paiement_jours: Optional[int] = Field(None, ge=0, le=365)
    mode_paiement: Optional[str] = Field(None, max_length=50)
    banque_nom: Optional[str] = Field(None, max_length=255)
    banque_iban: Optional[str] = Field(None, max_length=100)
    banque_swift: Optional[str] = Field(None, max_length=20)
    encours_autorise: Optional[float] = Field(None, ge=0)
    taux_remise: Optional[float] = Field(None, ge=0, le=100)
    taux_escompte: Optional[float] = Field(None, ge=0, le=100)
    commercial_nom: Optional[str] = Field(None, max_length=255)
    tiers_actif: Optional[bool] = None
    bloque: Optional[bool] = None
    notes: Optional[str] = None


class ClientResponse(TiersBase):
    """Réponse client"""
    id: int
    user_id: int
    type_tiers: str
    encours_actuel: float
    solde_compte: float
    total_ca: float
    nb_documents_total: int
    nb_documents_en_cours: int
    date_dernier_achat: Optional[datetime] = None
    date_derniere_vente: Optional[datetime] = None
    date_creation_compte: Optional[date] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class ClientWithDetails(ClientResponse):
    """Client avec détails complets"""
    contacts: List['TiersContactResponse'] = []
    adresses_livraison: List['TiersAdresseResponse'] = []
    
    class Config:
        from_attributes = True


class ClientStats(BaseModel):
    """Statistiques client"""
    client_id: int
    code: str
    raison_sociale: str
    total_ca: float
    ca_mois: float
    ca_annee: float
    nb_factures: int
    nb_devis: int
    nb_commandes: int
    solde_compte: float
    encours_actuel: float
    encours_autorise: float
    taux_utilisation_encours: float  # %
    retard_moyen_paiement_jours: float
    delai_moyen_paiement_jours: float
    taux_transformation_devis: float  # %
    panier_moyen: float
    derniere_commande: Optional[datetime] = None
    dernier_paiement: Optional[datetime] = None


class ClientStatement(BaseModel):
    """Relevé de compte client"""
    client_id: int
    code: str
    raison_sociale: str
    date_debut: datetime
    date_fin: datetime
    solde_initial: float
    solde_final: float
    total_debits: float
    total_credits: float
    lignes: List[dict]  # Liste mouvements


# ============================================
# FOURNISSEUR SCHEMAS
# ============================================

class FournisseurCreate(TiersBase):
    """Création fournisseur"""
    type_tiers: str = Field("fournisseur", pattern="^fournisseur$")
    date_creation_compte: Optional[date] = None


class FournisseurUpdate(ClientUpdate):
    """Mise à jour fournisseur (même structure que client)"""
    pass


class FournisseurResponse(ClientResponse):
    """Réponse fournisseur (même structure que client)"""
    pass


class FournisseurWithDetails(ClientWithDetails):
    """Fournisseur avec détails complets"""
    pass


class FournisseurStats(ClientStats):
    """Statistiques fournisseur (même structure que client)"""
    pass


# ============================================
# CONTACT SCHEMAS
# ============================================

class TiersContactBase(BaseModel):
    """Base contact"""
    nom: str = Field(..., min_length=1, max_length=100)
    prenom: Optional[str] = Field(None, max_length=100)
    fonction: Optional[str] = Field(None, max_length=100)
    telephone_fixe: Optional[str] = Field(None, max_length=20)
    telephone_mobile: Optional[str] = Field(None, max_length=20)
    email: Optional[EmailStr] = None
    contact_principal: bool = False
    actif: bool = True
    notes: Optional[str] = None


class TiersContactCreate(TiersContactBase):
    """Création contact"""
    tiers_id: int


class TiersContactUpdate(BaseModel):
    """Mise à jour contact"""
    nom: Optional[str] = Field(None, min_length=1, max_length=100)
    prenom: Optional[str] = Field(None, max_length=100)
    fonction: Optional[str] = Field(None, max_length=100)
    telephone_fixe: Optional[str] = Field(None, max_length=20)
    telephone_mobile: Optional[str] = Field(None, max_length=20)
    email: Optional[EmailStr] = None
    contact_principal: Optional[bool] = None
    actif: Optional[bool] = None
    notes: Optional[str] = None


class TiersContactResponse(TiersContactBase):
    """Réponse contact"""
    id: int
    tiers_id: int
    nom_complet: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


# ============================================
# ADRESSE LIVRAISON SCHEMAS
# ============================================

class TiersAdresseBase(BaseModel):
    """Base adresse livraison"""
    intitule: str = Field(..., min_length=1, max_length=255)
    contact: Optional[str] = Field(None, max_length=255)
    adresse_1: Optional[str] = Field(None, max_length=255)
    adresse_2: Optional[str] = Field(None, max_length=255)
    code_postal: Optional[str] = Field(None, max_length=20)
    ville: Optional[str] = Field(None, max_length=100)
    region: Optional[str] = Field(None, max_length=100)
    pays: str = Field("Côte d'Ivoire", max_length=100)
    telephone: Optional[str] = Field(None, max_length=20)
    email: Optional[EmailStr] = None
    adresse_principale: bool = False
    actif: bool = True


class TiersAdresseCreate(TiersAdresseBase):
    """Création adresse livraison"""
    tiers_id: int


class TiersAdresseUpdate(BaseModel):
    """Mise à jour adresse livraison"""
    intitule: Optional[str] = Field(None, min_length=1, max_length=255)
    contact: Optional[str] = Field(None, max_length=255)
    adresse_1: Optional[str] = Field(None, max_length=255)
    adresse_2: Optional[str] = Field(None, max_length=255)
    code_postal: Optional[str] = Field(None, max_length=20)
    ville: Optional[str] = Field(None, max_length=100)
    region: Optional[str] = Field(None, max_length=100)
    pays: Optional[str] = Field(None, max_length=100)
    telephone: Optional[str] = Field(None, max_length=20)
    email: Optional[EmailStr] = None
    adresse_principale: Optional[bool] = None
    actif: Optional[bool] = None


class TiersAdresseResponse(TiersAdresseBase):
    """Réponse adresse livraison"""
    id: int
    tiers_id: int
    created_at: datetime
    
    class Config:
        from_attributes = True


# ============================================
# SCHEMAS RECHERCHE & FILTRES
# ============================================

class TiersSearchFilters(BaseModel):
    """Filtres recherche tiers"""
    search: Optional[str] = None  # Raison sociale, code, téléphone, email
    categorie: Optional[str] = None
    ville: Optional[str] = None
    ca_min: Optional[float] = Field(None, ge=0)
    ca_max: Optional[float] = Field(None, ge=0)
    solde_min: Optional[float] = None
    solde_max: Optional[float] = None
    actifs_uniquement: bool = True
    non_bloques_uniquement: bool = True
    tri: str = Field("raison_sociale", pattern="^(raison_sociale|code|total_ca|solde_compte|date_derniere_vente)$")
    ordre: str = Field("asc", pattern="^(asc|desc)$")


class ClientExportRequest(BaseModel):
    """Export clients"""
    format: str = Field("excel", pattern="^(excel|csv|pdf)$")
    filters: Optional[TiersSearchFilters] = None
    colonnes: Optional[List[str]] = None  # Colonnes à exporter


# Rebuild models to resolve forward references
ClientWithDetails.model_rebuild()
FournisseurWithDetails.model_rebuild()
