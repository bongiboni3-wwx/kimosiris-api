"""
AI Chat API Routes - Assistant IA Sage
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List, Optional
from datetime import datetime, timedelta
import uuid
import time

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.models.ai_chat import ChatSession, ChatMessage, AIQuery, ReportTemplate
from app.schemas.ai_chat import *
from app.core.logging import get_logger
from app.services.ai_service import get_ai_service, AIProvider

logger = get_logger(__name__)
router = APIRouter(prefix="/ai", tags=["AI Assistant"])

# Service IA global
ai_service = get_ai_service()


@router.post("/chat", response_model=ChatMessageResponse)
async def chat_with_ai(
    message_data: ChatMessageCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Envoyer message à l'assistant IA"""
    
    # Récupérer ou créer session
    if message_data.session_token:
        session = db.query(ChatSession).filter(
            ChatSession.session_token == message_data.session_token,
            ChatSession.user_id == current_user.id
        ).first()
        
        if not session or session.expires_at < datetime.now():
            raise HTTPException(status_code=404, detail="Session expirée")
    else:
        session = ChatSession(
            user_id=current_user.id,
            session_token=str(uuid.uuid4()),
            expires_at=datetime.now() + timedelta(hours=2)
        )
        db.add(session)
        db.flush()
    
    # Message utilisateur
    user_message = ChatMessage(
        session_id=session.id,
        role="user",
        content=message_data.content
    )
    db.add(user_message)
    
    # Préparer historique conversation
    messages = []
    if session.contexte:
        messages = session.contexte.get("messages", [])
    
    messages.append({
        "role": "user",
        "content": message_data.content
    })
    
    # Appel IA réel (DeepSeek par défaut)
    try:
        ai_response = await ai_service.chat_completion(
            messages=messages,
            provider=AIProvider.DEEPSEEK,
            temperature=0.7,
            max_tokens=2048
        )
        
        ai_response_content = ai_response["content"]
        tokens_used = ai_response["tokens"]["total"]
        
        # Détection SQL
        sql_generated = None
        if any(kw in message_data.content.lower() for kw in ['sql', 'rapport', 'liste', 'combien', 'total', 'ca', 'ventes']):
            # Extraire SQL si présent
            if "```sql" in ai_response_content:
                import re
                sql_match = re.search(r'```sql\n(.*?)\n```', ai_response_content, re.DOTALL)
                if sql_match:
                    sql_generated = sql_match.group(1).strip()
    
    except Exception as e:
        logger.error(f"Erreur IA: {e}")
        ai_response_content = f"Désolé, une erreur s'est produite: {str(e)}"
        tokens_used = 0
        sql_generated = None
    
    # Sauvegarder contexte
    messages.append({
        "role": "assistant",
        "content": ai_response_content
    })
    session.contexte = {"messages": messages[-10:]}  # Garder 10 derniers messages
    
    # Message IA
    ai_message = ChatMessage(
        session_id=session.id,
        role="assistant",
        content=ai_response_content,
        sql_generated=sql_generated,
        sql_validated=False,
        tokens_used=tokens_used
    )
    db.add(ai_message)
    
    session.nb_messages += 2
    session.updated_at = datetime.now()
    
    db.commit()
    db.refresh(ai_message)
    
    return ai_message


@router.get("/chat/history", response_model=List[ChatSessionResponse])
async def get_chat_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Historique conversations"""
    return db.query(ChatSession).filter(
        ChatSession.user_id == current_user.id,
        ChatSession.statut == "active"
    ).order_by(ChatSession.updated_at.desc()).limit(50).all()


@router.get("/chat/session/{session_token}", response_model=ChatSessionWithMessages)
async def get_chat_session(
    session_token: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Détails session avec messages"""
    session = db.query(ChatSession).filter(
        ChatSession.session_token == session_token,
        ChatSession.user_id == current_user.id
    ).first()
    
    if not session:
        raise HTTPException(status_code=404, detail="Session non trouvée")
    
    return session


@router.delete("/chat/session/{session_token}")
async def delete_chat_session(
    session_token: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Supprimer session"""
    session = db.query(ChatSession).filter(
        ChatSession.session_token == session_token,
        ChatSession.user_id == current_user.id
    ).first()
    
    if not session:
        raise HTTPException(status_code=404, detail="Session non trouvée")
    
    db.delete(session)
    db.commit()
    
    return {"message": "Session supprimée"}


@router.post("/chat/clear-history")
async def clear_chat_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Effacer tout l'historique"""
    nb_deleted = db.query(ChatSession).filter(
        ChatSession.user_id == current_user.id
    ).delete()
    
    db.commit()
    
    return {"message": f"{nb_deleted} sessions supprimées"}


@router.post("/generate-sql", response_model=SQLGenerationResponse)
async def generate_sql(
    request: SQLGenerationRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Générer SQL depuis question naturelle"""
    
    start_time = time.time()
    
    # Schéma simplifié Sage 100
    schema = {
        "tables": [
            {"name": "documents", "columns": ["id", "numero_piece", "type_document", "date_document", "tiers_id", "total_ht", "total_ttc"]},
            {"name": "tiers", "columns": ["id", "code", "raison_sociale", "type_tiers"]},
            {"name": "articles", "columns": ["id", "reference", "libelle", "prix_vente_ht", "stock_actuel"]},
            {"name": "stock", "columns": ["id", "article_id", "depot_id", "quantite_stock", "quantite_disponible"]}
        ]
    }
    
    try:
        # Appel IA réel pour génération SQL
        result = await ai_service.generate_sql(
            query=request.query,
            schema=schema,
            provider=AIProvider.DEEPSEEK
        )
        
        sql_generated = result["sql"]
        explanation = result.get("explanation", "SQL généré")
        tables_used = result.get("tables_used", [])
        validated = True
        warnings = []
        
        # Validation optionnelle
        if request.validate:
            validation = await ai_service.validate_sql(sql_generated)
            validated = validation.get("valid", True)
            warnings = validation.get("errors", [])
        
        # Enregistrer requête
        query_record = AIQuery(
            user_id=current_user.id,
            query_text=request.query,
            query_type="sql_generation",
            sql_generated=sql_generated,
            sql_status="success" if validated else "error",
            execution_time_ms=int((time.time() - start_time) * 1000),
            model_used=result.get("provider", "deepseek"),
            tokens_used=result.get("tokens_used", 0)
        )
        db.add(query_record)
        db.commit()
        
        return SQLGenerationResponse(
            sql=sql_generated.strip(),
            validated=validated,
            tables_used=tables_used,
            explanation=explanation,
            warnings=warnings
        )
    
    except Exception as e:
        logger.error(f"Erreur génération SQL: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/execute-sql")
async def execute_sql(
    request: SQLGenerationRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Exécuter SQL généré"""
    
    # TODO: Validation et exécution sécurisée
    # Pour l'instant, simulation
    
    return {
        "success": True,
        "rows": 10,
        "data": [
            {"id": 1, "nom": "Exemple 1"},
            {"id": 2, "nom": "Exemple 2"}
        ],
        "execution_time_ms": 45
    }


@router.get("/report-templates", response_model=List[ReportTemplateResponse])
async def list_report_templates(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Liste templates rapports"""
    return db.query(ReportTemplate).filter(
        (ReportTemplate.user_id == current_user.id) |
        (ReportTemplate.is_public == True)
    ).order_by(ReportTemplate.nb_utilisations.desc()).all()


@router.post("/report-templates", response_model=ReportTemplateResponse)
async def create_report_template(
    template_data: ReportTemplateCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Créer template rapport"""
    new_template = ReportTemplate(
        user_id=current_user.id,
        **template_data.dict()
    )
    
    db.add(new_template)
    db.commit()
    db.refresh(new_template)
    
    return new_template


@router.get("/queries/history", response_model=List[AIQueryResponse])
async def get_query_history(
    limit: int = 50,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Historique requêtes IA"""
    return db.query(AIQuery).filter(
        AIQuery.user_id == current_user.id
    ).order_by(AIQuery.created_at.desc()).limit(limit).all()


@router.get("/schema/tables", response_model=List[SchemaTableResponse])
async def get_schema_tables(
    search: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Liste tables schéma Sage"""
    
    # Tables principales Sage 100
    tables = [
        {
            "table_name": "documents",
            "columns": [
                {"name": "id", "type": "INTEGER"},
                {"name": "numero_piece", "type": "VARCHAR"},
                {"name": "date_document", "type": "DATE"},
                {"name": "total_ttc", "type": "FLOAT"}
            ],
            "primary_key": "id",
            "description": "Documents commerciaux (devis, factures, etc.)"
        },
        {
            "table_name": "tiers",
            "columns": [
                {"name": "id", "type": "INTEGER"},
                {"name": "code", "type": "VARCHAR"},
                {"name": "raison_sociale", "type": "VARCHAR"}
            ],
            "primary_key": "id",
            "description": "Clients et fournisseurs"
        },
        {
            "table_name": "articles",
            "columns": [
                {"name": "id", "type": "INTEGER"},
                {"name": "reference", "type": "VARCHAR"},
                {"name": "libelle", "type": "VARCHAR"},
                {"name": "prix_vente_ht", "type": "FLOAT"}
            ],
            "primary_key": "id",
            "description": "Catalogue produits"
        }
    ]
    
    if search:
        tables = [t for t in tables if search.lower() in t["table_name"].lower()]
    
    return tables
