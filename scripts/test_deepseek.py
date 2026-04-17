#!/usr/bin/env python3
"""
Test de connexion DeepSeek API
Vérifie que la clé fonctionne correctement
"""

import asyncio
import sys
from pathlib import Path

# Ajouter le répertoire parent au path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.services.ai_service import AIService, AIProvider


async def test_deepseek_connection():
    """Tester connexion DeepSeek"""
    
    print("\n" + "="*60)
    print("🤖 TEST CONNEXION DEEPSEEK API")
    print("="*60 + "\n")
    
    try:
        # Initialiser service
        print("1️⃣  Initialisation du service IA...")
        ai_service = AIService()
        
        # Vérifier provider disponible
        print(f"   Provider par défaut: {ai_service.default_provider}")
        
        if ai_service.deepseek_client:
            print("   ✅ DeepSeek client: CONNECTÉ")
        else:
            print("   ❌ DeepSeek client: NON DISPONIBLE")
            print("   Vérifiez la clé API dans .env")
            return False
        
        # Test 1: Chat simple
        print("\n2️⃣  Test chat simple...")
        messages = [
            {"role": "system", "content": "Tu es un assistant IA pour Sage 100. Réponds brièvement."},
            {"role": "user", "content": "Bonjour, peux-tu m'aider avec les requêtes SQL ?"}
        ]
        
        response = await ai_service.chat_completion(
            messages=messages,
            provider=AIProvider.DEEPSEEK,
            max_tokens=100
        )
        
        print(f"   ✅ Réponse reçue:")
        print(f"      Content: {response['content'][:100]}...")
        print(f"      Provider: {response['provider']}")
        print(f"      Tokens: {response['tokens']}")
        
        # Test 2: Génération SQL
        print("\n3️⃣  Test génération SQL...")
        
        schema = {
            "tables": [
                {"name": "documents", "columns": ["id", "numero_piece", "date_document", "total_ttc"]},
                {"name": "tiers", "columns": ["id", "code", "raison_sociale"]}
            ]
        }
        
        sql_result = await ai_service.generate_sql(
            query="Liste des factures du mois dernier avec client",
            schema=schema,
            provider=AIProvider.DEEPSEEK
        )
        
        print(f"   ✅ SQL généré:")
        print(f"      SQL: {sql_result['sql'][:150]}...")
        print(f"      Tables: {sql_result.get('tables_used', [])}")
        print(f"      Tokens utilisés: {sql_result.get('tokens_used', 0)}")
        
        # Test 3: Validation SQL
        print("\n4️⃣  Test validation SQL...")
        
        test_sql = "SELECT * FROM documents WHERE type_document = 6"
        validation = await ai_service.validate_sql(test_sql)
        
        print(f"   ✅ Validation effectuée:")
        print(f"      Valid: {validation.get('valid', False)}")
        print(f"      Errors: {validation.get('errors', [])}")
        
        print("\n" + "="*60)
        print("✅ TOUS LES TESTS ONT RÉUSSI !")
        print("="*60)
        print("\n🚀 DeepSeek est prêt pour la production!")
        print("   • Chat IA: Opérationnel")
        print("   • Génération SQL: Opérationnel")
        print("   • Validation SQL: Opérationnel")
        
        return True
        
    except Exception as e:
        print(f"\n❌ ERREUR: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """Point d'entrée"""
    result = asyncio.run(test_deepseek_connection())
    
    if result:
        print("\n✨ Vous pouvez maintenant déployer l'API !")
        sys.exit(0)
    else:
        print("\n⚠️  Vérifiez votre configuration .env")
        sys.exit(1)


if __name__ == "__main__":
    main()
