from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from enum import StrEnum

import pytest

from app.common.errors import Error
from app.features.contracts.contract import (
    Contract,
    ContractStatus,
    ContractType,
    Release,
    ReleaseStatus,
)
from app.features.contracts.errors import ContractErrors

START = datetime(2026, 12, 31, 0, 0, tzinfo=UTC)
END = datetime(2027, 1, 1, 0, 0, tzinfo=UTC)
NOW = datetime(2026, 12, 31, 10, 0, tzinfo=UTC)
BEFORE_START = START - timedelta(seconds=1)
AFTER_END = END + timedelta(seconds=1)


def make_release(
    *,
    id: int | None,
    pretax_amount: Decimal,
    release_no: int = 1,
    contract_id: int | None = 1,
    tax: Decimal = Decimal("0"),
    status: ReleaseStatus = ReleaseStatus.WAPPR,
    created_at: datetime = NOW,
    approved_at: datetime | None = None,
) -> Release:
    return Release(
        contract_id=contract_id,
        release_no=release_no,
        pretax_amount=pretax_amount,
        tax=tax,
        status=status,
        created_at=created_at,
        approved_at=approved_at,
        id=id,
    )


def make_contract(
    *,
    type: ContractType = ContractType.BLANKET,
    status: ContractStatus = ContractStatus.APPR,
    create_release: bool = True,
    max_amount: Decimal = Decimal("1000"),
    max_release_amount: Decimal = Decimal("1000"),
    can_exceed: bool = False,
    start_at: datetime = START,
    end_at: datetime = END,
    utc_offset: int = 420,
    id: int | None = 1,
    releases: list[Release] | None = None,
) -> Contract:
    contract = Contract(
        type=type,
        status=status,
        create_release=create_release,
        max_amount=max_amount,
        max_release_amount=max_release_amount,
        can_exceed=can_exceed,
        start_at=start_at,
        end_at=end_at,
        utc_offset=utc_offset,
        id=id,
    )
    if releases is not None:
        contract.releases = releases
    return contract


def make_exceedable_overrun_contract() -> tuple[Contract, Release, Release]:
    committed = make_release(
        id=1, release_no=1, pretax_amount=Decimal("200"), status=ReleaseStatus.APPR
    )
    candidate = make_release(id=2, release_no=2, pretax_amount=Decimal("200"))
    contract = make_contract(
        max_amount=Decimal("350"),
        max_release_amount=Decimal("250"),
        can_exceed=True,
        releases=[committed, candidate],
    )
    return contract, committed, candidate


@pytest.mark.parametrize(
    ("enum", "expected"),
    [
        pytest.param(ContractType, ["BLANKET", "PRICE", "PURCHASE"], id="contract-type"),
        pytest.param(ContractStatus, ["APPR"], id="contract-status"),
        pytest.param(ReleaseStatus, ["WAPPR", "APPR", "CAN"], id="release-status"),
    ],
)
def test_enums_are_string_enums_with_spec_values(enum: type[StrEnum], expected: list[str]) -> None:
    # Arrange
    # (the enum class and its expected values are provided by parametrize)
    # Act
    actual = [member.value for member in enum]
    # Assert
    assert actual == expected
    assert issubclass(enum, str)


def test_contract_defaults_to_an_independent_empty_release_list() -> None:
    # Arrange
    first = make_contract()
    second = make_contract(id=2)
    # Act
    first.releases.append(make_release(id=1, pretax_amount=Decimal("100")))
    # Assert
    assert second.releases == []
    assert [release.id for release in first.releases] == [1]


def test_contract_id_defaults_to_none() -> None:
    # Arrange
    contract = Contract(
        type=ContractType.BLANKET,
        status=ContractStatus.APPR,
        create_release=True,
        max_amount=Decimal("1000"),
        max_release_amount=Decimal("500"),
        can_exceed=False,
        start_at=START,
        end_at=END,
        utc_offset=420,
    )
    # Act
    contract_id = contract.id
    # Assert
    assert contract_id is None


def test_committed_sums_only_approved_releases() -> None:
    # Arrange
    contract = make_contract(
        max_amount=Decimal("1000"),
        releases=[
            make_release(
                id=1, release_no=1, pretax_amount=Decimal("500"), status=ReleaseStatus.APPR
            ),
            make_release(
                id=2, release_no=2, pretax_amount=Decimal("600"), status=ReleaseStatus.WAPPR
            ),
            make_release(
                id=3, release_no=3, pretax_amount=Decimal("300"), status=ReleaseStatus.CAN
            ),
        ],
    )
    # Act
    committed = contract.committed
    # Assert
    assert committed == Decimal("500")


def test_uncommitted_sums_only_waiting_releases() -> None:
    # Arrange
    contract = make_contract(
        max_amount=Decimal("1000"),
        releases=[
            make_release(
                id=1, release_no=1, pretax_amount=Decimal("500"), status=ReleaseStatus.APPR
            ),
            make_release(
                id=2, release_no=2, pretax_amount=Decimal("600"), status=ReleaseStatus.WAPPR
            ),
            make_release(
                id=3, release_no=3, pretax_amount=Decimal("300"), status=ReleaseStatus.CAN
            ),
        ],
    )
    # Act
    uncommitted = contract.uncommitted
    # Assert
    assert uncommitted == Decimal("600")


def test_remaining_is_max_amount_minus_committed() -> None:
    # Arrange
    contract = make_contract(
        max_amount=Decimal("1000"),
        releases=[
            make_release(
                id=1, release_no=1, pretax_amount=Decimal("500"), status=ReleaseStatus.APPR
            ),
            make_release(id=2, release_no=2, pretax_amount=Decimal("600")),
        ],
    )
    # Act
    remaining = contract.remaining
    # Assert
    assert remaining == Decimal("500")


def test_remaining_can_be_negative_for_exceedable_contract() -> None:
    # Arrange
    contract = make_contract(
        max_amount=Decimal("350"),
        can_exceed=True,
        releases=[
            make_release(id=1, pretax_amount=Decimal("400"), status=ReleaseStatus.APPR),
        ],
    )
    # Act
    remaining = contract.remaining
    # Assert
    assert contract.committed == Decimal("400")
    assert contract.uncommitted == Decimal("0")
    assert remaining == Decimal("-50")


def test_empty_contract_has_zero_balances_and_full_remaining() -> None:
    # Arrange
    contract = make_contract()
    # Act
    committed = contract.committed
    uncommitted = contract.uncommitted
    remaining = contract.remaining
    # Assert
    assert (committed, uncommitted, remaining) == (
        Decimal("0"),
        Decimal("0"),
        Decimal("1000"),
    )


@pytest.mark.parametrize(
    ("now", "create_release", "contract_type", "expected_code", "expected_status"),
    [
        pytest.param(BEFORE_START, True, ContractType.BLANKET, "BMXAA0767E", 422, id="not-started"),
        pytest.param(
            BEFORE_START,
            False,
            ContractType.PRICE,
            "BMXAA0767E",
            422,
            id="not-started-before-disabled",
        ),
        pytest.param(END, True, ContractType.BLANKET, "BMXAA0775E", 422, id="expired-at-end-at"),
        pytest.param(
            AFTER_END, True, ContractType.BLANKET, "BMXAA0775E", 422, id="expired-after-end-at"
        ),
        pytest.param(
            END,
            False,
            ContractType.PRICE,
            "BMXAA0775E",
            422,
            id="expired-price-before-disabled",
        ),
        pytest.param(
            NOW, False, ContractType.PRICE, "RELEASE_NOT_ALLOWED", 422, id="active-disabled"
        ),
    ],
)
def test_request_release_rejections_use_expected_code_and_leave_releases_unchanged(
    now: datetime,
    create_release: bool,
    contract_type: ContractType,
    expected_code: str,
    expected_status: int,
) -> None:
    # Arrange
    contract = make_contract(type=contract_type, create_release=create_release)
    # Act
    result = contract.request_release(now=now, pretax_amount=Decimal("100"), tax=Decimal("10"))
    # Assert
    assert result.value is None
    assert result.error is not None
    assert (result.error.code, result.error.http_status) == (expected_code, expected_status)
    assert contract.releases == []


def test_request_release_succeeds_at_start_at() -> None:
    # Arrange
    contract = make_contract()
    # Act
    result = contract.request_release(now=START, pretax_amount=Decimal("100"), tax=Decimal("10"))
    # Assert
    assert result.error is None
    assert result.value is not None
    assert result.value.created_at == START
    assert contract.releases == [result.value]


def test_request_release_assigns_first_release_no_and_wappr_fields() -> None:
    # Arrange
    contract = make_contract(id=7)
    # Act
    result = contract.request_release(
        now=NOW, pretax_amount=Decimal("100.50"), tax=Decimal("10.05")
    )
    # Assert
    assert result.error is None
    release = result.value
    assert release is not None
    assert release.release_no == 1
    assert release.status == ReleaseStatus.WAPPR
    assert release.approved_at is None
    assert release.created_at == NOW
    assert release.contract_id == contract.id == 7
    assert release.pretax_amount == Decimal("100.50")
    assert release.tax == Decimal("10.05")
    assert release.id is None
    assert contract.releases == [release]


@pytest.mark.parametrize(
    ("existing_release_no", "expected_release_no"),
    [
        pytest.param(1, 2, id="after-first"),
        pytest.param(5, 6, id="after-highest"),
    ],
)
def test_request_release_assigns_next_release_no(
    existing_release_no: int, expected_release_no: int
) -> None:
    # Arrange
    contract = make_contract(
        id=7,
        releases=[
            make_release(
                id=1,
                release_no=existing_release_no,
                pretax_amount=Decimal("10"),
                status=ReleaseStatus.APPR,
            )
        ],
    )
    # Act
    result = contract.request_release(now=NOW, pretax_amount=Decimal("50"), tax=Decimal("0"))
    # Assert
    assert result.error is None
    release = result.value
    assert release is not None
    assert release.release_no == expected_release_no
    assert release.status == ReleaseStatus.WAPPR
    assert release.approved_at is None
    assert release.created_at == NOW
    assert release.contract_id == contract.id == 7
    assert contract.releases[-1] is release


@pytest.mark.parametrize(
    "confirm_overrun", [pytest.param(False, id="default"), pytest.param(True, id="confirmed")]
)
def test_approve_release_rejects_over_release_cap_even_on_exceedable_contract(
    confirm_overrun: bool,
) -> None:
    # Arrange
    release = make_release(id=1, pretax_amount=Decimal("600"))
    contract = make_contract(
        max_amount=Decimal("1000"),
        max_release_amount=Decimal("500"),
        can_exceed=True,
        releases=[release],
    )
    # Act
    result = contract.approve_release(release_id=1, now=NOW, confirm_overrun=confirm_overrun)
    # Assert
    assert result.value is None
    assert result.error is not None
    assert (result.error.code, result.error.http_status) == ("BMXAA3231E", 422)
    assert release.status == ReleaseStatus.WAPPR
    assert release.approved_at is None
    assert contract.committed == Decimal("0")
    assert contract.releases == [release]


def test_approve_release_checks_release_cap_before_contract_maximum() -> None:
    # Arrange
    release = make_release(id=1, pretax_amount=Decimal("600"))
    contract = make_contract(
        max_amount=Decimal("550"),
        max_release_amount=Decimal("500"),
        can_exceed=False,
        releases=[release],
    )
    # Act
    result = contract.approve_release(release_id=1, now=NOW)
    # Assert
    assert result.value is None
    assert result.error is not None
    assert result.error.code == "BMXAA3231E"
    assert release.status == ReleaseStatus.WAPPR
    assert release.approved_at is None


def test_approve_release_accepts_release_at_exact_release_cap() -> None:
    # Arrange
    release = make_release(id=1, pretax_amount=Decimal("500"))
    contract = make_contract(
        max_amount=Decimal("1000"),
        max_release_amount=Decimal("500"),
        releases=[release],
    )
    # Act
    result = contract.approve_release(release_id=1, now=NOW)
    # Assert
    assert result.error is None
    assert result.value is release
    assert release.status == ReleaseStatus.APPR
    assert release.approved_at == NOW
    assert contract.remaining == Decimal("500")


@pytest.mark.parametrize(
    "confirm_overrun", [pytest.param(False, id="default"), pytest.param(True, id="confirmed")]
)
def test_approve_release_rejects_over_hard_maximum(confirm_overrun: bool) -> None:
    # Arrange
    committed = make_release(
        id=1, release_no=1, pretax_amount=Decimal("100"), status=ReleaseStatus.APPR
    )
    candidate = make_release(id=2, release_no=2, pretax_amount=Decimal("100"))
    contract = make_contract(
        max_amount=Decimal("150"),
        max_release_amount=Decimal("100"),
        can_exceed=False,
        releases=[committed, candidate],
    )
    # Act
    result = contract.approve_release(release_id=2, now=NOW, confirm_overrun=confirm_overrun)
    # Assert
    assert result.value is None
    assert result.error is not None
    assert (result.error.code, result.error.http_status) == ("BMXAA3229E", 422)
    assert candidate.status == ReleaseStatus.WAPPR
    assert candidate.approved_at is None
    assert contract.committed == Decimal("100")
    assert contract.remaining == Decimal("50")
    assert contract.releases == [committed, candidate]


def test_approve_release_accepts_release_at_exact_contract_maximum() -> None:
    # Arrange
    committed = make_release(
        id=1, release_no=1, pretax_amount=Decimal("500"), status=ReleaseStatus.APPR
    )
    candidate = make_release(id=2, release_no=2, pretax_amount=Decimal("500"))
    contract = make_contract(
        max_amount=Decimal("1000"),
        max_release_amount=Decimal("1000"),
        releases=[committed, candidate],
    )
    # Act
    result = contract.approve_release(release_id=2, now=NOW)
    # Assert
    assert result.error is None
    assert result.value is candidate
    assert candidate.status == ReleaseStatus.APPR
    assert candidate.approved_at == NOW
    assert contract.committed == Decimal("1000")
    assert contract.remaining == Decimal("0")


def test_approve_release_warns_on_exceedable_overrun_without_changing_state() -> None:
    # Arrange
    contract, committed, candidate = make_exceedable_overrun_contract()
    # Act
    result = contract.approve_release(release_id=2, now=NOW)
    # Assert
    assert result.value is None
    assert result.error is not None
    assert (result.error.code, result.error.http_status) == ("BMXAA0724W", 409)
    assert candidate.status == ReleaseStatus.WAPPR
    assert candidate.approved_at is None
    assert contract.committed == Decimal("200")
    assert contract.uncommitted == Decimal("200")
    assert contract.remaining == Decimal("150")
    assert contract.releases == [committed, candidate]


def test_approve_release_confirms_exceedable_overrun() -> None:
    # Arrange
    contract, _, candidate = make_exceedable_overrun_contract()
    # Act
    result = contract.approve_release(release_id=2, now=NOW, confirm_overrun=True)
    # Assert
    assert result.error is None
    assert result.value is candidate
    assert candidate.status == ReleaseStatus.APPR
    assert candidate.approved_at == NOW
    assert contract.committed == Decimal("400")
    assert contract.uncommitted == Decimal("0")
    assert contract.remaining == Decimal("-50")


def test_approve_release_confirmation_does_not_bypass_release_cap() -> None:
    # Arrange
    release = make_release(id=1, pretax_amount=Decimal("600"))
    contract = make_contract(
        max_amount=Decimal("1000"),
        max_release_amount=Decimal("500"),
        can_exceed=True,
        releases=[release],
    )
    # Act
    result = contract.approve_release(release_id=1, now=NOW, confirm_overrun=True)
    # Assert
    assert result.value is None
    assert result.error is not None
    assert result.error.code == "BMXAA3231E"
    assert release.status == ReleaseStatus.WAPPR
    assert release.approved_at is None


def test_approve_release_accepts_confirmed_release_within_limits() -> None:
    # Arrange
    release = make_release(id=1, pretax_amount=Decimal("400"))
    contract = make_contract(
        max_amount=Decimal("1000"),
        max_release_amount=Decimal("500"),
        can_exceed=True,
        releases=[release],
    )
    # Act
    result = contract.approve_release(release_id=1, now=NOW, confirm_overrun=True)
    # Assert
    assert result.error is None
    assert result.value is release
    assert release.status == ReleaseStatus.APPR
    assert release.approved_at == NOW
    assert contract.committed == Decimal("400")
    assert contract.remaining == Decimal("600")


@pytest.mark.parametrize(
    ("status", "approved_at"),
    [
        pytest.param(ReleaseStatus.APPR, START, id="approved"),
        pytest.param(ReleaseStatus.CAN, START, id="cancelled"),
    ],
)
def test_approve_release_rejects_non_waiting_release(
    status: ReleaseStatus, approved_at: datetime
) -> None:
    # Arrange
    release = make_release(
        id=1, pretax_amount=Decimal("100"), status=status, approved_at=approved_at
    )
    contract = make_contract(
        max_amount=Decimal("100"),
        max_release_amount=Decimal("50"),
        releases=[release],
    )
    # Act
    result = contract.approve_release(release_id=1, now=NOW)
    # Assert
    assert result.value is None
    assert result.error == Error("NOT_WAITING", "Release 1 is not waiting for approval.", 409)
    assert release.status == status
    assert release.approved_at == approved_at


def test_approve_release_rejects_unknown_release() -> None:
    # Arrange
    release = make_release(id=1, pretax_amount=Decimal("100"))
    contract = make_contract(releases=[release])
    # Act
    result = contract.approve_release(release_id=999, now=NOW)
    # Assert
    assert result.value is None
    assert result.error == Error("NOT_FOUND", "Release 999 was not found.", 404)
    assert contract.releases == [release]
    assert release.status == ReleaseStatus.WAPPR


@pytest.mark.parametrize(
    ("start_at", "end_at"),
    [
        pytest.param(START, NOW, id="expired"),
        pytest.param(NOW + timedelta(hours=1), NOW + timedelta(days=1), id="not-started"),
    ],
)
def test_approve_release_does_not_check_contract_dates(
    start_at: datetime, end_at: datetime
) -> None:
    # Arrange
    release = make_release(id=3, release_no=3, pretax_amount=Decimal("40"))
    contract = make_contract(
        max_amount=Decimal("100"),
        max_release_amount=Decimal("100"),
        start_at=start_at,
        end_at=end_at,
        releases=[release],
    )
    # Act
    result = contract.approve_release(release_id=3, now=NOW)
    # Assert
    assert result.error is None
    assert result.value is release
    assert release.status == ReleaseStatus.APPR
    assert release.approved_at == NOW


def test_release_cap_error_message_matches_catalogue() -> None:
    # Arrange
    release = make_release(id=1, pretax_amount=Decimal("600"))
    contract = make_contract(
        max_amount=Decimal("1000"),
        max_release_amount=Decimal("500"),
        releases=[release],
    )
    # Act
    result = contract.approve_release(release_id=1, now=NOW)
    # Assert
    assert result.value is None
    assert result.error == Error(
        "BMXAA3231E",
        "The purchase order cannot be approved. The cost of the release PO exceeds the "
        "maximum amount of 500,00 ₫ for a single release by 100,00 ₫.",
        422,
    )


def test_contract_maximum_error_message_matches_catalogue() -> None:
    # Arrange
    committed = make_release(
        id=1, release_no=1, pretax_amount=Decimal("100"), status=ReleaseStatus.APPR
    )
    candidate = make_release(id=2, release_no=2, pretax_amount=Decimal("100"))
    contract = make_contract(
        max_amount=Decimal("150"),
        max_release_amount=Decimal("100"),
        releases=[committed, candidate],
    )
    # Act
    result = contract.approve_release(release_id=2, now=NOW)
    # Assert
    assert result.value is None
    assert result.error == Error(
        "BMXAA3229E",
        "The purchase order cannot be approved. The cost of the release PO exceeds the "
        "maximum value of 150,00 ₫ on the contract by 50,00 ₫.",
        422,
    )


def test_overrun_warning_message_matches_catalogue() -> None:
    # Arrange
    contract, _, _ = make_exceedable_overrun_contract()
    # Act
    result = contract.approve_release(release_id=2, now=NOW)
    # Assert
    assert result.value is None
    assert result.error == Error(
        "BMXAA0724W",
        "Approving this release PO will exceed the maximum value of 350,00 ₫ of contract 1 "
        "by 50,00 ₫. Do you want to proceed?",
        409,
    )


@pytest.mark.parametrize(
    ("now", "expected"),
    [
        pytest.param(
            BEFORE_START,
            Error(
                "BMXAA0767E",
                "The contract must be approved before a release purchase order can be created.",
                422,
            ),
            id="not-started",
        ),
        pytest.param(
            END,
            Error(
                "BMXAA0775E",
                "The contract is not currently active. Please select a valid contract.",
                422,
            ),
            id="expired",
        ),
    ],
)
def test_request_release_static_error_messages_match_catalogue(
    now: datetime, expected: Error
) -> None:
    # Arrange
    contract = make_contract()
    # Act
    result = contract.request_release(now=now, pretax_amount=Decimal("1"), tax=Decimal("0"))
    # Assert
    assert result.value is None
    assert result.error == expected


def test_release_not_allowed_error_message_matches_catalogue() -> None:
    # Arrange
    contract = make_contract(create_release=False)
    # Act
    result = contract.request_release(now=NOW, pretax_amount=Decimal("1"), tax=Decimal("0"))
    # Assert
    assert result.value is None
    assert result.error == Error(
        "RELEASE_NOT_ALLOWED", "This contract does not allow release creation.", 422
    )


@pytest.mark.parametrize(
    ("factory", "args", "expected"),
    [
        pytest.param(
            ContractErrors.contract_not_found,
            (42,),
            Error("NOT_FOUND", "Contract 42 was not found.", 404),
            id="contract-not-found",
        ),
        pytest.param(
            ContractErrors.release_not_found,
            (7,),
            Error("NOT_FOUND", "Release 7 was not found.", 404),
            id="release-not-found",
        ),
        pytest.param(
            ContractErrors.not_started,
            (),
            Error(
                "BMXAA0767E",
                "The contract must be approved before a release purchase order can be created.",
                422,
            ),
            id="not-started",
        ),
        pytest.param(
            ContractErrors.expired,
            (),
            Error(
                "BMXAA0775E",
                "The contract is not currently active. Please select a valid contract.",
                422,
            ),
            id="expired",
        ),
        pytest.param(
            ContractErrors.release_not_allowed,
            (),
            Error("RELEASE_NOT_ALLOWED", "This contract does not allow release creation.", 422),
            id="release-not-allowed",
        ),
        pytest.param(
            ContractErrors.not_waiting,
            (3,),
            Error("NOT_WAITING", "Release 3 is not waiting for approval.", 409),
            id="not-waiting",
        ),
        pytest.param(
            ContractErrors.over_release_cap,
            (Decimal("500"), Decimal("100")),
            Error(
                "BMXAA3231E",
                "The purchase order cannot be approved. The cost of the release PO exceeds the "
                "maximum amount of 500,00 ₫ for a single release by 100,00 ₫.",
                422,
            ),
            id="over-release-cap",
        ),
        pytest.param(
            ContractErrors.over_contract_maximum,
            (Decimal("150"), Decimal("50")),
            Error(
                "BMXAA3229E",
                "The purchase order cannot be approved. The cost of the release PO exceeds the "
                "maximum value of 150,00 ₫ on the contract by 50,00 ₫.",
                422,
            ),
            id="over-contract-maximum",
        ),
        pytest.param(
            ContractErrors.overrun_warning,
            (Decimal("350"), 1, Decimal("50")),
            Error(
                "BMXAA0724W",
                "Approving this release PO will exceed the maximum value of 350,00 ₫ of "
                "contract 1 by 50,00 ₫. Do you want to proceed?",
                409,
            ),
            id="overrun-warning",
        ),
    ],
)
def test_contract_error_factories_use_exact_templates(
    factory: Callable[..., Error], args: tuple[object, ...], expected: Error
) -> None:
    # Arrange
    # (the factory, its arguments and the expected error are provided by parametrize)
    # Act
    error = factory(*args)
    # Assert
    assert error == expected
