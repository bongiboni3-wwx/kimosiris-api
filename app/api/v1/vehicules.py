"""
Vehicules API Routes - Gestion véhicules/camions
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from typing import List, Optional

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.models.vehicule import Vehicule
from app.models.gps import GPSTracker
from app.schemas.vehicule import (
    VehiculeCreate,
    VehiculeUpdate,
    VehiculeResponse,
    VehiculeWithTracker,
    VehiculeStats,
)
from app.core.logging import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/vehicules", tags=["Véhicules"])


@router.post("/", response_model=VehiculeResponse, status_code=status.HTTP_201_CREATED)
async def create_vehicule(
    vehicule_data: VehiculeCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Créer un nouveau véhicule
    
    - **immatriculation**: Plaque d'immatriculation (unique)
    - **marque**: Marque du véhicule
    - **modele**: Modèle (optionnel)
    - **type_vehicule**: Type (Camion, Tracteur, etc.)
    - **annee**: Année de fabrication
    - **capacite_charge**: Capacité en tonnes
    - **kilometrage**: Kilométrage actuel
    """
    logger.info(f"Création véhicule: {vehicule_data.immatriculation} par user {current_user.id}")
    
    # Vérifier si immatriculation existe déjà
    existing = db.query(Vehicule).filter(
        Vehicule.immatriculation == vehicule_data.immatriculation
    ).first()
    
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Un véhicule avec l'immatriculation {vehicule_data.immatriculation} existe déjà"
        )
    
    # Vérifier que le tracker GPS appartient à l'utilisateur (si fourni)
    if vehicule_data.gps_tracker_id:
        tracker = db.query(GPSTracker).filter(
            GPSTracker.id == vehicule_data.gps_tracker_id,
            GPSTracker.user_id == current_user.id
        ).first()
        if not tracker:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Tracker GPS non trouvé ou non autorisé"
            )
    
    # Créer véhicule
    new_vehicule = Vehicule(
        user_id=current_user.id,
        **vehicule_data.dict()
    )
    
    db.add(new_vehicule)
    db.commit()
    db.refresh(new_vehicule)
    
    logger.info(f"Véhicule créé: {new_vehicule.id} - {new_vehicule.immatriculation}")
    
    return new_vehicule


@router.get("/", response_model=List[VehiculeResponse])
async def list_vehicules(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    statut: Optional[str] = None,
    marque: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Lister mes véhicules
    
    Filtres:
    - **statut**: disponible, en_mission, maintenance, hors_service
    - **marque**: Filtrer par marque
    - **skip**: Nombre d'éléments à sauter (pagination)
    - **limit**: Nombre max d'éléments (max 500)
    """
    logger.info(f"Liste véhicules user {current_user.id} (skip={skip}, limit={limit})")
    
    query = db.query(Vehicule).filter(Vehicule.user_id == current_user.id)
    
    # Filtres
    if statut:
        query = query.filter(Vehicule.statut == statut)
    if marque:
        query = query.filter(Vehicule.marque.ilike(f"%{marque}%"))
    
    vehicules = query.offset(skip).limit(limit).all()
    
    logger.info(f"Véhicules trouvés: {len(vehicules)}")
    return vehicules


@router.get("/{vehicule_id}", response_model=VehiculeWithTracker)
async def get_vehicule(
    vehicule_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Récupérer un véhicule par ID
    
    Retourne les détails complets incluant le tracker GPS si assigné.
    """
    logger.info(f"Consultation véhicule {vehicule_id} par user {current_user.id}")
    
    vehicule = db.query(Vehicule).filter(
        Vehicule.id == vehicule_id,
        Vehicule.user_id == current_user.id
    ).first()
    
    if not vehicule:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Véhicule {vehicule_id} non trouvé"
        )
    
    # Enrichir avec infos tracker
    response_data = vehicule.to_dict()
    
    if vehicule.gps_tracker_id and vehicule.gps_tracker:
        response_data["tracker_imei"] = vehicule.gps_tracker.imei
        response_data["tracker_nom"] = vehicule.gps_tracker.nom
        
        # Dernière position GPS
        if vehicule.gps_tracker.derniere_position:
            response_data["derniere_position"] = vehicule.gps_tracker.derniere_position.to_dict()
    
    return response_data


@router.put("/{vehicule_id}", response_model=VehiculeResponse)
async def update_vehicule(
    vehicule_id: int,
    vehicule_update: VehiculeUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Mettre à jour un véhicule
    
    Tous les champs sont optionnels.
    Seuls les champs fournis seront mis à jour.
    """
    logger.info(f"Mise à jour véhicule {vehicule_id} par user {current_user.id}")
    
    vehicule = db.query(Vehicule).filter(
        Vehicule.id == vehicule_id,
        Vehicule.user_id == current_user.id
    ).first()
    
    if not vehicule:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Véhicule {vehicule_id} non trouvé"
        )
    
    # Vérifier unicité immatriculation si changement
    if vehicule_update.immatriculation and vehicule_update.immatriculation != vehicule.immatriculation:
        existing = db.query(Vehicule).filter(
            Vehicule.immatriculation == vehicule_update.immatriculation
        ).first()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Immatriculation {vehicule_update.immatriculation} déjà utilisée"
            )
    
    # Vérifier tracker GPS si changement
    if vehicule_update.gps_tracker_id is not None:
        if vehicule_update.gps_tracker_id > 0:
            tracker = db.query(GPSTracker).filter(
                GPSTracker.id == vehicule_update.gps_tracker_id,
                GPSTracker.user_id == current_user.id
            ).first()
            if not tracker:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Tracker GPS non trouvé"
                )
    
    # Mettre à jour champs
    update_data = vehicule_update.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(vehicule, field, value)
    
    db.commit()
    db.refresh(vehicule)
    
    logger.info(f"Véhicule mis à jour: {vehicule.id}")
    return vehicule


@router.delete("/{vehicule_id}")
async def delete_vehicule(
    vehicule_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Supprimer un véhicule
    
    ⚠️ ATTENTION: Cela supprimera aussi toutes les missions associées !
    """
    logger.warning(f"Suppression véhicule {vehicule_id} par user {current_user.id}")
    
    vehicule = db.query(Vehicule).filter(
        Vehicule.id == vehicule_id,
        Vehicule.user_id == current_user.id
    ).first()
    
    if not vehicule:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Véhicule {vehicule_id} non trouvé"
        )
    
    immatriculation = vehicule.immatriculation
    
    db.delete(vehicule)
    db.commit()
    
    logger.info(f"Véhicule supprimé: {vehicule_id} - {immatriculation}")
    
    return {
        "message": "Véhicule supprimé avec succès",
        "immatriculation": immatriculation
    }


@router.get("/{vehicule_id}/stats", response_model=VehiculeStats)
async def get_vehicule_stats(
    vehicule_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Statistiques d'un véhicule
    
    - Nombre de missions total
    - Nombre de missions en cours
    - Distance totale parcourue
    - Consommation carburant totale
    - Coût total maintenance
    """
    logger.info(f"Stats véhicule {vehicule_id} par user {current_user.id}")
    
    vehicule = db.query(Vehicule).filter(
        Vehicule.id == vehicule_id,
        Vehicule.user_id == current_user.id
    ).first()
    
    if not vehicule:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Véhicule {vehicule_id} non trouvé"
        )
    
    # TODO: Calculer vraies statistiques depuis missions, carburant, maintenances
    # Pour l'instant, retourner placeholder
    
    from app.models.mission import Mission
    from sqlalchemy import func
    
    # Compter missions
    missions_total = db.query(func.count(Mission.id)).filter(
        Mission.vehicule_id == vehicule_id
    ).scalar() or 0
    
    missions_en_cours = db.query(func.count(Mission.id)).filter(
        Mission.vehicule_id == vehicule_id,
        Mission.statut == "en_cours"
    ).scalar() or 0
    
    # Distance totale
    distance_totale = db.query(func.sum(Mission.distance_km)).filter(
        Mission.vehicule_id == vehicule_id,
        Mission.distance_km.isnot(None)
    ).scalar() or 0.0
    
    # Dernière mission
    derniere_mission = db.query(func.max(Mission.date_depart_reelle)).filter(
        Mission.vehicule_id == vehicule_id
    ).scalar()
    
    return VehiculeStats(
        vehicule_id=vehicule.id,
        immatriculation=vehicule.immatriculation,
        missions_total=missions_total,
        missions_en_cours=missions_en_cours,
        distance_totale_km=float(distance_totale),
        carburant_total_litres=0.0,  # TODO: À calculer depuis table carburant
        cout_total_maintenance=0.0,  # TODO: À calculer depuis table maintenances
        derniere_mission=derniere_mission
    )
