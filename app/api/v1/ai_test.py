"""
AI Test Endpoint - Public (sans auth)
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Dict, Any
from app.services.ai_service import get_ai_service, AIProvider
from app.core.logging import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/ai-test", tags=["AI Test"])

ai_service = get_ai_service()


class TestChatRequest(BaseModel):
    messages: List[Dict[str, str]]
    provider: str = "deepseek"
    temperature: float = 0.7
    max_tokens: int = 2048


class TestChatResponse(BaseModel):
    response: str
    provider: str
    model: str
    tokens: Dict[str, int]


@router.post("/chat", response_model=TestChatResponse)
async def test_chat(request: TestChatRequest):
    """
    Test endpoint IA (PUBLIC - sans authentification)
    
    Exemple:
    ```json
    {
      "messages": [
        {"role": "user", "content": "Bonjour, comment vas-tu ?"}
      ]
    }
    ```
    """
    try:
        # Convertir provider string en enum
        provider = AIProvider.DEEPSEEK if request.provider == "deepseek" else AIProvider.OPENAI
        
        # Appel IA
        result = await ai_service.chat_completion(
            messages=request.messages,
            provider=provider,
            temperature=request.temperature,
            max_tokens=request.max_tokens
        )
        
        return TestChatResponse(
            response=result["content"],
            provider=result.get("provider", "deepseek"),
            model=result.get("model", "deepseek-chat"),
            tokens=result.get("tokens", {"prompt": 0, "completion": 0, "total": 0})
        )
    
    except Exception as e:
        logger.error(f"Erreur test IA: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/health")
async def health_check():
    """Vérifier si le service IA est actif"""
    try:
        # Test simple
        test_result = await ai_service.chat_completion(
            messages=[{"role": "user", "content": "Hi"}],
            provider=AIProvider.DEEPSEEK,
            max_tokens=10
        )
        
        return {
            "status": "healthy",
            "ai_service": "active",
            "provider": "deepseek",
            "test_response": test_result["content"][:50] + "..."
        }
    except Exception as e:
        return {
            "status": "unhealthy",
            "ai_service": "error",
            "error": str(e)
        }
