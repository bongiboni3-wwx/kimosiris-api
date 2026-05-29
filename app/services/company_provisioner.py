"""
Company Provisioner — Crée et gère les schémas PostgreSQL par company.
Chaque company a son propre schéma isolé (multi-tenant).
"""

from sqlalchemy.orm import Session
from sqlalchemy import text
from app.core.logging import get_logger

logger = get_logger(__name__)


# Tables du schéma Sage-compatible sur PostgreSQL
SCHEMA_DDL = """
-- Tiers (Clients + Fournisseurs)
CREATE TABLE IF NOT EXISTS {schema}.f_comptet (
    ct_num          VARCHAR(17) PRIMARY KEY,
    ct_intitule     VARCHAR(69),
    ct_type         SMALLINT DEFAULT 0,   -- 0=Client, 1=Fournisseur
    ct_adresse      VARCHAR(69),
    ct_complement   VARCHAR(69),
    ct_ville        VARCHAR(17),
    ct_pays         VARCHAR(35) DEFAULT 'Côte d''Ivoire',
    ct_telephone    VARCHAR(21),
    ct_email        VARCHAR(69),
    ct_siret        VARCHAR(14),
    ct_tva_num      VARCHAR(25),
    ct_devise       VARCHAR(3) DEFAULT 'XOF',
    ct_encours      NUMERIC(24,6) DEFAULT 0,
    ct_encours_max  NUMERIC(24,6) DEFAULT 0,
    ct_commentaire  TEXT,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ
);

-- Familles Articles
CREATE TABLE IF NOT EXISTS {schema}.f_famille (
    fa_code_famille VARCHAR(10) PRIMARY KEY,
    fa_intitule     VARCHAR(69),
    fa_type         SMALLINT DEFAULT 0
);

-- Dépôts/Entrepôts
CREATE TABLE IF NOT EXISTS {schema}.f_depot (
    de_no           SERIAL PRIMARY KEY,
    de_intitule     VARCHAR(35),
    de_adresse      VARCHAR(69),
    de_ville        VARCHAR(17),
    de_principal    BOOLEAN DEFAULT FALSE
);

-- Articles
CREATE TABLE IF NOT EXISTS {schema}.f_article (
    ar_ref          VARCHAR(18) PRIMARY KEY,
    ar_design       VARCHAR(69),
    fa_code_famille VARCHAR(10) REFERENCES {schema}.f_famille(fa_code_famille),
    ar_prixven      NUMERIC(24,6) DEFAULT 0,
    ar_prixach      NUMERIC(24,6) DEFAULT 0,
    ar_unite_ven    VARCHAR(9),
    ar_unite_ach    VARCHAR(9),
    ar_codebarre    VARCHAR(50),           -- EAN13 / code-barres
    ar_sommeil      SMALLINT DEFAULT 0,    -- 0=Actif, 1=En sommeil (Sage AR_Sommeil)
    ar_tva          NUMERIC(5,2) DEFAULT 18.0,
    ar_suivi_stock  SMALLINT DEFAULT 1,  -- 0=Sans, 1=FIFO, 2=CMUP
    ar_type         SMALLINT DEFAULT 0,    -- 0=Standard, 1=Composé, 2=Composant
    ar_qte_mini     NUMERIC(24,6) DEFAULT 0,
    ar_qte_maxi     NUMERIC(24,6) DEFAULT 0,
    ar_poids_net    NUMERIC(24,6) DEFAULT 0,
    ar_commentaire  TEXT,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ
);

-- En-têtes Documents Commerciaux (Sage 100 F_DOCENTETE compatible)
CREATE TABLE IF NOT EXISTS {schema}.f_docentete (
    do_domaine      SMALLINT NOT NULL,    -- 0=Vente, 1=Achat, 2=Stock
    do_type         SMALLINT NOT NULL,    -- 0=Devis 1=BC 2=PL 3=BL 4=BR 5=AV 6=FA 7=FC (vente) / 10-17 (achat)
    do_piece        VARCHAR(13) PRIMARY KEY,
    do_date         DATE,
    do_date_livr    DATE,
    ct_num          VARCHAR(17) REFERENCES {schema}.f_comptet(ct_num),
    do_tiers        VARCHAR(17),          -- Alias DO_Tiers (= ct_num, Sage compat.)
    do_devise       VARCHAR(3) DEFAULT 'XOF',
    do_total_ht     NUMERIC(24,6) DEFAULT 0,
    do_total_tva    NUMERIC(24,6) DEFAULT 0,
    do_total_ttc    NUMERIC(24,6) DEFAULT 0,
    do_statut       SMALLINT DEFAULT 0,   -- 0=En cours, 1=Clôturé, 2=Annulé
    do_ref          VARCHAR(17),
    do_commentaire  TEXT,
    do_expedie      BOOLEAN DEFAULT FALSE,
    do_coord01      VARCHAR(69),          -- Adresse ligne 1
    do_coord02      VARCHAR(69),          -- Adresse ligne 2
    do_coord03      VARCHAR(69),          -- Ville livraison
    do_coord04      VARCHAR(69),          -- Téléphone livraison
    do_txescompte   NUMERIC(5,2) DEFAULT 0,
    n_reglement     SMALLINT DEFAULT 0,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ
);

-- Lignes Documents Commerciaux
CREATE TABLE IF NOT EXISTS {schema}.f_docligne (
    dl_ligne        SERIAL PRIMARY KEY,
    do_piece        VARCHAR(13) REFERENCES {schema}.f_docentete(do_piece),
    ar_ref          VARCHAR(18) REFERENCES {schema}.f_article(ar_ref),
    dl_design       VARCHAR(69),
    dl_qte          NUMERIC(24,6) DEFAULT 0,
    dl_prix_unitaire NUMERIC(24,6) DEFAULT 0,
    dl_remise       NUMERIC(5,2) DEFAULT 0,
    dl_montant_ht   NUMERIC(24,6) DEFAULT 0,
    dl_tva          NUMERIC(5,2) DEFAULT 18.0,
    dl_montant_ttc  NUMERIC(24,6) DEFAULT 0,
    de_no           INTEGER DEFAULT 1,
    dl_no_serie     VARCHAR(30),
    dl_commentaire  TEXT
);

-- Stocks par Dépôt (colonnes Sage 100 exactes)
CREATE TABLE IF NOT EXISTS {schema}.f_artstock (
    ar_ref          VARCHAR(18) REFERENCES {schema}.f_article(ar_ref),
    de_no           INTEGER REFERENCES {schema}.f_depot(de_no),
    as_qte_sto      NUMERIC(24,6) DEFAULT 0,   -- QteSto  (Sage 100: AS_QteSto)
    as_qte_res      NUMERIC(24,6) DEFAULT 0,   -- Réservé (Sage 100: AS_QteRes)
    as_qte_com      NUMERIC(24,6) DEFAULT 0,   -- Commandé (Sage 100: AS_QteCom)
    as_pamp         NUMERIC(24,6) DEFAULT 0,   -- Prix Achat Moyen Pondéré (Sage 100: AS_Pamp)
    PRIMARY KEY (ar_ref, de_no)
);

-- Mouvements de Stock
CREATE TABLE IF NOT EXISTS {schema}.f_artstockmouv (
    am_id           SERIAL PRIMARY KEY,
    ar_ref          VARCHAR(18) REFERENCES {schema}.f_article(ar_ref),
    de_no           INTEGER DEFAULT 1,
    am_mouvement    SMALLINT,   -- 1=Entrée, 2=Sortie, 3=Transfert
    am_qte          NUMERIC(24,6) DEFAULT 0,
    am_prix_unit    NUMERIC(24,6) DEFAULT 0,
    do_piece        VARCHAR(13),
    am_date         DATE DEFAULT CURRENT_DATE,
    am_commentaire  TEXT,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

-- Journaux Comptables (compatible Sage 100 F_JOURNAL)
CREATE TABLE IF NOT EXISTS {schema}.f_journal (
    jo_num          VARCHAR(6) PRIMARY KEY,
    jo_intitule     VARCHAR(35),
    jo_type         SMALLINT DEFAULT 0,  -- 0=Vente, 1=Achat, 2=Banque, 3=Divers(OD), 4=Caisse, 5=A-nouveau
    jo_compte_ctr   VARCHAR(13),         -- compte de contrepartie (banque/caisse)
    jo_actif        BOOLEAN DEFAULT TRUE,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);
-- Journaux par défaut
INSERT INTO {schema}.f_journal (jo_num, jo_intitule, jo_type) VALUES
    ('VTE', 'Ventes', 0),
    ('ACH', 'Achats', 1),
    ('BQ',  'Banque', 2),
    ('CA',  'Caisse', 4),
    ('OD',  'Opérations Diverses', 3),
    ('AN',  'A-Nouveaux', 5)
ON CONFLICT (jo_num) DO NOTHING;

-- Écritures Comptables (compatible Sage 100 F_ECRITUREC)
CREATE TABLE IF NOT EXISTS {schema}.f_ecriturec (
    ec_no           SERIAL PRIMARY KEY,
    jo_num          VARCHAR(6),
    ec_piece        VARCHAR(13),
    ec_date         DATE NOT NULL,
    ct_num          VARCHAR(17),              -- compte tiers (nullable)
    cg_num          VARCHAR(13) NOT NULL,      -- compte général SYSCOHADA/PCG
    ec_libelle      VARCHAR(69),
    ec_debit        NUMERIC(24,6) DEFAULT 0,
    ec_credit       NUMERIC(24,6) DEFAULT 0,
    ec_sens         SMALLINT DEFAULT 0,        -- 0=Débit, 1=Crédit
    ec_lettrage     VARCHAR(3),
    ec_lettrage_date DATE,
    ec_valide       BOOLEAN DEFAULT FALSE,
    ec_origine      VARCHAR(20) DEFAULT 'MANUEL', -- VENTE, ACHAT, REGLEMENT, DEPENSE, MANUEL
    ec_origine_id   INTEGER,                  -- ID de la pièce d'origine
    created_at      TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_ec_date    ON {schema}.f_ecriturec(ec_date);
CREATE INDEX IF NOT EXISTS idx_ec_jo_num  ON {schema}.f_ecriturec(jo_num);
CREATE INDEX IF NOT EXISTS idx_ec_cg_num  ON {schema}.f_ecriturec(cg_num);
CREATE INDEX IF NOT EXISTS idx_ec_ct_num  ON {schema}.f_ecriturec(ct_num);

-- Compatibilité : ancien nom f_ecritures → vue ou alias
CREATE TABLE IF NOT EXISTS {schema}.f_ecritures (
    ec_id           SERIAL PRIMARY KEY,
    jo_num          VARCHAR(6),
    ec_piece        VARCHAR(13),
    ec_date         DATE,
    ct_num          VARCHAR(17),
    ec_libelle      VARCHAR(69),
    ec_debit        NUMERIC(24,6) DEFAULT 0,
    ec_credit       NUMERIC(24,6) DEFAULT 0,
    ec_compte       VARCHAR(13),
    ec_lettrage     VARCHAR(3),
    ec_valide       BOOLEAN DEFAULT FALSE,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

-- Plan Comptable Général (SYSCOHADA / PCG adapté)
CREATE TABLE IF NOT EXISTS {schema}.f_compte_general (
    cg_num          VARCHAR(13) PRIMARY KEY,
    cg_intitule     VARCHAR(69) NOT NULL,
    cg_classe       SMALLINT,   -- 1-9
    cg_type         SMALLINT DEFAULT 0, -- 0=Bilan, 1=Résultat, 2=Ordre/Régul
    cg_nature       SMALLINT DEFAULT 0, -- 0=Actif, 1=Passif, 2=Charge, 3=Produit
    cg_collectif    VARCHAR(2),         -- CT=Clients, FO=Fournisseurs, SA=Salaires
    cg_actif        BOOLEAN DEFAULT TRUE,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

-- Règlements (compatible Sage 100 F_REGLEMENT)
CREATE TABLE IF NOT EXISTS {schema}.f_reglement (
    rg_no           SERIAL PRIMARY KEY,
    ct_num          VARCHAR(17),
    rg_date         DATE,
    rg_echeance     DATE,
    rg_montant_r    NUMERIC(24,6) DEFAULT 0,  -- montant réglé
    rg_montant_d    NUMERIC(24,6) DEFAULT 0,  -- montant dû (pour partiel)
    rg_mode         SMALLINT DEFAULT 0,        -- 0=Chèque,1=Virement,2=Espèces,3=Prélèvement,4=Mobile Money
    rg_banque       VARCHAR(35),
    rg_reference    VARCHAR(35),              -- nº chèque / réf virement
    rg_piece        VARCHAR(13),              -- pièce liée (facture)
    jo_num          VARCHAR(6) DEFAULT 'BQ',  -- journal
    rg_sens         SMALLINT DEFAULT 0,        -- 0=client(encaissement), 1=fournisseur(décaissement)
    rg_lettrage     VARCHAR(3),
    rg_origine      VARCHAR(20) DEFAULT 'MANUEL',  -- MANUEL, VENTE, ACHAT, IMPORT
    rg_valide       BOOLEAN DEFAULT FALSE,
    ec_no_lie       INTEGER,                  -- écriture liée auto-générée
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS idx_rg_ct_num   ON {schema}.f_reglement(ct_num);
CREATE INDEX IF NOT EXISTS idx_rg_date     ON {schema}.f_reglement(rg_date);
CREATE INDEX IF NOT EXISTS idx_rg_sens     ON {schema}.f_reglement(rg_sens);

-- Dépenses (module VPS, non Sage)
CREATE TABLE IF NOT EXISTS {schema}.f_depense (
    dep_no          SERIAL PRIMARY KEY,
    dep_date        DATE NOT NULL,
    dep_libelle     VARCHAR(69) NOT NULL,
    dep_montant     NUMERIC(24,6) DEFAULT 0,
    dep_tva         NUMERIC(5,2) DEFAULT 0,
    dep_montant_ttc NUMERIC(24,6) DEFAULT 0,
    dep_categorie   VARCHAR(35),              -- Loyer, Transport, Salaires, Fournitures…
    dep_compte      VARCHAR(13) DEFAULT '6',  -- Compte PCG/SYSCOHADA (6xxx)
    dep_beneficiaire VARCHAR(69),
    dep_mode        SMALLINT DEFAULT 2,        -- 0=Chèque,1=Virement,2=Espèces,3=Prélèvement,4=Mobile Money
    dep_banque      VARCHAR(35),
    dep_reference   VARCHAR(35),
    jo_num          VARCHAR(6) DEFAULT 'OD',
    dep_valide      BOOLEAN DEFAULT FALSE,
    ec_no_lie       INTEGER,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS idx_dep_date    ON {schema}.f_depense(dep_date);
CREATE INDEX IF NOT EXISTS idx_dep_cat     ON {schema}.f_depense(dep_categorie);

-- Collaborateurs (Sage 100 F_COLLABORATEUR)
CREATE TABLE IF NOT EXISTS {schema}.f_collaborateur (
    co_no           SERIAL PRIMARY KEY,
    co_nom          VARCHAR(35) NOT NULL,
    co_prenom       VARCHAR(35),
    co_fonction     VARCHAR(35),
    co_telephone    VARCHAR(21),
    co_email        VARCHAR(69),
    co_actif        BOOLEAN DEFAULT TRUE,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

-- Taux TVA (Sage 100 F_TAXE)
CREATE TABLE IF NOT EXISTS {schema}.f_taxe (
    ta_code         VARCHAR(5) PRIMARY KEY,
    ta_intitule     VARCHAR(35),
    ta_taux         NUMERIC(6,3) DEFAULT 0,
    ta_sens         SMALLINT DEFAULT 0,     -- 0=Collectée, 1=Déductible
    ta_compte_collecte    VARCHAR(13),
    ta_compte_deductible  VARCHAR(13)
);

-- Conditionnements (Sage 100 F_CONDITION)
CREATE TABLE IF NOT EXISTS {schema}.f_condition (
    ec_no           SERIAL PRIMARY KEY,
    ec_intitule     VARCHAR(35),
    ec_quantite     NUMERIC(24,6) DEFAULT 1
);

-- Nomenclatures articles (Sage 100 F_NOMENCLAT)
CREATE TABLE IF NOT EXISTS {schema}.f_nomenclat (
    n_no            SERIAL PRIMARY KEY,
    no_ref_compose  VARCHAR(18) REFERENCES {schema}.f_article(ar_ref) ON DELETE CASCADE,
    no_ref_composant VARCHAR(18) REFERENCES {schema}.f_article(ar_ref) ON DELETE RESTRICT,
    no_qte          NUMERIC(24,6) DEFAULT 1,
    no_type         SMALLINT DEFAULT 0,     -- 0=Standard, 1=Variante
    UNIQUE (no_ref_compose, no_ref_composant)
);

-- Unités de vente (Sage 100 F_UNITEVENTE)
CREATE TABLE IF NOT EXISTS {schema}.f_unitevente (
    u_intitule      VARCHAR(35) PRIMARY KEY,
    u_coeff         NUMERIC(24,6) DEFAULT 1
);

-- Journal de Synchronisation Bridge
CREATE TABLE IF NOT EXISTS {schema}.wwx_sync_log (
    sync_id         SERIAL PRIMARY KEY,
    sync_date       TIMESTAMPTZ DEFAULT NOW(),
    endpoint        VARCHAR(100),
    direction       VARCHAR(10),   -- 'pull' ou 'push'
    records_synced  INTEGER DEFAULT 0,
    status          VARCHAR(20) DEFAULT 'ok',
    error_msg       TEXT
);

-- Données de session/préférences locales
CREATE TABLE IF NOT EXISTS {schema}.wwx_settings (
    key             VARCHAR(100) PRIMARY KEY,
    value           TEXT,
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);
"""


class CompanyProvisioner:
    """
    Gère la création et le cycle de vie des schémas PostgreSQL
    dédiés à chaque company (multi-tenant isolation).
    """

    def __init__(self, db: Session):
        self.db = db

    def provision_schema(self, schema_name: str) -> bool:
        """
        Crée le schéma PostgreSQL pour une company avec toutes ses tables.
        Idempotent — peut être appelé plusieurs fois sans erreur.
        """
        self._validate_schema_name(schema_name)

        try:
            # Créer le schéma
            self.db.execute(text(f"CREATE SCHEMA IF NOT EXISTS {schema_name}"))
            logger.info(f"📦 Schéma créé: {schema_name}")

            # Créer les tables
            ddl = SCHEMA_DDL.replace("{schema}", schema_name)
            for statement in ddl.split(";"):
                stmt = statement.strip()
                if stmt:
                    self.db.execute(text(stmt))

            # Données initiales
            self._seed_defaults(schema_name)

            self.db.commit()
            logger.info(f"✅ Schéma {schema_name} provisionné avec succès")
            return True

        except Exception as e:
            self.db.rollback()
            logger.error(f"❌ Erreur provision schéma {schema_name}: {e}", exc_info=True)
            raise

    def _seed_defaults(self, schema_name: str):
        """Insère les données par défaut (dépôt principal, journaux de base)."""
        self.db.execute(text(f"""
            INSERT INTO {schema_name}.f_depot (de_intitule, de_principal)
            VALUES ('Dépôt Principal', TRUE)
            ON CONFLICT DO NOTHING
        """))
        default_journals = [
            ("VT", "Ventes", 0),
            ("AC", "Achats", 1),
            ("BQ", "Banque", 2),
            ("CA", "Caisse", 2),
            ("OD", "Opérations Diverses", 3),
        ]
        for jo_num, intitule, jo_type in default_journals:
            self.db.execute(text(f"""
                INSERT INTO {schema_name}.f_journal (jo_num, jo_intitule, jo_type)
                VALUES (:num, :intitule, :type)
                ON CONFLICT DO NOTHING
            """), {"num": jo_num, "intitule": intitule, "type": jo_type})

        # Paramètre de mode opératoire
        self.db.execute(text(f"""
            INSERT INTO {schema_name}.wwx_settings (key, value)
            VALUES ('initialized_at', NOW()::TEXT)
            ON CONFLICT (key) DO NOTHING
        """))

    def drop_schema(self, schema_name: str) -> bool:
        """Supprime le schéma d'une company (irréversible)."""
        self._validate_schema_name(schema_name)
        self.db.execute(text(f"DROP SCHEMA IF EXISTS {schema_name} CASCADE"))
        self.db.commit()
        logger.warning(f"🗑️ Schéma supprimé: {schema_name}")
        return True

    def schema_exists(self, schema_name: str) -> bool:
        """Vérifie si le schéma existe."""
        result = self.db.execute(text(
            "SELECT schema_name FROM information_schema.schemata WHERE schema_name = :name"
        ), {"name": schema_name}).fetchone()
        return result is not None

    def _validate_schema_name(self, schema_name: str):
        """Valide le nom du schéma contre les injections SQL."""
        import re
        if not re.match(r'^co_[a-z0-9_]+$', schema_name):
            raise ValueError(f"Nom de schéma invalide: {schema_name}")
