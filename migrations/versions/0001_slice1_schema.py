"""Create slice 1 tables, constraints, indexes, app_role and grants.

Revision ID: 0001_slice1_schema
Revises:
Create Date: 2026-12-31 00:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0001_slice1_schema"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "contracts",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("type", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("create_release", sa.Boolean(), nullable=False),
        sa.Column("max_amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("max_release_amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("can_exceed", sa.Boolean(), nullable=False),
        sa.Column("start_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("end_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("utc_offset", sa.SmallInteger(), nullable=False),
        sa.CheckConstraint("max_amount >= 0", name="ck_contracts_max_amount_non_negative"),
        sa.CheckConstraint(
            "max_release_amount >= 0", name="ck_contracts_max_release_amount_non_negative"
        ),
        sa.CheckConstraint("end_at > start_at", name="ck_contracts_window"),
        sa.CheckConstraint(
            "(type = 'BLANKET' AND create_release) OR (type = 'PRICE' AND NOT create_release) "
            "OR (type = 'PURCHASE')",
            name="ck_contracts_type_create_release",
        ),
        sa.CheckConstraint("status = 'APPR'", name="ck_contracts_status"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "releases",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("contract_id", sa.BigInteger(), nullable=False),
        sa.Column("release_no", sa.Integer(), nullable=False),
        sa.Column("pretax_amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("tax", sa.Numeric(12, 2), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("status IN ('WAPPR', 'APPR', 'CAN')", name="ck_releases_status"),
        sa.CheckConstraint("pretax_amount >= 0", name="ck_releases_pretax_amount_non_negative"),
        sa.CheckConstraint("tax >= 0", name="ck_releases_tax_non_negative"),
        sa.ForeignKeyConstraint(
            ["contract_id"], ["contracts.id"], name="fk_releases_contract_id_contracts"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "audit_event",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("entity_type", sa.String(length=16), nullable=False),
        sa.Column("entity_id", sa.BigInteger(), nullable=False),
        sa.Column("action", sa.String(length=16), nullable=False),
        sa.Column("old_status", sa.String(length=16), nullable=True),
        sa.Column("new_status", sa.String(length=16), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("utc_offset", sa.SmallInteger(), nullable=False),
        sa.CheckConstraint(
            "entity_type IN ('contract', 'release')", name="ck_audit_event_entity_type"
        ),
        sa.CheckConstraint("action IN ('CREATE', 'STATUS_CHANGE')", name="ck_audit_event_action"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ux_releases_contract_id_release_no",
        "releases",
        ["contract_id", "release_no"],
        unique=True,
    )
    op.create_index(
        "ix_audit_event_entity_type_entity_id", "audit_event", ["entity_type", "entity_id"]
    )

    op.execute(
        "DO $$ BEGIN "
        "IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'app_role') THEN "
        "CREATE ROLE app_role LOGIN PASSWORD 'app_password'; "
        "END IF; "
        "END $$"
    )
    op.execute("GRANT USAGE ON SCHEMA public TO app_role")
    op.execute("GRANT SELECT, INSERT ON contracts TO app_role")
    op.execute("GRANT SELECT, INSERT, UPDATE ON releases TO app_role")
    op.execute("GRANT SELECT, INSERT ON audit_event TO app_role")
    op.execute("GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO app_role")


def downgrade() -> None:
    op.drop_index("ix_audit_event_entity_type_entity_id", table_name="audit_event")
    op.drop_index("ux_releases_contract_id_release_no", table_name="releases")
    op.drop_table("audit_event")
    op.drop_table("releases")
    op.drop_table("contracts")
    op.execute(
        "DO $$ BEGIN "
        "IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'app_role') THEN "
        "DROP OWNED BY app_role; "
        "DROP ROLE app_role; "
        "END IF; "
        "END $$"
    )
