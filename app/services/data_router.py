"""
DataRouter — Routage dynamique des requêtes selon le mode company.

Utilisé par tous les endpoints (articles, clients, documents, stock…)
pour décider transparently d'où viennent les données.

  Mode vps_only    → PostgreSQL VPS schema co_{slug}
  Mode bridge_sage → Bridge WebSocket → SQL Server Sage  (fallback: cache VPS)
  Mode bridge_wwx  → Bridge WebSocket → SQL Server local (fallback: cache VPS)

Web, Mobile et Bridge reçoivent tous exactement le même format de réponse.
"""

from __future__ import annotations

import re
from datetime import datetime
from enum import Enum
from typing import Any, Optional
from sqlalchemy.orm import Session
from sqlalchemy import text as _text

from app.core.logging import get_logger
from app.models.company import Company
from app.models.user import User

# Validation regex pour les noms de schéma PostgreSQL (protection injection)
_SCHEMA_RE  = re.compile(r'^co_[a-z0-9_]{1,60}$')
# Validation regex pour les clés d'endpoint (alpha-num + - + _)
_EP_KEY_RE  = re.compile(r'^[a-z0-9_\-]{1,80}$')
# Limite max pagination — configurable via VPS_MAX_LIMIT (0 = illimité)
# Par défaut 0 = aucune limite pour supporter les plus grandes entreprises
_MAX_LIMIT  = int(__import__('os').getenv('VPS_MAX_LIMIT', '0'))
# Statement timeout PostgreSQL (ms) — augmenté pour les gros exports
# Configurable via VPS_STMT_TIMEOUT_MS (défaut 120s pour les requêtes volumineuses)
_STMT_TIMEOUT_MS = int(__import__('os').getenv('VPS_STMT_TIMEOUT_MS', '120000'))


def _safe_date(value: str, default: str) -> str:
    """Valide et retourne une date ISO AAAA-MM-JJ ou le défaut.
    Accepte : YYYY-MM-DD, YYYY-MM-DDThh:mm:ss (ISO datetime).
    Rejette silencieusement toute valeur non valide (pas d'erreur SQL).
    Défauts : '1900-01-01' (début) et '2099-12-31' (fin) pour couvrir
    toute l'histoire des entreprises (données antérieures à 2000 incluses).
    """
    if not value:
        return default
    try:
        s = str(value).strip()
        # Tronquer à 10 caractères (gérer les datetimes ISO)
        date_part = s[:10]
        datetime.strptime(date_part, "%Y-%m-%d")
        return date_part
    except (ValueError, TypeError):
        logger.debug(f"_safe_date: valeur ignorée '{value}' → fallback '{default}'")
        return default


def _build_classe_filter(classe) -> str:
    """Génère un filtre SQL sur la classe de compte (1 ou plusieurs chiffres).
    Ex: classe='67' → AND SUBSTRING(cg_num,1,1) IN ('6','7')
        classe='6'  → AND SUBSTRING(cg_num,1,1) = :bal_cl_0
    """
    if not classe:
        return ""
    digits = list(set(str(classe)))  # déduplique les chiffres
    if len(digits) == 1:
        return "AND SUBSTRING(e.cg_num,1,1) = :bal_cl_0 "
    quoted = ", ".join(f"'{d}'" for d in sorted(digits))
    return f"AND SUBSTRING(e.cg_num,1,1) IN ({quoted}) "

logger = get_logger(__name__)


class DataSource(str, Enum):
    VPS_POSTGRES = "vps_postgres"   # PostgreSQL VPS schema dédié
    BRIDGE       = "bridge"         # Bridge WebSocket → SQL Server local
    VPS_CACHE    = "vps_cache"      # PostgreSQL VPS cache (mode dégradé si Bridge offline)


# Endpoints qui passent TOUJOURS par le VPS (modules exclusivement cloud)
VPS_ONLY_ENDPOINTS = frozenset({
    "fne/",
    "transit/",
    "gps/",
    "camions/",
    "gmao/",
    "cargo/",
    "ai/",
    "rapports/",
    "pos/",
    "parametres/",
    "users/",
    "auth/",
    "onboarding/",
    "bridges/",
    "admin/",
})

# Tables de paramétrage Sage → toujours sur VPS (pas exposées en écriture par le bridge SQL Server)
# Lecture : si bridge connecté on peut lire, mais écriture TOUJOURS sur VPS
VPS_SAGE_CATALOGUE = frozenset({
    # Toutes les tables catalogue Sage ont maintenant des handlers bridge :
    # taux-tva, conditionnements, nomenclatures, unites-vente, collaborateurs
    # → frozenset vide, la vérification reste active mais ne bloque rien.
})

# Endpoints analytiques — calculés TOUJOURS sur VPS PostgreSQL.
# Le bridge Windows (SQL Server) ne supporte pas les agrégations complexes
# (CA comparé N/N-1, panier moyen, ABC, etc.) → forcer VPS même si bridge online.
VPS_ANALYTICS_ENDPOINTS = frozenset({
    "ca_compare", "ca_mensuel", "ca_trimestriel", "panier_moyen",
    "ca_cumule_ytd", "ca_par_jour", "dashboard_stats",
    "top_articles", "top_flop_articles",
    "abc_clients", "abc_articles",
    "clients_dormants", "anciennete_clients", "frequence_achat", "fidelite_clients",
    "marge_clients", "marge_par_famille", "articles_marge_negative", "rentabilite_commercial",
    "marge_par_article", "marge_par_document", "marges_documents",
    "rotation_stock", "articles_sans_mouvement",
    "pipeline_conversion", "delai_conversion", "devis_perdus", "perf_vendeurs", "saisonnalite",
    "synthese_financiere",
    "reglements_clients", "reglements_par_mode", "evolution_tresorerie", "bfr",
    "paiements_fournisseurs",
    # NOTE: balance_clients, balance_fournisseurs, balance_agee_clients,
    # impayes_clients, top_clients, top_fournisseurs sont délibérément ABSENTS :
    # le bridge Windows a des handlers SQL complets pour ces endpoints.
})

# Endpoints qui passent par le Bridge si disponible
BRIDGE_ENDPOINTS = frozenset({
    "sage/",
    "articles",
    "familles",
    "clients",
    "fournisseurs",
    "documents",
    "stock",
    "depots",
    "dashboard",
    "ecritures",
    "journaux",
    "balance",
    "reglements",
    # Tiers
    "balance_clients",
    "balance_fournisseurs",
    "balance_agee_clients",
    "impayes_clients",
    "top_clients",
    "top_fournisseurs",
    # Stock
    "mouvements_stock",
    "stock_valorise",
    "stock_financier",
})


class DataRouter:
    """
    Détermine la source de données pour un endpoint et une company donnée.
    """

    def __init__(self, db: Session):
        self.db = db
        self._bridge_relay = None

    def _get_relay(self):
        if self._bridge_relay is None:
            try:
                from app.services.bridge_relay_service import get_bridge_relay
                self._bridge_relay = get_bridge_relay()
            except Exception:
                pass
        return self._bridge_relay

    def resolve(self, endpoint: str, company: Company) -> DataSource:
        """
        Retourne la DataSource appropriée pour cet endpoint et cette company.

        Règles:
        1. Si mode vps_only → toujours VPS_POSTGRES
        2. Si l'endpoint est exclusivement VPS → VPS_POSTGRES
        3. Si mode bridge_* ET bridge connecté → BRIDGE
        4. Si mode bridge_* ET bridge offline → VPS_CACHE (dégradé)
        """
        mode = getattr(company, "mode", "vps_only")

        # Toujours VPS pour les modules cloud
        if mode == "vps_only":
            return DataSource.VPS_POSTGRES

        if any(endpoint.startswith(ep) for ep in VPS_ONLY_ENDPOINTS):
            return DataSource.VPS_POSTGRES

        # Tables de paramétrage catalogue → toujours VPS même en mode bridge
        if any(endpoint.startswith(ep) for ep in VPS_SAGE_CATALOGUE):
            return DataSource.VPS_POSTGRES

        # Endpoints analytiques → toujours VPS (bridge Windows ne gère pas les agrégations)
        ep_last = endpoint.split("/")[-1].lower()
        if ep_last in VPS_ANALYTICS_ENDPOINTS:
            return DataSource.VPS_POSTGRES

        # Mode bridge — vérifier connexion Bridge via Redis
        if mode in ("bridge_sage", "bridge_wwx"):
            relay = self._get_relay()
            if relay:
                try:
                    connected = relay.is_bridge_connected(str(company.id))
                    if connected:
                        return DataSource.BRIDGE
                except Exception as e:
                    logger.warning(f"Erreur vérif bridge company {company.id}: {e}")

            # Bridge hors-ligne → fallback cache VPS
            logger.info(
                f"Company {company.id} mode={mode} bridge offline → VPS_CACHE"
            )
            return DataSource.VPS_CACHE

        return DataSource.VPS_POSTGRES

    def get_company_mode_info(self, company: Company) -> dict:
        """
        Retourne un résumé du mode pour inclusion dans les headers de réponse.
        Permet au client (Mobile, Web) de savoir d'où viennent les données.
        """
        mode = getattr(company, "mode", "vps_only")
        relay = self._get_relay()
        bridge_online = False
        if relay and mode in ("bridge_sage", "bridge_wwx"):
            try:
                bridge_online = relay.is_bridge_connected(str(company.id))
            except Exception:
                pass

        return {
            "mode": mode,
            "data_source": self.resolve("sage/", company).value,
            "bridge_online": bridge_online,
            "schema_name": getattr(company, "schema_name", None),
        }


async def route_sage_request(
    endpoint: str,
    params: dict,
    company: Company,
    db: Session,
    current_user: Optional[User] = None,
) -> dict:
    """
    Point d'entrée unifié pour les requêtes de données métier.
    Achemine vers Bridge ou VPS PostgreSQL selon le mode.

    Utilisé par: articles, clients, documents, stock, ecritures...
    """
    router = DataRouter(db)
    source = router.resolve(endpoint, company)

    logger.debug(f"route_sage_request: {endpoint} → {source.value} (company {company.id})")

    if source == DataSource.BRIDGE:
        result = await _fetch_from_bridge(endpoint, params, company)
        # Auto-fallback VPS_CACHE si bridge timeout/erreur et schéma disponible
        if not result.get("success") and result.get("items", []) == []:
            schema = getattr(company, "schema_name", None)
            if schema and _SCHEMA_RE.match(schema):
                logger.info(f"[DataRouter] Bridge KO pour {endpoint} → fallback VPS_CACHE")
                vps_result = await _fetch_from_vps(endpoint, params, schema, db, DataSource.VPS_CACHE)
                if vps_result.get("success") or vps_result.get("items"):
                    vps_result["_fallback"] = True
                    return vps_result
        return result

    elif source in (DataSource.VPS_POSTGRES, DataSource.VPS_CACHE):
        schema = getattr(company, "schema_name", None)
        if not schema:
            return {"success": False, "error": "Schéma VPS non provisionné", "items": [], "total": 0}
        # SECURITY: valider que schema_name correspond au pattern attendu
        if not _SCHEMA_RE.match(schema):
            logger.error(f"Schéma invalide bloqué: {schema!r}")
            return {"success": False, "error": "Schéma VPS invalide", "items": [], "total": 0}
        return await _fetch_from_vps(endpoint, params, schema, db, source)

    return {"success": False, "error": f"Source inconnue: {source}", "items": [], "total": 0}


async def _fetch_from_bridge(endpoint: str, params: dict, company: Company) -> dict:
    """Délègue au Bridge via Redis Pub/Sub. Timeout réduit à 15s pour réactivité mobile."""
    try:
        from app.services.bridge_relay_service import get_bridge_relay
        relay = get_bridge_relay()
        result = await relay.send_request_to_bridge(
            company_id=str(company.id),
            endpoint=endpoint,
            params=params,
            timeout=15,
        )
        if result is None:
            return {"success": False, "error": "Bridge timeout", "items": [], "total": 0}
        if not result.get("success"):
            items = result.get("items", [])
            return {"success": len(items) > 0, "items": items, "total": len(items),
                    "_source": DataSource.BRIDGE.value, "error": result.get("error")}
        items = result.get("items", [])
        return {"success": True, "items": items, "total": result.get("total", len(items)),
                "_source": DataSource.BRIDGE.value}
    except Exception as e:
        logger.error(f"Erreur bridge fetch {endpoint}: {e}")
        return {"success": False, "error": str(e), "items": [], "total": 0}


async def _write_to_vps(
    endpoint: str,
    method: str,
    payload: dict,
    schema: str,
    db: Session,
) -> dict:
    """
    Écrit dans le schéma PostgreSQL VPS (INSERT / UPDATE / DELETE).
    Mapping endpoint → table principale.
    """
    from sqlalchemy import text

    # ── BDD SCAN — Correspondance VPS PostgreSQL ↔ Sage 100 SQL Server ───────
    # Tables VPS (snake_case) → Nom exact Sage 100 (BDD.txt)
    #   f_reglement      → F_CREGLEMENT  (règlements/encaissements)
    #   f_journal        → F_JOURNAUX    (journaux comptables)
    #   f_depense        → TABLE VPS CUSTOM (absente de Sage 100)
    #   f_artstockmouv   → TABLE VPS CUSTOM (absente de Sage 100)
    #   f_compte_general → TABLE VPS CUSTOM (≈ F_COMPTEGING dans Sage 100)
    # Colonnes VPS renommées vs Sage :
    #   ec_libelle       → Sage = EC_Intitule
    #   ec_debit/credit  → Sage = EC_Montant + EC_Sens (split VPS)
    #   ec_valide        → Colonne VPS custom
    #   rg_montant_r     → Sage = RG_Montant
    #   rg_mode          → Sage = N_Reglement (smallint)
    #   rg_echeance      → Sage = RG_DateEchCont
    #   jo_actif         → Sage = JO_Sommeil (valeur inversée)
    #   jo_compte_ctr    → Sage = CG_Num
    #   co_actif         → Sage = CO_Sommeil (valeur inversée)
    #   ct_devise        → Sage = N_Devise
    #   dl_remise        → Sage = DL_Remise01REM_Valeur
    #   do_date_livr     → Sage = DO_DateLivr  (alias frontend = DO_DateEcheance)
    #   do_total_ttc     → Sage = DO_TotalTTC  (alias frontend = DO_TotalTTCCalc)
    #   do_ref           → Sage = DO_Ref       (alias frontend = DO_Reference)
    # ──────────────────────────────────────────────────────────────────────────
    WRITE_MAP = {
        "articles":         "f_article",
        "clients":          "f_comptet",
        "fournisseurs":     "f_comptet",
        "documents":        "f_docentete",
        "reglements":       "f_reglement",       # VPS: f_reglement ≈ Sage F_CREGLEMENT
        "ecritures":        "f_ecriturec",
        "stock":            "f_artstock",
        # Lignes de document (endpoint web + mobile)
        "document_lignes":  "f_docligne",
        "lignes":           "f_docligne",
        # Catalogue paramétrable
        "taux-tva":         "f_taxe",
        "collaborateurs":   "f_collaborateur",
        "conditionnements": "f_condition",
        "unites-vente":     "f_unitevente",
        "nomenclatures":    "f_nomenclat",
        # Comptabilité
        "depenses":         "f_depense",
        "journaux":         "f_journal",         # VPS: f_journal ≈ Sage F_JOURNAUX
        "compte_general":   "f_compte_general",
    }
    # Colonne PK (minuscules PostgreSQL) par endpoint — utilisé pour PUT/DELETE via URL
    PK_MAP = {
        "articles":         "ar_ref",
        "clients":          "ct_num",
        "fournisseurs":     "ct_num",
        "documents":        "do_piece",
        "reglements":       "rg_no",
        "ecritures":        "ec_no",
        "depenses":         "dep_no",
        "journaux":         "jo_num",
        "compte_general":   "cg_num",
        "stock":            "ar_ref",
        "taux-tva":         "ta_code",
        "collaborateurs":   "co_no",
        "conditionnements": "ec_no",
        "unites-vente":     "u_intitule",
        "nomenclatures":    "n_no",
        # Lignes : PK = dl_no (extrait du 3e segment d'URL)
        "document_lignes":  "dl_no",
        "lignes":           "dl_no",
    }

    # Extraire ep_key et l'éventuel ID depuis l'URL (sage/{ep}/{id})
    path_parts = endpoint.replace("sage/", "").split("/")
    ep_key = path_parts[0].lower()
    url_id = path_parts[1] if len(path_parts) > 1 else None
    # Lignes de document : URL = sage/document_lignes/{piece}/{dl_no}
    # → url_id doit être dl_no (3e composant), pas piece (2e)
    if ep_key in ("document_lignes", "lignes") and len(path_parts) >= 3:
        url_id = path_parts[2]

    table = WRITE_MAP.get(ep_key)
    if not table:
        return {"success": False, "error": f"Table VPS non mappée pour: {ep_key}"}

    pk_col = PK_MAP.get(ep_key)

    def _recalc_compose_price(ref_compose: str):
        """Recalcule ar_prixach d'un article composé = Σ(composant.ar_prixach * no_qte)."""
        try:
            recalc = text(f"""
                UPDATE {schema}.f_article
                SET ar_prixach = (
                    SELECT COALESCE(SUM(n.no_qte * a.ar_prixach), 0)
                    FROM {schema}.f_nomenclat n
                    JOIN {schema}.f_article a ON a.ar_ref = n.no_ref_composant
                    WHERE n.no_ref_compose = :rc
                ),
                updated_at = NOW()
                WHERE ar_ref = :rc
            """)
            db.execute(recalc, {"rc": ref_compose})
        except Exception as e:
            logger.warning(f"Recalc price {ref_compose}: {e}")

    method = method.upper()
    try:
        # ── Création bulk document (mobile envoie {entete:{…}, lignes:[…]}) ──
        if ep_key == "documents" and method == "POST" and "entete" in payload:
            entete  = payload["entete"]
            lignes  = payload.get("lignes", [])
            # INSERT entête
            cols = ", ".join(entete.keys())
            vals = ", ".join([f":{k}" for k in entete.keys()])
            db.execute(text(f"INSERT INTO {schema}.f_docentete ({cols}) VALUES ({vals})"), entete)
            db.commit()
            piece = entete.get("DO_Piece") or entete.get("do_piece")
            # INSERT lignes
            errors = []
            for ligne in lignes:
                try:
                    lkeys = ", ".join(ligne.keys())
                    lvals = ", ".join([f":{k}" for k in ligne.keys()])
                    db.execute(text(f"INSERT INTO {schema}.f_docligne ({lkeys}) VALUES ({lvals})"), ligne)
                    db.commit()
                except Exception as le:
                    db.rollback()
                    errors.append(str(le))
            return {
                "success": True, "action": "inserted_bulk",
                "data": {"created": piece},
                "lignes_ok": len(lignes) - len(errors),
                "errors": errors or None,
                "_source": DataSource.VPS_POSTGRES.value,
            }

        if method == "POST":
            if not payload:
                return {"success": False, "error": "Payload vide pour INSERT"}
            cols = ", ".join(payload.keys())
            vals = ", ".join([f":{k}" for k in payload.keys()])
            sql = f"INSERT INTO {schema}.{table} ({cols}) VALUES ({vals})"
            db.execute(text(sql), payload)
            db.commit()
            # Nomenclature : recalculer le PA de l'article composé
            if ep_key == "nomenclatures":
                ref = payload.get("NO_RefCompose") or payload.get("no_ref_compose")
                if ref:
                    _recalc_compose_price(ref)
                    db.commit()
            return {"success": True, "action": "inserted", "_source": DataSource.VPS_POSTGRES.value}

        elif method == "PUT":
            if not payload:
                return {"success": False, "error": "Payload vide pour UPDATE"}
            # Mise à jour bulk entête document (mobile envoie {entete:{…}, lignes:[…]})
            if ep_key == "documents" and "entete" in payload:
                entete = payload["entete"]
                sets   = ", ".join([f"{k} = :{k}" for k in entete.keys()])
                pk_val = url_id or entete.get("DO_Piece") or entete.get("do_piece")
                db.execute(text(f"UPDATE {schema}.f_docentete SET {sets} WHERE do_piece = :_pk_id"),
                           {**entete, "_pk_id": pk_val})
                db.commit()
                # Mise à jour lignes si fournies
                lignes = payload.get("lignes", [])
                errors = []
                for ligne in lignes:
                    try:
                        lsets = ", ".join([f"{k} = :{k}" for k in ligne.keys() if k != "DL_Ligne"])
                        lno   = ligne.get("DL_Ligne")
                        if lsets and lno:
                            db.execute(text(f"UPDATE {schema}.f_docligne SET {lsets} WHERE dl_no = :_dl_no"),
                                       {**ligne, "_dl_no": lno})
                            db.commit()
                    except Exception as le:
                        db.rollback()
                        errors.append(str(le))
                return {"success": True, "action": "updated_bulk", "errors": errors or None,
                        "_source": DataSource.VPS_POSTGRES.value}
            if pk_col and url_id:
                sets = ", ".join([f"{k} = :{k}" for k in payload.keys()])
                sql = f"UPDATE {schema}.{table} SET {sets} WHERE {pk_col} = :_pk_id"
                db.execute(text(sql), {**payload, "_pk_id": url_id})
            else:
                pk = list(payload.keys())[0]
                sets = ", ".join([f"{k} = :{k}" for k in payload.keys() if k != pk])
                sql = f"UPDATE {schema}.{table} SET {sets} WHERE {pk} = :{pk}"
                db.execute(text(sql), payload)
            db.commit()
            if ep_key == "nomenclatures":
                ref = payload.get("NO_RefCompose") or payload.get("no_ref_compose")
                if ref:
                    _recalc_compose_price(ref)
                    db.commit()
            return {"success": True, "action": "updated", "_source": DataSource.VPS_POSTGRES.value}

        elif method == "DELETE":
            # Pour nomenclatures : récupérer no_ref_compose avant suppression
            no_ref_compose_before_del = None
            if ep_key == "nomenclatures" and pk_col and url_id:
                row = db.execute(
                    text(f"SELECT no_ref_compose FROM {schema}.f_nomenclat WHERE n_no = :nno"),
                    {"nno": url_id}
                ).fetchone()
                no_ref_compose_before_del = row[0] if row else None

            if pk_col and url_id:
                sql = f"DELETE FROM {schema}.{table} WHERE {pk_col} = :_pk_id"
                db.execute(text(sql), {"_pk_id": url_id})
            elif payload:
                pk = list(payload.keys())[0]
                sql = f"DELETE FROM {schema}.{table} WHERE {pk} = :{pk}"
                db.execute(text(sql), payload)
            else:
                return {"success": False, "error": "Impossible d'identifier l'enregistrement à supprimer"}
            db.commit()
            if ep_key == "nomenclatures" and no_ref_compose_before_del:
                _recalc_compose_price(no_ref_compose_before_del)
                db.commit()
            return {"success": True, "action": "deleted", "_source": DataSource.VPS_POSTGRES.value}

        return {"success": False, "error": f"Méthode non supportée: {method}"}
    except Exception as e:
        logger.error(f"VPS write {method} {schema}.{table}: {e}")
        db.rollback()
        return {"success": False, "error": str(e)}


async def _fetch_from_vps(
    endpoint: str,
    params: dict,
    schema: str,
    db: Session,
    source: DataSource,
) -> dict:
    """
    Interroge le schéma PostgreSQL VPS dédié à la company.
    Même noms de tables que Sage (f_comptet, f_docentete…) en minuscules.
    """
    from sqlalchemy import text

    # Mapping endpoint → (table, colonnes avec aliases Sage uppercase)
    ENDPOINT_MAP = {
        "articles":     ("f_article",
            'ar_ref AS "AR_Ref", ar_design AS "AR_Design", '
            'ar_prixven AS "AR_PrixVen", ar_prixach AS "AR_PrixAch", '
            'ar_tva AS "AR_Tva", ar_suivi_stock AS "AR_SuiviStock", '
            'ar_codebarre AS "AR_CodeBarre", '
            'COALESCE(ar_type, 0) AS "AR_Type", '
            'ar_commentaire AS "AR_Commentaire"'),
        "familles":     ("f_famille",   'fa_code_famille AS "code", fa_intitule AS "intitule"'),
        "clients":      ("f_comptet",
            'ct_num AS "CT_Num", ct_intitule AS "CT_Intitule", ct_type AS "CT_Type", '
            'ct_telephone AS "CT_Telephone", ct_email AS "CT_Email", ct_ville AS "CT_Ville", '
            'ct_adresse AS "CT_Adresse", ct_complement AS "CT_Complement", ct_devise AS "CT_Devise"'),
        "fournisseurs": ("f_comptet",
            'ct_num AS "CT_Num", ct_intitule AS "CT_Intitule", ct_type AS "CT_Type", '
            'ct_telephone AS "CT_Telephone", ct_email AS "CT_Email", ct_ville AS "CT_Ville", '
            'ct_adresse AS "CT_Adresse", ct_complement AS "CT_Complement", ct_devise AS "CT_Devise"'),
        "documents":    ("f_docentete",
            'do_domaine AS "DO_Domaine", do_type AS "DO_Type", do_piece AS "DO_Piece", '
            'do_date AS "DO_Date", do_date_livr AS "DO_DateEcheance", '
            'ct_num AS "DO_Tiers", do_ref AS "DO_Ref", '
            'do_total_ht AS "DO_TotalHTNet", do_total_tva AS "DO_TotalTVA", '
            'do_total_ttc AS "DO_TotalTTCCalc", do_statut AS "DO_Statut"'),
        "lignes":       ("f_docligne",
            'dl_no AS "DL_No", do_piece AS "DO_Piece", do_type AS "DO_Type", '
            'do_domaine AS "DO_Domaine", ar_ref AS "AR_Ref", dl_design AS "DL_Design", '
            'dl_qte AS "DL_Qte", dl_prix_unitaire AS "DL_PrixUnitaire", '
            'dl_remise AS "DL_Remise", dl_remise AS "DL_Remise01REM_Valeur", '
            'dl_taxe1 AS "DL_Taxe1", dl_montant_ht AS "DL_MontantHT", '
            'dl_montant_ttc AS "DL_MontantTTC", de_no AS "DE_No"'),
        # Alias utilisé par le web (/sage-bridge/document_lignes)
        "document_lignes": ("f_docligne",
            'dl_no AS "DL_No", do_piece AS "DO_Piece", do_type AS "DO_Type", '
            'do_domaine AS "DO_Domaine", ar_ref AS "AR_Ref", dl_design AS "DL_Design", '
            'dl_qte AS "DL_Qte", dl_prix_unitaire AS "DL_PrixUnitaire", '
            'dl_remise AS "DL_Remise", dl_taxe1 AS "DL_Taxe1", '
            'dl_montant_ht AS "DL_MontantHT", dl_montant_ttc AS "DL_MontantTTC", '
            'de_no AS "DE_No"'),
        "stock":        ("f_artstock",
            'ar_ref AS "AR_Ref", de_no AS "DE_No", '
            'as_qte_sto AS "AS_QteSto", as_qte_res AS "AS_QteRes", as_qte_com AS "AS_QteCom"'),
        # as_pamp absent du schéma VPS — valorisation via f_article.ar_prixach
        "depots":       ("f_depot",     'de_no AS "DE_No", de_intitule AS "DE_Intitule", de_principal AS "DE_Principal"'),
        "reglements":   ("f_reglement",
            'rg_no AS "RG_No", ct_num AS "CT_Num", rg_date AS "RG_Date", '
            'rg_echeance AS "RG_Echeance", rg_montant_r AS "RG_MontantR", rg_montant_d AS "RG_MontantD", '
            'rg_mode AS "RG_Mode", rg_banque AS "RG_Banque", rg_reference AS "RG_Reference", '
            'rg_piece AS "RG_Piece", jo_num AS "JO_Num", rg_sens AS "RG_Sens", '
            'rg_lettrage AS "RG_Lettrage", rg_valide AS "RG_Valide", ec_no_lie AS "EC_No_Lie", '
            'created_at AS "created_at"'),
        "ecritures":    ("f_ecriturec",
            'ec_no AS "EC_No", jo_num AS "JO_Num", ec_piece AS "EC_Piece", '
            'ec_date AS "EC_Date", ct_num AS "CT_Num", cg_num AS "CG_Num", '
            'ec_libelle AS "EC_Libelle", ec_debit AS "EC_Debit", ec_credit AS "EC_Credit", '
            'ec_sens AS "EC_Sens", ec_lettrage AS "EC_Lettrage", ec_valide AS "EC_Valide", '
            'ec_origine AS "EC_Origine", created_at AS "created_at"'),
        "depenses":     ("f_depense",
            'dep_no AS "DEP_No", dep_date AS "DEP_Date", dep_libelle AS "DEP_Libelle", '
            'dep_montant AS "DEP_Montant", dep_tva AS "DEP_Tva", dep_montant_ttc AS "DEP_MontantTTC", '
            'dep_categorie AS "DEP_Categorie", dep_compte AS "DEP_Compte", '
            'dep_beneficiaire AS "DEP_Beneficiaire", dep_mode AS "DEP_Mode", '
            'dep_banque AS "DEP_Banque", dep_reference AS "DEP_Reference", '
            'jo_num AS "JO_Num", dep_valide AS "DEP_Valide", created_at AS "created_at"'),
        "journaux":     ("f_journal",
            'jo_num AS "JO_Num", jo_intitule AS "JO_Intitule", '
            'jo_type AS "JO_Type", jo_compte_ctr AS "JO_CompteCtr", jo_actif AS "JO_Actif"'),
        "compte_general": ("f_compte_general",
            'cg_num AS "CG_Num", cg_intitule AS "CG_Intitule", cg_classe AS "CG_Classe", '
            'cg_type AS "CG_Type", cg_nature AS "CG_Nature", cg_actif AS "CG_Actif"'),
        "balance_agee_clients":    ("f_docentete", ""),  # sentinel — SQL spécial ci-dessous
        "balance_agee_clients_v2": ("f_reglement",  ""),  # placeholder for special query
        "echeances_cheques":    ("f_reglement", ""),  # chèques en portefeuille
        # Endpoints spéciaux : SQL personnalisé dans le bloc try ci-dessous
        # Sentinel vide pour passer le check ENDPOINT_MAP sans early-return
        "grand_livre":      ("f_ecriturec", ""),
        "grand-livre":      ("f_ecriturec", ""),
        "balance_comptes":  ("f_ecriturec", ""),
        "balance":          ("f_ecriturec", ""),
        "journal_comptes":      ("f_ecriturec", ""),
        "journal_detail":         ("f_ecriturec", ""),
        "journal_comptable":      ("f_ecriturec", ""),
        "ecritures_non_lettrees": ("f_ecriturec", ""),
        "reglements_detail": ("f_reglement", ""),
        "top_clients":      ("f_comptet",   ""),
        "top_fournisseurs": ("f_comptet",   ""),
        "balance_clients":  ("f_comptet",   ""),
        "balance_fournisseurs": ("f_comptet", ""),
        "impayes_clients":  ("f_docentete", ""),
        # Info article enrichie (prix + TVA) — utilisé par DocumentEditModal
        "article_info":         ("f_article",     ""),
        # Alertes stock
        "alertes_rupture":      ("f_artstock",    ""),
        # Lettrage comptable
        "lettrage":             ("f_ecriturec",   ""),
        # Dashboard agrégé
        "dashboard_stats":      ("f_docentete",   ""),
        # CA & Marges
        "ca_mensuel":           ("f_docentete",   ""),
        "ca_compare":           ("f_docentete",   ""),
        "ca_trimestriel":       ("f_docentete",   ""),
        "panier_moyen":         ("f_docentete",   ""),
        # Clients
        "clients_dormants":     ("f_docentete",   ""),
        # Trésorerie
        "reglements_clients":   ("f_reglement",   ""),
        "paiements_fournisseurs": ("f_reglement", ""),
        "reglements_par_mode":  ("f_reglement",   ""),
        "evolution_tresorerie": ("f_reglement",   ""),
        "bfr":                  ("f_comptet",     ""),
        # Pipeline
        "devis_perdus":         ("f_docentete",   ""),
        # Articles
        "top_articles":         ("f_docligne",    ""),
        "marge_par_article":    ("f_docligne",    ""),
        "marge_par_document":   ("f_docligne",    ""),
        "marges_documents":     ("f_docligne",    ""),
        "marge_par_famille":    ("f_docligne",    ""),
        "articles_marge_negative": ("f_docligne", ""),
        "rentabilite_commercial":   ("f_docligne", ""),
        # Gescom Analytics
        "abc_clients":             ("f_docentete", ""),
        "anciennete_clients":      ("f_docentete", ""),
        "frequence_achat":         ("f_docentete", ""),
        "fidelite_clients":        ("f_docentete", ""),
        "marge_clients":           ("f_docligne",  ""),
        "rotation_stock":          ("f_article",   ""),
        "top_flop_articles":       ("f_docligne",  ""),
        "abc_articles":            ("f_docligne",  ""),
        "articles_sans_mouvement": ("f_article",   ""),
        "pipeline_conversion":     ("f_docentete", ""),
        "delai_conversion":        ("f_docentete", ""),
        "perf_vendeurs":           ("f_docentete", ""),
        "saisonnalite":            ("f_docentete", ""),
        # Immobilisations
        "immobilisations":      ("f_depense",     ""),
        # Caisse / POS
        "tickets_jour":         ("f_docentete",   ""),
        "caisses":              ("f_docentete",   ""),
        "clotures_caisse":      ("f_docentete",   ""),
        # Stock / Inventaire
        "inventaire":           ("f_artstock",    ""),
        # Synthèse financière / P&L
        "synthese_financiere":  ("f_docentete",   ""),
        "compte_pnl":           ("f_ecriturec",   ""),
        # Comptabilité Avancée
        "bilan_simplifie":         ("f_docentete", ""),
        "sig":                     ("f_docentete", ""),
        "tva_detaillee":           ("f_docligne",  ""),
        "declaration_tva":         ("f_docligne",  ""),
        "tva_par_journal":         ("f_ecriturec", ""),
        "flux_tresorerie":         ("f_reglement", ""),
        "ratios_financiers":       ("f_docentete", ""),
        "controle_equilibre":      ("f_ecriturec", ""),
        "charges_section":         ("f_docligne",  ""),
        "resultat_analytique":     ("f_docligne",  ""),
        "echeancier_global":       ("f_docentete", ""),
        "balance_agee_frs":        ("f_docentete", ""),
        "etat_lettrage":           ("f_ecriturec", ""),
        "comptes_sans_mvt":        ("f_compte_general", ""),
        "depassement_encours":     ("f_comptet",   ""),
        # Tiers
        "collaborateurs": ("f_collaborateur",
            'co_no AS "CO_No", co_nom AS "CO_Nom", co_prenom AS "CO_Prenom", '
            'co_fonction AS "CO_Fonction", co_telephone AS "CO_Telephone", '
            'co_email AS "CO_EMail", co_actif AS "CO_Actif"'),
        # Catalogue
        "taux-tva":     ("f_taxe",
            'ta_code AS "TA_Code", ta_intitule AS "TA_Intitule", '
            'ta_taux AS "TA_Taux", ta_sens AS "TA_Sens", '
            'ta_compte_collecte AS "TA_CompteCollecte", ta_compte_deductible AS "TA_CompteDeductible"'),
        "conditionnements": ("f_condition",
            'ec_no AS "EC_No", ec_intitule AS "EC_Intitule", ec_quantite AS "EC_Quantite"'),
        "nomenclatures": ("f_nomenclat",
            'n_no AS "N_No", no_ref_compose AS "NO_RefCompose", no_ref_composant AS "NO_RefComposant", '
            'no_qte AS "NO_Qte", no_type AS "NO_Type"'),
        "unites-vente": ("f_unitevente",
            'u_intitule AS "U_Intitule", u_coeff AS "U_Coeff"'),
        # Stock mouvements
        "mouvements_stock": ("f_artstockmouv",
            'am_id AS "AM_Id", ar_ref AS "AR_Ref", de_no AS "DE_No", '
            'am_mouvement AS "AM_Mouvement", am_qte AS "AM_Qte", '
            'am_prix_unit AS "AM_PrixUnit", do_piece AS "DO_Piece", '
            'am_date AS "AM_Date", am_commentaire AS "AM_Commentaire"'),
        # Stock valorisé / financier (vue JOIN f_artstock + f_article)
        "stock_valorise": ("f_artstock",
            'a.ar_ref AS "AR_Ref", a.ar_design AS "AR_Design", s.de_no AS "DE_No", '
            's.as_qte_sto AS "AS_QteSto", a.ar_prixven AS "AR_PrixVen", '
            'ROUND(s.as_qte_sto * a.ar_prixven, 2) AS "valeur_vente"'),
        "stock_financier": ("f_artstock",
            'a.ar_ref AS "AR_Ref", a.ar_design AS "AR_Design", s.de_no AS "DE_No", '
            's.as_qte_sto AS "AS_QteSto", a.ar_prixach AS "AS_Pamp", '
            'ROUND(s.as_qte_sto * a.ar_prixach, 2) AS "valeur_achat"'),
    }

    # Normaliser l'endpoint (prendre la dernière partie du path)
    ep_key = endpoint.split("/")[-1].lower().strip()
    # SECURITY: valider le format de la clé endpoint
    if not _EP_KEY_RE.match(ep_key):
        return {"success": False, "error": f"Endpoint invalide: {ep_key!r}", "items": [], "total": 0, "_source": source.value}

    # clients/fournisseurs : filtre sur ct_type
    ct_filter = ""
    if ep_key == "clients":
        ct_filter = "WHERE ct_type = 0"
    elif ep_key == "fournisseurs":
        ct_filter = "WHERE ct_type = 1"

    mapping = ENDPOINT_MAP.get(ep_key)
    if not mapping:
        return {
            "success": False,
            "error": f"Endpoint VPS non mappé: {ep_key}",
            "items": [], "total": 0,
            "_source": source.value,
        }

    table, cols = mapping
    try:
        _req_limit = int(params.get("limit", 500))
        # Si VPS_MAX_LIMIT=0 → illimité ; sinon cap au max configuré
        limit  = _req_limit if _MAX_LIMIT == 0 else min(_req_limit, _MAX_LIMIT)
        offset = max(0, int(params.get("offset", 0)))
    except (ValueError, TypeError):
        limit, offset = 500, 0
    piece  = params.get("piece")

    # Filtre WHERE
    where_parts = []
    bind: dict = {"limit": limit, "offset": offset}
    if ct_filter:
        where_parts.append(ct_filter.replace("WHERE ", ""))
    if piece and ep_key in ("documents", "lignes", "document_lignes"):
        where_parts.append("do_piece = :piece")
        bind["piece"] = piece
    # Filtres supplémentaires documents
    if ep_key == "documents":
        domaine = params.get("domaine")
        type_doc = params.get("type_doc")
        tiers = params.get("tiers")
        search = params.get("search")
        if domaine is not None:
            where_parts.append("do_domaine = :domaine")
            bind["domaine"] = int(domaine)
        if type_doc is not None:
            where_parts.append("do_type = :type_doc")
            bind["type_doc"] = int(type_doc)
        if tiers:
            where_parts.append("ct_num ILIKE :tiers")
            bind["tiers"] = f"%{tiers}%"
        if search:
            where_parts.append("(do_piece ILIKE :search OR ct_num ILIKE :search OR do_ref ILIKE :search)")
            bind["search"] = f"%{search}%"
        d_deb = params.get("date_debut")
        d_fin = params.get("date_fin")
        if d_deb:
            where_parts.append("do_date >= :doc_d_deb")
            bind["doc_d_deb"] = _safe_date(d_deb, "1900-01-01")
        if d_fin:
            where_parts.append("do_date <= :doc_d_fin")
            bind["doc_d_fin"] = _safe_date(d_fin, "2099-12-31")
    # Filtres articles
    if ep_key == "articles":
        barcode = params.get("barcode")
        search  = params.get("search")
        if barcode:
            where_parts.append("ar_codebarre = :barcode")
            bind["barcode"] = barcode
        elif search:
            where_parts.append("(ar_ref ILIKE :search OR ar_design ILIKE :search OR ar_codebarre ILIKE :search)")
            bind["search"] = f"%{search}%"
    # Filtres clients/fournisseurs
    if ep_key in ("clients", "fournisseurs"):
        search = params.get("search")
        if search:
            where_parts.append("(ct_num ILIKE :search OR ct_intitule ILIKE :search)")
            bind["search"] = f"%{search}%"

    # Filtres nomenclatures — filtre par article composé
    if ep_key == "nomenclatures":
        no_ref_compose = params.get("no_ref_compose") or params.get("compose")
        if no_ref_compose:
            where_parts.append("no_ref_compose = :no_ref_compose")
            bind["no_ref_compose"] = no_ref_compose
        search = params.get("search")
        if search:
            where_parts.append("(no_ref_compose ILIKE :search OR no_ref_composant ILIKE :search)")
            bind["search"] = f"%{search}%"

    # Filtres taux-tva
    if ep_key == "taux-tva":
        search = params.get("search")
        if search:
            where_parts.append("(ta_code ILIKE :search OR ta_intitule ILIKE :search)")
            bind["search"] = f"%{search}%"
    # Filtres collaborateurs
    if ep_key == "collaborateurs":
        search = params.get("search")
        if search:
            where_parts.append("(co_nom ILIKE :search OR co_prenom ILIKE :search OR co_fonction ILIKE :search)")
            bind["search"] = f"%{search}%"

    # Filtres mouvements_stock
    if ep_key == "mouvements_stock":
        mv_type = params.get("type")
        if mv_type == "entree":
            where_parts.append("am_mouvement = 1")
        elif mv_type == "sortie":
            where_parts.append("am_mouvement = 2")
        elif mv_type == "transfert":
            where_parts.append("am_mouvement = 3")
        d_deb = params.get("date_debut")
        d_fin = params.get("date_fin")
        if d_deb:
            where_parts.append("do_date >= :ms_d_deb")
            bind["ms_d_deb"] = _safe_date(d_deb, "1900-01-01")
        if d_fin:
            where_parts.append("do_date <= :ms_d_fin")
            bind["ms_d_fin"] = _safe_date(d_fin, "2099-12-31")

    # Filtres règlements
    if ep_key == "reglements":
        sens = params.get("sens") or params.get("rg_sens")
        ct   = params.get("ct_num") or params.get("tiers")
        d_deb = params.get("date_debut")
        d_fin = params.get("date_fin")
        jo    = params.get("jo_num")
        search = params.get("search")
        if sens is not None:
            where_parts.append("rg_sens = :rg_sens")
            bind["rg_sens"] = int(sens)
        if ct:
            where_parts.append("ct_num ILIKE :ct_num")
            bind["ct_num"] = f"%{ct}%"
        if d_deb:
            where_parts.append("rg_date >= :d_deb")
            bind["d_deb"] = d_deb
        if d_fin:
            where_parts.append("rg_date <= :d_fin")
            bind["d_fin"] = d_fin
        if jo:
            where_parts.append("jo_num = :jo_num")
            bind["jo_num"] = jo
        if search:
            where_parts.append("(ct_num ILIKE :search OR rg_reference ILIKE :search OR rg_piece ILIKE :search)")
            bind["search"] = f"%{search}%"

    # Filtres écritures comptables
    if ep_key == "ecritures":
        jo    = params.get("jo_num")
        cg    = params.get("cg_num") or params.get("compte")
        ct    = params.get("ct_num")
        d_deb = params.get("date_debut")
        d_fin = params.get("date_fin")
        orig  = params.get("origine")
        search = params.get("search")
        if jo:
            where_parts.append("jo_num = :jo_num_ec")
            bind["jo_num_ec"] = jo
        if cg:
            where_parts.append("cg_num LIKE :cg_num")
            bind["cg_num"] = f"{cg}%"
        if ct:
            where_parts.append("ct_num = :ct_num_ec")
            bind["ct_num_ec"] = ct
        if d_deb:
            where_parts.append("ec_date >= :ec_d_deb")
            bind["ec_d_deb"] = d_deb
        if d_fin:
            where_parts.append("ec_date <= :ec_d_fin")
            bind["ec_d_fin"] = d_fin
        if orig:
            where_parts.append("ec_origine = :ec_origine")
            bind["ec_origine"] = orig.upper()
        if search:
            where_parts.append("(ec_libelle ILIKE :search OR ec_piece ILIKE :search OR cg_num ILIKE :search)")
            bind["search"] = f"%{search}%"

    # Filtres dépenses
    if ep_key == "depenses":
        cat   = params.get("categorie")
        d_deb = params.get("date_debut")
        d_fin = params.get("date_fin")
        search = params.get("search")
        if cat:
            where_parts.append("dep_categorie ILIKE :dep_cat")
            bind["dep_cat"] = f"%{cat}%"
        if d_deb:
            where_parts.append("dep_date >= :dep_d_deb")
            bind["dep_d_deb"] = d_deb
        if d_fin:
            where_parts.append("dep_date <= :dep_d_fin")
            bind["dep_d_fin"] = d_fin
        if search:
            where_parts.append("(dep_libelle ILIKE :search OR dep_beneficiaire ILIKE :search OR dep_reference ILIKE :search)")
            bind["search"] = f"%{search}%"

    where_clause = ("WHERE " + " AND ".join(where_parts)) if where_parts else ""

    try:
        # ── Requêtes spéciales avec JOIN ────────────────────────────────────────
        if ep_key == "stock_valorise":
            search = params.get("search", "")
            sql = (
                f"SELECT a.ar_ref AS reference, a.ar_design AS designation, "
                f"COALESCE(d.de_intitule,'') AS depot, "
                f"COALESCE(s.as_qte_sto,0) AS quantite, "
                f"COALESCE(a.ar_prixven,0) AS prix_vente, "
                f"ROUND(COALESCE(s.as_qte_sto,0)*COALESCE(a.ar_prixven,0),2) AS valeur_vente "
                f"FROM {schema}.f_artstock s "
                f"JOIN {schema}.f_article a ON a.ar_ref = s.ar_ref "
                f"LEFT JOIN {schema}.f_depot d ON d.de_no = s.de_no "
                f"{'WHERE (a.ar_ref ILIKE :sv_search OR a.ar_design ILIKE :sv_search) ' if search else ''}"
                f"ORDER BY a.ar_ref LIMIT :limit OFFSET :offset"
            )
            if search:
                bind["sv_search"] = f"%{search}%"
        elif ep_key == "stock_financier":
            search = params.get("search", "")
            sql = (
                f"SELECT a.ar_ref AS reference, a.ar_design AS designation, "
                f"COALESCE(d.de_intitule,'') AS depot, "
                f"COALESCE(s.as_qte_sto,0) AS quantite, "
                f"COALESCE(a.ar_prixach,0) AS prix_achat, "
                f"ROUND(COALESCE(s.as_qte_sto,0)*COALESCE(a.ar_prixach,0),2) AS valeur_achat "
                f"FROM {schema}.f_artstock s "
                f"JOIN {schema}.f_article a ON a.ar_ref = s.ar_ref "
                f"LEFT JOIN {schema}.f_depot d ON d.de_no = s.de_no "
                f"{'WHERE (a.ar_ref ILIKE :sf2_search OR a.ar_design ILIKE :sf2_search) ' if search else ''}"
                f"ORDER BY a.ar_ref LIMIT :limit OFFSET :offset"
            )
            if search:
                bind["sf2_search"] = f"%{search}%"
        # ── Documents (clés lowercase bridge-compat + JOIN nom_tiers) ────────────
        elif ep_key == "documents":
            w_parts = []
            if "domaine" in bind:
                w_parts.append("d.do_domaine = :domaine")
            if "type_doc" in bind:
                w_parts.append("d.do_type = :type_doc")
            if "piece" in bind:
                w_parts.append("d.do_piece = :piece")
            if "tiers" in bind:
                w_parts.append("d.ct_num ILIKE :tiers")
            if "search" in bind:
                w_parts.append("(d.do_piece ILIKE :search OR d.ct_num ILIKE :search OR COALESCE(d.do_ref,'') ILIKE :search)")
            # Filtres date (ajoutés à bind par la section générique ci-dessus)
            if "doc_d_deb" in bind:
                w_parts.append("d.do_date >= :doc_d_deb")
            if "doc_d_fin" in bind:
                w_parts.append("d.do_date <= :doc_d_fin")
            doc_where = ("WHERE " + " AND ".join(w_parts)) if w_parts else ""
            sql = (
                f"SELECT d.do_piece AS piece, "
                f"TO_CHAR(d.do_date, 'DD/MM/YYYY') AS date, "
                f"d.ct_num AS tiers, COALESCE(c.ct_intitule, d.ct_num) AS nom_tiers, "
                f"d.do_type AS type_doc, d.do_domaine AS domaine, "
                f"COALESCE(d.do_ref, '') AS reference, "
                f"COALESCE(d.do_total_ht, 0) AS total_ht, "
                f"COALESCE(d.do_total_ttc, 0) AS total_ttc, "
                f"CASE WHEN COALESCE(d.do_statut, 0) = 1 THEN 'Validé' ELSE 'En cours' END AS statut "
                f"FROM {schema}.f_docentete d "
                f"LEFT JOIN {schema}.f_comptet c ON c.ct_num = d.ct_num "
                f"{doc_where} "
                f"ORDER BY d.do_date DESC, d.do_piece DESC "
                f"LIMIT :limit OFFSET :offset"
            )
        # ── Balance clients (agrégé depuis documents vente) ─────────────────────
        elif ep_key == "balance_clients":
            _bc_s = params.get("search", "")
            _bc_w = "AND (c.ct_num ILIKE :bc_s OR c.ct_intitule ILIKE :bc_s) " if _bc_s else ""
            if _bc_s: bind["bc_s"] = f"%{_bc_s}%"
            sql = (
                f"SELECT c.ct_num AS code, c.ct_intitule AS nom, "
                f"COALESCE(SUM(CASE WHEN d.do_type IN (6,7) THEN d.do_total_ttc ELSE 0 END),0) AS total_debit, "
                f"COALESCE(SUM(CASE WHEN d.do_type = 5 THEN d.do_total_ttc ELSE 0 END),0) AS total_credit, "
                f"COALESCE(SUM(CASE WHEN d.do_type IN (6,7) THEN d.do_total_ttc "
                f"WHEN d.do_type = 5 THEN -d.do_total_ttc ELSE 0 END),0) AS solde "
                f"FROM {schema}.f_comptet c "
                f"LEFT JOIN {schema}.f_docentete d ON d.ct_num = c.ct_num AND d.do_domaine = 0 "
                f"WHERE c.ct_type = 0 {_bc_w}"
                f"GROUP BY c.ct_num, c.ct_intitule "
                f"ORDER BY solde DESC LIMIT :limit OFFSET :offset"
            )
        elif ep_key == "balance_fournisseurs":
            _bf_s = params.get("search", "")
            _bf_w = "AND (c.ct_num ILIKE :bf_s OR c.ct_intitule ILIKE :bf_s) " if _bf_s else ""
            if _bf_s: bind["bf_s"] = f"%{_bf_s}%"
            sql = (
                f"SELECT c.ct_num AS code, c.ct_intitule AS nom, "
                f"COALESCE(SUM(CASE WHEN d.do_type = 16 THEN d.do_total_ttc ELSE 0 END),0) AS total_debit, "
                f"COALESCE(SUM(CASE WHEN d.do_type = 15 THEN d.do_total_ttc ELSE 0 END),0) AS total_credit, "
                f"COALESCE(SUM(CASE WHEN d.do_type = 16 THEN d.do_total_ttc "
                f"WHEN d.do_type = 15 THEN -d.do_total_ttc ELSE 0 END),0) AS solde "
                f"FROM {schema}.f_comptet c "
                f"LEFT JOIN {schema}.f_docentete d ON d.ct_num = c.ct_num AND d.do_domaine = 1 "
                f"WHERE c.ct_type = 1 {_bf_w}"
                f"GROUP BY c.ct_num, c.ct_intitule "
                f"ORDER BY solde DESC LIMIT :limit OFFSET :offset"
            )
        elif ep_key == "top_clients":
            _tc_s = params.get("search", "")
            _tc_w = "AND (c.ct_num ILIKE :tc_s OR c.ct_intitule ILIKE :tc_s) " if _tc_s else ""
            if _tc_s: bind["tc_s"] = f"%{_tc_s}%"
            sql = (
                f"SELECT c.ct_num AS code, c.ct_intitule AS client, c.ct_ville AS ville, "
                f"COUNT(d.do_piece) AS nb_factures, "
                f"COALESCE(SUM(d.do_total_ht),0) AS total_ht, "
                f"COALESCE(SUM(d.do_total_ttc),0) AS total_ttc "
                f"FROM {schema}.f_comptet c "
                f"JOIN {schema}.f_docentete d ON d.ct_num = c.ct_num AND d.do_domaine = 0 AND d.do_type IN (6,7) "
                f"WHERE c.ct_type = 0 {_tc_w}"
                f"GROUP BY c.ct_num, c.ct_intitule, c.ct_ville "
                f"ORDER BY total_ttc DESC LIMIT :limit OFFSET :offset"
            )
        elif ep_key == "top_fournisseurs":
            _tf_s = params.get("search", "")
            _tf_w = "AND (c.ct_num ILIKE :tf_s OR c.ct_intitule ILIKE :tf_s) " if _tf_s else ""
            if _tf_s: bind["tf_s"] = f"%{_tf_s}%"
            sql = (
                f"SELECT c.ct_num AS code, c.ct_intitule AS fournisseur, "
                f"COUNT(d.do_piece) AS nb_factures, "
                f"COALESCE(SUM(d.do_total_ht),0) AS total_ht, "
                f"COALESCE(SUM(d.do_total_ttc),0) AS total_ttc "
                f"FROM {schema}.f_comptet c "
                f"JOIN {schema}.f_docentete d ON d.ct_num = c.ct_num AND d.do_domaine = 1 AND d.do_type IN (16,17) "
                f"WHERE c.ct_type = 1 {_tf_w}"
                f"GROUP BY c.ct_num, c.ct_intitule "
                f"ORDER BY total_ttc DESC LIMIT :limit OFFSET :offset"
            )
        # ── Grand Livre (mouvements par compte) ─────────────────────────────────
        elif ep_key == "grand-livre" or ep_key == "grand_livre":
            cg = params.get("cg_num") or params.get("compte", "")
            gl_search = params.get("search", "")
            d_deb = _safe_date(params.get("date_debut", ""), "1900-01-01")
            d_fin = _safe_date(params.get("date_fin", ""), "2099-12-31")
            _gl_sw = "AND (cg_num ILIKE :gl_s OR ec_libelle ILIKE :gl_s OR ec_piece ILIKE :gl_s) " if gl_search else ""
            sql = (
                f"SELECT ec_no, jo_num AS journal, ec_piece AS piece, "
                f"ec_date AS date, ct_num AS tiers, cg_num AS compte, ec_libelle AS libelle, "
                f"ec_debit AS debit, ec_credit AS credit, "
                f"(ec_debit - ec_credit) AS solde_mouv, "
                f"SUM(ec_debit - ec_credit) OVER (PARTITION BY cg_num ORDER BY ec_date, ec_no) AS solde_cumul, "
                f"SUM(ec_debit - ec_credit) OVER (PARTITION BY cg_num ORDER BY ec_date, ec_no) AS solde "
                f"FROM {schema}.f_ecriturec "
                f"WHERE ec_date BETWEEN :gl_d_deb AND :gl_d_fin "
                f"{'AND cg_num LIKE :gl_cg ' if cg else ''}"
                f"{_gl_sw}"
                f"ORDER BY cg_num, ec_date, ec_no "
                f"LIMIT :limit OFFSET :offset"
            )
            bind["gl_d_deb"] = d_deb
            bind["gl_d_fin"] = d_fin
            if cg:
                bind["gl_cg"] = f"{cg}%"
            if gl_search:
                bind["gl_s"] = f"%{gl_search}%"
        # ── Balance des Comptes ──────────────────────────────────────────────────
        elif ep_key == "balance" or ep_key == "balance_comptes":
            d_deb = _safe_date(params.get("date_debut", ""), "1900-01-01")
            d_fin = _safe_date(params.get("date_fin", ""), "2099-12-31")
            classe = params.get("classe")  # filtre optionnel classe 1-9
            bal_search = params.get("search", "")
            _bal_sw = "AND (e.cg_num ILIKE :bal_s OR COALESCE(c.cg_intitule,'') ILIKE :bal_s) " if bal_search else ""
            sql = (
                f"SELECT e.cg_num AS compte, COALESCE(c.cg_intitule, e.cg_num) AS intitule, "
                f"COALESCE(c.cg_intitule, e.cg_num) AS cg_intitule, "
                f"CASE WHEN e.cg_num ~ '^[0-9]' THEN CAST(LEFT(e.cg_num,1) AS INTEGER) ELSE NULL END AS classe, "
                f"COALESCE(SUM(e.ec_debit),0) AS total_debit, "
                f"COALESCE(SUM(e.ec_credit),0) AS total_credit, "
                f"COALESCE(SUM(e.ec_debit),0) - COALESCE(SUM(e.ec_credit),0) AS solde "
                f"FROM {schema}.f_ecriturec e "
                f"LEFT JOIN {schema}.f_compte_general c ON c.cg_num = e.cg_num "
                f"WHERE e.ec_date BETWEEN :bal_d_deb AND :bal_d_fin "
                f"{_build_classe_filter(classe)}"
                f"{_bal_sw}"
                f"GROUP BY e.cg_num, c.cg_intitule "
                f"ORDER BY e.cg_num "
                f"LIMIT :limit OFFSET :offset"
            )
            bind["bal_d_deb"] = d_deb
            bind["bal_d_fin"] = d_fin
            if classe:
                for i, ch in enumerate(set(str(classe))):
                    bind[f"bal_cl_{i}"] = ch
            if bal_search:
                bind["bal_s"] = f"%{bal_search}%"
        # ── Journal comptable (totaux par journal et période) ───────────────────
        elif ep_key in ("journal_comptes", "journal_detail", "journal_comptable"):
            jo_num = params.get("jo_num", "")
            d_deb = _safe_date(params.get("date_debut", ""), "1900-01-01")
            d_fin = _safe_date(params.get("date_fin", ""), "2099-12-31")
            sql = (
                f"SELECT e.ec_no, e.jo_num, e.ec_piece, e.ec_date, e.ct_num, e.cg_num, "
                f"e.ec_libelle, e.ec_debit, e.ec_credit, e.ec_sens, e.ec_lettrage, e.ec_origine "
                f"FROM {schema}.f_ecriturec e "
                f"WHERE e.ec_date BETWEEN :jd_d_deb AND :jd_d_fin "
                f"{'AND e.jo_num = :jd_jo ' if jo_num else ''}"
                f"ORDER BY e.jo_num, e.ec_date, e.ec_no "
                f"LIMIT :limit OFFSET :offset"
            )
            bind["jd_d_deb"] = d_deb
            bind["jd_d_fin"] = d_fin
            if jo_num:
                bind["jd_jo"] = jo_num
        # ── Écritures non lettrées ───────────────────────────────────────────────
        elif ep_key == "ecritures_non_lettrees":
            d_deb = _safe_date(params.get("date_debut", ""), "1900-01-01")
            d_fin = _safe_date(params.get("date_fin", ""), "2099-12-31")
            cg = params.get("cg_num") or params.get("compte", "")
            sql = (
                f"SELECT ec_no, jo_num, ec_piece, ec_date, ct_num, cg_num, "
                f"ec_libelle, ec_debit, ec_credit, ec_sens "
                f"FROM {schema}.f_ecriturec "
                f"WHERE (ec_lettrage IS NULL OR ec_lettrage = '') "
                f"AND ec_date BETWEEN :enl_d_deb AND :enl_d_fin "
                f"{'AND cg_num LIKE :enl_cg ' if cg else ''}"
                f"ORDER BY ec_date DESC, ec_no DESC "
                f"LIMIT :limit OFFSET :offset"
            )
            bind["enl_d_deb"] = d_deb
            bind["enl_d_fin"] = d_fin
            if cg:
                bind["enl_cg"] = f"{cg}%"
        # ── Règlements avec infos tiers (JOIN) ──────────────────────────────────
        elif ep_key == "reglements_detail":
            d_deb = _safe_date(params.get("date_debut", ""), "1900-01-01")
            d_fin = _safe_date(params.get("date_fin", ""), "2099-12-31")
            sens  = params.get("sens")
            sql = (
                f"SELECT r.rg_no, r.ct_num, c.ct_intitule AS ct_nom, "
                f"r.rg_date, r.rg_echeance, r.rg_montant_r, r.rg_montant_d, "
                f"r.rg_mode, r.rg_banque, r.rg_reference, r.rg_piece, "
                f"r.jo_num, r.rg_sens, r.rg_lettrage, r.rg_valide "
                f"FROM {schema}.f_reglement r "
                f"LEFT JOIN {schema}.f_comptet c ON c.ct_num = r.ct_num "
                f"WHERE r.rg_date BETWEEN :rgd_d_deb AND :rgd_d_fin "
                f"{'AND r.rg_sens = :rgd_sens ' if sens is not None else ''}"
                f"ORDER BY r.rg_date DESC, r.rg_no DESC "
                f"LIMIT :limit OFFSET :offset"
            )
            bind["rgd_d_deb"] = d_deb
            bind["rgd_d_fin"] = d_fin
            if sens is not None:
                try:
                    bind["rgd_sens"] = int(sens)
                except (ValueError, TypeError):
                    pass
        # ── Balance âgée clients (agrégée par client avec tranches) ────────────
        elif ep_key == "balance_agee_clients":
            sql = (
                f"SELECT d.ct_num AS code, c.ct_intitule AS nom, "
                f"COALESCE(SUM(CASE WHEN (CURRENT_DATE - d.do_date::date) BETWEEN 0 AND 30 THEN d.do_total_ttc ELSE 0 END),0) AS tranche_0_30, "
                f"COALESCE(SUM(CASE WHEN (CURRENT_DATE - d.do_date::date) BETWEEN 31 AND 60 THEN d.do_total_ttc ELSE 0 END),0) AS tranche_31_60, "
                f"COALESCE(SUM(CASE WHEN (CURRENT_DATE - d.do_date::date) BETWEEN 61 AND 90 THEN d.do_total_ttc ELSE 0 END),0) AS tranche_61_90, "
                f"COALESCE(SUM(CASE WHEN (CURRENT_DATE - d.do_date::date) > 90 THEN d.do_total_ttc ELSE 0 END),0) AS tranche_90_plus, "
                f"COALESCE(SUM(d.do_total_ttc),0) AS total "
                f"FROM {schema}.f_docentete d "
                f"JOIN {schema}.f_comptet c ON c.ct_num = d.ct_num "
                f"WHERE d.do_domaine = 0 AND d.do_type IN (6,7) AND d.do_statut = 0 "
                f"GROUP BY d.ct_num, c.ct_intitule HAVING SUM(d.do_total_ttc) > 0 "
                f"ORDER BY total DESC LIMIT :limit OFFSET :offset"
            )
        # ── Impâyés clients (détail par document) ─────────────────────────
        elif ep_key == "impayes_clients":
            imp_search = params.get("search", "")
            _imp_w = (
                f"AND (d.ct_num ILIKE :imp_s OR COALESCE(c.ct_intitule,'') ILIKE :imp_s "
                f"OR d.do_piece ILIKE :imp_s) "
            ) if imp_search else ""
            sql = (
                f"SELECT d.ct_num AS code, d.ct_num AS \"CT_Num\", "
                f"COALESCE(c.ct_intitule, d.ct_num) AS client, "
                f"COALESCE(c.ct_intitule, d.ct_num) AS \"CT_Intitule\", "
                f"d.do_piece AS document, d.do_date AS date, "
                f"ROUND(COALESCE(d.do_total_ttc,0),2) AS montant, "
                f"ROUND(COALESCE(d.do_total_ttc,0),2) AS \"Montant\", "
                f"0 AS regle, "
                f"ROUND(COALESCE(d.do_total_ttc,0),2) AS impaye, "
                f"GREATEST(0, (CURRENT_DATE - d.do_date::date)::int) AS jours_retard "
                f"FROM {schema}.f_docentete d "
                f"JOIN {schema}.f_comptet c ON c.ct_num = d.ct_num "
                f"WHERE d.do_domaine = 0 AND d.do_type IN (6,7) AND d.do_statut = 0 "
                f"{_imp_w}"
                f"ORDER BY jours_retard DESC LIMIT :limit OFFSET :offset"
            )
            if imp_search:
                bind["imp_s"] = f"%{imp_search}%"
        # ── Alertes Rupture Stock ────────────────────────────────────────
        elif ep_key == "article_info":
            ar_ref_p = params.get("ar_ref", "")
            sql = (
                f"SELECT a.ar_ref AS reference, a.ar_design AS libelle, "
                f"a.ar_prixven AS prix_vente, a.ar_prixach AS prix_achat, "
                f"COALESCE(t.ta_taux, a.ar_tva, 0) AS tva_taux, "
                f"0 AS prix_est_ttc "
                f"FROM {schema}.f_article a "
                f"LEFT JOIN {schema}.f_taxe t ON t.ta_code = CAST(a.ar_tva AS VARCHAR) "
                f"WHERE a.ar_ref = :ai_ref "
                f"LIMIT 1"
            )
            bind["ai_ref"] = ar_ref_p
        elif ep_key == "alertes_rupture":
            search = params.get("search", "")
            sql = (
                f"SELECT a.ar_ref AS reference, a.ar_design AS designation, "
                f"COALESCE(SUM(s.as_qte_sto),0) AS stock, "
                f"COALESCE(a.ar_qte_mini, 0) AS seuil, "
                f"CASE WHEN COALESCE(SUM(s.as_qte_sto),0) <= 0 THEN 'rupture' "
                f"     WHEN COALESCE(SUM(s.as_qte_sto),0) <= COALESCE(a.ar_qte_mini,5) THEN 'alerte' "
                f"     ELSE 'ok' END AS statut "
                f"FROM {schema}.f_article a "
                f"LEFT JOIN {schema}.f_artstock s ON s.ar_ref = a.ar_ref "
                f"WHERE COALESCE(a.ar_suivi_stock,0) > 0 "
                f"{'AND (a.ar_ref ILIKE :rupt_search OR a.ar_design ILIKE :rupt_search) ' if search else ''}"
                f"GROUP BY a.ar_ref, a.ar_design, a.ar_qte_mini "
                f"HAVING COALESCE(SUM(s.as_qte_sto),0) < COALESCE(a.ar_qte_mini, 5) "
                f"ORDER BY stock ASC LIMIT :limit OFFSET :offset"
            )
            if search:
                bind["rupt_search"] = f"%{search}%"
        # ── Lettrage comptable ────────────────────────────────────────────
        elif ep_key == "lettrage":
            cg = params.get("cg_num", "")
            sql = (
                f"SELECT e.ec_lettrage AS lettre, e.cg_num AS compte, "
                f"MAX(e.ec_date) AS date, MAX(e.ec_piece) AS piece, "
                f"e.jo_num AS journal, COALESCE(c.cg_intitule,'') AS intitule, "
                f"COALESCE(SUM(e.ec_debit),0) AS debit, "
                f"COALESCE(SUM(e.ec_credit),0) AS credit "
                f"FROM {schema}.f_ecriturec e "
                f"LEFT JOIN {schema}.f_compte_general c ON c.cg_num = e.cg_num "
                f"WHERE e.ec_lettrage IS NOT NULL AND e.ec_lettrage != '' "
                f"{'AND e.cg_num LIKE :let_cg ' if cg else ''}"
                f"GROUP BY e.ec_lettrage, e.cg_num, e.jo_num, c.cg_intitule "
                f"ORDER BY e.cg_num, e.ec_lettrage "
                f"LIMIT :limit OFFSET :offset"
            )
            if cg:
                bind["let_cg"] = f"{cg}%"
        # ── Dashboard Stats agrégé (KPIs principaux) ────────────────────────────
        # BDD.txt: F_DOCENTETE.DO_Date est datetime → utiliser ::date pour comparaison exacte
        # Types: 5=Avoir,6=Facture,7=Fact.compta. | Domaine: 0=Vente
        elif ep_key == "dashboard_stats":
            sql = (
                f"WITH docs AS ("
                f"  SELECT "
                f"    COALESCE(SUM(CASE WHEN do_type IN (6,7) AND do_date::date=CURRENT_DATE THEN do_total_ttc WHEN do_type=5 AND do_date::date=CURRENT_DATE THEN -do_total_ttc ELSE 0 END),0) AS ca_jour,"
                f"    COALESCE(SUM(CASE WHEN do_type IN (6,7) AND do_date>=DATE_TRUNC('month',CURRENT_DATE) THEN do_total_ttc WHEN do_type=5 AND do_date>=DATE_TRUNC('month',CURRENT_DATE) THEN -do_total_ttc ELSE 0 END),0) AS ca_mois,"
                f"    COALESCE(SUM(CASE WHEN do_type IN (6,7) AND do_date>=DATE_TRUNC('year',CURRENT_DATE) THEN do_total_ttc WHEN do_type=5 AND do_date>=DATE_TRUNC('year',CURRENT_DATE) THEN -do_total_ttc ELSE 0 END),0) AS ca_annee,"
                f"    COALESCE(SUM(CASE WHEN do_type IN (6,7) AND do_date::date=CURRENT_DATE THEN do_total_ht WHEN do_type=5 AND do_date::date=CURRENT_DATE THEN -do_total_ht ELSE 0 END),0) AS ca_jour_ht,"
                f"    COUNT(DISTINCT CASE WHEN do_type IN (6,7) AND do_date::date=CURRENT_DATE THEN do_piece END) AS nb_factures_jour,"
                f"    COUNT(DISTINCT CASE WHEN do_type IN (6,7) AND do_date>=DATE_TRUNC('month',CURRENT_DATE) THEN do_piece END) AS nb_factures_mois,"
                f"    COUNT(DISTINCT CASE WHEN do_type IN (6,7) AND do_date::date=CURRENT_DATE THEN ct_num END) AS nb_clients_jour,"
                f"    COUNT(DISTINCT CASE WHEN do_type IN (6,7) AND do_statut=0 THEN do_piece END) AS nb_impayes,"
                f"    COALESCE(SUM(CASE WHEN do_type IN (6,7) AND do_statut=0 THEN do_total_ttc ELSE 0 END),0) AS total_impayes"
                f"  FROM {schema}.f_docentete WHERE do_domaine=0 AND do_type IN (5,6,7)"
                f"), articles AS ("
                f"  SELECT COUNT(*) AS nb_articles FROM {schema}.f_article WHERE COALESCE(ar_type,0)<3"
                f"), clients AS ("
                f"  SELECT COUNT(*) AS nb_clients FROM {schema}.f_comptet WHERE ct_type=0"
                f"), marges AS ("
                f"  SELECT "
                f"    COALESCE(SUM(CASE WHEN d.do_type IN (6,7) AND d.do_date::date=CURRENT_DATE THEN (dl.dl_prix_unitaire*(1-COALESCE(dl.dl_remise,0)/100)-COALESCE(a.ar_prixach,0))*dl.dl_qte WHEN d.do_type=5 AND d.do_date::date=CURRENT_DATE THEN -(dl.dl_prix_unitaire*(1-COALESCE(dl.dl_remise,0)/100)-COALESCE(a.ar_prixach,0))*dl.dl_qte ELSE 0 END),0) AS marge_brute_jour,"
                f"    COALESCE(SUM(CASE WHEN d.do_type IN (6,7) AND d.do_date>=DATE_TRUNC('month',CURRENT_DATE) THEN (dl.dl_prix_unitaire*(1-COALESCE(dl.dl_remise,0)/100)-COALESCE(a.ar_prixach,0))*dl.dl_qte WHEN d.do_type=5 AND d.do_date>=DATE_TRUNC('month',CURRENT_DATE) THEN -(dl.dl_prix_unitaire*(1-COALESCE(dl.dl_remise,0)/100)-COALESCE(a.ar_prixach,0))*dl.dl_qte ELSE 0 END),0) AS marge_brute_mois"
                f"  FROM {schema}.f_docentete d"
                f"  LEFT JOIN {schema}.f_docligne dl ON dl.do_piece=d.do_piece"
                f"  LEFT JOIN {schema}.f_article a ON a.ar_ref=dl.ar_ref"
                f"  WHERE d.do_domaine=0 AND d.do_type IN (5,6,7)"
                f"), stock AS ("
                f"  SELECT COALESCE(SUM(s.as_qte_sto * COALESCE(a.ar_prixach,0)),0) AS valeur_stock"
                f"  FROM {schema}.f_artstock s"
                f"  JOIN {schema}.f_article a ON a.ar_ref=s.ar_ref"
                f")"
                f"SELECT docs.ca_jour, docs.ca_jour_ht,"
                f"  docs.ca_mois, docs.ca_annee, docs.ca_annee AS ca_annuel,"
                f"  docs.nb_factures_jour, docs.nb_factures_mois, docs.nb_clients_jour,"
                f"  docs.nb_impayes, docs.total_impayes,"
                f"  articles.nb_articles, clients.nb_clients,"
                f"  marges.marge_brute_jour, marges.marge_brute_mois,"
                f"  ROUND(CASE WHEN docs.ca_mois>0 THEN marges.marge_brute_mois/docs.ca_mois*100 ELSE 0 END,1) AS marge_pct,"
                f"  stock.valeur_stock"
                f" FROM docs, articles, clients, marges, stock"
            )
        # ── CA Mensuel (liste par mois/année avec marge) ─────────────────────────
        elif ep_key == "ca_mensuel":
            d_deb = _safe_date(params.get("date_debut", ""), "1900-01-01")
            d_fin = _safe_date(params.get("date_fin", ""), "2099-12-31")
            sql = (
                f"WITH doc_ca AS ("
                f"  SELECT EXTRACT(YEAR FROM do_date)::int AS annee,"
                f"  EXTRACT(MONTH FROM do_date)::int AS mois,"
                f"  TO_CHAR(do_date,'YYYY-MM') AS periode,"
                f"  TO_CHAR(do_date,'TMMonth') AS nom_mois,"
                f"  COUNT(CASE WHEN do_type IN (6,7) THEN 1 END) AS nb_factures,"
                f"  COALESCE(SUM(CASE WHEN do_type IN (6,7) THEN do_total_ht WHEN do_type=5 THEN -do_total_ht ELSE 0 END),0) AS ca_ht,"
                f"  COALESCE(SUM(CASE WHEN do_type IN (6,7) THEN do_total_ttc WHEN do_type=5 THEN -do_total_ttc ELSE 0 END),0) AS ca_ttc"
                f"  FROM {schema}.f_docentete"
                f"  WHERE do_domaine=0 AND do_type IN (5,6,7) AND do_date BETWEEN :cam_d_deb AND :cam_d_fin"
                f"  GROUP BY 1,2,3,4"
                f")"
                f"SELECT t.annee, t.mois, t.periode, t.nom_mois,"
                f" t.nb_factures, t.ca_ht, t.ca_ttc,"
                f" t.ca_ht AS total_ht, t.ca_ttc AS total_ttc"
                f" FROM doc_ca t"
                f" ORDER BY t.annee DESC, t.mois DESC"
                f" LIMIT :limit OFFSET :offset"
            )
            bind["cam_d_deb"] = d_deb
            bind["cam_d_fin"] = d_fin
        # ── CA Comparé N vs N-1 (format attendu par GescomReportsScreen) ─────────
        elif ep_key == "ca_compare":
            sql = (
                f"WITH annee_n AS ("
                f"  SELECT EXTRACT(MONTH FROM do_date)::int AS mois,"
                f"  TO_CHAR(DATE_TRUNC('month',do_date),'TMMonth') AS nom_mois,"
                f"  COALESCE(SUM(CASE WHEN do_type IN (6,7) THEN do_total_ttc WHEN do_type=5 THEN -do_total_ttc ELSE 0 END),0) AS ca_n,"
                f"  COALESCE(SUM(CASE WHEN do_type IN (6,7) THEN do_total_ht  WHEN do_type=5 THEN -do_total_ht  ELSE 0 END),0) AS ca_n_ht,"
                f"  COUNT(CASE WHEN do_type IN (6,7) THEN 1 END) AS nb_factures"
                f"  FROM {schema}.f_docentete"
                f"  WHERE do_domaine=0 AND do_type IN (5,6,7)"
                f"    AND EXTRACT(YEAR FROM do_date)=EXTRACT(YEAR FROM CURRENT_DATE)"
                f"  GROUP BY 1,2"
                f"), annee_n1 AS ("
                f"  SELECT EXTRACT(MONTH FROM do_date)::int AS mois,"
                f"  COALESCE(SUM(CASE WHEN do_type IN (6,7) THEN do_total_ttc WHEN do_type=5 THEN -do_total_ttc ELSE 0 END),0) AS ca_n1"
                f"  FROM {schema}.f_docentete"
                f"  WHERE do_domaine=0 AND do_type IN (5,6,7)"
                f"    AND EXTRACT(YEAR FROM do_date)=EXTRACT(YEAR FROM CURRENT_DATE)-1"
                f"  GROUP BY 1"
                f")"
                f"SELECT n.mois, n.nom_mois AS \"Mois\", n.nom_mois,"
                f"  n.ca_n, n.ca_n_ht,"
                f"  COALESCE(n1.ca_n1,0) AS ca_n1,"
                f"  n.nb_factures,"
                f"  ROUND(CASE WHEN COALESCE(n1.ca_n1,0)>0"
                f"    THEN (n.ca_n - COALESCE(n1.ca_n1,0))/NULLIF(n1.ca_n1,0)*100"
                f"    ELSE NULL END,1) AS ecart_pct"
                f" FROM annee_n n"
                f" LEFT JOIN annee_n1 n1 ON n1.mois=n.mois"
                f" ORDER BY n.mois DESC"
                f" LIMIT :limit OFFSET :offset"
            )
        # ── CA Trimestriel ────────────────────────────────────────────────────────
        elif ep_key == "ca_trimestriel":
            sql = (
                f"SELECT EXTRACT(YEAR FROM do_date)::int AS annee,"
                f"  EXTRACT(QUARTER FROM do_date)::int AS trimestre_num,"
                f"  CONCAT('T',EXTRACT(QUARTER FROM do_date)::int,' ',EXTRACT(YEAR FROM do_date)::int) AS trimestre,"
                f"  CONCAT('T',EXTRACT(QUARTER FROM do_date)::int,' ',EXTRACT(YEAR FROM do_date)::int) AS \"Trimestre\","
                f"  COALESCE(SUM(CASE WHEN do_type IN (6,7) THEN do_total_ht  WHEN do_type=5 THEN -do_total_ht  ELSE 0 END),0) AS ca_ht,"
                f"  COALESCE(SUM(CASE WHEN do_type IN (6,7) THEN do_total_ttc WHEN do_type=5 THEN -do_total_ttc ELSE 0 END),0) AS ca_ttc,"
                f"  COALESCE(SUM(CASE WHEN do_type IN (6,7) THEN do_total_ht  WHEN do_type=5 THEN -do_total_ht  ELSE 0 END),0) AS \"CA HT\","
                f"  COUNT(CASE WHEN do_type IN (6,7) THEN 1 END) AS nb_factures"
                f" FROM {schema}.f_docentete"
                f" WHERE do_domaine=0 AND do_type IN (5,6,7)"
                f"   AND do_date >= CURRENT_DATE - INTERVAL '3 years'"
                f" GROUP BY 1,2,3,4"
                f" ORDER BY 1 DESC, 2 DESC"
                f" LIMIT :limit OFFSET :offset"
            )
        # ── Panier Moyen Mensuel ──────────────────────────────────────────────────
        elif ep_key == "panier_moyen":
            sql = (
                f"SELECT"
                f"  TO_CHAR(DATE_TRUNC('month',do_date),'TMMonth YYYY') AS mois,"
                f"  EXTRACT(YEAR FROM do_date)*100+EXTRACT(MONTH FROM do_date) AS mois_num,"
                f"  COUNT(DISTINCT do_piece) AS nb_factures,"
                f"  COALESCE(SUM(do_total_ht),0) AS ca_ht,"
                f"  ROUND(CASE WHEN COUNT(DISTINCT do_piece)>0"
                f"    THEN COALESCE(SUM(do_total_ht),0)/COUNT(DISTINCT do_piece)"
                f"    ELSE 0 END,0) AS panier_moyen,"
                f"  ROUND(CASE WHEN COUNT(DISTINCT do_piece)>0"
                f"    THEN COALESCE(SUM(do_total_ht),0)/COUNT(DISTINCT do_piece)"
                f"    ELSE 0 END,0) AS \"Panier Moyen HT\""
                f" FROM {schema}.f_docentete"
                f" WHERE do_domaine=0 AND do_type IN (6,7)"
                f"   AND do_date >= CURRENT_DATE - INTERVAL '12 months'"
                f" GROUP BY TO_CHAR(DATE_TRUNC('month',do_date),'TMMonth YYYY'),"
                f"   EXTRACT(YEAR FROM do_date)*100+EXTRACT(MONTH FROM do_date)"
                f" ORDER BY mois_num DESC"
                f" LIMIT :limit OFFSET :offset"
            )
        # ── Marge par Document (marge_par_article / marge_par_document) ──
        elif ep_key in ("marge_par_article", "marge_par_document", "marges_documents"):
            d_deb = _safe_date(params.get("date_debut", ""), "1900-01-01")
            d_fin = _safe_date(params.get("date_fin", ""), "2099-12-31")
            sql = (
                f"SELECT d.do_piece AS piece, d.do_date AS date, d.ct_num AS tiers, "
                f"c.ct_intitule AS nom_tiers, d.do_type AS type_document, "
                f"CASE WHEN d.do_type=5 THEN 'Avoir' ELSE 'Facture' END AS type_libelle, "
                f"CASE WHEN d.do_type=5 THEN -1 ELSE 1 END * "
                f"  COALESCE(d.do_total_ht,0) AS ca_ht, "
                f"CASE WHEN d.do_type=5 THEN -1 ELSE 1 END * "
                f"  COALESCE(d.do_total_ttc,0) AS ca_ttc, "
                f"CASE WHEN d.do_type=5 THEN -1 ELSE 1 END * "
                f"  COALESCE(SUM(a.ar_prixach * dl.dl_qte),0) AS cout_revient, "
                f"CASE WHEN d.do_type=5 THEN -1 ELSE 1 END * "
                f"  (COALESCE(d.do_total_ht,0) - COALESCE(SUM(a.ar_prixach * dl.dl_qte),0)) AS marge_ht, "
                f"ROUND(CASE WHEN d.do_type=5 THEN -1 ELSE 1 END * "
                f"  (COALESCE(d.do_total_ht,0) - COALESCE(SUM(a.ar_prixach * dl.dl_qte),0)) "
                f"  * CASE WHEN COALESCE(d.do_total_ht,0)>0 THEN d.do_total_ttc/d.do_total_ht ELSE 1 END, 2) AS marge_ttc, "
                f"CASE WHEN d.do_type=5 THEN -1 ELSE 1 END * "
                f"  (COALESCE(d.do_total_ht,0) - COALESCE(SUM(a.ar_prixach * dl.dl_qte),0)) AS marge, "
                f"ROUND(CASE WHEN COALESCE(d.do_total_ht,0)>0 "
                f"  THEN (COALESCE(d.do_total_ht,0)-COALESCE(SUM(a.ar_prixach*dl.dl_qte),0))/d.do_total_ht*100 "
                f"  ELSE 0 END, 2) AS taux_marge "
                f"FROM {schema}.f_docentete d "
                f"LEFT JOIN {schema}.f_docligne dl ON dl.do_piece=d.do_piece "
                f"LEFT JOIN {schema}.f_article a ON a.ar_ref=dl.ar_ref "
                f"LEFT JOIN {schema}.f_comptet c ON c.ct_num=d.ct_num "
                f"WHERE d.do_domaine=0 AND d.do_type IN (5,6,7) "
                f"AND d.do_date BETWEEN :mpa_d_deb AND :mpa_d_fin "
                f"GROUP BY d.do_piece,d.do_date,d.ct_num,c.ct_intitule,d.do_type,d.do_total_ht,d.do_total_ttc "
                f"ORDER BY d.do_date DESC LIMIT :limit OFFSET :offset"
            )
            bind["mpa_d_deb"] = d_deb
            bind["mpa_d_fin"] = d_fin
        # ── Marge par Famille ─────────────────────────────────────────────
        elif ep_key == "marge_par_famille":
            d_deb = _safe_date(params.get("date_debut", ""), "1900-01-01")
            d_fin = _safe_date(params.get("date_fin", ""), "2099-12-31")
            sql = (
                f"SELECT COALESCE(a.fa_code_famille,'SANS') AS famille, "
                f"COALESCE(fa.fa_intitule,'Sans famille') AS libelle, "
                f"COALESCE(SUM(dl.dl_prix_unitaire*dl.dl_qte*(1-COALESCE(dl.dl_remise,0)/100)),0) AS ca_ht, "
                f"COALESCE(SUM(dl.dl_prix_unitaire*dl.dl_qte*(1-COALESCE(dl.dl_remise,0)/100)"
                f"  *(d.do_total_ttc/NULLIF(d.do_total_ht,0))),0) AS ca_ttc, "
                f"COALESCE(SUM(a.ar_prixach*dl.dl_qte),0) AS cout_revient, "
                f"COALESCE(SUM((dl.dl_prix_unitaire*(1-COALESCE(dl.dl_remise,0)/100)-a.ar_prixach)*dl.dl_qte),0) AS marge_ht, "
                f"ROUND(COALESCE(SUM((dl.dl_prix_unitaire*(1-COALESCE(dl.dl_remise,0)/100)-a.ar_prixach)*dl.dl_qte),0)"
                f"  *(COALESCE(SUM(dl.dl_prix_unitaire*dl.dl_qte*(1-COALESCE(dl.dl_remise,0)/100)"
                f"  *(d.do_total_ttc/NULLIF(d.do_total_ht,0))),0)"
                f"  /NULLIF(SUM(dl.dl_prix_unitaire*dl.dl_qte*(1-COALESCE(dl.dl_remise,0)/100)),0.001)),2) AS marge_ttc, "
                f"COALESCE(SUM((dl.dl_prix_unitaire*(1-COALESCE(dl.dl_remise,0)/100)-a.ar_prixach)*dl.dl_qte),0) AS marge, "
                f"ROUND(CASE WHEN SUM(dl.dl_prix_unitaire*dl.dl_qte)>0 "
                f"  THEN SUM((dl.dl_prix_unitaire-a.ar_prixach)*dl.dl_qte)/SUM(dl.dl_prix_unitaire*dl.dl_qte)*100 "
                f"  ELSE 0 END,2) AS taux_marge "
                f"FROM {schema}.f_docligne dl "
                f"JOIN {schema}.f_article a ON a.ar_ref=dl.ar_ref "
                f"LEFT JOIN {schema}.f_famille fa ON fa.fa_code_famille=a.fa_code_famille "
                f"JOIN {schema}.f_docentete d ON d.do_piece=dl.do_piece "
                f"WHERE d.do_domaine=0 AND d.do_type IN (6,7) "
                f"AND d.do_date BETWEEN :mpf_d_deb AND :mpf_d_fin "
                f"GROUP BY a.fa_code_famille, fa.fa_intitule "
                f"ORDER BY marge DESC LIMIT :limit OFFSET :offset"
            )
            bind["mpf_d_deb"] = d_deb
            bind["mpf_d_fin"] = d_fin
        # ── Articles à Marge Négative ─────────────────────────────────────
        elif ep_key == "articles_marge_negative":
            sql = (
                f"SELECT a.ar_ref AS reference, a.ar_design AS designation, "
                f"COALESCE(SUM(dl.dl_montant_ht),0) AS ca_ht, "
                f"COALESCE(SUM(dl.dl_qte*COALESCE(a.ar_prixach,0)),0) AS cout, "
                f"COALESCE(SUM(dl.dl_montant_ht),0)"
                f" - COALESCE(SUM(dl.dl_qte*COALESCE(a.ar_prixach,0)),0) AS marge "
                f"FROM {schema}.f_docligne dl "
                f"JOIN {schema}.f_docentete d ON d.do_piece=dl.do_piece AND d.do_type=dl.do_type "
                f"JOIN {schema}.f_article a ON a.ar_ref=dl.ar_ref "
                f"WHERE d.do_domaine=0 AND d.do_type IN (6,7) "
                f"AND d.do_date >= CURRENT_DATE - INTERVAL '1 year' "
                f"GROUP BY a.ar_ref, a.ar_design "
                f"HAVING COALESCE(SUM(dl.dl_montant_ht),0)"
                f" - COALESCE(SUM(dl.dl_qte*COALESCE(a.ar_prixach,0)),0) < 0 "
                f"ORDER BY marge ASC LIMIT :limit OFFSET :offset"
            )
        # ── Rentabilité par Commercial (groupé par famille) ──────────────────
        elif ep_key == "rentabilite_commercial":
            sql = (
                f"SELECT COALESCE(fa.fa_intitule,'Sans famille') AS famille, "
                f"COALESCE(fa.fa_code_famille,'SANS') AS commercial, "
                f"COUNT(DISTINCT d.do_piece) AS nb_factures, "
                f"COALESCE(SUM(dl.dl_montant_ht),0) AS ca_ht, "
                f"COALESCE(SUM(dl.dl_qte*COALESCE(a.ar_prixach,0)),0) AS cout, "
                f"COALESCE(SUM(dl.dl_montant_ht),0)"
                f" - COALESCE(SUM(dl.dl_qte*COALESCE(a.ar_prixach,0)),0) AS marge, "
                f"COALESCE(SUM(dl.dl_montant_ht),0)"
                f" - COALESCE(SUM(dl.dl_qte*COALESCE(a.ar_prixach,0)),0) AS marge_ht, "
                f"ROUND(CASE WHEN COALESCE(SUM(dl.dl_montant_ht),0)>0 "
                f"  THEN (COALESCE(SUM(dl.dl_montant_ht),0)-COALESCE(SUM(dl.dl_qte*COALESCE(a.ar_prixach,0)),0))"
                f"/COALESCE(SUM(dl.dl_montant_ht),0)*100 "
                f"  ELSE 0 END,2) AS taux_marge "
                f"FROM {schema}.f_docligne dl "
                f"JOIN {schema}.f_docentete d ON d.do_piece=dl.do_piece AND d.do_type=dl.do_type "
                f"JOIN {schema}.f_article a ON a.ar_ref=dl.ar_ref "
                f"LEFT JOIN {schema}.f_famille fa ON fa.fa_code_famille=a.fa_code_famille "
                f"WHERE d.do_domaine=0 AND d.do_type IN (6,7) "
                f"AND d.do_date >= CURRENT_DATE - INTERVAL '1 year' "
                f"GROUP BY fa.fa_intitule, fa.fa_code_famille "
                f"ORDER BY marge DESC LIMIT :limit OFFSET :offset"
            )
        # ── ABC Clients ───────────────────────────────────────────────────
        elif ep_key == "abc_clients":
            sql = (
                f"SELECT tiers, nom, ca_total AS ca_ht, nb_factures, "
                f"CASE WHEN rn<=5 THEN 'A' WHEN rn<=15 THEN 'B' ELSE 'C' END AS segment_abc, "
                f"CASE WHEN rn<=5 THEN 'A' WHEN rn<=15 THEN 'B' ELSE 'C' END AS classe_abc, "
                f"ROUND(ca_total*100.0/NULLIF(SUM(ca_total) OVER (),0),1) AS pct_ca "
                f"FROM (SELECT c.ct_num AS tiers, c.ct_intitule AS nom, "
                f"  COALESCE(SUM(d.do_total_ht),0) AS ca_total, COUNT(*) AS nb_factures, "
                f"  ROW_NUMBER() OVER (ORDER BY SUM(d.do_total_ht) DESC) AS rn "
                f"  FROM {schema}.f_docentete d "
                f"  JOIN {schema}.f_comptet c ON c.ct_num=d.ct_num "
                f"  WHERE d.do_domaine=0 AND d.do_type IN (6,7) "
                f"  AND d.do_date >= CURRENT_DATE - INTERVAL '1 year' AND c.ct_type=0 "
                f"  GROUP BY c.ct_num, c.ct_intitule) sub "
                f"ORDER BY ca_total DESC LIMIT :limit OFFSET :offset"
            )
        # ── Ancienneté Clients ────────────────────────────────────────────
        elif ep_key == "anciennete_clients":
            sql = (
                f"SELECT c.ct_num AS tiers, c.ct_intitule AS nom, "
                f"MIN(d.do_date) AS premiere_commande, "
                f"(EXTRACT(YEAR FROM AGE(CURRENT_DATE,MIN(d.do_date)))*12 "
                f" + EXTRACT(MONTH FROM AGE(CURRENT_DATE,MIN(d.do_date))))::int AS anciennete_mois, "
                f"COUNT(*) AS nb_factures, COALESCE(SUM(d.do_total_ht),0) AS ca_total "
                f"FROM {schema}.f_docentete d "
                f"JOIN {schema}.f_comptet c ON c.ct_num=d.ct_num "
                f"WHERE d.do_domaine=0 AND d.do_type IN (6,7) AND c.ct_type=0 "
                f"GROUP BY c.ct_num, c.ct_intitule "
                f"ORDER BY anciennete_mois DESC LIMIT :limit OFFSET :offset"
            )
        # ── Fréquence d'Achat ─────────────────────────────────────────────
        elif ep_key == "frequence_achat":
            sql = (
                f"SELECT c.ct_num AS tiers, c.ct_intitule AS nom, "
                f"COUNT(*) AS nb_commandes, "
                f"ROUND(CASE WHEN COUNT(*)>1 AND (MAX(d.do_date::date)-MIN(d.do_date::date))>0 "
                f"  THEN (MAX(d.do_date::date)-MIN(d.do_date::date))::float/(COUNT(*)-1) "
                f"  ELSE 0 END,1) AS intervalle_moyen_jours, "
                f"ROUND(CASE WHEN COUNT(*)>0 "
                f"  THEN COALESCE(SUM(d.do_total_ht),0)/COUNT(*) ELSE 0 END,2) AS panier_moyen "
                f"FROM {schema}.f_docentete d "
                f"JOIN {schema}.f_comptet c ON c.ct_num=d.ct_num "
                f"WHERE d.do_domaine=0 AND d.do_type IN (6,7) "
                f"AND d.do_date >= CURRENT_DATE - INTERVAL '1 year' AND c.ct_type=0 "
                f"GROUP BY c.ct_num, c.ct_intitule HAVING COUNT(*)>=2 "
                f"ORDER BY nb_commandes DESC LIMIT :limit OFFSET :offset"
            )
        # ── Clients Dormants ──────────────────────────────────────────────
        elif ep_key == "clients_dormants":
            try:
                mois = max(1, min(int(params.get("mois", 6)), 60))
            except (ValueError, TypeError):
                mois = 6
            sql = (
                f"SELECT c.ct_num AS tiers, c.ct_intitule AS nom,"
                f"  MAX(d.do_date)::date AS derniere_commande,"
                f"  (CURRENT_DATE - MAX(d.do_date)::date)::int AS jours_inactif,"
                f"  COALESCE(SUM(d.do_total_ht),0) AS ca_total,"
                f"  COUNT(*) AS nb_commandes"
                f" FROM {schema}.f_comptet c"
                f" JOIN {schema}.f_docentete d ON d.ct_num=c.ct_num"
                f"   AND d.do_domaine=0 AND d.do_type IN (6,7)"
                f" WHERE c.ct_type=0"
                f" GROUP BY c.ct_num, c.ct_intitule"
                f" HAVING MAX(d.do_date)::date < CURRENT_DATE - INTERVAL '{mois} months'"
                f" ORDER BY jours_inactif DESC"
                f" LIMIT :limit OFFSET :offset"
            )
        # ── Devis Perdus ──────────────────────────────────────────────────
        elif ep_key == "devis_perdus":
            sql = (
                f"SELECT dv.do_piece AS devis, dv.do_piece AS piece,"
                f"  TO_CHAR(dv.do_date,'DD/MM/YYYY') AS date,"
                f"  dv.ct_num AS tiers,"
                f"  COALESCE(c.ct_intitule,dv.ct_num) AS nom_tiers,"
                f"  COALESCE(dv.do_total_ht,0) AS montant,"
                f"  (CURRENT_DATE - dv.do_date::date)::int AS jours_anciennete,"
                f"  'Non converti' AS statut"
                f" FROM {schema}.f_docentete dv"
                f" LEFT JOIN {schema}.f_comptet c ON c.ct_num=dv.ct_num"
                f" WHERE dv.do_domaine=0 AND dv.do_type=0"
                f"   AND dv.do_date >= CURRENT_DATE - INTERVAL '1 year'"
                f"   AND NOT EXISTS ("
                f"     SELECT 1 FROM {schema}.f_docentete fa"
                f"     WHERE fa.ct_num=dv.ct_num AND fa.do_domaine=0"
                f"       AND fa.do_type IN (6,7) AND fa.do_date>=dv.do_date"
                f"       AND fa.do_date<=dv.do_date + INTERVAL '3 months')"
                f" ORDER BY dv.do_date DESC"
                f" LIMIT :limit OFFSET :offset"
            )
        # ── Top Articles (classement CA) ───────────────────────────────────
        elif ep_key == "top_articles":
            sql = (
                f"SELECT dl.ar_ref AS reference, dl.ar_ref AS \"AR_Ref\","
                f"  COALESCE(a.ar_design,dl.ar_ref) AS designation,"
                f"  COALESCE(a.ar_design,dl.ar_ref) AS \"AR_Design\","
                f"  COALESCE(fa.fa_intitule,'') AS famille,"
                f"  COALESCE(SUM(dl.dl_qte),0) AS qte_vendue,"
                f"  COALESCE(SUM(dl.dl_montant_ht),0) AS ca_ht,"
                f"  COALESCE(SUM(dl.dl_montant_ttc),0) AS ca_ttc,"
                f"  COALESCE(SUM(dl.dl_montant_ttc),0) AS total,"
                f"  ROW_NUMBER() OVER (ORDER BY SUM(dl.dl_montant_ht) DESC) AS rang"
                f" FROM {schema}.f_docligne dl"
                f" JOIN {schema}.f_docentete d ON d.do_piece=dl.do_piece AND d.do_type=dl.do_type"
                f" LEFT JOIN {schema}.f_article a ON a.ar_ref=dl.ar_ref"
                f" LEFT JOIN {schema}.f_famille fa ON fa.fa_code_famille=a.fa_code_famille"
                f" WHERE d.do_domaine=0 AND d.do_type IN (6,7)"
                f"   AND d.do_date >= CURRENT_DATE - INTERVAL '1 year'"
                f" GROUP BY dl.ar_ref, a.ar_design, fa.fa_intitule"
                f" ORDER BY ca_ht DESC"
                f" LIMIT :limit OFFSET :offset"
            )
        # ── Fidélité Clients ──────────────────────────────────────────────
        elif ep_key == "fidelite_clients":
            sql = (
                f"SELECT c.ct_num AS tiers, c.ct_intitule AS nom, "
                f"COUNT(*) AS nb_commandes_annee, COALESCE(SUM(d.do_total_ht),0) AS ca_annee, "
                f"CASE WHEN COALESCE(SUM(d.do_total_ht),0)>=1000000 THEN 'VIP' "
                f"     WHEN COALESCE(SUM(d.do_total_ht),0)>=500000  THEN 'Fid\u00e8le' "
                f"     WHEN COALESCE(SUM(d.do_total_ht),0)>=100000  THEN 'R\u00e9gulier' "
                f"     ELSE 'Occasionnel' END AS segment "
                f"FROM {schema}.f_docentete d "
                f"JOIN {schema}.f_comptet c ON c.ct_num=d.ct_num "
                f"WHERE d.do_domaine=0 AND d.do_type IN (6,7) "
                f"AND d.do_date >= CURRENT_DATE - INTERVAL '1 year' AND c.ct_type=0 "
                f"GROUP BY c.ct_num, c.ct_intitule "
                f"ORDER BY ca_annee DESC LIMIT :limit OFFSET :offset"
            )
        # ── Marge Clients ─────────────────────────────────────────────────
        elif ep_key == "marge_clients":
            sql = (
                f"SELECT c.ct_num AS tiers, c.ct_intitule AS nom, "
                f"COALESCE(SUM(dl.dl_montant_ht),0) AS ca_ht, "
                f"COALESCE(SUM(dl.dl_qte*COALESCE(a.ar_prixach,0)),0) AS cout, "
                f"COALESCE(SUM(dl.dl_montant_ht),0)-COALESCE(SUM(dl.dl_qte*COALESCE(a.ar_prixach,0)),0) AS marge, "
                f"ROUND(CASE WHEN COALESCE(SUM(dl.dl_montant_ht),0)>0 "
                f"  THEN (COALESCE(SUM(dl.dl_montant_ht),0)-COALESCE(SUM(dl.dl_qte*COALESCE(a.ar_prixach,0)),0)) "
                f"  /COALESCE(SUM(dl.dl_montant_ht),0)*100 ELSE 0 END,2) AS taux_marge "
                f"FROM {schema}.f_docligne dl "
                f"JOIN {schema}.f_docentete d ON d.do_piece=dl.do_piece AND d.do_type=dl.do_type "
                f"JOIN {schema}.f_article a ON a.ar_ref=dl.ar_ref "
                f"JOIN {schema}.f_comptet c ON c.ct_num=d.ct_num "
                f"WHERE d.do_domaine=0 AND d.do_type IN (6,7) "
                f"AND d.do_date >= CURRENT_DATE - INTERVAL '1 year' "
                f"GROUP BY c.ct_num, c.ct_intitule "
                f"ORDER BY marge DESC LIMIT :limit OFFSET :offset"
            )
        # ── Rotation Stock ────────────────────────────────────────────────
        elif ep_key == "rotation_stock":
            sql = (
                f"SELECT a.ar_ref AS reference, a.ar_design AS designation, "
                f"COALESCE(s.qte_stock,0) AS stock_actuel, COALESCE(s.qte_stock,0) AS stock_moyen, "
                f"COALESCE(v.qte_vendue,0) AS qte_vendue_annee, "
                f"ROUND(CASE WHEN COALESCE(s.qte_stock,0)>0 AND COALESCE(v.qte_vendue,0)>0 "
                f"  THEN COALESCE(v.qte_vendue,0)/COALESCE(s.qte_stock,1.0) ELSE 0 END,2) AS rotation, "
                f"ROUND(CASE WHEN COALESCE(s.qte_stock,0)>0 AND COALESCE(v.qte_vendue,0)>0 "
                f"  THEN COALESCE(v.qte_vendue,0)/COALESCE(s.qte_stock,1.0) ELSE 0 END,2) AS taux_rotation, "
                f"ROUND(CASE WHEN COALESCE(v.qte_vendue,0)>0 "
                f"  THEN COALESCE(s.qte_stock,0)/(COALESCE(v.qte_vendue,0)/365.0) ELSE 999 END,0) AS jours_couverture "
                f"FROM {schema}.f_article a "
                f"LEFT JOIN (SELECT ar_ref,SUM(as_qte_sto) AS qte_stock "
                f"  FROM {schema}.f_artstock GROUP BY ar_ref) s ON s.ar_ref=a.ar_ref "
                f"LEFT JOIN (SELECT dl.ar_ref,SUM(dl.dl_qte) AS qte_vendue "
                f"  FROM {schema}.f_docligne dl "
                f"  JOIN {schema}.f_docentete d ON d.do_piece=dl.do_piece AND d.do_type=dl.do_type "
                f"  WHERE d.do_domaine=0 AND d.do_type IN (6,7) "
                f"  AND d.do_date >= CURRENT_DATE - INTERVAL '1 year' "
                f"  GROUP BY dl.ar_ref) v ON v.ar_ref=a.ar_ref "
                f"WHERE a.ar_suivi_stock=1 "
                f"ORDER BY rotation DESC LIMIT :limit OFFSET :offset"
            )
        # ── Top/Flop Articles ─────────────────────────────────────────────
        elif ep_key == "top_flop_articles":
            sql = (
                f"SELECT a.ar_ref AS reference, a.ar_design AS designation, "
                f"COALESCE(fa.fa_intitule,'') AS famille, "
                f"COALESCE(SUM(dl.dl_qte),0) AS qte_vendue, "
                f"COALESCE(SUM(dl.dl_montant_ht),0) AS ca_ht, 'TOP' AS categorie, "
                f"ROW_NUMBER() OVER (ORDER BY SUM(dl.dl_montant_ht) DESC) AS rang_top "
                f"FROM {schema}.f_article a "
                f"JOIN {schema}.f_docligne dl ON dl.ar_ref=a.ar_ref "
                f"JOIN {schema}.f_docentete d ON d.do_piece=dl.do_piece AND d.do_type=dl.do_type "
                f"LEFT JOIN {schema}.f_famille fa ON fa.fa_code_famille=a.fa_code_famille "
                f"WHERE d.do_domaine=0 AND d.do_type IN (6,7) "
                f"AND d.do_date >= CURRENT_DATE - INTERVAL '1 year' "
                f"GROUP BY a.ar_ref, a.ar_design, fa.fa_intitule "
                f"ORDER BY ca_ht DESC LIMIT :limit OFFSET :offset"
            )
        # ── ABC Articles ──────────────────────────────────────────────────
        elif ep_key == "abc_articles":
            sql = (
                f"SELECT reference, designation, ca_ht, nb_ventes, "
                f"CASE WHEN rn<=10 THEN 'A' WHEN rn<=30 THEN 'B' ELSE 'C' END AS segment_abc "
                f"FROM (SELECT a.ar_ref AS reference, a.ar_design AS designation, "
                f"  COALESCE(SUM(dl.dl_montant_ht),0) AS ca_ht, COUNT(*) AS nb_ventes, "
                f"  ROW_NUMBER() OVER (ORDER BY SUM(dl.dl_montant_ht) DESC) AS rn "
                f"  FROM {schema}.f_article a "
                f"  JOIN {schema}.f_docligne dl ON dl.ar_ref=a.ar_ref "
                f"  JOIN {schema}.f_docentete d ON d.do_piece=dl.do_piece AND d.do_type=dl.do_type "
                f"  WHERE d.do_domaine=0 AND d.do_type IN (6,7) "
                f"  AND d.do_date >= CURRENT_DATE - INTERVAL '1 year' "
                f"  GROUP BY a.ar_ref, a.ar_design) sub "
                f"ORDER BY ca_ht DESC LIMIT :limit OFFSET :offset"
            )
        # ── Articles Sans Mouvement ───────────────────────────────────────
        elif ep_key == "articles_sans_mouvement":
            sql = (
                f"SELECT a.ar_ref AS reference, a.ar_design AS designation, "
                f"COALESCE(s.qte_stock,0) AS stock, COALESCE(s.qte_stock,0) AS stock_actuel, "
                f"last_mv.do_date AS derniere_vente "
                f"FROM {schema}.f_article a "
                f"LEFT JOIN (SELECT ar_ref,SUM(as_qte_sto) AS qte_stock "
                f"  FROM {schema}.f_artstock GROUP BY ar_ref) s ON s.ar_ref=a.ar_ref "
                f"LEFT JOIN (SELECT dl.ar_ref,MAX(d.do_date) AS do_date "
                f"  FROM {schema}.f_docligne dl "
                f"  JOIN {schema}.f_docentete d ON d.do_piece=dl.do_piece AND d.do_type=dl.do_type "
                f"  WHERE d.do_domaine=0 GROUP BY dl.ar_ref) last_mv ON last_mv.ar_ref=a.ar_ref "
                f"WHERE a.ar_suivi_stock=1 AND COALESCE(s.qte_stock,0)>0 "
                f"AND NOT EXISTS ( "
                f"  SELECT 1 FROM {schema}.f_docligne dl2 "
                f"  JOIN {schema}.f_docentete d2 ON d2.do_piece=dl2.do_piece AND d2.do_type=dl2.do_type "
                f"  WHERE dl2.ar_ref=a.ar_ref AND d2.do_date >= CURRENT_DATE - INTERVAL '6 months') "
                f"ORDER BY stock DESC LIMIT :limit OFFSET :offset"
            )
        # ── Pipeline Conversion (taux mensuel devis→facture) ─────────────
        elif ep_key == "pipeline_conversion":
            sql = (
                f"SELECT TO_CHAR(do_date,'Mon YYYY') AS mois, "
                f"EXTRACT(YEAR FROM do_date)*100+EXTRACT(MONTH FROM do_date) AS mois_num, "
                f"COUNT(CASE WHEN do_type=0 THEN 1 END) AS nb_devis, "
                f"COUNT(CASE WHEN do_type=6 THEN 1 END) AS nb_factures, "
                f"ROUND(CASE WHEN COUNT(CASE WHEN do_type=0 THEN 1 END)>0 "
                f"  THEN COUNT(CASE WHEN do_type=6 THEN 1 END)*100.0 "
                f"  /COUNT(CASE WHEN do_type=0 THEN 1 END) ELSE 0 END,1) AS taux_conversion "
                f"FROM {schema}.f_docentete "
                f"WHERE do_domaine=0 AND do_type IN (0,6) "
                f"AND do_date >= CURRENT_DATE - INTERVAL '1 year' "
                f"GROUP BY TO_CHAR(do_date,'Mon YYYY'), "
                f"EXTRACT(YEAR FROM do_date)*100+EXTRACT(MONTH FROM do_date) "
                f"ORDER BY mois_num LIMIT :limit OFFSET :offset"
            )
        # ── Délai Conversion ──────────────────────────────────────────────
        elif ep_key == "delai_conversion":
            sql = (
                f"SELECT dv.do_piece AS devis, dv.do_date AS date_devis, "
                f"fa.do_date AS date_facture, "
                f"(fa.do_date::date - dv.do_date::date) AS delai_jours, "
                f"fa.do_total_ht AS montant "
                f"FROM {schema}.f_docentete dv "
                f"JOIN {schema}.f_docentete fa ON fa.ct_num=dv.ct_num "
                f"  AND fa.do_domaine=0 AND fa.do_type=6 "
                f"  AND fa.do_date >= dv.do_date "
                f"  AND fa.do_date <= dv.do_date + INTERVAL '3 months' "
                f"WHERE dv.do_domaine=0 AND dv.do_type=0 "
                f"AND dv.do_date >= CURRENT_DATE - INTERVAL '1 year' "
                f"ORDER BY dv.do_date DESC LIMIT :limit OFFSET :offset"
            )
        # ── Performance Commerciaux (top clients) ────────────────────────
        elif ep_key == "perf_vendeurs":
            sql = (
                f"SELECT c.ct_num AS tiers, c.ct_intitule AS nom, "
                f"c.ct_intitule AS commercial, "
                f"COUNT(*) AS nb_factures, "
                f"COALESCE(SUM(d.do_total_ht),0) AS ca_ht, "
                f"ROUND(CASE WHEN COUNT(*)>0 "
                f"  THEN COALESCE(SUM(d.do_total_ht),0)/COUNT(*) ELSE 0 END,2) AS panier_moyen, "
                f"COUNT(DISTINCT d.do_date::date) AS jours_actifs "
                f"FROM {schema}.f_docentete d "
                f"JOIN {schema}.f_comptet c ON c.ct_num=d.ct_num "
                f"WHERE d.do_domaine=0 AND d.do_type IN (6,7) "
                f"AND d.do_date >= CURRENT_DATE - INTERVAL '1 year' AND c.ct_type=0 "
                f"GROUP BY c.ct_num, c.ct_intitule "
                f"ORDER BY ca_ht DESC LIMIT :limit OFFSET :offset"
            )
        # ── Saisonnalité des Ventes ───────────────────────────────────────
        elif ep_key == "saisonnalite":
            sql = (
                f"SELECT EXTRACT(MONTH FROM do_date)::int AS mois_num, "
                f"CASE EXTRACT(MONTH FROM do_date)::int "
                f"  WHEN 1 THEN 'Janvier' WHEN 2 THEN 'F\u00e9vrier' WHEN 3 THEN 'Mars' "
                f"  WHEN 4 THEN 'Avril' WHEN 5 THEN 'Mai' WHEN 6 THEN 'Juin' "
                f"  WHEN 7 THEN 'Juillet' WHEN 8 THEN 'Ao\u00fbt' WHEN 9 THEN 'Septembre' "
                f"  WHEN 10 THEN 'Octobre' WHEN 11 THEN 'Novembre' WHEN 12 THEN 'D\u00e9cembre' "
                f"  END AS mois, "
                f"ROUND(COALESCE(AVG(do_total_ht),0),0) AS ca_moyen, "
                f"ROUND(COALESCE(SUM(do_total_ht),0),0) AS ca_total, "
                f"ROUND(COALESCE(SUM(do_total_ht),0),0) AS ca_ht, "
                f"COUNT(*) AS nb_factures "
                f"FROM {schema}.f_docentete "
                f"WHERE do_domaine=0 AND do_type IN (6,7) "
                f"AND do_date >= CURRENT_DATE - INTERVAL '3 years' "
                f"GROUP BY EXTRACT(MONTH FROM do_date)::int "
                f"ORDER BY mois_num LIMIT :limit OFFSET :offset"
            )
        # ── Immobilisations (depuis dépenses compte 2*) ───────────────────
        elif ep_key == "immobilisations":
            sql = (
                f"SELECT dep_no AS reference, dep_libelle AS libelle, "
                f"dep_date AS date_acquisition, dep_montant AS valeur_acquisition, "
                f"0 AS amortissement_cumule, dep_montant AS vnc, "
                f"dep_categorie AS categorie, dep_compte AS compte "
                f"FROM {schema}.f_depense "
                f"WHERE dep_compte LIKE '2%' OR dep_categorie ILIKE '%immob%' "
                f"ORDER BY dep_date DESC LIMIT :limit OFFSET :offset"
            )
        # ── Tickets Jour (POS — factures du jour) ────────────────────────
        elif ep_key == "tickets_jour":
            jour = params.get("date", "")
            sql = (
                f"SELECT do_piece AS numero, "
                f"COALESCE(do_heure, '') AS heure, "
                f"COALESCE(ct_num, '') AS client, "
                f"COALESCE(do_total_ht, 0) AS total_ht, "
                f"do_total_ttc AS total_ttc, "
                f"COALESCE(do_net_a_payer, do_total_ttc) AS net_a_payer, "
                f"COALESCE(do_montant_regle, 0) AS montant_regle, "
                f"CASE WHEN COALESCE(do_montant_regle,0) >= COALESCE(do_net_a_payer, do_total_ttc) "
                f"  THEN 'Réglé' ELSE 'En cours' END AS statut, "
                f"'Espèces' AS mode_reglement "
                f"FROM {schema}.f_docentete "
                f"WHERE do_domaine = 3 "
                f"AND do_date::date = {'(:tkt_jour)::date' if jour else 'CURRENT_DATE'} "
                f"ORDER BY do_heure DESC, do_piece DESC "
                f"LIMIT :limit OFFSET :offset"
            )
            if jour:
                bind["tkt_jour"] = jour
        # ── Caisses (soldes par journal de caisse) ────────────────────────
        elif ep_key == "caisses":
            sql = (
                f"SELECT jo_num AS numero, CONCAT('Caisse — ', jo_num) AS nom, "
                f"COALESCE(SUM(ec_debit-ec_credit),0) AS solde, "
                f"COUNT(*) AS nb_operations "
                f"FROM {schema}.f_ecriturec "
                f"WHERE cg_num LIKE '53%' OR jo_num LIKE 'CA%' "
                f"GROUP BY jo_num "
                f"ORDER BY jo_num LIMIT :limit OFFSET :offset"
            )
        # ── Clôtures Caisse (mouvements caisse chronologiques) ────────────
        elif ep_key == "clotures_caisse":
            d_deb = _safe_date(params.get("date_debut", ""), "1900-01-01")
            d_fin = _safe_date(params.get("date_fin", ""), "2099-12-31")
            sql = (
                f"SELECT ec_date AS date, jo_num AS caisse, ec_libelle AS libelle, "
                f"ec_piece AS piece, "
                f"CASE WHEN ec_debit>0 THEN ec_debit ELSE 0 END AS entree, "
                f"CASE WHEN ec_credit>0 THEN ec_credit ELSE 0 END AS sortie, "
                f"ec_debit - ec_credit AS solde "
                f"FROM {schema}.f_ecriturec "
                f"WHERE (cg_num LIKE '53%' OR jo_num LIKE 'CA%') "
                f"AND ec_date BETWEEN :clt_d_deb AND :clt_d_fin "
                f"ORDER BY ec_date DESC, ec_no DESC "
                f"LIMIT :limit OFFSET :offset"
            )
            bind["clt_d_deb"] = d_deb
            bind["clt_d_fin"] = d_fin
        # ── Synthèse Financière (1 seul objet P&L) ───────────────────────
        elif ep_key == "synthese_financiere":
            sql = (
                f"SELECT ca_ht, ca_ht AS total_ventes_ht, achats_ht, "
                f"ca_ht - achats_ht AS marge_brute, "
                f"ROUND(CASE WHEN ca_ht>0 THEN (ca_ht-achats_ht)*100.0/ca_ht ELSE 0 END,1) AS taux_marge, "
                f"0 AS charges_personnel, "
                f"ca_ht - achats_ht AS resultat_exploitation, "
                f"ca_ht - achats_ht AS resultat, "
                f"ca_ht - achats_ht AS resultat_net, "
                f"nb_factures "
                f"FROM ( "
                f"  SELECT "
                f"  COALESCE((SELECT SUM(do_total_ht) FROM {schema}.f_docentete "
                f"    WHERE do_domaine=0 AND do_type IN (6,7) "
                f"    AND EXTRACT(YEAR FROM do_date)=EXTRACT(YEAR FROM CURRENT_DATE)),0) AS ca_ht, "
                f"  COALESCE((SELECT SUM(do_total_ht) FROM {schema}.f_docentete "
                f"    WHERE do_domaine=1 AND do_type IN (16,17) "
                f"    AND EXTRACT(YEAR FROM do_date)=EXTRACT(YEAR FROM CURRENT_DATE)),0) AS achats_ht, "
                f"  COALESCE((SELECT COUNT(*) FROM {schema}.f_docentete "
                f"    WHERE do_domaine=0 AND do_type IN (6,7) "
                f"    AND EXTRACT(YEAR FROM do_date)=EXTRACT(YEAR FROM CURRENT_DATE)),0) AS nb_factures "
                f") s LIMIT 1"
            )
        # ── Bilan Simplifié ───────────────────────────────────────────────
        elif ep_key == "bilan_simplifie":
            sql = (
                f"SELECT section, poste, poste AS libelle, montant FROM ("
                f"SELECT 'ACTIF' AS section, 'Stocks' AS poste, "
                f"COALESCE((SELECT SUM(s.as_qte_sto*COALESCE(a.ar_prixach,0)) "
                f"  FROM {schema}.f_artstock s JOIN {schema}.f_article a ON s.ar_ref=a.ar_ref),0) AS montant, 1 AS ord "
                f"UNION ALL SELECT 'ACTIF','Cr\u00e9ances Clients', "
                f"COALESCE((SELECT SUM(ct_encours) FROM {schema}.f_comptet WHERE ct_type=0),0), 2 "
                f"UNION ALL SELECT 'ACTIF','Tr\u00e9sorerie', "
                f"COALESCE((SELECT SUM(ec_debit - ec_credit) "
                f"  FROM {schema}.f_ecriturec e JOIN {schema}.f_compte_general cg ON cg.cg_num=e.cg_num "
                f"  WHERE cg.cg_num LIKE '51%' OR cg.cg_num LIKE '53%'),0), 3 "
                f"UNION ALL SELECT 'PASSIF','Dettes Fournisseurs', "
                f"COALESCE((SELECT SUM(ct_encours) FROM {schema}.f_comptet WHERE ct_type=1),0), 4 "
                f"UNION ALL SELECT 'R\u00c9SULTAT','Marge Brute Ann\u00e9e', "
                f"COALESCE((SELECT SUM(do_total_ht) FROM {schema}.f_docentete "
                f"  WHERE do_domaine=0 AND do_type IN (6,7) AND EXTRACT(YEAR FROM do_date)=EXTRACT(YEAR FROM CURRENT_DATE)),0)"
                f"-COALESCE((SELECT SUM(do_total_ht) FROM {schema}.f_docentete "
                f"  WHERE do_domaine=1 AND do_type IN (16,17) AND EXTRACT(YEAR FROM do_date)=EXTRACT(YEAR FROM CURRENT_DATE)),0), 5 "
                f") sub ORDER BY ord LIMIT :limit OFFSET :offset"
            )
        # ── SIG (Soldes Intermédiaires de Gestion) ────────────────────────
        elif ep_key == "sig":
            sql = (
                f"SELECT poste, poste AS libelle, montant FROM ("
                f"SELECT 'Chiffre d''Affaires' AS poste, "
                f"COALESCE((SELECT SUM(do_total_ht) FROM {schema}.f_docentete "
                f"  WHERE do_domaine=0 AND do_type IN (6,7) AND EXTRACT(YEAR FROM do_date)=EXTRACT(YEAR FROM CURRENT_DATE)),0) AS montant, 1 AS ord "
                f"UNION ALL SELECT 'Achats', "
                f"COALESCE((SELECT SUM(do_total_ht) FROM {schema}.f_docentete "
                f"  WHERE do_domaine=1 AND do_type IN (16,17) AND EXTRACT(YEAR FROM do_date)=EXTRACT(YEAR FROM CURRENT_DATE)),0), 2 "
                f"UNION ALL SELECT 'Marge Brute', "
                f"COALESCE((SELECT SUM(do_total_ht) FROM {schema}.f_docentete "
                f"  WHERE do_domaine=0 AND do_type IN (6,7) AND EXTRACT(YEAR FROM do_date)=EXTRACT(YEAR FROM CURRENT_DATE)),0)"
                f"-COALESCE((SELECT SUM(do_total_ht) FROM {schema}.f_docentete "
                f"  WHERE do_domaine=1 AND do_type IN (16,17) AND EXTRACT(YEAR FROM do_date)=EXTRACT(YEAR FROM CURRENT_DATE)),0), 3 "
                f"UNION ALL SELECT 'Valeur Stock', "
                f"COALESCE((SELECT SUM(s.as_qte_sto*COALESCE(a.ar_prixach,0)) "
                f"  FROM {schema}.f_artstock s JOIN {schema}.f_article a ON s.ar_ref=a.ar_ref),0), 4 "
                f"UNION ALL SELECT 'Encours Clients', "
                f"COALESCE((SELECT SUM(ct_encours) FROM {schema}.f_comptet WHERE ct_type=0),0), 5 "
                f") sub ORDER BY ord LIMIT :limit OFFSET :offset"
            )
        # ── TVA Détaillée (regroupée par taux) ────────────────────────────
        elif ep_key == "tva_detaillee":
            sql = (
                f"SELECT TO_CHAR(d.do_date,'Mon YYYY') AS periode, "
                f"EXTRACT(YEAR FROM d.do_date)*100+EXTRACT(MONTH FROM d.do_date) AS mois_num, "
                f"'TVA' AS journal, "
                f"ROUND(COALESCE(SUM(dl.dl_montant_ht),0),2) AS base_ht, "
                f"ROUND(COALESCE(SUM(dl.dl_montant_ttc-dl.dl_montant_ht),0),2) AS montant_tva, "
                f"ROUND(COALESCE(SUM(dl.dl_montant_ttc-dl.dl_montant_ht),0),2) AS tva_collectee, "
                f"ROUND(COALESCE(SUM(dl.dl_montant_ttc-dl.dl_montant_ht),0),2) AS tva_nette, "
                f"COUNT(DISTINCT d.do_piece) AS nb_factures "
                f"FROM {schema}.f_docligne dl "
                f"JOIN {schema}.f_docentete d ON d.do_piece=dl.do_piece AND d.do_type=dl.do_type "
                f"WHERE d.do_domaine=0 AND d.do_type IN (6,7) "
                f"AND d.do_date >= CURRENT_DATE - INTERVAL '1 year' "
                f"GROUP BY TO_CHAR(d.do_date,'Mon YYYY'), "
                f"EXTRACT(YEAR FROM d.do_date)*100+EXTRACT(MONTH FROM d.do_date) "
                f"ORDER BY mois_num DESC LIMIT :limit OFFSET :offset"
            )
        # ── Déclaration TVA ───────────────────────────────────────────────
        elif ep_key == "declaration_tva":
            sql = (
                f"SELECT TO_CHAR(d.do_date,'Mon YYYY') AS periode, "
                f"TO_CHAR(d.do_date,'Mon YYYY') AS libelle, "
                f"EXTRACT(YEAR FROM d.do_date) AS annee, "
                f"EXTRACT(MONTH FROM d.do_date) AS mois_num, "
                f"ROUND(COALESCE(SUM(dl.dl_montant_ht),0),2) AS base_ht, "
                f"ROUND(COALESCE(SUM(dl.dl_montant_ttc-dl.dl_montant_ht),0),2) AS tva_collectee, "
                f"ROUND(COALESCE(SUM(dl.dl_montant_ttc-dl.dl_montant_ht),0),2) AS montant "
                f"FROM {schema}.f_docligne dl "
                f"JOIN {schema}.f_docentete d ON d.do_piece=dl.do_piece AND d.do_type=dl.do_type "
                f"WHERE d.do_domaine=0 AND d.do_type IN (6,7) "
                f"AND d.do_date >= CURRENT_DATE - INTERVAL '2 years' "
                f"GROUP BY TO_CHAR(d.do_date,'Mon YYYY'), "
                f"EXTRACT(YEAR FROM d.do_date), EXTRACT(MONTH FROM d.do_date) "
                f"ORDER BY annee DESC, mois_num DESC LIMIT :limit OFFSET :offset"
            )
        # ── TVA par Journal ───────────────────────────────────────────────
        elif ep_key == "tva_par_journal":
            sql = (
                f"SELECT e.jo_num AS journal, "
                f"COALESCE(j.jo_intitule, e.jo_num) AS libelle, "
                f"ROUND(COALESCE(SUM(e.ec_debit),0),2) AS debit, "
                f"ROUND(COALESCE(SUM(e.ec_debit),0),2) AS base_ht, "
                f"ROUND(COALESCE(SUM(e.ec_credit),0),2) AS credit, "
                f"ROUND(COALESCE(SUM(e.ec_credit),0),2) AS montant_tva, "
                f"ROUND(COALESCE(SUM(e.ec_credit),0),2) AS tva, "
                f"ROUND(COALESCE(SUM(e.ec_debit) - SUM(e.ec_credit),0),2) AS solde "
                f"FROM {schema}.f_ecriturec e "
                f"LEFT JOIN {schema}.f_journal j ON j.jo_num=e.jo_num "
                f"JOIN {schema}.f_compte_general cg ON cg.cg_num=e.cg_num "
                f"WHERE (cg.cg_num LIKE '44%' OR cg.cg_num LIKE '45%') "
                f"AND e.ec_date >= CURRENT_DATE - INTERVAL '1 year' "
                f"GROUP BY e.jo_num, COALESCE(j.jo_intitule, e.jo_num) "
                f"ORDER BY ABS(SUM(e.ec_debit) - SUM(e.ec_credit)) DESC "
                f"LIMIT :limit OFFSET :offset"
            )
        # ── Règlements Clients / Paiements Fournisseurs ───────────────────
        elif ep_key in ("reglements_clients", "paiements_fournisseurs"):
            sens = 0 if ep_key == "reglements_clients" else 1
            sql = (
                f"SELECT r.ct_num AS tiers,"
                f"  COALESCE(c.ct_intitule,r.ct_num) AS nom,"
                f"  r.rg_date AS date_reglement,"
                f"  COALESCE(r.rg_piece,'') AS piece,"
                f"  COALESCE(r.rg_montant_r,0) AS montant,"
                f"  CASE r.rg_mode::int"
                f"    WHEN 0 THEN 'Ch\u00e8que' WHEN 1 THEN 'Virement' WHEN 2 THEN 'LCR'"
                f"    WHEN 3 THEN 'Esp\u00e8ces' WHEN 4 THEN 'Carte' WHEN 5 THEN 'Mobile'"
                f"    ELSE CONCAT('Mode ',r.rg_mode) END AS mode_paiement"
                f" FROM {schema}.f_reglement r"
                f" LEFT JOIN {schema}.f_comptet c ON c.ct_num=r.ct_num"
                f" WHERE r.rg_sens={sens}"
                f"   AND r.rg_date >= CURRENT_DATE - INTERVAL '6 months'"
                f" ORDER BY r.rg_date DESC"
                f" LIMIT :limit OFFSET :offset"
            )
        # ── Règlements par Mode de Paiement ───────────────────────────────
        elif ep_key == "reglements_par_mode":
            sql = (
                f"WITH total_g AS ("
                f"  SELECT COALESCE(SUM(rg_montant_r),1) AS v"
                f"  FROM {schema}.f_reglement"
                f"  WHERE rg_sens=0 AND rg_date >= CURRENT_DATE - INTERVAL '1 year'"
                f")"
                f"SELECT"
                f"  CASE rg_mode::int"
                f"    WHEN 0 THEN 'Ch\u00e8que' WHEN 1 THEN 'Virement' WHEN 2 THEN 'LCR'"
                f"    WHEN 3 THEN 'Esp\u00e8ces' WHEN 4 THEN 'Carte' WHEN 5 THEN 'Mobile'"
                f"    ELSE CONCAT('Mode ',rg_mode) END AS mode_paiement,"
                f"  COALESCE(SUM(rg_montant_r),0) AS montant_total,"
                f"  ROUND(COALESCE(SUM(rg_montant_r),0)/(SELECT v FROM total_g)*100,1) AS pct_total,"
                f"  COUNT(*) AS nb_reglements"
                f" FROM {schema}.f_reglement"
                f" WHERE rg_sens=0 AND rg_date >= CURRENT_DATE - INTERVAL '1 year'"
                f" GROUP BY rg_mode"
                f" ORDER BY montant_total DESC"
                f" LIMIT :limit OFFSET :offset"
            )
        # ── Évolution Trésorerie mensuelle ────────────────────────────────
        elif ep_key == "evolution_tresorerie":
            sql = (
                f"SELECT"
                f"  TO_CHAR(DATE_TRUNC('month',rg_date),'TMMonth YYYY') AS mois,"
                f"  EXTRACT(YEAR FROM rg_date)*100+EXTRACT(MONTH FROM rg_date) AS mois_num,"
                f"  ROUND(COALESCE(SUM(CASE WHEN rg_sens=0 THEN rg_montant_r ELSE 0 END),0),2) AS entrees,"
                f"  ROUND(COALESCE(SUM(CASE WHEN rg_sens=1 THEN rg_montant_r ELSE 0 END),0),2) AS sorties,"
                f"  ROUND(COALESCE(SUM(CASE WHEN rg_sens=0 THEN rg_montant_r ELSE -rg_montant_r END),0),2) AS flux_net"
                f" FROM {schema}.f_reglement"
                f" WHERE rg_date >= CURRENT_DATE - INTERVAL '6 months'"
                f" GROUP BY TO_CHAR(DATE_TRUNC('month',rg_date),'TMMonth YYYY'),"
                f"   EXTRACT(YEAR FROM rg_date)*100+EXTRACT(MONTH FROM rg_date)"
                f" ORDER BY mois_num DESC"
                f" LIMIT :limit OFFSET :offset"
            )
        # ── BFR — Besoin en Fonds de Roulement ───────────────────────────
        elif ep_key == "bfr":
            sql = (
                f"SELECT poste, ROUND(montant,2) AS montant FROM ("
                f"  SELECT 'Stocks' AS poste,"
                f"    COALESCE((SELECT SUM(s.as_qte_sto*COALESCE(a.ar_prixach,0))"
                f"      FROM {schema}.f_artstock s"
                f"      JOIN {schema}.f_article a ON a.ar_ref=s.ar_ref),0) AS montant, 1 AS ord"
                f"  UNION ALL SELECT 'Cr\u00e9ances Clients',"
                f"    COALESCE((SELECT SUM(ct_encours) FROM {schema}.f_comptet WHERE ct_type=0),0), 2"
                f"  UNION ALL SELECT 'Dettes Fournisseurs',"
                f"    -COALESCE((SELECT SUM(ct_encours) FROM {schema}.f_comptet WHERE ct_type=1),0), 3"
                f"  UNION ALL SELECT 'BFR Net',"
                f"    COALESCE((SELECT SUM(s.as_qte_sto*COALESCE(a.ar_prixach,0))"
                f"      FROM {schema}.f_artstock s"
                f"      JOIN {schema}.f_article a ON a.ar_ref=s.ar_ref),0)"
                f"    +COALESCE((SELECT SUM(ct_encours) FROM {schema}.f_comptet WHERE ct_type=0),0)"
                f"    -COALESCE((SELECT SUM(ct_encours) FROM {schema}.f_comptet WHERE ct_type=1),0), 4"
                f") sub ORDER BY ord LIMIT :limit OFFSET :offset"
            )
        # ── Flux de Trésorerie ────────────────────────────────────────────
        elif ep_key == "flux_tresorerie":
            sql = (
                f"SELECT EXTRACT(YEAR FROM rg_date) AS annee, "
                f"EXTRACT(MONTH FROM rg_date) AS mois_num, "
                f"CASE EXTRACT(MONTH FROM rg_date)::int "
                f"  WHEN 1 THEN 'Janvier' WHEN 2 THEN 'F\u00e9vrier' WHEN 3 THEN 'Mars' "
                f"  WHEN 4 THEN 'Avril' WHEN 5 THEN 'Mai' WHEN 6 THEN 'Juin' "
                f"  WHEN 7 THEN 'Juillet' WHEN 8 THEN 'Ao\u00fbt' WHEN 9 THEN 'Septembre' "
                f"  WHEN 10 THEN 'Octobre' WHEN 11 THEN 'Novembre' WHEN 12 THEN 'D\u00e9cembre' "
                f"  END AS mois, "
                f"ROUND(COALESCE(SUM(CASE WHEN rg_sens=0 THEN rg_montant_r ELSE 0 END),0),2) AS encaissements, "
                f"ROUND(COALESCE(SUM(CASE WHEN rg_sens=0 THEN rg_montant_r ELSE 0 END),0),2) AS entrees, "
                f"ROUND(COALESCE(SUM(CASE WHEN rg_sens=1 THEN rg_montant_r ELSE 0 END),0),2) AS decaissements, "
                f"ROUND(COALESCE(SUM(CASE WHEN rg_sens=1 THEN rg_montant_r ELSE 0 END),0),2) AS sorties, "
                f"ROUND(COALESCE(SUM(CASE WHEN rg_sens=0 THEN rg_montant_r ELSE -rg_montant_r END),0),2) AS flux_net "
                f"FROM {schema}.f_reglement "
                f"WHERE rg_date >= CURRENT_DATE - INTERVAL '12 months' "
                f"GROUP BY EXTRACT(YEAR FROM rg_date), EXTRACT(MONTH FROM rg_date) "
                f"ORDER BY annee DESC, mois_num DESC LIMIT :limit OFFSET :offset"
            )
        # ── Ratios Financiers ─────────────────────────────────────────────
        elif ep_key == "ratios_financiers":
            sql = (
                f"SELECT ratio, valeur FROM ("
                f"SELECT 'Taux de Marge (%)' AS ratio, "
                f"ROUND(CASE WHEN ca>0 THEN (ca-ach)/ca*100 ELSE 0 END,2) AS valeur, 1 AS ord "
                f"FROM (SELECT "
                f"  COALESCE((SELECT SUM(do_total_ht) FROM {schema}.f_docentete WHERE do_domaine=0 AND do_type IN (6,7) AND EXTRACT(YEAR FROM do_date)=EXTRACT(YEAR FROM CURRENT_DATE)),1) AS ca, "
                f"  COALESCE((SELECT SUM(do_total_ht) FROM {schema}.f_docentete WHERE do_domaine=1 AND do_type IN (16,17) AND EXTRACT(YEAR FROM do_date)=EXTRACT(YEAR FROM CURRENT_DATE)),0) AS ach, "
                f"  COALESCE((SELECT SUM(s.as_qte_sto*COALESCE(a.ar_prixach,0)) FROM {schema}.f_artstock s JOIN {schema}.f_article a ON s.ar_ref=a.ar_ref),0) AS stk "
                f") t "
                f"UNION ALL SELECT 'Rotation Stock (fois)', "
                f"ROUND(CASE WHEN stk>0 THEN ach/stk ELSE 0 END,2), 2 "
                f"FROM (SELECT "
                f"  COALESCE((SELECT SUM(do_total_ht) FROM {schema}.f_docentete WHERE do_domaine=1 AND do_type IN (16,17) AND EXTRACT(YEAR FROM do_date)=EXTRACT(YEAR FROM CURRENT_DATE)),0) AS ach, "
                f"  COALESCE((SELECT SUM(s.as_qte_sto*COALESCE(a.ar_prixach,0)) FROM {schema}.f_artstock s JOIN {schema}.f_article a ON s.ar_ref=a.ar_ref),1) AS stk "
                f") t "
                f"UNION ALL SELECT 'Couverture Stock (jours)', "
                f"ROUND(CASE WHEN ach>0 THEN stk/(ach/365.0) ELSE 0 END,1), 3 "
                f"FROM (SELECT "
                f"  COALESCE((SELECT SUM(do_total_ht) FROM {schema}.f_docentete WHERE do_domaine=1 AND do_type IN (16,17) AND EXTRACT(YEAR FROM do_date)=EXTRACT(YEAR FROM CURRENT_DATE)),1) AS ach, "
                f"  COALESCE((SELECT SUM(s.as_qte_sto*COALESCE(a.ar_prixach,0)) FROM {schema}.f_artstock s JOIN {schema}.f_article a ON s.ar_ref=a.ar_ref),0) AS stk "
                f") t "
                f") sub ORDER BY ord LIMIT :limit OFFSET :offset"
            )
        # ── Contrôle Équilibre Journaux ───────────────────────────────────
        elif ep_key == "controle_equilibre":
            sql = (
                f"SELECT e.jo_num AS journal, "
                f"COALESCE(j.jo_intitule, e.jo_num) AS libelle, "
                f"EXTRACT(YEAR FROM e.ec_date) AS annee, "
                f"EXTRACT(MONTH FROM e.ec_date) AS mois_num, "
                f"ROUND(COALESCE(SUM(e.ec_debit),0),2) AS total_debit, "
                f"ROUND(COALESCE(SUM(e.ec_credit),0),2) AS total_credit, "
                f"ROUND(COALESCE(SUM(e.ec_debit) - SUM(e.ec_credit),0),2) AS ecart, "
                f"ROUND(COALESCE(SUM(e.ec_debit) - SUM(e.ec_credit),0),2) AS solde "
                f"FROM {schema}.f_ecriturec e "
                f"LEFT JOIN {schema}.f_journal j ON j.jo_num=e.jo_num "
                f"WHERE e.ec_date >= CURRENT_DATE - INTERVAL '1 year' "
                f"GROUP BY e.jo_num, COALESCE(j.jo_intitule, e.jo_num), "
                f"EXTRACT(YEAR FROM e.ec_date), EXTRACT(MONTH FROM e.ec_date) "
                f"HAVING ABS(COALESCE(SUM(e.ec_debit) - SUM(e.ec_credit),0))>0.01 "
                f"ORDER BY annee DESC, mois_num DESC LIMIT :limit OFFSET :offset"
            )
        # ── Charges par Section (= CA par famille achat) ──────────────────
        elif ep_key == "charges_section":
            sql = (
                f"SELECT COALESCE(fa.fa_intitule,'Sans famille') AS section, "
                f"COALESCE(fa.fa_intitule,'Sans famille') AS libelle, "
                f"COALESCE(fa.fa_code_famille,'SANS') AS AN_Num, "
                f"ROUND(COALESCE(SUM(dl.dl_montant_ht),0),2) AS charges, "
                f"ROUND(COALESCE(SUM(dl.dl_montant_ht),0),2) AS ca_ht, "
                f"COUNT(DISTINCT d.do_piece) AS nb_factures "
                f"FROM {schema}.f_docligne dl "
                f"JOIN {schema}.f_docentete d ON d.do_piece=dl.do_piece AND d.do_type=dl.do_type "
                f"JOIN {schema}.f_article a ON a.ar_ref=dl.ar_ref "
                f"LEFT JOIN {schema}.f_famille fa ON fa.fa_code_famille=a.fa_code_famille "
                f"WHERE d.do_domaine=1 AND d.do_type IN (16,17) "
                f"AND EXTRACT(YEAR FROM d.do_date)=EXTRACT(YEAR FROM CURRENT_DATE) "
                f"GROUP BY fa.fa_intitule, fa.fa_code_famille "
                f"ORDER BY charges DESC LIMIT :limit OFFSET :offset"
            )
        # ── Résultat Analytique (par famille article) ─────────────────────
        elif ep_key == "resultat_analytique":
            sql = (
                f"SELECT COALESCE(fa.fa_intitule,'Sans famille') AS famille, "
                f"COALESCE(fa.fa_intitule,'Sans famille') AS libelle, "
                f"COALESCE(fa.fa_intitule,'Sans famille') AS section, "
                f"COALESCE(fa.fa_code_famille,'SANS') AS AN_Num, "
                f"ROUND(COALESCE(SUM(dl.dl_montant_ht),0),2) AS ca_ht, "
                f"ROUND(COALESCE(SUM(dl.dl_qte*COALESCE(a.ar_prixach,0)),0),2) AS cout, "
                f"ROUND(COALESCE(SUM(dl.dl_montant_ht),0)-COALESCE(SUM(dl.dl_qte*COALESCE(a.ar_prixach,0)),0),2) AS resultat, "
                f"ROUND(CASE WHEN COALESCE(SUM(dl.dl_montant_ht),0)>0 "
                f"  THEN (COALESCE(SUM(dl.dl_montant_ht),0)-COALESCE(SUM(dl.dl_qte*COALESCE(a.ar_prixach,0)),0)) "
                f"  /COALESCE(SUM(dl.dl_montant_ht),0)*100 ELSE 0 END,2) AS taux_marge, "
                f"ROUND(CASE WHEN COALESCE(SUM(dl.dl_montant_ht),0)>0 "
                f"  THEN (COALESCE(SUM(dl.dl_montant_ht),0)-COALESCE(SUM(dl.dl_qte*COALESCE(a.ar_prixach,0)),0)) "
                f"  /COALESCE(SUM(dl.dl_montant_ht),0)*100 ELSE 0 END,2) AS taux "
                f"FROM {schema}.f_docligne dl "
                f"JOIN {schema}.f_docentete d ON d.do_piece=dl.do_piece AND d.do_type=dl.do_type "
                f"JOIN {schema}.f_article a ON a.ar_ref=dl.ar_ref "
                f"LEFT JOIN {schema}.f_famille fa ON fa.fa_code_famille=a.fa_code_famille "
                f"WHERE d.do_domaine=0 AND d.do_type IN (6,7) "
                f"AND EXTRACT(YEAR FROM d.do_date)=EXTRACT(YEAR FROM CURRENT_DATE) "
                f"GROUP BY fa.fa_intitule, fa.fa_code_famille "
                f"ORDER BY ca_ht DESC LIMIT :limit OFFSET :offset"
            )
        # ── Échéancier Global ─────────────────────────────────────────────
        elif ep_key == "echeancier_global":
            sql = (
                f"SELECT d.ct_num AS tiers, d.ct_num AS \"CT_Num\", "
                f"COALESCE(c.ct_intitule, d.ct_num) AS nom, "
                f"COALESCE(c.ct_intitule, d.ct_num) AS \"CT_Intitule\", "
                f"d.do_piece AS piece, "
                f"d.do_date_livr AS date_echeance, "
                f"d.do_date_livr AS \"Date Ech.\", "
                f"CASE c.ct_type WHEN 0 THEN 'Client' ELSE 'Fournisseur' END AS type_tiers, "
                f"ROUND(COALESCE(d.do_total_ttc,0)-COALESCE(r.regle,0),2) AS montant, "
                f"ROUND(COALESCE(d.do_total_ttc,0)-COALESCE(r.regle,0),2) AS \"Montant\", "
                f"(CURRENT_DATE - d.do_date_livr::date) AS jours_retard "
                f"FROM {schema}.f_docentete d "
                f"JOIN {schema}.f_comptet c ON c.ct_num=d.ct_num "
                f"LEFT JOIN (SELECT do_piece,SUM(rc_montant) AS regle "
                f"  FROM {schema}.f_reglech GROUP BY do_piece) r ON r.do_piece=d.do_piece "
                f"WHERE d.do_type IN (6,7,16,17) "
                f"AND COALESCE(d.do_total_ttc,0)-COALESCE(r.regle,0)>0.01 "
                f"AND d.do_date_livr IS NOT NULL "
                f"ORDER BY d.do_date_livr ASC LIMIT :limit OFFSET :offset"
            )
        # ── Balance Âgée Fournisseurs ─────────────────────────────────────
        elif ep_key == "balance_agee_frs":
            sql = (
                f"SELECT d.ct_num AS tiers, d.ct_num AS \"CT_Num\", "
                f"COALESCE(c.ct_intitule, d.ct_num) AS nom, "
                f"COALESCE(c.ct_intitule, d.ct_num) AS fournisseur, "
                f"COALESCE(c.ct_intitule, d.ct_num) AS \"CT_Intitule\", "
                f"ROUND(COALESCE(SUM(CASE WHEN (CURRENT_DATE-d.do_date::date)<=30 THEN d.do_total_ttc ELSE 0 END),0),2) AS tranche_0_30, "
                f"ROUND(COALESCE(SUM(CASE WHEN (CURRENT_DATE-d.do_date::date) BETWEEN 31 AND 60 THEN d.do_total_ttc ELSE 0 END),0),2) AS tranche_31_60, "
                f"ROUND(COALESCE(SUM(CASE WHEN (CURRENT_DATE-d.do_date::date) BETWEEN 61 AND 90 THEN d.do_total_ttc ELSE 0 END),0),2) AS tranche_61_90, "
                f"ROUND(COALESCE(SUM(CASE WHEN (CURRENT_DATE-d.do_date::date)>90 THEN d.do_total_ttc ELSE 0 END),0),2) AS tranche_90_plus, "
                f"ROUND(COALESCE(SUM(d.do_total_ttc),0),2) AS total, "
                f"ROUND(COALESCE(SUM(d.do_total_ttc),0),2) AS \"Total\" "
                f"FROM {schema}.f_docentete d "
                f"JOIN {schema}.f_comptet c ON c.ct_num=d.ct_num "
                f"WHERE d.do_domaine=1 AND d.do_type IN (16,17) AND c.ct_type=1 "
                f"AND d.do_date >= CURRENT_DATE - INTERVAL '1 year' "
                f"GROUP BY d.ct_num, c.ct_intitule "
                f"ORDER BY total DESC LIMIT :limit OFFSET :offset"
            )
        # ── État de Lettrage ──────────────────────────────────────────────
        elif ep_key == "etat_lettrage":
            sql = (
                f"SELECT e.cg_num AS compte, e.cg_num AS \"CG_Num\", "
                f"COALESCE(cg.cg_intitule, e.cg_num) AS intitule, "
                f"e.ct_num AS tiers, e.ct_num AS \"CT_Num\", "
                f"COALESCE(c.ct_intitule,'') AS nom_tiers, "
                f"COUNT(*) AS nb_ecritures, "
                f"ROUND(COALESCE(SUM(e.ec_debit),0),2) AS total_debit, "
                f"ROUND(COALESCE(SUM(e.ec_credit),0),2) AS total_credit, "
                f"ROUND(COALESCE(SUM(e.ec_debit) - SUM(e.ec_credit),0),2) AS solde_non_lettre, "
                f"ROUND(COALESCE(SUM(e.ec_debit) - SUM(e.ec_credit),0),2) AS solde "
                f"FROM {schema}.f_ecriturec e "
                f"JOIN {schema}.f_compte_general cg ON cg.cg_num=e.cg_num "
                f"LEFT JOIN {schema}.f_comptet c ON c.ct_num=e.ct_num "
                f"WHERE (e.ec_lettrage IS NULL OR e.ec_lettrage='') AND e.cg_num LIKE '4%' "
                f"GROUP BY e.cg_num, cg.cg_intitule, e.ct_num, c.ct_intitule "
                f"HAVING ABS(COALESCE(SUM(e.ec_debit) - SUM(e.ec_credit),0))>0.01 "
                f"ORDER BY ABS(SUM(e.ec_debit) - SUM(e.ec_credit)) DESC "
                f"LIMIT :limit OFFSET :offset"
            )
        # ── Écritures Non Lettrées ────────────────────────────────────────
        elif ep_key == "ecritures_non_lettrees":
            enl_search = params.get("search", "")
            _enl_w = (
                f"AND (e.cg_num ILIKE :enl_s OR COALESCE(c.ct_intitule,'') ILIKE :enl_s "
                f"OR e.ec_libelle ILIKE :enl_s) "
            ) if enl_search else ""
            sql = (
                f"SELECT e.ec_date AS date, e.jo_num AS journal, "
                f"e.cg_num AS compte, "
                f"COALESCE(c.ct_intitule, COALESCE(e.ct_num,'')) AS tiers, "
                f"COALESCE(e.ec_libelle,'') AS libelle, "
                f"COALESCE(e.ec_debit,0) AS debit, "
                f"COALESCE(e.ec_credit,0) AS credit, "
                f"COALESCE(e.ec_debit,0) - COALESCE(e.ec_credit,0) AS solde "
                f"FROM {schema}.f_ecriturec e "
                f"LEFT JOIN {schema}.f_comptet c ON c.ct_num=e.ct_num "
                f"WHERE (e.ec_lettrage IS NULL OR e.ec_lettrage='') "
                f"AND e.cg_num LIKE '4%' "
                f"AND e.ec_date >= CURRENT_DATE - INTERVAL '2 years' "
                f"{_enl_w}"
                f"ORDER BY e.ec_date DESC "
                f"LIMIT :limit OFFSET :offset"
            )
            if enl_search:
                bind["enl_s"] = f"%{enl_search}%"
        # ── Comptes Sans Mouvement ────────────────────────────────────────
        elif ep_key == "comptes_sans_mvt":
            sql = (
                f"SELECT cg.cg_num AS compte, cg.cg_num AS \"CG_Num\", "
                f"cg.cg_intitule AS intitule, cg.cg_intitule AS \"CG_Intitule\" "
                f"FROM {schema}.f_compte_general cg "
                f"WHERE NOT EXISTS ( "
                f"  SELECT 1 FROM {schema}.f_ecriturec e "
                f"  WHERE e.cg_num=cg.cg_num "
                f"  AND e.ec_date >= CURRENT_DATE - INTERVAL '1 year') "
                f"ORDER BY cg.cg_num LIMIT :limit OFFSET :offset"
            )
        # ── Dépassement Encours ───────────────────────────────────────────
        elif ep_key == "depassement_encours":
            sql = (
                f"SELECT c.ct_num AS tiers, c.ct_intitule AS nom, "
                f"COALESCE(c.ct_encours,0) AS encours_actuel, "
                f"0 AS encours_autorise, "
                f"COALESCE(c.ct_encours,0) AS depassement, "
                f"100 AS taux_utilisation "
                f"FROM {schema}.f_comptet c "
                f"WHERE c.ct_type=0 AND COALESCE(c.ct_encours,0)>0 "
                f"ORDER BY encours_actuel DESC LIMIT :limit OFFSET :offset"
            )
        # ── Échéances chèques (règlements mode CHÈQUE non validés) ──────
        elif ep_key == "echeances_cheques":
            search = params.get("search", "")
            _ech_search_clause = "AND (r.ct_num ILIKE :ech_search OR COALESCE(c.ct_intitule,'') ILIKE :ech_search) " if search else ""
            sql = (
                f"SELECT CAST(r.rg_no AS TEXT) AS piece, "
                f"r.ct_num AS tiers, "
                f"COALESCE(c.ct_intitule, r.ct_num) AS nom_tiers, "
                f"r.rg_echeance AS date_echeance, "
                f"r.rg_montant_r AS montant, "
                f"EXTRACT(DAY FROM r.rg_echeance::timestamp - NOW()::timestamp)::int AS jours, "
                f"CASE WHEN r.rg_echeance::date < CURRENT_DATE THEN 'Echu' "
                f"     WHEN EXTRACT(DAY FROM r.rg_echeance::timestamp - NOW()::timestamp) <= 7 THEN 'Urgent' "
                f"     ELSE 'A venir' END AS statut "
                f"FROM {schema}.f_reglement r "
                f"LEFT JOIN {schema}.f_comptet c ON c.ct_num = r.ct_num "
                f"WHERE r.rg_mode::int = 0 AND r.rg_valide::int = 0 AND r.rg_echeance IS NOT NULL "
                f"{_ech_search_clause}"
                f"ORDER BY r.rg_echeance ASC LIMIT :limit OFFSET :offset"
            )
            if search:
                bind["ech_search"] = f"%{search}%"
        # ── Écritures comptables (lowercase aliases + intitulé compte) ───────────
        elif ep_key == "ecritures":
            sql = (
                f"SELECT sub.id, sub.date, sub.journal, sub.compte,"
                f"COALESCE(c.cg_intitule, sub.compte) AS intitule,"
                f"sub.piece, sub.libelle, sub.debit, sub.credit, sub.sens, sub.lettrage"
                f" FROM ("
                f"  SELECT ec_no AS id, ec_date AS date, jo_num AS journal,"
                f"  cg_num AS compte, ec_piece AS piece, ec_libelle AS libelle,"
                f"  ec_debit AS debit, ec_credit AS credit,"
                f"  ec_sens AS sens, ec_lettrage AS lettrage"
                f"  FROM {schema}.f_ecriturec {where_clause}"
                f"  ORDER BY ec_date DESC, ec_no DESC LIMIT :limit OFFSET :offset"
                f") sub"
                f" LEFT JOIN {schema}.f_compte_general c ON c.cg_num = sub.compte"
                f" ORDER BY sub.date DESC, sub.id DESC"
            )
        # ── Inventaire (stock réel vs minimum) ──────────────────────────────────
        elif ep_key == "inventaire":
            search = params.get("search", "")
            depot = params.get("depot")
            sql = (
                f"SELECT a.ar_ref AS reference, a.ar_design AS designation, "
                f"COALESCE(d.de_intitule, 'Principal') AS depot, "
                f"COALESCE(s.as_qte_mini, 0) AS qte_theorique, "
                f"COALESCE(s.as_qte_sto, 0) AS qte_reelle, "
                f"COALESCE(s.as_qte_sto, 0) - COALESCE(s.as_qte_mini, 0) AS ecart "
                f"FROM {schema}.f_artstock s "
                f"JOIN {schema}.f_article a ON a.ar_ref = s.ar_ref "
                f"LEFT JOIN {schema}.f_depot d ON d.de_no = s.de_no "
                f"WHERE a.ar_suivi_stock > 0 "
                f"{'AND (a.ar_ref ILIKE :inv_search OR a.ar_design ILIKE :inv_search) ' if search else ''}"
                f"{'AND s.de_no = :inv_depot ' if depot else ''}"
                f"ORDER BY a.ar_ref LIMIT :limit OFFSET :offset"
            )
            if search:
                bind["inv_search"] = f"%{search}%"
            if depot:
                try:
                    bind["inv_depot"] = int(depot)
                except (ValueError, TypeError):
                    pass
        # ── Règlements (lowercase aliases + nom_tiers JOIN + type_reglement label)
        elif ep_key == "reglements":
            sql = (
                f"SELECT sub.numero, sub.date, sub.tiers,"
                f"COALESCE(c.ct_intitule, sub.tiers) AS nom_tiers,"
                f"CASE sub.rg_mode::int"
                f"  WHEN 0 THEN 'Chèque' WHEN 1 THEN 'Virement' WHEN 2 THEN 'LCR'"
                f"  WHEN 3 THEN 'Espèces' WHEN 4 THEN 'Carte' WHEN 5 THEN 'Mobile'"
                f"  ELSE CONCAT('Mode ',sub.rg_mode) END AS type_reglement,"
                f"sub.montant, sub.piece, sub.journal, sub.sens, sub.reference, sub.valide"
                f" FROM ("
                f"  SELECT rg_no AS numero, rg_date AS date, ct_num AS tiers,"
                f"  rg_montant_r AS montant, rg_piece AS piece, jo_num AS journal,"
                f"  rg_reference AS reference, rg_valide AS valide, rg_mode,"
                f"  CASE rg_sens WHEN 0 THEN 'Encaissement' WHEN 1 THEN 'Décaissement'"
                f"  ELSE '—' END AS sens"
                f"  FROM {schema}.f_reglement {where_clause}"
                f"  ORDER BY rg_date DESC, rg_no DESC LIMIT :limit OFFSET :offset"
                f") sub"
                f" LEFT JOIN {schema}.f_comptet c ON c.ct_num = sub.tiers"
                f" ORDER BY sub.date DESC, sub.numero DESC"
            )
        # ── Articles (snake_case compatibles bridge + JOIN famille) ────────────
        elif ep_key == "articles":
            search = params.get("search", "")
            barcode = params.get("barcode")
            art_where = ""
            if barcode:
                art_where = "WHERE a.ar_ref = :art_bc"  # pas ar_codebarre (colonne optionnelle)
                bind["art_bc"] = barcode
            elif search:
                art_where = "WHERE (a.ar_ref ILIKE :art_s OR a.ar_design ILIKE :art_s)"
                bind["art_s"] = f"%{search}%"
            # Essai avec colonnes optionnelles (ar_unite_ven, ar_codebarre, ar_sommeil)
            sql_full = (
                f"SELECT a.ar_ref AS reference, a.ar_design AS libelle, "
                f"COALESCE(a.fa_code_famille,'') AS code_famille, "
                f"COALESCE(a.ar_prixven,0) AS prix_vente, COALESCE(a.ar_prixach,0) AS prix_achat, "
                f"COALESCE(a.ar_unite_ven,'') AS unite_vente, "
                f"COALESCE(a.ar_codebarre,'') AS code_barres, "
                f"COALESCE(a.ar_suivi_stock,0) AS suivi_stock, "
                f"COALESCE(a.ar_sommeil,0) AS article_inactif, "
                f"COALESCE(a.ar_type,0) AS ar_type "
                f"FROM {schema}.f_article a "
                f"{art_where} "
                f"ORDER BY a.ar_ref LIMIT :limit OFFSET :offset"
            )
            # Fallback sans colonnes optionnelles absentes sur tables anciennes
            sql_safe = (
                f"SELECT a.ar_ref AS reference, a.ar_design AS libelle, "
                f"COALESCE(a.fa_code_famille,'') AS code_famille, "
                f"COALESCE(a.ar_prixven,0) AS prix_vente, COALESCE(a.ar_prixach,0) AS prix_achat, "
                f"'' AS unite_vente, '' AS code_barres, "
                f"COALESCE(a.ar_suivi_stock,0) AS suivi_stock, "
                f"0 AS article_inactif, COALESCE(a.ar_type,0) AS ar_type "
                f"FROM {schema}.f_article a "
                f"{art_where} "
                f"ORDER BY a.ar_ref LIMIT :limit OFFSET :offset"
            )
            try:
                rows = db.execute(text(sql_full), bind).fetchall()
                result_rows = [dict(r._mapping) for r in rows]
                return {"success": True, "items": result_rows, "total": len(result_rows), "source": "vps"}
            except Exception as e_full:
                err_str = str(e_full)
                if "UndefinedColumn" in err_str or "does not exist" in err_str:
                    logger.warning(f"[vps_fallback/{ep_key}] Colonne manquante, retry safe: {err_str[:120]}")
                    try:
                        rows2 = db.execute(text(sql_safe), bind).fetchall()
                        result_rows2 = [dict(r._mapping) for r in rows2]
                        return {"success": True, "items": result_rows2, "total": len(result_rows2), "source": "vps_safe"}
                    except Exception as e2:
                        logger.error(f"[vps_fallback/{ep_key}] Safe query also failed: {e2}")
                        return {"success": False, "items": [], "error": str(e2)}
                raise
        # ── Familles (snake_case + nb_articles) ────────────────────────────────
        elif ep_key == "familles":
            sql = (
                f"SELECT f.fa_code_famille AS code, f.fa_intitule AS intitule, "
                f"COUNT(a.ar_ref) AS nb_articles "
                f"FROM {schema}.f_famille f "
                f"LEFT JOIN {schema}.f_article a ON a.fa_code_famille = f.fa_code_famille "
                f"GROUP BY f.fa_code_famille, f.fa_intitule "
                f"ORDER BY f.fa_intitule LIMIT :limit OFFSET :offset"
            )
        # ── Clients / Fournisseurs (snake_case compatibles bridge) ────────────
        elif ep_key in ("clients", "fournisseurs"):
            ct_type_val = 0 if ep_key == "clients" else 1
            search = params.get("search", "")
            ct_search = "AND (ct_num ILIKE :ct_s OR ct_intitule ILIKE :ct_s) " if search else ""
            if search:
                bind["ct_s"] = f"%{search}%"
            sql = (
                f"SELECT ct_num AS numero, ct_intitule AS intitule, ct_type, "
                f"COALESCE(ct_telephone,'') AS telephone, COALESCE(ct_email,'') AS email, "
                f"COALESCE(ct_ville,'') AS ville, COALESCE(ct_adresse,'') AS adresse, "
                f"COALESCE(ct_code_postal,'') AS code_postal, "
                f"COALESCE(ct_complement,'') AS complement "
                f"FROM {schema}.f_comptet "
                f"WHERE ct_type = {ct_type_val} {ct_search}"
                f"ORDER BY ct_intitule LIMIT :limit OFFSET :offset"
            )
        # ── Stock (snake_case + JOIN article + famille + dépôt) ────────────────
        elif ep_key == "stock":
            search = params.get("search", "")
            st_search = "AND (s.ar_ref ILIKE :st_s OR a.ar_design ILIKE :st_s) " if search else ""
            if search:
                bind["st_s"] = f"%{search}%"
            sql = (
                f"SELECT s.ar_ref AS reference, a.ar_design AS designation, "
                f"COALESCE(f.fa_intitule,'') AS famille, "
                f"COALESCE(d.de_intitule,'Principal') AS depot, "
                f"COALESCE(s.as_qte_sto,0) AS quantite, "
                f"COALESCE(a.ar_prixach,0) AS prix_achat, "
                f"COALESCE(a.ar_prixven,0) AS prix_vente, "
                f"ROUND(COALESCE(s.as_qte_sto,0)*COALESCE(a.ar_prixach,0),2) AS valeur_achat, "
                f"ROUND(COALESCE(s.as_qte_sto,0)*COALESCE(a.ar_prixven,0),2) AS valeur_vente "
                f"FROM {schema}.f_artstock s "
                f"JOIN {schema}.f_article a ON a.ar_ref = s.ar_ref "
                f"LEFT JOIN {schema}.f_famille f ON f.fa_code_famille = a.fa_code_famille "
                f"LEFT JOIN {schema}.f_depot d ON d.de_no = s.de_no "
                f"WHERE s.as_qte_sto <> 0 {st_search}"
                f"ORDER BY s.ar_ref LIMIT :limit OFFSET :offset"
            )
        # ── Dépôts (snake_case + nb_articles + valeur_stock) ─────────────────
        elif ep_key == "depots":
            sql = (
                f"SELECT d.de_no AS numero, d.de_intitule AS intitule, "
                f"COALESCE(d.de_adresse,'') AS adresse, "
                f"COALESCE(d.de_code_postal,'') AS code_postal, "
                f"COALESCE(d.de_ville,'') AS ville, "
                f"COUNT(DISTINCT s.ar_ref) AS nb_articles, "
                f"COALESCE(SUM(s.as_qte_sto * a.ar_prixach),0) AS valeur_stock "
                f"FROM {schema}.f_depot d "
                f"LEFT JOIN {schema}.f_artstock s ON s.de_no = d.de_no "
                f"LEFT JOIN {schema}.f_article a ON a.ar_ref = s.ar_ref "
                f"GROUP BY d.de_no, d.de_intitule, d.de_adresse, d.de_code_postal, d.de_ville "
                f"ORDER BY d.de_intitule LIMIT :limit OFFSET :offset"
            )
        # ── Mouvements stock (snake_case + JOIN article + dépôts) ─────────────
        elif ep_key == "mouvements_stock":
            mv_type = params.get("type", "")
            mv_filter = ""
            if mv_type == "entree":
                mv_filter = "AND e.do_type = 0"
            elif mv_type == "sortie":
                mv_filter = "AND e.do_type = 1"
            elif mv_type == "transfert":
                mv_filter = "AND e.do_type = 2"
            elif mv_type == "depreciation":
                mv_filter = "AND e.do_type = 3"
            # Filtres date
            mv_date_filter = ""
            if "ms_d_deb" in bind:
                mv_date_filter += " AND e.do_date >= :ms_d_deb"
            if "ms_d_fin" in bind:
                mv_date_filter += " AND e.do_date <= :ms_d_fin"
            sql = (
                f"SELECT TO_CHAR(e.do_date,'DD/MM/YYYY') AS date, "
                f"e.do_piece AS document, "
                f"CASE e.do_type WHEN 0 THEN 'Entr\u00e9e' WHEN 1 THEN 'Sortie' "
                f"  WHEN 2 THEN 'Transfert' WHEN 3 THEN 'D\u00e9pr\u00e9ciation' ELSE 'Autre' END AS type, "
                f"l.ar_ref AS reference, a.ar_design AS designation, "
                f"l.dl_qte AS quantite, "
                f"COALESCE(ds.de_intitule,'Principal') AS depot_source, "
                f"'' AS depot_dest "
                f"FROM {schema}.f_docligne l "
                f"JOIN {schema}.f_docentete e ON l.do_piece=e.do_piece AND l.do_type=e.do_type "
                f"JOIN {schema}.f_article a ON a.ar_ref=l.ar_ref "
                f"LEFT JOIN {schema}.f_depot ds ON ds.de_no=l.de_no "
                f"WHERE e.do_domaine=2 {mv_filter}{mv_date_filter} "
                f"ORDER BY e.do_date DESC, e.do_piece DESC "
                f"LIMIT :limit OFFSET :offset"
            )
        # ── Compte de Résultat (P&L depuis écritures par classe de compte) ──────
        elif ep_key == "compte_pnl":
            d_deb = _safe_date(params.get("date_debut", ""), "1900-01-01")
            d_fin = _safe_date(params.get("date_fin", ""), "2099-12-31")
            sql = (
                f"SELECT "
                f"  CASE "
                f"    WHEN LEFT(e.cg_num,1) = '7' THEN 'Produits' "
                f"    WHEN LEFT(e.cg_num,1) = '6' THEN 'Charges' "
                f"    ELSE 'Autre' END AS categorie, "
                f"  LEFT(e.cg_num,3) AS compte_prefix, "
                f"  COALESCE(c.cg_intitule, LEFT(e.cg_num,3)) AS libelle, "
                f"  COALESCE(SUM(e.ec_debit),0)  AS total_debit, "
                f"  COALESCE(SUM(e.ec_credit),0) AS total_credit, "
                f"  CASE WHEN LEFT(e.cg_num,1) = '7' "
                f"    THEN COALESCE(SUM(e.ec_credit),0) - COALESCE(SUM(e.ec_debit),0) "
                f"    WHEN LEFT(e.cg_num,1) = '6' "
                f"    THEN COALESCE(SUM(e.ec_debit),0) - COALESCE(SUM(e.ec_credit),0) "
                f"    ELSE 0 END AS montant "
                f"FROM {schema}.f_ecriturec e "
                f"LEFT JOIN {schema}.f_compte_general c ON c.cg_num = LEFT(e.cg_num,3) "
                f"WHERE e.ec_date BETWEEN :pnl_d_deb AND :pnl_d_fin "
                f"  AND LEFT(e.cg_num,1) IN ('6','7') "
                f"GROUP BY LEFT(e.cg_num,1), LEFT(e.cg_num,3), c.cg_intitule "
                f"ORDER BY categorie DESC, compte_prefix "
                f"LIMIT :limit OFFSET :offset"
            )
            bind["pnl_d_deb"] = d_deb
            bind["pnl_d_fin"] = d_fin
        # ── Journaux (snake_case compatibles bridge) ───────────────────────────
        elif ep_key == "journaux":
            sql = (
                f"SELECT jo_num AS numero, jo_num AS code, jo_intitule AS intitule, "
                f"CASE jo_type WHEN 0 THEN 'Achat' WHEN 1 THEN 'Vente' WHEN 2 THEN 'Tr\u00e9sorerie' "
                f"  WHEN 3 THEN 'G\u00e9n\u00e9ral' WHEN 4 THEN 'Situation' ELSE 'Autre' END AS type, "
                f"COALESCE(jo_compte_ctr,'') AS compte_ctr, "
                f"COALESCE(jo_actif, TRUE) AS actif "
                f"FROM {schema}.f_journal "
                f"ORDER BY jo_num LIMIT :limit OFFSET :offset"
            )
        else:
            sql = f"SELECT {cols} FROM {schema}.{table} {where_clause} ORDER BY 1 DESC LIMIT :limit OFFSET :offset"

        # Statement timeout PostgreSQL : configurable via VPS_STMT_TIMEOUT_MS
        # (défaut 120s — suffisant pour les plus grandes entreprises)
        try:
            db.execute(text(f"SET LOCAL statement_timeout = {_STMT_TIMEOUT_MS}"))
        except Exception:
            pass
        rows = db.execute(text(sql), bind).mappings().all()
        items = [dict(r) for r in rows]

        # Total réel : COUNT(*) sans LIMIT pour pagination correcte côté client
        # Uniquement si une pagination est utilisée (offset > 0 ou limit < résultat)
        real_total = len(items)
        if offset > 0 or (limit > 0 and len(items) == limit):
            try:
                # Construire la requête COUNT depuis le SQL (wrap dans subquery)
                count_sql = f"SELECT COUNT(*) FROM ({sql.rsplit('LIMIT', 1)[0]}) AS _cnt"
                cnt_bind = {k: v for k, v in bind.items() if k not in ('limit', 'offset')}
                cnt_row = db.execute(text(count_sql), cnt_bind).fetchone()
                if cnt_row:
                    real_total = cnt_row[0]
            except Exception as _ce:
                logger.debug(f"COUNT(*) skip {ep_key}: {_ce}")

        return {
            "success": True,
            "items": items,
            "total": real_total,
            "count": len(items),
            "_source": source.value,
            "_schema": schema,
        }
    except Exception as e:
        logger.error(f"VPS fetch {schema}.{ep_key}: {e}")
        return {"success": False, "error": str(e), "items": [], "total": 0, "_source": source.value}
