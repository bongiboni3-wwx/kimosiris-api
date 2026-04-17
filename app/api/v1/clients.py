"""
Clients API Routes - CRM complet
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, and_, or_
from typing import List, Optional
from datetime import datetime, timedelta

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.models.client import Tiers, TiersContact, TiersAdresse
from app.schemas.client import (
    ClientCreate,
    ClientUpdate,
    ClientResponse,
    ClientWithDetails,
    ClientStats,
    ClientStatement,
    TiersContactCreate,
    TiersContactUpdate,
    TiersContactResponse,
    TiersAdresseCreate,
    TiersAdresseUpdate,
    TiersAdresseResponse,
)
from app.core.logging import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/clients", tags=["Clients"])


@router.post("/", response_model=ClientResponse, status_code=status.HTTP_201_CREATED)
async def create_client(
    client_data: ClientCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Créer nouveau client"""
    logger.info(f"Création client: {client_data.code} par user {current_user.id}")
    
    existing = db.query(Tiers).filter(
        Tiers.code == client_data.code,
        Tiers.user_id == current_user.id,
        Tiers.type_tiers == "client"
    ).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Client {client_data.code} existe déjà"
        )
    
    if client_data.email:
        existing_email = db.query(Tiers).filter(
            Tiers.email == client_data.email,
            Tiers.user_id == current_user.id
        ).first()
        if existing_email:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Email {client_data.email} déjà utilisé"
            )
    
    new_client = Tiers(
        user_id=current_user.id,
        type_tiers="client",
        **client_data.dict(exclude={"type_tiers"})
    )
    
    db.add(new_client)
    db.commit()
    db.refresh(new_client)
    
    logger.info(f"Client créé: {new_client.id} - {new_client.code}")
    return new_client


@router.get("/", response_model=List[ClientResponse])
async def list_clients(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    search: Optional[str] = None,
    ville: Optional[str] = None,
    categorie: Optional[str] = None,
    ca_min: Optional[float] = None,
    actifs_uniquement: bool = True,
    tri: str = Query("raison_sociale", regex="^(raison_sociale|code|total_ca|solde_compte)$"),
    ordre: str = Query("asc", regex="^(asc|desc)$"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Lister clients avec filtres avancés"""
    logger.info(f"Liste clients user {current_user.id}")
    
    query = db.query(Tiers).filter(
        Tiers.user_id == current_user.id,
        Tiers.type_tiers == "client"
    )
    
    if actifs_uniquement:
        query = query.filter(Tiers.tiers_actif == True, Tiers.bloque == False)
    
    if search:
        pattern = f"%{search}%"
        query = query.filter(
            or_(
                Tiers.code.ilike(pattern),
                Tiers.raison_sociale.ilike(pattern),
                Tiers.telephone.ilike(pattern),
                Tiers.email.ilike(pattern)
            )
        )
    
    if ville:
        query = query.filter(Tiers.ville.ilike(f"%{ville}%"))
    
    if categorie:
        query = query.filter(Tiers.categorie == categorie)
    
    if ca_min:
        query = query.filter(Tiers.total_ca >= ca_min)
    
    tri_column = getattr(Tiers, tri)
    query = query.order_by(tri_column.desc() if ordre == "desc" else tri_column.asc())
    
    clients = query.offset(skip).limit(limit).all()
    
    logger.info(f"Clients: {len(clients)}")
    return clients


@router.get("/{client_id}", response_model=ClientWithDetails)
async def get_client(
    client_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Client avec détails complets"""
    logger.info(f"Client {client_id} user {current_user.id}")
    
    client = db.query(Tiers).filter(
        Tiers.id == client_id,
        Tiers.user_id == current_user.id,
        Tiers.type_tiers == "client"
    ).first()
    
    if not client:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Client non trouvé")
    
    return client


@router.put("/{client_id}", response_model=ClientResponse)
async def update_client(
    client_id: int,
    client_update: ClientUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Mettre à jour client"""
    client = db.query(Tiers).filter(
        Tiers.id == client_id,
        Tiers.user_id == current_user.id,
        Tiers.type_tiers == "client"
    ).first()
    
    if not client:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Client non trouvé")
    
    if client_update.code and client_update.code != client.code:
        existing = db.query(Tiers).filter(
            Tiers.code == client_update.code,
            Tiers.user_id == current_user.id,
            Tiers.type_tiers == "client"
        ).first()
        if existing:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Code déjà utilisé")
    
    update_data = client_update.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(client, field, value)
    
    db.commit()
    db.refresh(client)
    
    return client


@router.delete("/{client_id}")
async def delete_client(
    client_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Supprimer client"""
    client = db.query(Tiers).filter(
        Tiers.id == client_id,
        Tiers.user_id == current_user.id,
        Tiers.type_tiers == "client"
    ).first()
    
    if not client:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Client non trouvé")
    
    code = client.code
    db.delete(client)
    db.commit()
    
    return {"message": "Client supprimé", "code": code}


@router.get("/{client_id}/stats", response_model=ClientStats)
async def get_client_stats(
    client_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Statistiques client détaillées"""
    client = db.query(Tiers).filter(
        Tiers.id == client_id,
        Tiers.user_id == current_user.id,
        Tiers.type_tiers == "client"
    ).first()
    
    if not client:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Client non trouvé")
    
    taux_utilisation = (client.encours_actuel / client.encours_autorise * 100) if client.encours_autorise > 0 else 0
    
    return ClientStats(
        client_id=client.id,
        code=client.code,
        raison_sociale=client.raison_sociale,
        total_ca=client.total_ca,
        ca_mois=0.0,
        ca_annee=client.total_ca,
        nb_factures=client.nb_documents_total,
        nb_devis=0,
        nb_commandes=0,
        solde_compte=client.solde_compte,
        encours_actuel=client.encours_actuel,
        encours_autorise=client.encours_autorise,
        taux_utilisation_encours=taux_utilisation,
        retard_moyen_paiement_jours=0.0,
        delai_moyen_paiement_jours=float(client.delai_paiement_jours),
        taux_transformation_devis=0.0,
        panier_moyen=0.0,
        derniere_commande=client.date_derniere_vente,
        dernier_paiement=None
    )


@router.get("/{client_id}/contacts", response_model=List[TiersContactResponse])
async def get_client_contacts(
    client_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Contacts d'un client"""
    client = db.query(Tiers).filter(
        Tiers.id == client_id,
        Tiers.user_id == current_user.id,
        Tiers.type_tiers == "client"
    ).first()
    
    if not client:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Client non trouvé")
    
    contacts = db.query(TiersContact).filter(
        TiersContact.tiers_id == client_id,
        TiersContact.actif == True
    ).all()
    
    for contact in contacts:
        contact.nom_complet = contact.nom_complet
    
    return contacts


@router.post("/{client_id}/contacts", response_model=TiersContactResponse, status_code=status.HTTP_201_CREATED)
async def create_client_contact(
    client_id: int,
    contact_data: TiersContactCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Créer contact client"""
    client = db.query(Tiers).filter(
        Tiers.id == client_id,
        Tiers.user_id == current_user.id,
        Tiers.type_tiers == "client"
    ).first()
    
    if not client:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Client non trouvé")
    
    if contact_data.contact_principal:
        db.query(TiersContact).filter(
            TiersContact.tiers_id == client_id,
            TiersContact.contact_principal == True
        ).update({"contact_principal": False})
    
    new_contact = TiersContact(
        tiers_id=client_id,
        **contact_data.dict(exclude={"tiers_id"})
    )
    
    db.add(new_contact)
    db.commit()
    db.refresh(new_contact)
    
    new_contact.nom_complet = new_contact.nom_complet
    return new_contact


@router.put("/{client_id}/contacts/{contact_id}", response_model=TiersContactResponse)
async def update_client_contact(
    client_id: int,
    contact_id: int,
    contact_update: TiersContactUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Mettre à jour contact"""
    contact = db.query(TiersContact).join(Tiers).filter(
        TiersContact.id == contact_id,
        TiersContact.tiers_id == client_id,
        Tiers.user_id == current_user.id
    ).first()
    
    if not contact:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Contact non trouvé")
    
    if contact_update.contact_principal and not contact.contact_principal:
        db.query(TiersContact).filter(
            TiersContact.tiers_id == client_id,
            TiersContact.contact_principal == True
        ).update({"contact_principal": False})
    
    update_data = contact_update.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(contact, field, value)
    
    db.commit()
    db.refresh(contact)
    
    contact.nom_complet = contact.nom_complet
    return contact


@router.delete("/{client_id}/contacts/{contact_id}")
async def delete_client_contact(
    client_id: int,
    contact_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Supprimer contact"""
    contact = db.query(TiersContact).join(Tiers).filter(
        TiersContact.id == contact_id,
        TiersContact.tiers_id == client_id,
        Tiers.user_id == current_user.id
    ).first()
    
    if not contact:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Contact non trouvé")
    
    db.delete(contact)
    db.commit()
    
    return {"message": "Contact supprimé"}


@router.get("/{client_id}/adresses", response_model=List[TiersAdresseResponse])
async def get_client_adresses(
    client_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Adresses livraison client"""
    client = db.query(Tiers).filter(
        Tiers.id == client_id,
        Tiers.user_id == current_user.id,
        Tiers.type_tiers == "client"
    ).first()
    
    if not client:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Client non trouvé")
    
    return db.query(TiersAdresse).filter(
        TiersAdresse.tiers_id == client_id,
        TiersAdresse.actif == True
    ).all()


@router.post("/{client_id}/adresses", response_model=TiersAdresseResponse, status_code=status.HTTP_201_CREATED)
async def create_client_adresse(
    client_id: int,
    adresse_data: TiersAdresseCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Créer adresse livraison"""
    client = db.query(Tiers).filter(
        Tiers.id == client_id,
        Tiers.user_id == current_user.id,
        Tiers.type_tiers == "client"
    ).first()
    
    if not client:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Client non trouvé")
    
    if adresse_data.adresse_principale:
        db.query(TiersAdresse).filter(
            TiersAdresse.tiers_id == client_id,
            TiersAdresse.adresse_principale == True
        ).update({"adresse_principale": False})
    
    new_adresse = TiersAdresse(
        tiers_id=client_id,
        **adresse_data.dict(exclude={"tiers_id"})
    )
    
    db.add(new_adresse)
    db.commit()
    db.refresh(new_adresse)
    
    return new_adresse
