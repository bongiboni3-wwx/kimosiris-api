"""
Missions API Routes - Gestion missions/trajets
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, and_, or_
from typing import List, Optional
from datetime import datetime, timedelta

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.models.mission import Mission
from app.models.vehicule import Vehicule
from app.models.conducteur import Conducteur
from app.models.gps import GPSPosition
from app.schemas.mission import (
    MissionCreate,
    MissionUpdate,
    MissionResponse,
    MissionWithDetails,
    MissionStart,
    MissionEnd,
)
from app.core.logging import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/missions", tags=["Missions"])


@router.post("/", response_model=MissionResponse, status_code=status.HTTP_201_CREATED)
async def create_mission(
    mission_data: MissionCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Créer une nouvelle mission/trajet
    
    - **reference**: Référence unique mission
    - **type_mission**: livraison, transport, collecte, transfert, autre
    - **vehicule_id**: ID véhicule assigné (optionnel)
    - **conducteur_id**: ID conducteur assigné (optionnel)
    - **depart_lieu**: Lieu de départ
    - **depart_lat/lon**: Coordonnées GPS départ
    - **arrivee_lieu**: Lieu d'arrivée
    - **arrivee_lat/lon**: Coordonnées GPS arrivée
    - **date_depart_prevue**: Date/heure départ prévue
    - **date_arrivee_prevue**: Date/heure arrivée prévue
    - **marchandise**: Description marchandise
    - **poids_kg**: Poids en kg
    - **client_nom**: Nom client destinataire
    - **montant**: Montant mission
    - **statut**: planifiee, en_cours, terminee, annulee
    """
    logger.info(f"Création mission: {mission_data.reference} par user {current_user.id}")
    
    # Vérifier référence unique
    existing = db.query(Mission).filter(
        Mission.reference == mission_data.reference,
        Mission.user_id == current_user.id
    ).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Une mission avec la référence {mission_data.reference} existe déjà"
        )
    
    # Vérifier véhicule existe et appartient à user
    if mission_data.vehicule_id:
        vehicule = db.query(Vehicule).filter(
            Vehicule.id == mission_data.vehicule_id,
            Vehicule.user_id == current_user.id
        ).first()
        if not vehicule:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Véhicule {mission_data.vehicule_id} non trouvé"
            )
        
        # Vérifier véhicule disponible
        if vehicule.statut == "en_mission":
            # Vérifier si mission en cours
            mission_active = db.query(Mission).filter(
                Mission.vehicule_id == mission_data.vehicule_id,
                Mission.statut == "en_cours"
            ).first()
            if mission_active:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Le véhicule {vehicule.immatriculation} est déjà en mission ({mission_active.reference})"
                )
    
    # Vérifier conducteur existe et appartient à user
    if mission_data.conducteur_id:
        conducteur = db.query(Conducteur).filter(
            Conducteur.id == mission_data.conducteur_id,
            Conducteur.user_id == current_user.id
        ).first()
        if not conducteur:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Conducteur {mission_data.conducteur_id} non trouvé"
            )
        
        # Vérifier conducteur actif
        if conducteur.statut != "actif":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Le conducteur {conducteur.nom_complet} n'est pas actif (statut: {conducteur.statut})"
            )
        
        # Vérifier permis valide
        if conducteur.date_expiration_permis:
            from datetime import date
            if conducteur.date_expiration_permis < date.today():
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Le permis du conducteur {conducteur.nom_complet} a expiré le {conducteur.date_expiration_permis}"
                )
    
    # Créer mission
    new_mission = Mission(
        user_id=current_user.id,
        **mission_data.dict()
    )
    
    db.add(new_mission)
    
    # Mettre à jour statut véhicule si assigné et statut en_cours
    if mission_data.vehicule_id and mission_data.statut == "en_cours":
        vehicule.statut = "en_mission"
    
    db.commit()
    db.refresh(new_mission)
    
    logger.info(f"Mission créée: {new_mission.id} - {new_mission.reference}")
    
    return new_mission


@router.get("/", response_model=List[MissionWithDetails])
async def list_missions(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    statut: Optional[str] = None,
    vehicule_id: Optional[int] = None,
    conducteur_id: Optional[int] = None,
    date_debut: Optional[datetime] = None,
    date_fin: Optional[datetime] = None,
    search: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Lister mes missions
    
    Filtres:
    - **statut**: planifiee, en_cours, terminee, annulee
    - **vehicule_id**: Filtrer par véhicule
    - **conducteur_id**: Filtrer par conducteur
    - **date_debut**: Date début période
    - **date_fin**: Date fin période
    - **search**: Recherche par référence, client, marchandise
    - **skip**: Pagination
    - **limit**: Nombre max (max 500)
    """
    logger.info(f"Liste missions user {current_user.id} (skip={skip}, limit={limit})")
    
    query = db.query(Mission).filter(Mission.user_id == current_user.id)
    
    # Filtres
    if statut:
        query = query.filter(Mission.statut == statut)
    
    if vehicule_id:
        query = query.filter(Mission.vehicule_id == vehicule_id)
    
    if conducteur_id:
        query = query.filter(Mission.conducteur_id == conducteur_id)
    
    if date_debut:
        query = query.filter(Mission.date_depart_prevue >= date_debut)
    
    if date_fin:
        query = query.filter(Mission.date_depart_prevue <= date_fin)
    
    if search:
        search_pattern = f"%{search}%"
        query = query.filter(
            or_(
                Mission.reference.ilike(search_pattern),
                Mission.client_nom.ilike(search_pattern),
                Mission.marchandise.ilike(search_pattern)
            )
        )
    
    # Tri par date départ décroissant
    query = query.order_by(Mission.date_depart_prevue.desc())
    
    missions = query.offset(skip).limit(limit).all()
    
    # Enrichir avec détails véhicule/conducteur
    result = []
    for mission in missions:
        mission_dict = mission.__dict__.copy()
        
        # Ajouter infos véhicule
        if mission.vehicule_id and mission.vehicule:
            mission_dict["vehicule_immatriculation"] = mission.vehicule.immatriculation
            mission_dict["vehicule_marque"] = mission.vehicule.marque
        
        # Ajouter infos conducteur
        if mission.conducteur_id and mission.conducteur:
            mission_dict["conducteur_nom_complet"] = mission.conducteur.nom_complet
            mission_dict["conducteur_telephone"] = mission.conducteur.telephone
        
        # Compter positions GPS
        if mission.vehicule and mission.vehicule.gps_tracker_id:
            positions_count = db.query(func.count(GPSPosition.id)).filter(
                GPSPosition.tracker_id == mission.vehicule.gps_tracker_id,
                GPSPosition.timestamp >= mission.date_depart_reelle if mission.date_depart_reelle else mission.date_depart_prevue,
                GPSPosition.timestamp <= mission.date_arrivee_reelle if mission.date_arrivee_reelle else datetime.now()
            ).scalar() or 0
            mission_dict["positions_count"] = positions_count
        else:
            mission_dict["positions_count"] = 0
        
        mission_dict["derniere_position"] = None  # TODO: Implémenter
        
        result.append(mission_dict)
    
    logger.info(f"Missions trouvées: {len(result)}")
    return result


@router.get("/en-cours", response_model=List[MissionWithDetails])
async def list_missions_en_cours(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Missions en cours uniquement
    
    Retourne toutes les missions avec statut "en_cours"
    """
    logger.info(f"Missions en cours user {current_user.id}")
    
    missions = db.query(Mission).filter(
        Mission.user_id == current_user.id,
        Mission.statut == "en_cours"
    ).order_by(Mission.date_depart_reelle.desc()).all()
    
    # Enrichir (même logique que list_missions)
    result = []
    for mission in missions:
        mission_dict = mission.__dict__.copy()
        if mission.vehicule:
            mission_dict["vehicule_immatriculation"] = mission.vehicule.immatriculation
            mission_dict["vehicule_marque"] = mission.vehicule.marque
        if mission.conducteur:
            mission_dict["conducteur_nom_complet"] = mission.conducteur.nom_complet
            mission_dict["conducteur_telephone"] = mission.conducteur.telephone
        mission_dict["positions_count"] = 0
        mission_dict["derniere_position"] = None
        result.append(mission_dict)
    
    logger.info(f"Missions en cours: {len(result)}")
    return result


@router.get("/{mission_id}", response_model=MissionWithDetails)
async def get_mission(
    mission_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Récupérer une mission par ID avec tous les détails
    """
    logger.info(f"Consultation mission {mission_id} par user {current_user.id}")
    
    mission = db.query(Mission).filter(
        Mission.id == mission_id,
        Mission.user_id == current_user.id
    ).first()
    
    if not mission:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Mission {mission_id} non trouvée"
        )
    
    # Enrichir
    mission_dict = mission.__dict__.copy()
    
    if mission.vehicule:
        mission_dict["vehicule_immatriculation"] = mission.vehicule.immatriculation
        mission_dict["vehicule_marque"] = mission.vehicule.marque
    
    if mission.conducteur:
        mission_dict["conducteur_nom_complet"] = mission.conducteur.nom_complet
        mission_dict["conducteur_telephone"] = mission.conducteur.telephone
    
    mission_dict["positions_count"] = 0  # TODO
    mission_dict["derniere_position"] = None  # TODO
    
    return mission_dict


@router.put("/{mission_id}", response_model=MissionResponse)
async def update_mission(
    mission_id: int,
    mission_update: MissionUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Mettre à jour une mission
    
    Tous les champs sont optionnels.
    """
    logger.info(f"Mise à jour mission {mission_id} par user {current_user.id}")
    
    mission = db.query(Mission).filter(
        Mission.id == mission_id,
        Mission.user_id == current_user.id
    ).first()
    
    if not mission:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Mission {mission_id} non trouvée"
        )
    
    # Vérifier véhicule si changement
    if mission_update.vehicule_id is not None and mission_update.vehicule_id != mission.vehicule_id:
        if mission_update.vehicule_id > 0:
            vehicule = db.query(Vehicule).filter(
                Vehicule.id == mission_update.vehicule_id,
                Vehicule.user_id == current_user.id
            ).first()
            if not vehicule:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Véhicule non trouvé"
                )
    
    # Vérifier conducteur si changement
    if mission_update.conducteur_id is not None and mission_update.conducteur_id != mission.conducteur_id:
        if mission_update.conducteur_id > 0:
            conducteur = db.query(Conducteur).filter(
                Conducteur.id == mission_update.conducteur_id,
                Conducteur.user_id == current_user.id
            ).first()
            if not conducteur:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Conducteur non trouvé"
                )
    
    # Mettre à jour
    update_data = mission_update.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(mission, field, value)
    
    db.commit()
    db.refresh(mission)
    
    logger.info(f"Mission mise à jour: {mission.id}")
    return mission


@router.post("/{mission_id}/start", response_model=MissionResponse)
async def start_mission(
    mission_id: int,
    start_data: MissionStart,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Démarrer une mission
    
    - Passe le statut à "en_cours"
    - Enregistre date/heure départ réelle
    - Met à jour statut véhicule à "en_mission"
    """
    logger.info(f"Démarrage mission {mission_id} par user {current_user.id}")
    
    mission = db.query(Mission).filter(
        Mission.id == mission_id,
        Mission.user_id == current_user.id
    ).first()
    
    if not mission:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Mission {mission_id} non trouvée"
        )
    
    if mission.statut != "planifiee":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Mission ne peut pas être démarrée (statut actuel: {mission.statut})"
        )
    
    # Démarrer mission
    mission.statut = "en_cours"
    mission.date_depart_reelle = start_data.date_depart_reelle
    
    # Mettre à jour véhicule
    if mission.vehicule:
        mission.vehicule.statut = "en_mission"
    
    db.commit()
    db.refresh(mission)
    
    logger.info(f"Mission démarrée: {mission.id} - {mission.reference}")
    
    return mission


@router.post("/{mission_id}/end", response_model=MissionResponse)
async def end_mission(
    mission_id: int,
    end_data: MissionEnd,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Terminer une mission
    
    - Passe le statut à "terminee"
    - Enregistre date/heure arrivée réelle
    - Enregistre distance réelle si fournie
    - Calcule durée réelle
    - Remet véhicule "disponible"
    """
    logger.info(f"Fin mission {mission_id} par user {current_user.id}")
    
    mission = db.query(Mission).filter(
        Mission.id == mission_id,
        Mission.user_id == current_user.id
    ).first()
    
    if not mission:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Mission {mission_id} non trouvée"
        )
    
    if mission.statut != "en_cours":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Mission ne peut pas être terminée (statut actuel: {mission.statut})"
        )
    
    # Terminer mission
    mission.statut = "terminee"
    mission.date_arrivee_reelle = end_data.date_arrivee_reelle
    
    if end_data.distance_reelle_km:
        mission.distance_km = end_data.distance_reelle_km
    
    if end_data.notes_fin:
        mission.notes = (mission.notes or "") + f"\n\nNotes fin: {end_data.notes_fin}"
    
    # Calculer durée réelle
    if mission.date_depart_reelle:
        duree = end_data.date_arrivee_reelle - mission.date_depart_reelle
        mission.duree_reelle_minutes = int(duree.total_seconds() / 60)
    
    # Mettre à jour véhicule
    if mission.vehicule:
        mission.vehicule.statut = "disponible"
        if end_data.distance_reelle_km:
            mission.vehicule.kilometrage = (mission.vehicule.kilometrage or 0) + int(end_data.distance_reelle_km)
    
    db.commit()
    db.refresh(mission)
    
    logger.info(f"Mission terminée: {mission.id} - {mission.reference}")
    
    return mission


@router.delete("/{mission_id}")
async def delete_mission(
    mission_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Supprimer une mission
    
    Ne peut supprimer que missions planifiées ou annulées.
    """
    logger.warning(f"Suppression mission {mission_id} par user {current_user.id}")
    
    mission = db.query(Mission).filter(
        Mission.id == mission_id,
        Mission.user_id == current_user.id
    ).first()
    
    if not mission:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Mission {mission_id} non trouvée"
        )
    
    if mission.statut in ["en_cours", "terminee"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Impossible de supprimer une mission {mission.statut}"
        )
    
    reference = mission.reference
    
    db.delete(mission)
    db.commit()
    
    logger.info(f"Mission supprimée: {mission_id} - {reference}")
    
    return {
        "message": "Mission supprimée avec succès",
        "reference": reference
    }
