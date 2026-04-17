#!/usr/bin/env python3
"""
Test de connexion DeepSeek API (Version simple)
Vérifie que la clé fonctionne sans besoin de DB
"""

import asyncio
import os
from pathlib import Path

# Charger .env manuellement
env_path = Path(__file__).parent.parent / ".env"
if env_path.exists():
    with open(env_path, 'r') as f:
        for line in f:
            if '=' in line and not line.startswith('#'):
                key, value = line.strip().split('=', 1)
                os.environ[key] = value

from openai import AsyncOpenAI


async def test_deepseek():
    """Tester connexion DeepSeek directement"""
    
    print("\n" + "="*60)
    print("🤖 TEST CONNEXION DEEPSEEK API")
    print("="*60 + "\n")
    
    api_key = os.getenv('DEEPSEEK_API_KEY')
    
    if not api_key:
        print("❌ Clé API non trouvée dans .env")
        return False
    
    print(f"✅ Clé API trouvée: {api_key[:20]}...")
    
    # Créer client DeepSeek
    client = AsyncOpenAI(
        api_key=api_key,
        base_url="https://api.deepseek.com/v1"
    )
    
    try:
        print("\n📝 Test chat simple...")
        
        response = await client.chat.completions.create(
            model="deepseek-chat",
            messages=[
                {"role": "system", "content": "Tu es un assistant IA pour Sage 100."},
                {"role": "user", "content": "Bonjour ! Peux-tu générer du SQL pour lister les clients ?"}
            ],
            max_tokens=150,
            temperature=0.7
        )
        
        print(f"✅ Réponse reçue !")
        print(f"   Content: {response.choices[0].message.content[:100]}...")
        print(f"   Model: {response.model}")
        print(f"   Tokens: {response.usage.total_tokens}")
        
        print("\n" + "="*60)
        print("✅ CONNEXION DEEPSECK RÉUSSIE !")
        print("="*60)
        print("\n🚀 La clé API fonctionne parfaitement !")
        print("   Vous pouvez maintenant démarrer l'API.")
        
        return True
        
    except Exception as e:
        print(f"\n❌ Erreur: {e}")
        return False


if __name__ == "__main__":
    result = asyncio.run(test_deepseek())
    exit(0 if result else 1)
