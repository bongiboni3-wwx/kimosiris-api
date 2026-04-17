"""
AI Chat Schemas - Assistant IA
"""

from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime


class ChatMessageCreate(BaseModel):
    content: str = Field(..., min_length=1)
    session_token: Optional[str] = None


class ChatMessageResponse(BaseModel):
    id: int
    role: str
    content: str
    sql_generated: Optional[str] = None
    sql_validated: bool
    sql_result: Optional[Dict[str, Any]] = None
    tokens_used: int
    created_at: datetime
    
    class Config:
        from_attributes = True


class ChatSessionResponse(BaseModel):
    id: int
    session_token: str
    titre: str
    nb_messages: int
    created_at: datetime
    expires_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class ChatSessionWithMessages(ChatSessionResponse):
    messages: List[ChatMessageResponse] = []
    
    class Config:
        from_attributes = True


class SQLGenerationRequest(BaseModel):
    query: str = Field(..., min_length=1)
    context: Optional[Dict[str, Any]] = None
    validate: bool = True


class SQLGenerationResponse(BaseModel):
    sql: str
    validated: bool
    tables_used: List[str]
    explanation: str
    warnings: List[str] = []


class ReportGenerationRequest(BaseModel):
    template_id: Optional[int] = None
    query: str = Field(..., min_length=1)
    format: str = Field("pdf", pattern="^(pdf|excel|csv)$")
    parametres: Optional[Dict[str, Any]] = None


class ReportTemplateCreate(BaseModel):
    nom: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    categorie: Optional[str] = None
    sql_template: str = Field(..., min_length=1)
    parametres: Optional[Dict[str, Any]] = None
    format_export: str = "pdf"
    is_public: bool = False


class ReportTemplateResponse(BaseModel):
    id: int
    nom: str
    description: Optional[str] = None
    categorie: Optional[str] = None
    nb_utilisations: int
    created_at: datetime
    
    class Config:
        from_attributes = True


class AIQueryResponse(BaseModel):
    id: int
    query_text: str
    query_type: str
    sql_generated: Optional[str] = None
    sql_status: str
    result_rows: int
    execution_time_ms: Optional[int] = None
    model_used: Optional[str] = None
    created_at: datetime
    
    class Config:
        from_attributes = True


class SchemaTableResponse(BaseModel):
    table_name: str
    columns: List[Dict[str, str]]
    primary_key: Optional[str] = None
    description: Optional[str] = None
