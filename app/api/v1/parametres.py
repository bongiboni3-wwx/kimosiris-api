"""
Paramètres API Routes - Configuration application
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional, Dict, Any

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.core.logging import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/parametres", tags=["Paramètres"])


class ParametreResponse(BaseModel):
    cle: str
    valeur: Any
    description: Optional[str] = None


class ParametreUpdate(BaseModel):
    valeur: Any


# Paramètres par défaut
PARAMETRES_DEFAUT = {
    "devise": {"valeur": "FCFA", "description": "Devise par défaut"},
    "taux_tva": {"valeur": 18.0, "description": "Taux TVA par défaut (%)"},
    "conditions_paiement": {"valeur": "30 jours fin de mois", "description": "Conditions paiement défaut"},
    "delai_paiement_jours": {"valeur": 30, "description": "Délai paiement défaut (jours)"},
    "format_numero_facture": {"valeur": "FA{YYYY}{MM}{NNNN}", "description": "Format numéro facture"},
    "format_numero_devis": {"valeur": "DV{YYYY}{MM}{NNNN}", "description": "Format numéro devis"},
    "logo_entreprise_url": {"valeur": None, "description": "URL logo entreprise"},
    "email_entreprise": {"valeur": None, "description": "Email entreprise"},
    "telephone_entreprise": {"valeur": None, "description": "Téléphone entreprise"},
    "adresse_entreprise": {"valeur": None, "description": "Adresse entreprise"},
}


@router.get("/", response_model=Dict[str, ParametreResponse])
async def get_all_parametres(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Tous paramètres utilisateur"""
    # TODO: Stocker en base de données
    # Pour l'instant, retourne paramètres par défaut
    return {
        cle: ParametreResponse(
            cle=cle,
            valeur=param["valeur"],
            description=param["description"]
        )
        for cle, param in PARAMETRES_DEFAUT.items()
    }


@router.get("/{cle}", response_model=ParametreResponse)
async def get_parametre(
    cle: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Paramètre spécifique"""
    if cle not in PARAMETRES_DEFAUT:
        raise HTTPException(status_code=404, detail="Paramètre non trouvé")
    
    param = PARAMETRES_DEFAUT[cle]
    return ParametreResponse(
        cle=cle,
        valeur=param["valeur"],
        description=param["description"]
    )


@router.put("/{cle}", response_model=ParametreResponse)
async def update_parametre(
    cle: str,
    param_update: ParametreUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Modifier paramètre"""
    if cle not in PARAMETRES_DEFAUT:
        raise HTTPException(status_code=404, detail="Paramètre non trouvé")
    
    # TODO: Sauvegarder en base
    logger.info(f"Paramètre {cle} modifié: {param_update.valeur} par user {current_user.id}")
    
    param = PARAMETRES_DEFAUT[cle]
    return ParametreResponse(
        cle=cle,
        valeur=param_update.valeur,
        description=param["description"]
    )


@router.post("/reset")
async def reset_parametres(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Réinitialiser tous paramètres"""
    logger.info(f"Réinitialisation paramètres user {current_user.id}")
    
    # TODO: Supprimer paramètres personnalisés en base
    
    return {"message": "Paramètres réinitialisés", "nb_parametres": len(PARAMETRES_DEFAUT)}
