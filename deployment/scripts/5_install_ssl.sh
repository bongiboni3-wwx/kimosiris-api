#!/bin/bash
# ============================================
# Kimosiris API - Installation SSL/TLS
# À exécuter APRÈS propagation DNS
# ============================================

set -e

echo "=========================================="
echo "  KIMOSIRIS - Installation SSL"
echo "=========================================="
echo ""

# Email pour Let's Encrypt
echo "Entrez votre email pour Let's Encrypt (pour notifications SSL):"
read LE_EMAIL

if [ -z "$LE_EMAIL" ]; then
    echo "❌ Email requis !"
    exit 1
fi

# ============================================
# 1. Vérification DNS
# ============================================
echo ""
echo "[1/5] Vérification propagation DNS..."
echo ""

VPS_IP=$(curl -s ifconfig.me)
DOMAINS=("api.kimosiris.com" "app.kimosiris.com" "admin.kimosiris.com" "gps.kimosiris.com")

DNS_OK=true
for domain in "${DOMAINS[@]}"; do
    echo -n "  Vérification $domain... "
    RESOLVED_IP=$(dig +short $domain | tail -n1)
    
    if [ "$RESOLVED_IP" == "$VPS_IP" ]; then
        echo "✅ OK ($RESOLVED_IP)"
    else
        echo "❌ FAIL (résolu: $RESOLVED_IP, attendu: $VPS_IP)"
        DNS_OK=false
    fi
done

echo ""

if [ "$DNS_OK" = false ]; then
    echo "⚠️  DNS pas encore propagé pour tous les domaines"
    echo ""
    echo "Options :"
    echo "  1. Attendre et réessayer plus tard"
    echo "  2. Continuer quand même (peut échouer)"
    echo ""
    read -p "Continuer ? (o/N) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Oo]$ ]]; then
        echo "❌ Installation SSL annulée"
        echo "Réessayez plus tard quand DNS sera propagé"
        exit 1
    fi
fi

# ============================================
# 2. Configuration Nginx temporaire (HTTP)
# ============================================
echo ""
echo "[2/5] Configuration Nginx temporaire..."

cat > /etc/nginx/sites-available/kimosiris <<'EOF'
server {
    listen 80;
    server_name api.kimosiris.com app.kimosiris.com admin.kimosiris.com gps.kimosiris.com;

    location / {
        proxy_pass http://localhost:8000;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /api/v1/gps/ws/ {
        proxy_pass http://localhost:8000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_read_timeout 3600s;
    }
}
EOF

ln -sf /etc/nginx/sites-available/kimosiris /etc/nginx/sites-enabled/
rm -f /etc/nginx/sites-enabled/default

nginx -t
systemctl reload nginx

echo "✅ Nginx configuré (HTTP)"
echo ""

# ============================================
# 3. Installation certificats SSL
# ============================================
echo "[3/5] Installation certificats SSL..."
echo "  Cela peut prendre 1-2 minutes..."
echo ""

certbot --nginx \
    -d api.kimosiris.com \
    -d app.kimosiris.com \
    -d admin.kimosiris.com \
    -d gps.kimosiris.com \
    --email "$LE_EMAIL" \
    --agree-tos \
    --non-interactive \
    --redirect

if [ $? -eq 0 ]; then
    echo "✅ Certificats SSL installés"
else
    echo "❌ Erreur installation SSL"
    exit 1
fi
echo ""

# ============================================
# 4. Configuration Nginx finale (HTTPS optimisé)
# ============================================
echo "[4/5] Configuration Nginx optimisée..."

# Copier config complète depuis projet
cp /opt/kimosiris-api/deployment/nginx/kimosiris.conf /etc/nginx/sites-available/kimosiris

# Mettre à jour les chemins SSL
sed -i "s|/etc/letsencrypt/live/api.kimosiris.com/|/etc/letsencrypt/live/api.kimosiris.com/|g" /etc/nginx/sites-available/kimosiris

nginx -t
systemctl reload nginx

echo "✅ Nginx optimisé (HTTPS)"
echo ""

# ============================================
# 5. Configuration auto-renouvellement
# ============================================
echo "[5/5] Configuration auto-renouvellement..."

# Test renouvellement
certbot renew --dry-run > /dev/null 2>&1

if [ $? -eq 0 ]; then
    echo "✅ Auto-renouvellement configuré"
else
    echo "⚠️  Auto-renouvellement : vérifiez manuellement"
fi
echo ""

# ============================================
# Résumé
# ============================================
echo ""
echo "=========================================="
echo "  ✅ SSL/TLS installé !"
echo "=========================================="
echo ""

echo "Certificats installés pour :"
echo "  ✅ api.kimosiris.com"
echo "  ✅ app.kimosiris.com"
echo "  ✅ admin.kimosiris.com"
echo "  ✅ gps.kimosiris.com"
echo ""

echo "Renouvellement automatique :"
echo "  Let's Encrypt renouvelle automatiquement tous les 60 jours"
echo "  Email notifications : $LE_EMAIL"
echo ""

echo "Accès HTTPS :"
echo "  API  : https://api.kimosiris.com"
echo "  Docs : https://api.kimosiris.com/docs"
echo "  App  : https://app.kimosiris.com"
echo ""

echo "Vérification SSL..."
echo ""

# Test HTTPS
HTTPS_TEST=$(curl -s https://api.kimosiris.com/ping 2>&1 || echo "FAIL")

if echo "$HTTPS_TEST" | grep -q "pong"; then
    echo "✅ HTTPS fonctionne parfaitement !"
else
    echo "⚠️  HTTPS : vérifiez manuellement"
fi
echo ""

echo "Commandes utiles :"
echo "  Renouveler SSL  : certbot renew"
echo "  Statut SSL      : certbot certificates"
echo "  Test Nginx      : nginx -t"
echo "  Reload Nginx    : systemctl reload nginx"
echo ""

echo "🎉 API Kimosiris en PRODUCTION avec SSL !"
echo ""
