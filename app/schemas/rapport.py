"""
Rapport Schemas - Génération rapports
"""

from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import date
from enum import Enum


class FormatExport(str, Enum):
    PDF = "pdf"
    EXCEL = "excel"
    CSV = "csv"


class TypeRapport(str, Enum):
    # Ventes
    CA_PAR_CLIENT = "ca_par_client"
    CA_PAR_ARTICLE = "ca_par_article"
    CA_PAR_FAMILLE = "ca_par_famille"
    EVOLUTION_CA = "evolution_ca"
    TOP_CLIENTS = "top_clients"
    TOP_ARTICLES = "top_articles"
    
    # Achats
    ACHATS_FOURNISSEURS = "achats_fournisseurs"
    ACHATS_PAR_ARTICLE = "achats_par_article"
    
    # Stock
    ETAT_STOCK = "etat_stock"
    MOUVEMENTS_STOCK = "mouvements_stock"
    VALORISATION_STOCK = "valorisation_stock"
    RUPTURES_STOCK = "ruptures_stock"
    INVENTAIRE = "inventaire"
    
    # Trésorerie
    ENCAISSEMENTS = "encaissements"
    DECAISSEMENTS = "decaissements"
    SOLDES_CLIENTS = "soldes_clients"
    SOLDES_FOURNISSEURS = "soldes_fournisseurs"
    
    # Caisse
    JOURNAL_CAISSE = "journal_caisse"
    CLOTURES_CAISSE = "clotures_caisse"
    
    # Fiscal
    TVA_COLLECTEE = "tva_collectee"
    TVA_DEDUCTIBLE = "tva_deductible"
    DECLARATION_TVA = "declaration_tva"
    
    # Documents
    LISTE_DEVIS = "liste_devis"
    LISTE_FACTURES = "liste_factures"
    LISTE_AVOIRS = "liste_avoirs"
    FACTURES_IMPAYEES = "factures_impayees"
    
    # Flotte
    MISSIONS_PAR_VEHICULE = "missions_par_vehicule"
    CONSOMMATION_CARBURANT = "consommation_carburant"
    
    # Général
    ACTIVITE_GENERALE = "activite_generale"
    STATISTIQUES_GLOBALES = "statistiques_globales"


class RapportRequest(BaseModel):
    """Requête génération rapport"""
    type_rapport: TypeRapport
    format_export: FormatExport = FormatExport.PDF
    date_debut: date
    date_fin: date
    
    # Filtres optionnels
    client_id: Optional[int] = None
    fournisseur_id: Optional[int] = None
    article_id: Optional[int] = None
    famille_id: Optional[int] = None
    depot_id: Optional[int] = None
    vehicule_id: Optional[int] = None
    
    # Options
    inclure_graphiques: bool = True
    inclure_totaux: bool = True
    grouper_par: Optional[str] = None  # jour, semaine, mois, trimestre, annee
    
    # Pagination pour CSV
    limit: Optional[int] = None


class RapportResponse(BaseModel):
    """Réponse rapport généré"""
    id: str
    type_rapport: str
    format_export: str
    date_debut: date
    date_fin: date
    date_generation: str
    
    # Données
    lignes: List[Dict[str, Any]]
    totaux: Optional[Dict[str, Any]] = None
    statistiques: Optional[Dict[str, Any]] = None
    
    # Fichier
    filename: Optional[str] = None
    download_url: Optional[str] = None
    
    class Config:
        from_attributes = True


class RapportStatistiques(BaseModel):
    """Statistiques rapport"""
    nb_lignes: int
    total_montant: float
    moyenne: float
    minimum: float
    maximum: float
