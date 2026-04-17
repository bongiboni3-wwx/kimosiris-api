#!/bin/bash
# Correction firewall VPS - Ouvrir port 8000

echo "🔧 Configuration firewall..."

# 1. Ouvrir port 8000 avec iptables
iptables -I INPUT -p tcp --dport 8000 -j ACCEPT
iptables -I INPUT -p tcp --dport 80 -j ACCEPT
iptables -I INPUT -p tcp --dport 443 -j ACCEPT

# 2. Sauvegarder règles
cd /opt/kimosiris-api

# 3. Vérifier Docker compose
if ! grep -q "8000:8000" docker-compose.production.yml; then
    echo "⚠️  Port 8000 non exposé dans docker-compose !"
fi

# 4. Vérifier containers
docker compose ps

# 5. Tester localement
echo "🧪 Test API locale..."
curl -s http://localhost:8000/health | head -1

# 6. Vérifier ports
echo ""
echo "📡 Ports en écoute :"
ss -tlnp | grep -E "(8000|80|443)" || netstat -tlnp 2>/dev/null | grep -E "(8000|80|443)"

echo ""
echo "✅ Firewall configuré !"
echo "Testez depuis votre machine : curl http://213.156.133.48:8000/health"
