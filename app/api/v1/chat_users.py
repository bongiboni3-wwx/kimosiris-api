"""
User Chat API Routes - Messaging entre utilisateurs
"""

from fastapi import APIRouter, Depends, HTTPException, status, WebSocket, WebSocketDisconnect, UploadFile, File
from sqlalchemy.orm import Session
from typing import List, Dict
from datetime import datetime

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.models.chat_user import Conversation, ConversationParticipant, UserMessage
from app.schemas.chat_user import *
from app.core.logging import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/chat-users", tags=["Chat Utilisateurs"])

# WebSocket connections manager
class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[int, WebSocket] = {}
    
    async def connect(self, user_id: int, websocket: WebSocket):
        await websocket.accept()
        self.active_connections[user_id] = websocket
        logger.info(f"User {user_id} connected to chat WebSocket")
    
    def disconnect(self, user_id: int):
        if user_id in self.active_connections:
            del self.active_connections[user_id]
            logger.info(f"User {user_id} disconnected from chat")
    
    async def send_personal_message(self, message: dict, user_id: int):
        if user_id in self.active_connections:
            websocket = self.active_connections[user_id]
            await websocket.send_json(message)
    
    async def broadcast(self, message: dict):
        for websocket in self.active_connections.values():
            await websocket.send_json(message)

manager = ConnectionManager()


@router.websocket("/ws/{user_id}")
async def websocket_endpoint(websocket: WebSocket, user_id: int):
    """WebSocket pour chat temps réel"""
    await manager.connect(user_id, websocket)
    try:
        while True:
            data = await websocket.receive_json()
            
            # Traiter message
            if data.get("type") == "message":
                # Broadcaster aux participants conversation
                conversation_id = data.get("conversation_id")
                message_content = data.get("content")
                
                # TODO: Sauvegarder en DB et envoyer aux participants
                await manager.broadcast({
                    "type": "new_message",
                    "conversation_id": conversation_id,
                    "sender_id": user_id,
                    "content": message_content,
                    "timestamp": datetime.now().isoformat()
                })
    
    except WebSocketDisconnect:
        manager.disconnect(user_id)


@router.post("/conversations", response_model=ConversationResponse)
async def create_conversation(
    conv_data: ConversationCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Créer conversation"""
    new_conv = Conversation(
        type_conversation=conv_data.type_conversation,
        nom_groupe=conv_data.nom_groupe,
        created_by_id=current_user.id
    )
    
    db.add(new_conv)
    db.flush()
    
    # Ajouter créateur comme participant
    participant = ConversationParticipant(
        conversation_id=new_conv.id,
        user_id=current_user.id,
        role="admin"
    )
    db.add(participant)
    
    # Ajouter autres participants
    for user_id in conv_data.participant_ids:
        if user_id != current_user.id:
            participant = ConversationParticipant(
                conversation_id=new_conv.id,
                user_id=user_id,
                role="member"
            )
            db.add(participant)
    
    db.commit()
    db.refresh(new_conv)
    
    return new_conv


@router.get("/conversations", response_model=List[ConversationResponse])
async def list_conversations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Liste conversations utilisateur"""
    participations = db.query(ConversationParticipant).filter(
        ConversationParticipant.user_id == current_user.id
    ).all()
    
    conversations = [p.conversation for p in participations]
    
    return conversations


@router.get("/conversations/{conversation_id}", response_model=ConversationWithMessages)
async def get_conversation(
    conversation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Détails conversation avec messages"""
    # Vérifier participation
    participation = db.query(ConversationParticipant).filter(
        ConversationParticipant.conversation_id == conversation_id,
        ConversationParticipant.user_id == current_user.id
    ).first()
    
    if not participation:
        raise HTTPException(status_code=403, detail="Accès refusé")
    
    conversation = db.query(Conversation).filter(
        Conversation.id == conversation_id
    ).first()
    
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation non trouvée")
    
    return conversation


@router.post("/messages", response_model=MessageResponse)
async def send_message(
    message_data: MessageCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Envoyer message"""
    # Vérifier participation
    participation = db.query(ConversationParticipant).filter(
        ConversationParticipant.conversation_id == message_data.conversation_id,
        ConversationParticipant.user_id == current_user.id
    ).first()
    
    if not participation:
        raise HTTPException(status_code=403, detail="Accès refusé")
    
    new_message = UserMessage(
        conversation_id=message_data.conversation_id,
        sender_id=current_user.id,
        type_message=message_data.type_message,
        contenu=message_data.contenu,
        reponse_a_message_id=message_data.reponse_a_message_id,
        delivre=True
    )
    
    db.add(new_message)
    
    # Mettre à jour conversation
    conversation = db.query(Conversation).filter(
        Conversation.id == message_data.conversation_id
    ).first()
    if conversation:
        conversation.updated_at = datetime.now()
    
    db.commit()
    db.refresh(new_message)
    
    # Notifier via WebSocket
    participants = db.query(ConversationParticipant).filter(
        ConversationParticipant.conversation_id == message_data.conversation_id,
        ConversationParticipant.user_id != current_user.id
    ).all()
    
    for p in participants:
        await manager.send_personal_message({
            "type": "new_message",
            "message": {
                "id": new_message.id,
                "conversation_id": new_message.conversation_id,
                "sender_id": new_message.sender_id,
                "contenu": new_message.contenu,
                "created_at": new_message.created_at.isoformat()
            }
        }, p.user_id)
    
    return new_message


@router.put("/messages/{message_id}/read")
async def mark_message_read(
    message_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Marquer message comme lu"""
    message = db.query(UserMessage).filter(
        UserMessage.id == message_id
    ).first()
    
    if not message:
        raise HTTPException(status_code=404, detail="Message non trouvé")
    
    # Vérifier participation
    participation = db.query(ConversationParticipant).filter(
        ConversationParticipant.conversation_id == message.conversation_id,
        ConversationParticipant.user_id == current_user.id
    ).first()
    
    if not participation:
        raise HTTPException(status_code=403, detail="Accès refusé")
    
    message.lu = True
    participation.dernier_lu_message_id = message_id
    
    db.commit()
    
    return {"message": "Message marqué comme lu"}


@router.post("/conversations/{conversation_id}/participants", response_model=ConversationResponse)
async def add_participant(
    conversation_id: int,
    participant_data: ParticipantAdd,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Ajouter participant à conversation"""
    # Vérifier si admin
    participation = db.query(ConversationParticipant).filter(
        ConversationParticipant.conversation_id == conversation_id,
        ConversationParticipant.user_id == current_user.id,
        ConversationParticipant.role == "admin"
    ).first()
    
    if not participation:
        raise HTTPException(status_code=403, detail="Seuls les admins peuvent ajouter des participants")
    
    # Vérifier si déjà participant
    existing = db.query(ConversationParticipant).filter(
        ConversationParticipant.conversation_id == conversation_id,
        ConversationParticipant.user_id == participant_data.user_id
    ).first()
    
    if existing:
        raise HTTPException(status_code=400, detail="Utilisateur déjà participant")
    
    new_participant = ConversationParticipant(
        conversation_id=conversation_id,
        user_id=participant_data.user_id,
        role=participant_data.role
    )
    
    db.add(new_participant)
    db.commit()
    
    conversation = db.query(Conversation).filter(Conversation.id == conversation_id).first()
    return conversation


@router.get("/online-users", response_model=List[OnlineUserResponse])
async def get_online_users(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Liste utilisateurs en ligne"""
    online_ids = list(manager.active_connections.keys())
    
    users = db.query(User).filter(User.id.in_(online_ids)).all()
    
    return [
        OnlineUserResponse(
            user_id=u.id,
            username=u.username,
            is_online=True,
            last_seen=datetime.now()
        )
        for u in users
    ]


@router.post("/upload")
async def upload_file(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user)
):
    """Upload fichier pour message"""
    # TODO: Sauvegarder fichier sur serveur/S3
    
    return {
        "filename": file.filename,
        "url": f"/files/{file.filename}",
        "size": file.size
    }
