@echo off
REM ============================================
REM Kimosiris API - Setup Local
REM Préparation avant déploiement VPS
REM ============================================

echo.
echo ========================================
echo   KIMOSIRIS API - Setup Local
echo ========================================
echo.

REM 1. Vérifier Python
echo [1/5] Verification Python...
python --version
if errorlevel 1 (
    echo ERREUR: Python n'est pas installe !
    echo Installez Python 3.11+ depuis https://www.python.org/
    pause
    exit /b 1
)
echo OK: Python detecte
echo.

REM 2. Vérifier Git
echo [2/5] Verification Git...
git --version
if errorlevel 1 (
    echo ERREUR: Git n'est pas installe !
    echo Installez Git depuis https://git-scm.com/
    pause
    exit /b 1
)
echo OK: Git detecte
echo.

REM 3. Créer environnement virtuel
echo [3/5] Creation environnement virtuel...
cd /d %~dp0..\..
if not exist "venv\" (
    python -m venv venv
    echo OK: Environnement virtuel cree
) else (
    echo OK: Environnement virtuel existe deja
)
echo.

REM 4. Activer venv et installer dépendances
echo [4/5] Installation dependances...
call venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
echo OK: Dependances installees
echo.

REM 5. Copier .env.example vers .env
echo [5/5] Configuration .env...
if not exist ".env" (
    copy .env.example .env
    echo OK: Fichier .env cree
    echo.
    echo IMPORTANT: Editez le fichier .env avec vos parametres !
    echo.
    notepad .env
) else (
    echo OK: Fichier .env existe deja
)
echo.

REM 6. Tester l'API localement
echo ========================================
echo   Setup termine !
echo ========================================
echo.
echo Voulez-vous tester l'API localement ? (O/N)
set /p test="Reponse: "
if /i "%test%"=="O" (
    echo.
    echo Demarrage API locale...
    echo Acces: http://localhost:8000/docs
    echo Appuyez sur Ctrl+C pour arreter
    echo.
    uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
)

pause
