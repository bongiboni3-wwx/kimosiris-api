"""
Article Schemas - Validation catalogue produits
"""

from pydantic import BaseModel, Field, validator
from typing import Optional, List
from datetime import datetime


# ============================================
# ARTICLE SCHEMAS
# ============================================

class ArticleBase(BaseModel):
    """Base article (champs communs)"""
    reference: str = Field(..., min_length=1, max_length=50)
    libelle: str = Field(..., min_length=1, max_length=255)
    libelle_long: Optional[str] = None
    code_barres: Optional[str] = Field(None, max_length=50)
    famille_id: Optional[int] = None
    sous_famille: Optional[str] = Field(None, max_length=100)
    type_article: Optional[str] = Field("Article", max_length=50)
    unite_vente: str = Field("Unité", max_length=20)
    unite_achat: Optional[str] = Field(None, max_length=20)
    coefficient_conversion: float = Field(1.0, ge=0)
    prix_vente_ht: float = Field(0.0, ge=0)
    prix_achat_ht: float = Field(0.0, ge=0)
    prix_revient: float = Field(0.0, ge=0)
    taux_tva: float = Field(18.0, ge=0, le=100)
    taux_remise: float = Field(0.0, ge=0, le=100)
    stock_mini: float = Field(0.0, ge=0)
    stock_maxi: float = Field(0.0, ge=0)
    stock_alerte: float = Field(0.0, ge=0)
    poids_net: Optional[float] = Field(None, ge=0)
    poids_brut: Optional[float] = Field(None, ge=0)
    volume: Optional[float] = Field(None, ge=0)
    longueur: Optional[float] = Field(None, ge=0)
    largeur: Optional[float] = Field(None, ge=0)
    hauteur: Optional[float] = Field(None, ge=0)
    fournisseur_principal: Optional[str] = Field(None, max_length=255)
    delai_livraison_jours: Optional[int] = Field(None, ge=0)
    suivi_stock: bool = True
    article_actif: bool = True
    publie_web: bool = False
    notes: Optional[str] = None


class ArticleCreate(ArticleBase):
    """Création article"""
    stock_actuel: float = Field(0.0, ge=0)


class ArticleUpdate(BaseModel):
    """Mise à jour article (tous champs optionnels)"""
    reference: Optional[str] = Field(None, min_length=1, max_length=50)
    libelle: Optional[str] = Field(None, min_length=1, max_length=255)
    libelle_long: Optional[str] = None
    code_barres: Optional[str] = Field(None, max_length=50)
    famille_id: Optional[int] = None
    sous_famille: Optional[str] = Field(None, max_length=100)
    type_article: Optional[str] = Field(None, max_length=50)
    unite_vente: Optional[str] = Field(None, max_length=20)
    unite_achat: Optional[str] = Field(None, max_length=20)
    coefficient_conversion: Optional[float] = Field(None, ge=0)
    prix_vente_ht: Optional[float] = Field(None, ge=0)
    prix_achat_ht: Optional[float] = Field(None, ge=0)
    prix_revient: Optional[float] = Field(None, ge=0)
    taux_tva: Optional[float] = Field(None, ge=0, le=100)
    taux_remise: Optional[float] = Field(None, ge=0, le=100)
    stock_actuel: Optional[float] = Field(None, ge=0)
    stock_mini: Optional[float] = Field(None, ge=0)
    stock_maxi: Optional[float] = Field(None, ge=0)
    stock_alerte: Optional[float] = Field(None, ge=0)
    poids_net: Optional[float] = Field(None, ge=0)
    poids_brut: Optional[float] = Field(None, ge=0)
    volume: Optional[float] = Field(None, ge=0)
    longueur: Optional[float] = Field(None, ge=0)
    largeur: Optional[float] = Field(None, ge=0)
    hauteur: Optional[float] = Field(None, ge=0)
    fournisseur_principal: Optional[str] = Field(None, max_length=255)
    delai_livraison_jours: Optional[int] = Field(None, ge=0)
    suivi_stock: Optional[bool] = None
    article_actif: Optional[bool] = None
    publie_web: Optional[bool] = None
    notes: Optional[str] = None


class ArticleResponse(ArticleBase):
    """Réponse article"""
    id: int
    user_id: int
    stock_actuel: float
    date_creation: datetime
    date_modification: datetime
    date_dernier_achat: Optional[datetime] = None
    date_derniere_vente: Optional[datetime] = None
    quantite_vendue_total: float
    ca_total: float
    photo_url: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class ArticleWithStock(ArticleResponse):
    """Article avec détails stock multi-dépôts"""
    stock_par_depot: Optional[List[dict]] = []
    stock_disponible: float = 0.0
    stock_reserve: float = 0.0
    
    class Config:
        from_attributes = True


class ArticleStats(BaseModel):
    """Statistiques article"""
    article_id: int
    reference: str
    libelle: str
    stock_actuel: float
    stock_valorise: float
    quantite_vendue_mois: float
    quantite_vendue_annee: float
    ca_mois: float
    ca_annee: float
    rotation_stock: float  # Nombre de rotations par an
    marge_moyenne: float  # En %
    derniere_vente: Optional[datetime] = None
    dernier_achat: Optional[datetime] = None


# ============================================
# FAMILLE SCHEMAS
# ============================================

class FamilleBase(BaseModel):
    """Base famille"""
    code: str = Field(..., min_length=1, max_length=50)
    libelle: str = Field(..., min_length=1, max_length=255)
    parent_id: Optional[int] = None
    niveau: int = Field(1, ge=1, le=10)
    compte_vente: Optional[str] = Field(None, max_length=20)
    compte_achat: Optional[str] = Field(None, max_length=20)
    actif: bool = True


class FamilleCreate(FamilleBase):
    """Création famille"""
    pass


class FamilleUpdate(BaseModel):
    """Mise à jour famille"""
    code: Optional[str] = Field(None, min_length=1, max_length=50)
    libelle: Optional[str] = Field(None, min_length=1, max_length=255)
    parent_id: Optional[int] = None
    niveau: Optional[int] = Field(None, ge=1, le=10)
    compte_vente: Optional[str] = Field(None, max_length=20)
    compte_achat: Optional[str] = Field(None, max_length=20)
    actif: Optional[bool] = None


class FamilleResponse(FamilleBase):
    """Réponse famille"""
    id: int
    user_id: int
    nb_articles: int
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class FamilleWithArticles(FamilleResponse):
    """Famille avec liste articles"""
    articles: List[ArticleResponse] = []
    
    class Config:
        from_attributes = True


# ============================================
# TARIF SCHEMAS
# ============================================

class TarifBase(BaseModel):
    """Base tarif"""
    type_tarif: str = Field(..., min_length=1, max_length=50)
    libelle: Optional[str] = Field(None, max_length=255)
    prix_ht: float = Field(..., ge=0)
    prix_ttc: Optional[float] = Field(None, ge=0)
    remise_pourcent: float = Field(0.0, ge=0, le=100)
    quantite_min: float = Field(1.0, ge=0)
    quantite_max: Optional[float] = Field(None, ge=0)
    date_debut: Optional[datetime] = None
    date_fin: Optional[datetime] = None
    actif: bool = True


class TarifCreate(TarifBase):
    """Création tarif"""
    article_id: int


class TarifUpdate(BaseModel):
    """Mise à jour tarif"""
    type_tarif: Optional[str] = Field(None, min_length=1, max_length=50)
    libelle: Optional[str] = Field(None, max_length=255)
    prix_ht: Optional[float] = Field(None, ge=0)
    prix_ttc: Optional[float] = Field(None, ge=0)
    remise_pourcent: Optional[float] = Field(None, ge=0, le=100)
    quantite_min: Optional[float] = Field(None, ge=0)
    quantite_max: Optional[float] = Field(None, ge=0)
    date_debut: Optional[datetime] = None
    date_fin: Optional[datetime] = None
    actif: Optional[bool] = None


class TarifResponse(TarifBase):
    """Réponse tarif"""
    id: int
    article_id: int
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


# ============================================
# PHOTO SCHEMAS
# ============================================

class ArticlePhotoBase(BaseModel):
    """Base photo article"""
    url: str = Field(..., max_length=500)
    filename: Optional[str] = Field(None, max_length=255)
    mimetype: Optional[str] = Field(None, max_length=100)
    size_bytes: Optional[int] = Field(None, ge=0)
    ordre: int = Field(0, ge=0)
    is_principale: bool = False
    legende: Optional[str] = Field(None, max_length=255)


class ArticlePhotoCreate(ArticlePhotoBase):
    """Création photo"""
    article_id: int


class ArticlePhotoResponse(ArticlePhotoBase):
    """Réponse photo"""
    id: int
    article_id: int
    created_at: datetime
    
    class Config:
        from_attributes = True


# ============================================
# SCHEMAS RECHERCHE & FILTRES
# ============================================

class ArticleSearchFilters(BaseModel):
    """Filtres recherche articles"""
    search: Optional[str] = None  # Recherche texte (ref, libelle, code-barres)
    famille_id: Optional[int] = None
    type_article: Optional[str] = None
    prix_min: Optional[float] = Field(None, ge=0)
    prix_max: Optional[float] = Field(None, ge=0)
    stock_min: Optional[float] = Field(None, ge=0)
    stock_disponible_uniquement: bool = False
    rupture_stock: bool = False  # Articles en rupture
    actifs_uniquement: bool = True
    publies_web_uniquement: bool = False
    tri: str = Field("reference", pattern="^(reference|libelle|prix_vente_ht|stock_actuel|date_creation)$")
    ordre: str = Field("asc", pattern="^(asc|desc)$")


class ArticleBarcodeGenerate(BaseModel):
    """Génération code-barres"""
    article_id: int
    format: str = Field("EAN13", pattern="^(EAN13|EAN8|CODE128|QR)$")
    largeur: int = Field(300, ge=100, le=1000)
    hauteur: int = Field(100, ge=50, le=500)


class ArticleExportRequest(BaseModel):
    """Export articles"""
    format: str = Field("excel", pattern="^(excel|csv|pdf)$")
    filters: Optional[ArticleSearchFilters] = None
    colonnes: Optional[List[str]] = None  # Colonnes à exporter
