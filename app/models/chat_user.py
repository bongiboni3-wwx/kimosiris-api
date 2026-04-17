"""
User Chat Models - Messaging entre utilisateurs
"""

from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, ForeignKey, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from datetime import datetime

from app.core.database import Base


class Conversation(Base):
    """Conversation entre utilisateurs"""
    __tablename__ = "conversations"
    
    id = Column(Integer, primary_key=True, index=True)
    
    type_conversation = Column(String(20), default="direct")  # direct, group
    
    nom_groupe = Column(String(255))  # Pour groupes uniquement
    
    created_by_id = Column(Integer, ForeignKey("mobile_users.id", ondelete="CASCADE"))
    
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    
    created_by = relationship("User", foreign_keys=[created_by_id])
    participants = relationship("ConversationParticipant", back_populates="conversation", cascade="all, delete-orphan")
    messages = relationship("UserMessage", back_populates="conversation", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<Conversation {self.id} - {self.type_conversation}>"


class ConversationParticipant(Base):
    """Participant conversation"""
    __tablename__ = "conversation_participants"
    
    id = Column(Integer, primary_key=True, index=True)
    conversation_id = Column(Integer, ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("mobile_users.id", ondelete="CASCADE"), nullable=False, index=True)
    
    role = Column(String(20), default="member")  # admin, member
    
    dernier_lu_message_id = Column(Integer, ForeignKey("user_messages.id", ondelete="SET NULL"))
    
    notifications_actives = Column(Boolean, default=True)
    
    date_ajout = Column(DateTime, server_default=func.now())
    
    conversation = relationship("Conversation", back_populates="participants")
    user = relationship("User")
    dernier_lu = relationship("UserMessage", foreign_keys=[dernier_lu_message_id])
    
    def __repr__(self):
        return f"<Participant User {self.user_id} - Conv {self.conversation_id}>"


class UserMessage(Base):
    """Message utilisateur"""
    __tablename__ = "user_messages"
    
    id = Column(Integer, primary_key=True, index=True)
    conversation_id = Column(Integer, ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False, index=True)
    sender_id = Column(Integer, ForeignKey("mobile_users.id", ondelete="CASCADE"), nullable=False, index=True)
    
    type_message = Column(String(20), default="text")  # text, file, audio, image
    
    contenu = Column(Text)
    
    fichier_url = Column(String(500))
    fichier_nom = Column(String(255))
    fichier_taille = Column(Integer)
    
    reponse_a_message_id = Column(Integer, ForeignKey("user_messages.id", ondelete="SET NULL"))
    
    metadata_info = Column(JSON)
    
    lu = Column(Boolean, default=False)
    delivre = Column(Boolean, default=False)
    
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    
    conversation = relationship("Conversation", back_populates="messages")
    sender = relationship("User", foreign_keys=[sender_id])
    reponse_a = relationship("UserMessage", remote_side=[id], foreign_keys=[reponse_a_message_id])
    
    def __repr__(self):
        return f"<UserMessage {self.id} - {self.type_message}>"


class MessageFile(Base):
    """Fichier attaché message"""
    __tablename__ = "message_files"
    
    id = Column(Integer, primary_key=True, index=True)
    message_id = Column(Integer, ForeignKey("user_messages.id", ondelete="CASCADE"), nullable=False, index=True)
    
    nom_fichier = Column(String(255), nullable=False)
    chemin_fichier = Column(String(500), nullable=False)
    taille_octets = Column(Integer)
    type_mime = Column(String(100))
    
    uploaded_at = Column(DateTime, server_default=func.now())
    
    message = relationship("UserMessage")
    
    def __repr__(self):
        return f"<MessageFile {self.nom_fichier}>"


# Ajouter relations User
from app.models.user import User
User.conversations_created = relationship("Conversation", foreign_keys=[Conversation.created_by_id], back_populates="created_by")
User.conversation_participations = relationship("ConversationParticipant", back_populates="user")
User.messages_sent = relationship("UserMessage", foreign_keys=[UserMessage.sender_id], back_populates="sender")
