#!/bin/bash
# Correction extraction archive

cd /opt/kimosiris-api

echo "📁 Contenu du répertoire :"
ls -la

echo ""
echo "🔍 Recherche de l'archive..."
find . -name "*.zip" -type f

echo ""
echo "📦 Extraction de l'archive trouvée :"
if [ -f "kimosiris_deploy_20260417_012337.zip" ]; then
    unzip -o kimosiris_deploy_20260417_012337.zip
elif ls kimosiris_deploy_*.zip 1> /dev/null 2>&1; then
    unzip -o kimosiris_deploy_*.zip
else
    echo "❌ Archive non trouvée"
    exit 1
fi

echo ""
echo "✅ Extraction terminée"
echo "📁 Nouveau contenu :"
ls -la
