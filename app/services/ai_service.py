"""
AI Service - Multi-provider (OpenAI, Anthropic, DeepSeek)
Support pour génération SQL, chat intelligent, rapports
"""

from typing import Optional, List, Dict, Any, AsyncGenerator
from enum import Enum
import os
from datetime import datetime

# Imports providers
try:
    from openai import AsyncOpenAI
    OPENAI_AVAILABLE = True
except ImportError:
    OPENAI_AVAILABLE = False

try:
    from anthropic import AsyncAnthropic
    ANTHROPIC_AVAILABLE = True
except ImportError:
    ANTHROPIC_AVAILABLE = False

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)
settings = get_settings()


class AIProvider(str, Enum):
    """Providers IA disponibles"""
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    DEEPSEEK = "deepseek"


class AIService:
    """Service IA multi-provider"""
    
    def __init__(self):
        self.settings = get_settings()
        
        # Initialiser clients
        self.openai_client = None
        self.anthropic_client = None
        self.deepseek_client = None
        
        # DeepSeek utilise l'API OpenAI
        if self.settings.DEEPSEEK_API_KEY:
            try:
                from openai import AsyncOpenAI
                self.deepseek_client = AsyncOpenAI(
                    api_key=self.settings.DEEPSEEK_API_KEY,
                    base_url="https://api.deepseek.com/v1"
                )
                logger.info("✅ DeepSeek client initialisé")
            except Exception as e:
                logger.warning(f"⚠️  DeepSeek non disponible: {e}")
        
        if self.settings.OPENAI_API_KEY and OPENAI_AVAILABLE:
            try:
                self.openai_client = AsyncOpenAI(
                    api_key=self.settings.OPENAI_API_KEY
                )
                logger.info("✅ OpenAI client initialisé")
            except Exception as e:
                logger.warning(f"⚠️  OpenAI non disponible: {e}")
        
        if self.settings.ANTHROPIC_API_KEY and ANTHROPIC_AVAILABLE:
            try:
                self.anthropic_client = AsyncAnthropic(
                    api_key=self.settings.ANTHROPIC_API_KEY
                )
                logger.info("✅ Anthropic client initialisé")
            except Exception as e:
                logger.warning(f"⚠️  Anthropic non disponible: {e}")
        
        # Provider par défaut
        self.default_provider = self._get_default_provider()
        if self.default_provider:
            logger.info(f"🤖 Provider par défaut: {self.default_provider}")
        else:
            logger.info("ℹ️  Service IA désactivé (aucune clé API configurée)")
    
    def _get_default_provider(self) -> Optional[AIProvider]:
        """Déterminer provider par défaut"""
        # Priorité: DeepSeek > OpenAI > Anthropic
        if self.deepseek_client:
            return AIProvider.DEEPSEEK
        elif self.openai_client:
            return AIProvider.OPENAI
        elif self.anthropic_client:
            return AIProvider.ANTHROPIC
        else:
            logger.warning("⚠️  Aucun provider IA disponible - service désactivé")
            return None
    
    async def chat_completion(
        self,
        messages: List[Dict[str, str]],
        provider: Optional[AIProvider] = None,
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        stream: bool = False
    ) -> Dict[str, Any]:
        """
        Génération chat completion
        
        Args:
            messages: Liste messages [{role, content}]
            provider: Provider à utiliser (auto si None)
            model: Modèle spécifique (auto si None)
            temperature: Créativité (0-1)
            max_tokens: Tokens max
            stream: Streaming activé
        
        Returns:
            Dict avec response, tokens, provider
        """
        provider = provider or self.default_provider
        
        if not provider:
            raise RuntimeError(
                "Service IA non disponible. Configurez au moins une clé API "
                "(OPENAI_API_KEY, ANTHROPIC_API_KEY ou DEEPSEEK_API_KEY)"
            )
        
        logger.info(f"🤖 Chat completion avec {provider}")
        
        try:
            if provider == AIProvider.DEEPSEEK:
                return await self._deepseek_completion(
                    messages, model or "deepseek-chat", temperature, max_tokens, stream
                )
            elif provider == AIProvider.OPENAI:
                return await self._openai_completion(
                    messages, model or "gpt-4-turbo-preview", temperature, max_tokens, stream
                )
            elif provider == AIProvider.ANTHROPIC:
                return await self._anthropic_completion(
                    messages, model or "claude-3-opus-20240229", temperature, max_tokens, stream
                )
        except Exception as e:
            logger.error(f"❌ Erreur chat completion: {e}")
            raise
    
    async def _deepseek_completion(
        self, messages, model, temperature, max_tokens, stream
    ) -> Dict[str, Any]:
        """Completion avec DeepSeek"""
        if not self.deepseek_client:
            raise RuntimeError("DeepSeek non disponible")
        
        response = await self.deepseek_client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            stream=stream
        )
        
        if stream:
            return {"stream": response}
        
        return {
            "content": response.choices[0].message.content,
            "provider": AIProvider.DEEPSEEK,
            "model": model,
            "tokens": {
                "prompt": response.usage.prompt_tokens,
                "completion": response.usage.completion_tokens,
                "total": response.usage.total_tokens
            }
        }
    
    async def _openai_completion(
        self, messages, model, temperature, max_tokens, stream
    ) -> Dict[str, Any]:
        """Completion avec OpenAI"""
        if not self.openai_client:
            raise RuntimeError("OpenAI non disponible")
        
        response = await self.openai_client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            stream=stream
        )
        
        if stream:
            return {"stream": response}
        
        return {
            "content": response.choices[0].message.content,
            "provider": AIProvider.OPENAI,
            "model": model,
            "tokens": {
                "prompt": response.usage.prompt_tokens,
                "completion": response.usage.completion_tokens,
                "total": response.usage.total_tokens
            }
        }
    
    async def _anthropic_completion(
        self, messages, model, temperature, max_tokens, stream
    ) -> Dict[str, Any]:
        """Completion avec Anthropic"""
        if not self.anthropic_client:
            raise RuntimeError("Anthropic non disponible")
        
        # Anthropic utilise format différent
        system_message = next((m["content"] for m in messages if m["role"] == "system"), None)
        user_messages = [m for m in messages if m["role"] != "system"]
        
        response = await self.anthropic_client.messages.create(
            model=model,
            system=system_message,
            messages=user_messages,
            temperature=temperature,
            max_tokens=max_tokens,
            stream=stream
        )
        
        if stream:
            return {"stream": response}
        
        return {
            "content": response.content[0].text,
            "provider": AIProvider.ANTHROPIC,
            "model": model,
            "tokens": {
                "prompt": response.usage.input_tokens,
                "completion": response.usage.output_tokens,
                "total": response.usage.input_tokens + response.usage.output_tokens
            }
        }
    
    async def generate_sql(
        self,
        query: str,
        schema: Dict[str, Any],
        provider: Optional[AIProvider] = None
    ) -> Dict[str, Any]:
        """
        Générer SQL depuis question naturelle
        
        Args:
            query: Question en langage naturel
            schema: Schéma base de données
            provider: Provider IA
        
        Returns:
            Dict avec SQL, explanation, tables_used
        """
        
        system_prompt = f"""Tu es un expert SQL pour Sage 100.
        
Schéma disponible:
{schema}

Règles STRICTES:
1. Générer UNIQUEMENT du SQL SELECT valide
2. Utiliser UNIQUEMENT les tables du schéma
3. Retourner SQL propre sans markdown
4. Optimiser les performances
5. Gérer les jointures correctement
6. Format: SQL pur, pas de ``` ou autre

Réponds en JSON:
{{
    "sql": "SELECT ...",
    "explanation": "Ce que fait la requête",
    "tables_used": ["table1", "table2"]
}}
"""
        
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": query}
        ]
        
        response = await self.chat_completion(
            messages=messages,
            provider=provider,
            temperature=0.3,  # Moins de créativité pour SQL
            max_tokens=2048
        )
        
        # Parser réponse JSON
        import json
        try:
            result = json.loads(response["content"])
            result["provider"] = response["provider"]
            result["tokens_used"] = response["tokens"]["total"]
            return result
        except json.JSONDecodeError:
            # Fallback si pas JSON
            return {
                "sql": response["content"],
                "explanation": "SQL généré",
                "tables_used": [],
                "provider": response["provider"],
                "tokens_used": response["tokens"]["total"]
            }
    
    async def validate_sql(self, sql: str) -> Dict[str, Any]:
        """Valider et corriger SQL"""
        
        system_prompt = """Tu es un validateur SQL expert.
        
Analyse le SQL et:
1. Vérifie la syntaxe
2. Détecte les erreurs
3. Propose corrections si besoin
4. Vérifie sécurité (injection SQL)

Réponds en JSON:
{
    "valid": true/false,
    "errors": ["erreur1", ...],
    "corrected_sql": "SQL corrigé si erreurs",
    "security_issues": ["issue1", ...]
}
"""
        
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"Valide ce SQL:\n\n{sql}"}
        ]
        
        response = await self.chat_completion(
            messages=messages,
            temperature=0.1,
            max_tokens=1024
        )
        
        import json
        return json.loads(response["content"])
    
    async def stream_chat(
        self,
        messages: List[Dict[str, str]],
        provider: Optional[AIProvider] = None
    ) -> AsyncGenerator[str, None]:
        """Stream chat responses"""
        
        response = await self.chat_completion(
            messages=messages,
            provider=provider,
            stream=True
        )
        
        stream = response["stream"]
        
        async for chunk in stream:
            if hasattr(chunk.choices[0].delta, "content"):
                content = chunk.choices[0].delta.content
                if content:
                    yield content


# Instance globale
_ai_service: Optional[AIService] = None


def get_ai_service() -> AIService:
    """Get AI service instance"""
    global _ai_service
    if _ai_service is None:
        _ai_service = AIService()
    return _ai_service
