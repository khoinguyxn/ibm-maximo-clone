from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Enum,
    ForeignKey,
    Identity,
    Index,
    Integer,
    MetaData,
    Numeric,
    SmallInteger,
    String,
    Table,
)
from sqlalchemy.orm import registry, relationship

from app.features.contracts.contract import (
    Contract,
    ContractStatus,
    ContractType,
    Release,
    ReleaseStatus,
)

metadata = MetaData()

contracts = Table(
    "contracts",
    metadata,
    Column("id", BigInteger, Identity(), primary_key=True),
    Column("type", Enum(ContractType, native_enum=False, length=16), nullable=False),
    Column("status", Enum(ContractStatus, native_enum=False, length=16), nullable=False),
    Column("create_release", Boolean, nullable=False),
    Column("max_amount", Numeric(12, 2), nullable=False),
    Column("max_release_amount", Numeric(12, 2), nullable=False),
    Column("can_exceed", Boolean, nullable=False),
    Column("start_at", DateTime(timezone=True), nullable=False),
    Column("end_at", DateTime(timezone=True), nullable=False),
    Column("utc_offset", SmallInteger, nullable=False),
    CheckConstraint("max_amount >= 0", name="ck_contracts_max_amount_non_negative"),
    CheckConstraint("max_release_amount >= 0", name="ck_contracts_max_release_amount_non_negative"),
    CheckConstraint("end_at > start_at", name="ck_contracts_window"),
    CheckConstraint(
        "(type = 'BLANKET' AND create_release) OR (type = 'PRICE' AND NOT create_release) "
        "OR (type = 'PURCHASE')",
        name="ck_contracts_type_create_release",
    ),
    CheckConstraint("status = 'APPR'", name="ck_contracts_status"),
)

releases = Table(
    "releases",
    metadata,
    Column("id", BigInteger, Identity(), primary_key=True),
    Column(
        "contract_id",
        BigInteger,
        ForeignKey("contracts.id", name="fk_releases_contract_id_contracts"),
        nullable=False,
    ),
    Column("release_no", Integer, nullable=False),
    Column("pretax_amount", Numeric(12, 2), nullable=False),
    Column("tax", Numeric(12, 2), nullable=False),
    Column("status", Enum(ReleaseStatus, native_enum=False, length=16), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("approved_at", DateTime(timezone=True), nullable=True),
    CheckConstraint("status IN ('WAPPR', 'APPR', 'CAN')", name="ck_releases_status"),
    CheckConstraint("pretax_amount >= 0", name="ck_releases_pretax_amount_non_negative"),
    CheckConstraint("tax >= 0", name="ck_releases_tax_non_negative"),
    Index("ux_releases_contract_id_release_no", "contract_id", "release_no", unique=True),
)

audit_event = Table(
    "audit_event",
    metadata,
    Column("id", BigInteger, Identity(), primary_key=True),
    Column("entity_type", String(16), nullable=False),
    Column("entity_id", BigInteger, nullable=False),
    Column("action", String(16), nullable=False),
    Column("old_status", String(16), nullable=True),
    Column("new_status", String(16), nullable=False),
    Column("occurred_at", DateTime(timezone=True), nullable=False),
    Column("utc_offset", SmallInteger, nullable=False),
    CheckConstraint("entity_type IN ('contract', 'release')", name="ck_audit_event_entity_type"),
    CheckConstraint("action IN ('CREATE', 'STATUS_CHANGE')", name="ck_audit_event_action"),
    Index("ix_audit_event_entity_type_entity_id", "entity_type", "entity_id"),
)

mapper_registry = registry(metadata=metadata)

mapper_registry.map_imperatively(Release, releases)
mapper_registry.map_imperatively(
    Contract,
    contracts,
    properties={
        "releases": relationship(
            Release,
            order_by=releases.c.release_no,
            collection_class=list,
        )
    },
)
mapper_registry.configure()
