"""
GPS API Routes - Tracking GPS temps réel + WebSocket
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session
from sqlalchemy import func, and_, or_
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta
import json

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.models.gps import GPSTracker, GPSPosition
from app.models.vehicule import Vehicule
from app.schemas.gps import (
    GPSTrackerCreate,
    GPSTrackerUpdate,
    GPSTrackerResponse,
    GPSPositionCreate,
    GPSPositionResponse,
    GPSPositionGeoJSON,
    GPSTrackingLive,
    GPSHistoryRequest,
    GPSHistoryResponse,
)
from app.core.logging import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/gps", tags=["GPS Tracking"])


# ============================================
# TRACKERS GPS (Dispositifs)
# ============================================

@router.post("/trackers", response_model=GPSTrackerResponse, status_code=status.HTTP_201_CREATED)
async def create_tracker(
    tracker_data: GPSTrackerCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Créer un nouveau tracker GPS
    
    - **imei**: IMEI unique du tracker (15-17 chiffres)
    - **nom**: Nom descriptif du tracker
    - **modele**: Modèle du tracker
    - **fabricant**: Fabricant (Teltonika, Queclink, etc.)
    - **numero_serie**: Numéro de série
    - **numero_sim**: Numéro carte SIM
    - **operateur**: Opérateur mobile (MTN, Orange, Moov, etc.)
    - **firmware_version**: Version firmware
    - **date_activation**: Date activation
    - **date_expiration**: Date expiration abonnement
    - **statut**: actif, inactif, maintenance
    """
    logger.info(f"Création tracker GPS: {tracker_data.imei} par user {current_user.id}")
    
    # Vérifier IMEI unique
    existing = db.query(GPSTracker).filter(
        GPSTracker.imei == tracker_data.imei
    ).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Un tracker avec l'IMEI {tracker_data.imei} existe déjà"
        )
    
    # Créer tracker
    new_tracker = GPSTracker(
        user_id=current_user.id,
        **tracker_data.dict()
    )
    
    db.add(new_tracker)
    db.commit()
    db.refresh(new_tracker)
    
    logger.info(f"Tracker GPS créé: {new_tracker.id} - {new_tracker.imei}")
    
    return new_tracker


@router.get("/trackers", response_model=List[GPSTrackerResponse])
async def list_trackers(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    statut: Optional[str] = None,
    assigned: Optional[bool] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Lister mes trackers GPS
    
    Filtres:
    - **statut**: actif, inactif, maintenance
    - **assigned**: true (assignés à un véhicule), false (non assignés)
    """
    logger.info(f"Liste trackers GPS user {current_user.id}")
    
    query = db.query(GPSTracker).filter(GPSTracker.user_id == current_user.id)
    
    if statut:
        query = query.filter(GPSTracker.statut == statut)
    
    if assigned is not None:
        if assigned:
            # Trackers assignés
            query = query.join(Vehicule, Vehicule.gps_tracker_id == GPSTracker.id)
        else:
            # Trackers non assignés
            query = query.outerjoin(Vehicule, Vehicule.gps_tracker_id == GPSTracker.id).filter(Vehicule.id == None)
    
    query = query.order_by(GPSTracker.nom)
    
    trackers = query.offset(skip).limit(limit).all()
    
    logger.info(f"Trackers trouvés: {len(trackers)}")
    return trackers


@router.get("/trackers/{tracker_id}", response_model=GPSTrackerResponse)
async def get_tracker(
    tracker_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Récupérer un tracker GPS par ID
    """
    logger.info(f"Consultation tracker {tracker_id} par user {current_user.id}")
    
    tracker = db.query(GPSTracker).filter(
        GPSTracker.id == tracker_id,
        GPSTracker.user_id == current_user.id
    ).first()
    
    if not tracker:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Tracker {tracker_id} non trouvé"
        )
    
    return tracker


@router.put("/trackers/{tracker_id}", response_model=GPSTrackerResponse)
async def update_tracker(
    tracker_id: int,
    tracker_update: GPSTrackerUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Mettre à jour un tracker GPS
    """
    logger.info(f"Mise à jour tracker {tracker_id} par user {current_user.id}")
    
    tracker = db.query(GPSTracker).filter(
        GPSTracker.id == tracker_id,
        GPSTracker.user_id == current_user.id
    ).first()
    
    if not tracker:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Tracker {tracker_id} non trouvé"
        )
    
    # Vérifier IMEI unique si changement
    if tracker_update.imei and tracker_update.imei != tracker.imei:
        existing = db.query(GPSTracker).filter(
            GPSTracker.imei == tracker_update.imei
        ).first()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"IMEI {tracker_update.imei} déjà utilisé"
            )
    
    # Mettre à jour
    update_data = tracker_update.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(tracker, field, value)
    
    db.commit()
    db.refresh(tracker)
    
    logger.info(f"Tracker mis à jour: {tracker.id}")
    return tracker


@router.delete("/trackers/{tracker_id}")
async def delete_tracker(
    tracker_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Supprimer un tracker GPS
    
    ⚠️ Supprime aussi toutes les positions GPS historiques !
    """
    logger.warning(f"Suppression tracker {tracker_id} par user {current_user.id}")
    
    tracker = db.query(GPSTracker).filter(
        GPSTracker.id == tracker_id,
        GPSTracker.user_id == current_user.id
    ).first()
    
    if not tracker:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Tracker {tracker_id} non trouvé"
        )
    
    # Vérifier si assigné à un véhicule
    vehicule = db.query(Vehicule).filter(Vehicule.gps_tracker_id == tracker_id).first()
    if vehicule:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Tracker assigné au véhicule {vehicule.immatriculation}. Désassignez-le d'abord."
        )
    
    imei = tracker.imei
    
    db.delete(tracker)
    db.commit()
    
    logger.info(f"Tracker supprimé: {tracker_id} - {imei}")
    
    return {
        "message": "Tracker supprimé avec succès",
        "imei": imei
    }


# ============================================
# POSITIONS GPS
# ============================================

@router.post("/positions", response_model=GPSPositionResponse, status_code=status.HTTP_201_CREATED)
async def create_position(
    position_data: GPSPositionCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Enregistrer une nouvelle position GPS
    
    Utilisé par les trackers GPS ou applications mobiles pour envoyer position.
    
    - **tracker_id**: ID du tracker GPS
    - **latitude**: Latitude (-90 à 90)
    - **longitude**: Longitude (-180 à 180)
    - **altitude**: Altitude en mètres
    - **vitesse**: Vitesse en km/h
    - **direction**: Direction (0-360°)
    - **precision**: Précision en mètres
    - **satellites**: Nombre de satellites
    - **timestamp**: Date/heure de la position
    - **statut_moteur**: Moteur allumé (true/false)
    - **battery_level**: Niveau batterie (0-100%)
    - **signal_strength**: Force signal (0-100%)
    - **odometer**: Odomètre en km
    """
    logger.debug(f"Nouvelle position GPS tracker {position_data.tracker_id}")
    
    # Vérifier tracker existe et appartient à user
    tracker = db.query(GPSTracker).filter(
        GPSTracker.id == position_data.tracker_id,
        GPSTracker.user_id == current_user.id
    ).first()
    
    if not tracker:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Tracker {position_data.tracker_id} non trouvé"
        )
    
    # Créer position
    new_position = GPSPosition(
        **position_data.dict()
    )
    
    db.add(new_position)
    db.commit()
    db.refresh(new_position)
    
    # TODO: Broadcast via WebSocket aux clients connectés
    
    logger.debug(f"Position GPS enregistrée: {new_position.id}")
    
    return new_position


@router.get("/positions/current", response_model=List[Dict[str, Any]])
async def get_current_positions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Positions GPS actuelles de tous mes trackers
    
    Retourne la dernière position connue de chaque tracker actif.
    """
    logger.info(f"Positions actuelles user {current_user.id}")
    
    # Récupérer tous mes trackers actifs
    trackers = db.query(GPSTracker).filter(
        GPSTracker.user_id == current_user.id,
        GPSTracker.is_active == True
    ).all()
    
    result = []
    
    for tracker in trackers:
        # Dernière position
        last_position = db.query(GPSPosition).filter(
            GPSPosition.tracker_id == tracker.id
        ).order_by(GPSPosition.timestamp.desc()).first()
        
        if last_position:
            # Infos véhicule si assigné
            vehicule = db.query(Vehicule).filter(
                Vehicule.gps_tracker_id == tracker.id
            ).first()
            
            result.append({
                "tracker_id": tracker.id,
                "imei": tracker.imei,
                "nom": tracker.nom,
                "vehicule_id": vehicule.id if vehicule else None,
                "vehicule_immatriculation": vehicule.immatriculation if vehicule else None,
                "position": {
                    "latitude": last_position.latitude,
                    "longitude": last_position.longitude,
                    "altitude": last_position.altitude,
                    "vitesse": last_position.vitesse,
                    "direction": last_position.direction,
                    "timestamp": last_position.timestamp.isoformat(),
                    "statut_moteur": last_position.statut_moteur,
                    "battery_level": last_position.battery_level,
                }
            })
    
    logger.info(f"Positions actuelles: {len(result)}")
    return result


@router.get("/positions/history", response_model=GPSHistoryResponse)
async def get_positions_history(
    tracker_id: int,
    date_debut: datetime,
    date_fin: datetime,
    interval_minutes: int = Query(5, ge=1, le=60),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Historique des positions GPS d'un tracker
    
    - **tracker_id**: ID du tracker
    - **date_debut**: Date/heure début
    - **date_fin**: Date/heure fin
    - **interval_minutes**: Intervalle entre points (1-60 min)
    
    Retourne:
    - Liste positions
    - GeoJSON FeatureCollection
    - Statistiques (distance, vitesse max/moy, etc.)
    """
    logger.info(f"Historique GPS tracker {tracker_id} user {current_user.id}")
    
    # Vérifier tracker
    tracker = db.query(GPSTracker).filter(
        GPSTracker.id == tracker_id,
        GPSTracker.user_id == current_user.id
    ).first()
    
    if not tracker:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Tracker {tracker_id} non trouvé"
        )
    
    # Récupérer positions
    positions = db.query(GPSPosition).filter(
        GPSPosition.tracker_id == tracker_id,
        GPSPosition.timestamp >= date_debut,
        GPSPosition.timestamp <= date_fin
    ).order_by(GPSPosition.timestamp).all()
    
    if not positions:
        return GPSHistoryResponse(
            tracker_id=tracker_id,
            date_debut=date_debut,
            date_fin=date_fin,
            positions=[],
            geojson={
                "type": "FeatureCollection",
                "features": []
            },
            stats={
                "total_points": 0,
                "distance_km": 0,
                "vitesse_max": 0,
                "vitesse_moy": 0,
                "duree_minutes": 0
            }
        )
    
    # Sous-échantillonner selon interval
    sampled_positions = []
    last_time = None
    for pos in positions:
        if last_time is None or (pos.timestamp - last_time).total_seconds() >= interval_minutes * 60:
            sampled_positions.append(pos)
            last_time = pos.timestamp
    
    # Calculer statistiques
    vitesses = [p.vitesse for p in sampled_positions if p.vitesse is not None]
    vitesse_max = max(vitesses) if vitesses else 0
    vitesse_moy = sum(vitesses) / len(vitesses) if vitesses else 0
    
    # Calculer distance approximative (Haversine)
    def haversine(lat1, lon1, lat2, lon2):
        from math import radians, cos, sin, asin, sqrt
        R = 6371  # Rayon terre en km
        dlat = radians(lat2 - lat1)
        dlon = radians(lon2 - lon1)
        a = sin(dlat/2)**2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon/2)**2
        c = 2 * asin(sqrt(a))
        return R * c
    
    distance_km = 0
    for i in range(1, len(sampled_positions)):
        distance_km += haversine(
            sampled_positions[i-1].latitude,
            sampled_positions[i-1].longitude,
            sampled_positions[i].latitude,
            sampled_positions[i].longitude
        )
    
    duree = (sampled_positions[-1].timestamp - sampled_positions[0].timestamp).total_seconds() / 60
    
    # Construire GeoJSON
    features = []
    coordinates = []
    
    for pos in sampled_positions:
        coordinates.append([pos.longitude, pos.latitude, pos.altitude or 0])
        
        features.append({
            "type": "Feature",
            "geometry": {
                "type": "Point",
                "coordinates": [pos.longitude, pos.latitude, pos.altitude or 0]
            },
            "properties": {
                "timestamp": pos.timestamp.isoformat(),
                "vitesse": pos.vitesse,
                "direction": pos.direction,
                "statut_moteur": pos.statut_moteur,
                "battery_level": pos.battery_level
            }
        })
    
    # Ajouter LineString du trajet
    features.append({
        "type": "Feature",
        "geometry": {
            "type": "LineString",
            "coordinates": coordinates
        },
        "properties": {
            "name": f"Trajet {tracker.nom}",
            "distance_km": round(distance_km, 2)
        }
    })
    
    geojson = {
        "type": "FeatureCollection",
        "features": features
    }
    
    stats = {
        "total_points": len(sampled_positions),
        "distance_km": round(distance_km, 2),
        "vitesse_max": round(vitesse_max, 1),
        "vitesse_moy": round(vitesse_moy, 1),
        "duree_minutes": int(duree)
    }
    
    logger.info(f"Historique: {len(sampled_positions)} points, {distance_km:.2f} km")
    
    return GPSHistoryResponse(
        tracker_id=tracker_id,
        date_debut=date_debut,
        date_fin=date_fin,
        positions=[GPSPositionResponse(**p.__dict__) for p in sampled_positions],
        geojson=geojson,
        stats=stats
    )


# ============================================
# WEBSOCKET TEMPS RÉEL
# ============================================

class ConnectionManager:
    """Gestionnaire connexions WebSocket"""
    
    def __init__(self):
        self.active_connections: Dict[int, List[WebSocket]] = {}
    
    async def connect(self, websocket: WebSocket, user_id: int):
        await websocket.accept()
        if user_id not in self.active_connections:
            self.active_connections[user_id] = []
        self.active_connections[user_id].append(websocket)
        logger.info(f"WebSocket connecté: user {user_id}")
    
    def disconnect(self, websocket: WebSocket, user_id: int):
        if user_id in self.active_connections:
            self.active_connections[user_id].remove(websocket)
            if not self.active_connections[user_id]:
                del self.active_connections[user_id]
        logger.info(f"WebSocket déconnecté: user {user_id}")
    
    async def broadcast_to_user(self, user_id: int, message: dict):
        """Envoyer message à toutes les connexions d'un user"""
        if user_id in self.active_connections:
            for connection in self.active_connections[user_id]:
                try:
                    await connection.send_json(message)
                except:
                    pass

manager = ConnectionManager()


@router.websocket("/ws/tracking")
async def websocket_tracking(
    websocket: WebSocket,
    token: str = Query(...),
    db: Session = Depends(get_db)
):
    """
    WebSocket pour tracking GPS temps réel
    
    Connexion:
    ```
    ws://api.kimosiris.com/api/v1/gps/ws/tracking?token=YOUR_JWT_TOKEN
    ```
    
    Messages reçus (format JSON):
    - Type "subscribe": S'abonner aux mises à jour
    - Type "unsubscribe": Se désabonner
    - Type "ping": Keepalive
    
    Messages envoyés (format JSON):
    - Type "position": Nouvelle position GPS
    - Type "alert": Alerte (survitesse, géofencing, etc.)
    - Type "status": Changement statut tracker
    """
    
    # TODO: Valider token JWT et extraire user_id
    # Pour l'instant, mock user_id
    user_id = 1  # À remplacer par validation JWT réelle
    
    await manager.connect(websocket, user_id)
    
    try:
        while True:
            # Attendre message client
            data = await websocket.receive_json()
            
            msg_type = data.get("type")
            
            if msg_type == "ping":
                await websocket.send_json({"type": "pong", "timestamp": datetime.now().isoformat()})
            
            elif msg_type == "subscribe":
                tracker_ids = data.get("tracker_ids", [])
                logger.info(f"User {user_id} subscribed to trackers: {tracker_ids}")
                await websocket.send_json({
                    "type": "subscribed",
                    "tracker_ids": tracker_ids,
                    "message": f"Abonné à {len(tracker_ids)} trackers"
                })
            
            elif msg_type == "unsubscribe":
                logger.info(f"User {user_id} unsubscribed")
                await websocket.send_json({"type": "unsubscribed"})
            
            else:
                await websocket.send_json({
                    "type": "error",
                    "message": f"Type de message inconnu: {msg_type}"
                })
    
    except WebSocketDisconnect:
        manager.disconnect(websocket, user_id)
        logger.info(f"WebSocket fermé: user {user_id}")
    
    except Exception as e:
        logger.error(f"Erreur WebSocket: {e}")
        manager.disconnect(websocket, user_id)
