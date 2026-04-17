"""Add companies table and link to users (multi-tenant)

Revision ID: 002_add_companies
Revises: 001_initial_schema
Create Date: 2026-04-17

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import text

# Revision identifiers
revision = "002_add_companies"
down_revision = "001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Crée la table companies et ajoute company_id à mobile_users (idempotent)"""
    
    conn = op.get_bind()

    # 1. Créer table companies si elle n'existe pas
    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS companies (
            id SERIAL PRIMARY KEY,
            name VARCHAR(255) NOT NULL,
            slug VARCHAR(100) UNIQUE NOT NULL,
            siret VARCHAR(20) UNIQUE,
            vat_number VARCHAR(20),
            email VARCHAR(255),
            phone VARCHAR(20),
            address TEXT,
            city VARCHAR(100),
            country VARCHAR(100) NOT NULL DEFAULT 'Côte d''Ivoire',
            sqlserver_host VARCHAR(255),
            sqlserver_port INTEGER NOT NULL DEFAULT 1433,
            sqlserver_database VARCHAR(255),
            sqlserver_user VARCHAR(255),
            sqlserver_password TEXT,
            sqlserver_driver VARCHAR(100) NOT NULL DEFAULT 'ODBC Driver 17 for SQL Server',
            is_active BOOLEAN NOT NULL DEFAULT TRUE,
            subscription_plan VARCHAR(50) NOT NULL DEFAULT 'free',
            max_users INTEGER NOT NULL DEFAULT 5,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at TIMESTAMPTZ
        )
    """))

    # Index sur companies.name
    conn.execute(text("""
        CREATE INDEX IF NOT EXISTS ix_companies_name ON companies (name)
    """))
    # Index sur companies.slug
    conn.execute(text("""
        CREATE INDEX IF NOT EXISTS ix_companies_slug ON companies (slug)
    """))
    # Index sur companies.id
    conn.execute(text("""
        CREATE INDEX IF NOT EXISTS ix_companies_id ON companies (id)
    """))

    # 2. Ajouter colonne company_id à mobile_users si elle n'existe pas
    conn.execute(text("""
        ALTER TABLE mobile_users
        ADD COLUMN IF NOT EXISTS company_id INTEGER REFERENCES companies(id) ON DELETE SET NULL
    """))

    # 3. Index sur mobile_users.company_id
    conn.execute(text("""
        CREATE INDEX IF NOT EXISTS ix_mobile_users_company_id ON mobile_users (company_id)
    """))


def downgrade() -> None:
    """Supprime company_id et la table companies"""
    op.drop_index("ix_mobile_users_company_id", table_name="mobile_users")
    op.drop_constraint(
        "fk_mobile_users_company_id", "mobile_users", type_="foreignkey"
    )
    op.drop_column("mobile_users", "company_id")
    op.drop_table("companies")
