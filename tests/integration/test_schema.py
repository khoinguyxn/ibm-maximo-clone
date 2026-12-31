from collections.abc import Iterator
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, inspect, select, text
from sqlalchemy.exc import IntegrityError, ProgrammingError
from sqlalchemy.orm import Session

from app.features.contracts.contract import (
    Contract,
    ContractStatus,
    ContractType,
    Release,
    ReleaseStatus,
)

CONTRACT_INSERT = text(
    "INSERT INTO contracts (type, status, create_release, max_amount, max_release_amount, "
    "can_exceed, start_at, end_at, utc_offset) "
    "VALUES (:type, :status, :create_release, :max_amount, :max_release_amount, "
    ":can_exceed, :start_at, :end_at, :utc_offset) RETURNING id"
)
RELEASE_INSERT = text(
    "INSERT INTO releases (contract_id, release_no, pretax_amount, tax, status, created_at, "
    "approved_at) VALUES (:contract_id, :release_no, :pretax_amount, :tax, :status, "
    ":created_at, :approved_at) RETURNING id"
)
AUDIT_INSERT = text(
    "INSERT INTO audit_event (entity_type, entity_id, action, old_status, new_status, "
    "occurred_at, utc_offset) VALUES (:entity_type, :entity_id, :action, :old_status, "
    ":new_status, :occurred_at, :utc_offset) RETURNING id"
)


def _contract_values(**overrides: object) -> dict[str, object]:
    values: dict[str, object] = {
        "type": "BLANKET",
        "status": "APPR",
        "create_release": True,
        "max_amount": Decimal("1000.00"),
        "max_release_amount": Decimal("500.00"),
        "can_exceed": False,
        "start_at": datetime(2026, 12, 30, 17, 0, tzinfo=UTC),
        "end_at": datetime(2026, 12, 31, 17, 0, tzinfo=UTC),
        "utc_offset": 420,
    }
    values.update(overrides)
    return values


def _release_values(owning_contract_id: int, **overrides: object) -> dict[str, object]:
    values: dict[str, object] = {
        "contract_id": owning_contract_id,
        "release_no": 1,
        "pretax_amount": Decimal("100.00"),
        "tax": Decimal("10.00"),
        "status": "WAPPR",
        "created_at": datetime(2026, 12, 31, 1, 0, tzinfo=UTC),
        "approved_at": None,
    }
    values.update(overrides)
    return values


def _audit_values(**overrides: object) -> dict[str, object]:
    values: dict[str, object] = {
        "entity_type": "contract",
        "entity_id": 1,
        "action": "CREATE",
        "old_status": None,
        "new_status": "APPR",
        "occurred_at": datetime(2026, 12, 31, 1, 0, tzinfo=UTC),
        "utc_offset": 420,
    }
    values.update(overrides)
    return values


def _insert_contract(engine: Engine, **overrides: object) -> int:
    with engine.begin() as connection:
        return int(connection.execute(CONTRACT_INSERT, _contract_values(**overrides)).scalar_one())


def _insert_release(engine: Engine, contract_id: int, **overrides: object) -> int:
    with engine.begin() as connection:
        return int(
            connection.execute(
                RELEASE_INSERT, _release_values(contract_id, **overrides)
            ).scalar_one()
        )


def _insert_audit(engine: Engine, **overrides: object) -> int:
    with engine.begin() as connection:
        return int(connection.execute(AUDIT_INSERT, _audit_values(**overrides)).scalar_one())


@pytest.fixture(scope="function")
def role_engine(app_url: str) -> Iterator[Engine]:
    engine = create_engine(app_url)
    try:
        yield engine
    finally:
        engine.dispose()


def test_schema_tables_columns_and_indexes(owner_engine: Engine) -> None:
    # Arrange
    insp = inspect(owner_engine)

    # Act
    table_names = set(insp.get_table_names())
    audit_columns = {column["name"] for column in insp.get_columns("audit_event")}
    unique_release_indexes = [
        index
        for index in insp.get_indexes("releases")
        if index["unique"] and index["column_names"] == ["contract_id", "release_no"]
    ]

    # Assert
    assert {"contracts", "releases", "audit_event"} <= table_names
    assert audit_columns == {
        "id",
        "entity_type",
        "entity_id",
        "action",
        "old_status",
        "new_status",
        "occurred_at",
        "utc_offset",
    }
    assert "details" not in audit_columns
    assert len(unique_release_indexes) == 1
    assert insp.get_pk_constraint("contracts")["constrained_columns"] == ["id"]
    assert insp.get_pk_constraint("releases")["constrained_columns"] == ["id"]


def test_schema_has_exact_tables_and_single_head_revision(owner_engine: Engine) -> None:
    # Arrange
    insp = inspect(owner_engine)

    # Act
    table_names = set(insp.get_table_names())
    with owner_engine.connect() as connection:
        revisions = list(connection.scalars(text("SELECT version_num FROM alembic_version")))

    # Assert
    assert table_names == {"contracts", "releases", "audit_event", "alembic_version"}
    assert revisions == ["0001_slice1_schema"]


def test_primary_keys_are_identity_columns(owner_engine: Engine) -> None:
    # Arrange
    insp = inspect(owner_engine)

    # Act
    primary_keys = {
        table: insp.get_pk_constraint(table)["constrained_columns"]
        for table in ("contracts", "releases", "audit_event")
    }
    with owner_engine.connect() as connection:
        identity_columns = [
            tuple(row)
            for row in connection.execute(
                text(
                    "SELECT table_name, column_name FROM information_schema.columns "
                    "WHERE table_schema = 'public' AND is_identity = 'YES' "
                    "ORDER BY table_name, column_name"
                )
            )
        ]

    # Assert
    assert primary_keys == {
        "contracts": ["id"],
        "releases": ["id"],
        "audit_event": ["id"],
    }
    assert identity_columns == [
        ("audit_event", "id"),
        ("contracts", "id"),
        ("releases", "id"),
    ]


def test_releases_columns_and_nullability(owner_engine: Engine) -> None:
    # Arrange
    columns = {column["name"]: column for column in inspect(owner_engine).get_columns("releases")}

    # Act
    column_names = list(columns)
    nullable_columns = [name for name, column in columns.items() if column["nullable"]]

    # Assert
    assert column_names == [
        "id",
        "contract_id",
        "release_no",
        "pretax_amount",
        "tax",
        "status",
        "created_at",
        "approved_at",
    ]
    assert nullable_columns == ["approved_at"]


def test_audit_event_has_target_index(owner_engine: Engine) -> None:
    # Arrange
    insp = inspect(owner_engine)

    # Act
    indexes = [
        (index["column_names"], bool(index["unique"])) for index in insp.get_indexes("audit_event")
    ]

    # Assert
    assert indexes == [(["entity_type", "entity_id"], False)]


@pytest.mark.parametrize(
    ("overrides", "constraint"),
    [
        pytest.param(
            {"max_amount": Decimal("-0.01")},
            "ck_contracts_max_amount_non_negative",
            id="negative-max-amount",
        ),
        pytest.param(
            {"max_release_amount": Decimal("-0.01")},
            "ck_contracts_max_release_amount_non_negative",
            id="negative-max-release-amount",
        ),
        pytest.param(
            {"end_at": datetime(2026, 12, 30, 17, 0, tzinfo=UTC)},
            "ck_contracts_window",
            id="end-not-after-start",
        ),
        pytest.param(
            {"type": "BLANKET", "create_release": False},
            "ck_contracts_type_create_release",
            id="blanket-without-release-creation",
        ),
        pytest.param(
            {"type": "PRICE", "create_release": True},
            "ck_contracts_type_create_release",
            id="price-with-release-creation",
        ),
        pytest.param({"status": "WAPPR"}, "ck_contracts_status", id="contract-status-not-appr"),
    ],
)
def test_contracts_reject_invalid_rows(
    owner_engine: Engine, overrides: dict[str, object], constraint: str
) -> None:
    # Arrange
    # Act
    with pytest.raises(IntegrityError) as exc_info:
        _insert_contract(owner_engine, **overrides)

    # Assert
    assert constraint in str(exc_info.value)


@pytest.mark.parametrize(
    ("contract_type", "create_release", "max_amount", "max_release_amount"),
    [
        ("BLANKET", True, Decimal("1000.00"), Decimal("500.00")),
        ("PRICE", False, Decimal("1000.00"), Decimal("500.00")),
        ("PURCHASE", True, Decimal("0"), Decimal("0")),
        ("PURCHASE", False, Decimal("1000.00"), Decimal("500.00")),
    ],
    ids=["blanket", "price", "purchase-enabled-zero-limits", "purchase-disabled"],
)
def test_contracts_accept_valid_rows(
    owner_engine: Engine,
    contract_type: str,
    create_release: bool,
    max_amount: Decimal,
    max_release_amount: Decimal,
) -> None:
    # Arrange
    # Act
    contract_id = _insert_contract(
        owner_engine,
        type=contract_type,
        create_release=create_release,
        max_amount=max_amount,
        max_release_amount=max_release_amount,
    )

    # Assert
    assert contract_id > 0


@pytest.mark.parametrize(
    ("overrides", "constraint"),
    [
        pytest.param(
            {"pretax_amount": Decimal("-0.01")},
            "ck_releases_pretax_amount_non_negative",
            id="negative-pretax-amount",
        ),
        pytest.param(
            {"tax": Decimal("-0.01")},
            "ck_releases_tax_non_negative",
            id="negative-tax",
        ),
        pytest.param({"status": "CLOSE"}, "ck_releases_status", id="unknown-release-status"),
        pytest.param(
            {"contract_id": 2_147_483_647},
            "fk_releases_contract_id_contracts",
            id="missing-contract",
        ),
    ],
)
def test_releases_reject_invalid_rows(
    owner_engine: Engine, overrides: dict[str, object], constraint: str
) -> None:
    # Arrange
    contract_id = _insert_contract(owner_engine)
    values = _release_values(contract_id, **overrides)

    # Act
    with pytest.raises(IntegrityError) as exc_info:
        with owner_engine.begin() as connection:
            connection.execute(RELEASE_INSERT, values)

    # Assert
    assert constraint in str(exc_info.value)


def test_releases_reject_duplicate_contract_release_no(owner_engine: Engine) -> None:
    # Arrange
    contract_id = _insert_contract(owner_engine)
    _insert_release(owner_engine, contract_id, release_no=1)

    # Act
    with pytest.raises(IntegrityError) as exc_info:
        _insert_release(owner_engine, contract_id, release_no=1)

    # Assert
    assert "ux_releases_contract_id_release_no" in str(exc_info.value)


@pytest.mark.parametrize(
    ("status", "approved_at", "pretax_amount", "tax"),
    [
        ("WAPPR", None, Decimal("0"), Decimal("0")),
        ("APPR", datetime(2026, 12, 31, 2, 0, tzinfo=UTC), Decimal("100.00"), Decimal("10.00")),
        ("CAN", None, Decimal("100.00"), Decimal("10.00")),
    ],
    ids=["waiting-zero-amounts", "approved", "cancelled"],
)
def test_releases_accept_valid_rows(
    owner_engine: Engine,
    status: str,
    approved_at: datetime | None,
    pretax_amount: Decimal,
    tax: Decimal,
) -> None:
    # Arrange
    contract_id = _insert_contract(owner_engine)

    # Act
    release_id = _insert_release(
        owner_engine,
        contract_id,
        status=status,
        approved_at=approved_at,
        pretax_amount=pretax_amount,
        tax=tax,
    )

    # Assert
    assert release_id > 0


@pytest.mark.parametrize(
    ("overrides", "constraint"),
    [
        pytest.param(
            {"entity_type": "contracts"},
            "ck_audit_event_entity_type",
            id="unknown-entity-type",
        ),
        pytest.param({"action": "DELETE"}, "ck_audit_event_action", id="unknown-action"),
    ],
)
def test_audit_events_reject_invalid_rows(
    owner_engine: Engine, overrides: dict[str, object], constraint: str
) -> None:
    # Arrange
    values = _audit_values(**overrides)

    # Act
    with pytest.raises(IntegrityError) as exc_info:
        with owner_engine.begin() as connection:
            connection.execute(AUDIT_INSERT, values)

    # Assert
    assert constraint in str(exc_info.value)


@pytest.mark.parametrize(
    ("entity_type", "action", "old_status", "new_status"),
    [
        ("contract", "CREATE", None, "APPR"),
        ("release", "STATUS_CHANGE", "WAPPR", "APPR"),
    ],
    ids=["contract-create", "release-status-change"],
)
def test_audit_events_accept_valid_rows(
    owner_engine: Engine,
    entity_type: str,
    action: str,
    old_status: str | None,
    new_status: str,
) -> None:
    # Arrange
    # Act
    event_id = _insert_audit(
        owner_engine,
        entity_type=entity_type,
        action=action,
        old_status=old_status,
        new_status=new_status,
    )

    # Assert
    assert event_id > 0


def test_app_role_can_login(role_engine: Engine) -> None:
    # Arrange
    # Act
    with role_engine.connect() as connection:
        current_user = connection.execute(text("SELECT current_user")).scalar_one()

    # Assert
    assert current_user == "app_role"


def test_app_role_can_insert_and_select_contracts(role_engine: Engine) -> None:
    # Arrange
    # Act
    with role_engine.begin() as connection:
        contract_id = connection.execute(CONTRACT_INSERT, _contract_values()).scalar_one()
    with role_engine.connect() as connection:
        selected_id = connection.execute(
            text("SELECT id FROM contracts WHERE id = :id"), {"id": contract_id}
        ).scalar_one()

    # Assert
    assert selected_id == contract_id


def test_app_role_can_insert_and_update_releases(role_engine: Engine) -> None:
    # Arrange
    with role_engine.begin() as connection:
        contract_id = connection.execute(CONTRACT_INSERT, _contract_values()).scalar_one()

    # Act
    with role_engine.begin() as connection:
        release_id = connection.execute(RELEASE_INSERT, _release_values(contract_id)).scalar_one()
    with role_engine.begin() as connection:
        connection.execute(
            text("UPDATE releases SET status = 'APPR', approved_at = :approved_at WHERE id = :id"),
            {"approved_at": datetime(2026, 12, 31, 2, 0, tzinfo=UTC), "id": release_id},
        )
    with role_engine.connect() as connection:
        status = connection.execute(
            text("SELECT status FROM releases WHERE id = :id"), {"id": release_id}
        ).scalar_one()

    # Assert
    assert status == "APPR"


def test_app_role_can_insert_and_select_audit_events(role_engine: Engine) -> None:
    # Arrange
    values = _audit_values(
        entity_type="release",
        action="STATUS_CHANGE",
        old_status="WAPPR",
        new_status="APPR",
    )

    # Act
    with role_engine.begin() as connection:
        event_id = connection.execute(AUDIT_INSERT, values).scalar_one()
    with role_engine.connect() as connection:
        row = connection.execute(
            text("SELECT id, old_status, new_status FROM audit_event WHERE id = :id"),
            {"id": event_id},
        ).one()

    # Assert
    assert tuple(row) == (event_id, "WAPPR", "APPR")


@pytest.mark.parametrize(
    "statement",
    [
        pytest.param(
            "UPDATE audit_event SET new_status = 'APPR' WHERE id = :id", id="update-audit-event"
        ),
        pytest.param("DELETE FROM audit_event WHERE id = :id", id="delete-audit-event"),
    ],
)
def test_app_role_cannot_update_or_delete_audit_events(
    role_engine: Engine, owner_engine: Engine, statement: str
) -> None:
    # Arrange
    event_id = _insert_audit(owner_engine)

    # Act
    with pytest.raises(ProgrammingError) as exc_info:
        with role_engine.begin() as connection:
            connection.execute(text(statement), {"id": event_id})

    # Assert
    assert "permission denied for table audit_event" in str(exc_info.value)
    with owner_engine.connect() as connection:
        remaining = connection.execute(
            text("SELECT count(*) FROM audit_event WHERE id = :id"), {"id": event_id}
        ).scalar_one()
    assert remaining == 1


@pytest.mark.parametrize(
    "statement",
    [
        pytest.param("UPDATE contracts SET status = 'APPR' WHERE id = :id", id="update-contract"),
        pytest.param("DELETE FROM contracts WHERE id = :id", id="delete-contract"),
    ],
)
def test_app_role_cannot_update_or_delete_contracts(
    role_engine: Engine, owner_engine: Engine, statement: str
) -> None:
    # Arrange
    contract_id = _insert_contract(owner_engine)

    # Act
    with pytest.raises(ProgrammingError) as exc_info:
        with role_engine.begin() as connection:
            connection.execute(text(statement), {"id": contract_id})

    # Assert
    assert "permission denied for table contracts" in str(exc_info.value)
    with owner_engine.connect() as connection:
        remaining = connection.execute(
            text("SELECT count(*) FROM contracts WHERE id = :id"), {"id": contract_id}
        ).scalar_one()
    assert remaining == 1


def test_app_role_cannot_delete_releases(role_engine: Engine, owner_engine: Engine) -> None:
    # Arrange
    contract_id = _insert_contract(owner_engine)
    release_id = _insert_release(owner_engine, contract_id)

    # Act
    with pytest.raises(ProgrammingError) as exc_info:
        with role_engine.begin() as connection:
            connection.execute(text("DELETE FROM releases WHERE id = :id"), {"id": release_id})

    # Assert
    assert "permission denied for table releases" in str(exc_info.value)
    with owner_engine.connect() as connection:
        remaining = connection.execute(
            text("SELECT count(*) FROM releases WHERE id = :id"), {"id": release_id}
        ).scalar_one()
    assert remaining == 1


def test_imperative_mapping_round_trips_contract_with_ordered_releases(
    owner_engine: Engine,
) -> None:
    # Arrange
    created_at = datetime(2026, 12, 31, 1, 0, tzinfo=UTC)
    with Session(owner_engine) as session:
        contract = Contract(
            type=ContractType.BLANKET,
            status=ContractStatus.APPR,
            create_release=True,
            max_amount=Decimal("1000.00"),
            max_release_amount=Decimal("500.00"),
            can_exceed=False,
            start_at=datetime(2026, 12, 30, 17, 0, tzinfo=UTC),
            end_at=datetime(2026, 12, 31, 17, 0, tzinfo=UTC),
            utc_offset=420,
        )
        session.add(contract)
        session.flush()
        contract_id = contract.id
        assert contract_id is not None
        session.add_all(
            [
                Release(
                    contract_id=contract_id,
                    release_no=2,
                    pretax_amount=Decimal("200.00"),
                    tax=Decimal("20.00"),
                    status=ReleaseStatus.APPR,
                    created_at=created_at,
                    approved_at=created_at,
                ),
                Release(
                    contract_id=contract_id,
                    release_no=1,
                    pretax_amount=Decimal("100.00"),
                    tax=Decimal("10.00"),
                    status=ReleaseStatus.WAPPR,
                    created_at=created_at,
                    approved_at=None,
                ),
            ]
        )
        session.commit()

    # Act
    with Session(owner_engine) as session:
        loaded = session.scalars(select(Contract)).one()
        loaded_id = loaded.id
        loaded_type = loaded.type
        loaded_status = loaded.status
        release_nos = [release.release_no for release in loaded.releases]
        release_statuses = [release.status for release in loaded.releases]

    # Assert
    assert loaded_id == contract_id
    assert loaded_type is ContractType.BLANKET
    assert loaded_status is ContractStatus.APPR
    assert release_nos == [1, 2]
    assert release_statuses == [ReleaseStatus.WAPPR, ReleaseStatus.APPR]


def test_migration_downgrade_drops_tables_and_app_role(owner_engine: Engine) -> None:
    # Arrange
    config = Config(str(Path(__file__).resolve().parents[2] / "alembic.ini"))

    # Act
    command.downgrade(config, "base")

    # Assert
    with owner_engine.connect() as connection:
        role_exists = connection.execute(
            text("SELECT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'app_role')")
        ).scalar_one()
    assert set(inspect(owner_engine).get_table_names()) == {"alembic_version"}
    assert role_exists is False
