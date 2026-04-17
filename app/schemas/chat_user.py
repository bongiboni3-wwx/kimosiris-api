"""
User Chat Schemas - Messaging
"""

from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime


class MessageCreate(BaseModel):
    conversation_id: int
    contenu: str = Field(..., min_length=1)
    type_message: str = "text"
    reponse_a_message_id: Optional[int] = None


class MessageResponse(BaseModel):
    id: int
    conversation_id: int
    sender_id: int
    type_message: str
    contenu: Optional[str] = None
    fichier_url: Optional[str] = None
    lu: bool
    delivre: bool
    created_at: datetime
    
    class Config:
        from_attributes = True


class ConversationCreate(BaseModel):
    type_conversation: str = Field("direct", pattern="^(direct|group)$")
    nom_groupe: Optional[str] = None
    participant_ids: List[int] = []


class ConversationResponse(BaseModel):
    id: int
    type_conversation: str
    nom_groupe: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class ConversationWithMessages(ConversationResponse):
    messages: List[MessageResponse] = []
    
    class Config:
        from_attributes = True


class ParticipantAdd(BaseModel):
    user_id: int
    role: str = "member"


class OnlineUserResponse(BaseModel):
    user_id: int
    username: str
    is_online: bool
    last_seen: Optional[datetime] = None
