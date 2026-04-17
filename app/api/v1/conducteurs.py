"""
Conducteurs API Routes - Gestion chauffeurs/conducteurs
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, and_, or_
from typing import List, Optional
from datetime import date, datetime

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.models.conducteur import Conducteur
from app.models.mission import Mission
from app.schemas.conducteur import (
    ConducteurCreate,
    ConducteurUpdate,
    ConducteurResponse,
    ConducteurWithStats,
)
from app.core.logging import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/conducteurs", tags=["Conducteurs"])


@router.post("/", response_model=ConducteurResponse, status_code=status.HTTP_201_CREATED)
async def create_conducteur(
    conducteur_data: ConducteurCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Créer un nouveau conducteur/chauffeur
    
    - **nom**: Nom du conducteur (requis)
    - **prenom**: Prénom du conducteur (requis)
    - **telephone**: Téléphone (requis, unique)
    - **email**: Email (optionnel, unique si fourni)
    - **numero_permis**: Numéro permis de conduire (requis, unique)
    - **type_permis**: Type permis (B, C, CE, D, DE)
    - **date_expiration_permis**: Date expiration permis
    - **numero_carte_identite**: Numéro CNI/Passeport
    - **adresse**: Adresse complète
    - **ville**: Ville
    - **pays**: Pays (défaut: Côte d'Ivoire)
    - **date_naissance**: Date de naissance
    - **date_embauche**: Date d'embauche
    - **statut**: Statut (actif, en_conge, suspendu, inactif)
    """
    logger.info(f"Création conducteur: {conducteur_data.nom} {conducteur_data.prenom} par user {current_user.id}")
    
    # Vérifier téléphone unique
    existing_phone = db.query(Conducteur).filter(
        Conducteur.telephone == conducteur_data.telephone
    ).first()
    if existing_phone:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Un conducteur avec le téléphone {conducteur_data.telephone} existe déjà"
        )
    
    # Vérifier email unique si fourni
    if conducteur_data.email:
        existing_email = db.query(Conducteur).filter(
            Conducteur.email == conducteur_data.email
        ).first()
        if existing_email:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Un conducteur avec l'email {conducteur_data.email} existe déjà"
            )
    
    # Vérifier numéro permis unique
    existing_permis = db.query(Conducteur).filter(
        Conducteur.numero_permis == conducteur_data.numero_permis
    ).first()
    if existing_permis:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Un conducteur avec le permis {conducteur_data.numero_permis} existe déjà"
        )
    
    # Vérifier date expiration permis (doit être future)
    if conducteur_data.date_expiration_permis:
        if conducteur_data.date_expiration_permis < date.today():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="La date d'expiration du permis ne peut pas être dans le passé"
            )
    
    # Créer conducteur
    new_conducteur = Conducteur(
        user_id=current_user.id,
        **conducteur_data.dict()
    )
    
    db.add(new_conducteur)
    db.commit()
    db.refresh(new_conducteur)
    
    logger.info(f"Conducteur créé: {new_conducteur.id} - {new_conducteur.nom_complet}")
    
    return new_conducteur


@router.get("/", response_model=List[ConducteurResponse])
async def list_conducteurs(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    statut: Optional[str] = None,
    search: Optional[str] = None,
    permis_expire: Optional[bool] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Lister mes conducteurs
    
    Filtres:
    - **statut**: actif, en_conge, suspendu, inactif
    - **search**: Recherche par nom, prénom ou téléphone
    - **permis_expire**: Filtre permis expirés (true) ou non expirés (false)
    - **skip**: Pagination - éléments à sauter
    - **limit**: Pagination - nombre max (max 500)
    """
    logger.info(f"Liste conducteurs user {current_user.id} (skip={skip}, limit={limit})")
    
    query = db.query(Conducteur).filter(Conducteur.user_id == current_user.id)
    
    # Filtre statut
    if statut:
        query = query.filter(Conducteur.statut == statut)
    
    # Recherche textuelle
    if search:
        search_pattern = f"%{search}%"
        query = query.filter(
            or_(
                Conducteur.nom.ilike(search_pattern),
                Conducteur.prenom.ilike(search_pattern),
                Conducteur.telephone.ilike(search_pattern)
            )
        )
    
    # Filtre permis expiré
    if permis_expire is not None:
        if permis_expire:
            # Permis expirés
            query = query.filter(
                and_(
                    Conducteur.date_expiration_permis.isnot(None),
                    Conducteur.date_expiration_permis < date.today()
                )
            )
        else:
            # Permis valides
            query = query.filter(
                or_(
                    Conducteur.date_expiration_permis.is_(None),
                    Conducteur.date_expiration_permis >= date.today()
                )
            )
    
    # Tri par nom
    query = query.order_by(Conducteur.nom, Conducteur.prenom)
    
    conducteurs = query.offset(skip).limit(limit).all()
    
    logger.info(f"Conducteurs trouvés: {len(conducteurs)}")
    return conducteurs


@router.get("/alertes", response_model=List[ConducteurResponse])
async def get_conducteurs_alertes(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Conducteurs avec alertes (permis expiré ou expire < 30 jours)
    """
    from datetime import timedelta
    
    logger.info(f"Alertes conducteurs user {current_user.id}")
    
    date_limite = date.today() + timedelta(days=30)
    
    conducteurs = db.query(Conducteur).filter(
        Conducteur.user_id == current_user.id,
        Conducteur.is_active == True,
        Conducteur.date_expiration_permis.isnot(None),
        Conducteur.date_expiration_permis <= date_limite
    ).order_by(Conducteur.date_expiration_permis).all()
    
    logger.info(f"Alertes trouvées: {len(conducteurs)}")
    return conducteurs


@router.get("/{conducteur_id}", response_model=ConducteurWithStats)
async def get_conducteur(
    conducteur_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Récupérer un conducteur par ID avec statistiques
    
    Inclut:
    - Informations complètes
    - Nombre de missions total
    - Nombre de missions en cours
    - Distance totale parcourue
    - Dernière mission
    """
    logger.info(f"Consultation conducteur {conducteur_id} par user {current_user.id}")
    
    conducteur = db.query(Conducteur).filter(
        Conducteur.id == conducteur_id,
        Conducteur.user_id == current_user.id
    ).first()
    
    if not conducteur:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Conducteur {conducteur_id} non trouvé"
        )
    
    # Calculer statistiques
    missions_total = db.query(func.count(Mission.id)).filter(
        Mission.conducteur_id == conducteur_id
    ).scalar() or 0
    
    missions_en_cours = db.query(func.count(Mission.id)).filter(
        Mission.conducteur_id == conducteur_id,
        Mission.statut == "en_cours"
    ).scalar() or 0
    
    distance_totale = db.query(func.sum(Mission.distance_km)).filter(
        Mission.conducteur_id == conducteur_id,
        Mission.distance_km.isnot(None)
    ).scalar() or 0.0
    
    derniere_mission = db.query(func.max(Mission.date_depart_reelle)).filter(
        Mission.conducteur_id == conducteur_id
    ).scalar()
    
    # Préparer réponse
    conducteur_dict = {
        **conducteur.__dict__,
        "missions_total": missions_total,
        "missions_en_cours": missions_en_cours,
        "distance_totale_km": float(distance_totale),
        "derniere_mission": derniere_mission
    }
    
    return conducteur_dict


@router.put("/{conducteur_id}", response_model=ConducteurResponse)
async def update_conducteur(
    conducteur_id: int,
    conducteur_update: ConducteurUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Mettre à jour un conducteur
    
    Tous les champs sont optionnels.
    Seuls les champs fournis seront mis à jour.
    """
    logger.info(f"Mise à jour conducteur {conducteur_id} par user {current_user.id}")
    
    conducteur = db.query(Conducteur).filter(
        Conducteur.id == conducteur_id,
        Conducteur.user_id == current_user.id
    ).first()
    
    if not conducteur:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Conducteur {conducteur_id} non trouvé"
        )
    
    # Vérifier unicité téléphone si changement
    if conducteur_update.telephone and conducteur_update.telephone != conducteur.telephone:
        existing = db.query(Conducteur).filter(
            Conducteur.telephone == conducteur_update.telephone
        ).first()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Téléphone {conducteur_update.telephone} déjà utilisé"
            )
    
    # Vérifier unicité email si changement
    if conducteur_update.email and conducteur_update.email != conducteur.email:
        existing = db.query(Conducteur).filter(
            Conducteur.email == conducteur_update.email
        ).first()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Email {conducteur_update.email} déjà utilisé"
            )
    
    # Vérifier unicité permis si changement
    if conducteur_update.numero_permis and conducteur_update.numero_permis != conducteur.numero_permis:
        existing = db.query(Conducteur).filter(
            Conducteur.numero_permis == conducteur_update.numero_permis
        ).first()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Permis {conducteur_update.numero_permis} déjà utilisé"
            )
    
    # Mettre à jour champs
    update_data = conducteur_update.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(conducteur, field, value)
    
    db.commit()
    db.refresh(conducteur)
    
    logger.info(f"Conducteur mis à jour: {conducteur.id}")
    return conducteur


@router.delete("/{conducteur_id}")
async def delete_conducteur(
    conducteur_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Supprimer un conducteur
    
    ⚠️ ATTENTION: Cela supprimera aussi toutes les missions associées !
    """
    logger.warning(f"Suppression conducteur {conducteur_id} par user {current_user.id}")
    
    conducteur = db.query(Conducteur).filter(
        Conducteur.id == conducteur_id,
        Conducteur.user_id == current_user.id
    ).first()
    
    if not conducteur:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Conducteur {conducteur_id} non trouvé"
        )
    
    nom_complet = conducteur.nom_complet
    
    db.delete(conducteur)
    db.commit()
    
    logger.info(f"Conducteur supprimé: {conducteur_id} - {nom_complet}")
    
    return {
        "message": "Conducteur supprimé avec succès",
        "nom_complet": nom_complet
    }


@router.get("/{conducteur_id}/missions", response_model=List[dict])
async def get_conducteur_missions(
    conducteur_id: int,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    statut: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Missions d'un conducteur
    
    Filtres:
    - **statut**: planifiee, en_cours, terminee, annulee
    - **skip**: Pagination
    - **limit**: Nombre max missions
    """
    logger.info(f"Missions conducteur {conducteur_id} par user {current_user.id}")
    
    # Vérifier conducteur existe et appartient à user
    conducteur = db.query(Conducteur).filter(
        Conducteur.id == conducteur_id,
        Conducteur.user_id == current_user.id
    ).first()
    
    if not conducteur:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Conducteur {conducteur_id} non trouvé"
        )
    
    # Récupérer missions
    query = db.query(Mission).filter(Mission.conducteur_id == conducteur_id)
    
    if statut:
        query = query.filter(Mission.statut == statut)
    
    query = query.order_by(Mission.date_depart_prevue.desc())
    
    missions = query.offset(skip).limit(limit).all()
    
    logger.info(f"Missions trouvées: {len(missions)}")
    
    return [mission.__dict__ for mission in missions]
