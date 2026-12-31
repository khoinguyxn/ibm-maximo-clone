from decimal import Decimal

from app.common.errors import Error
from app.common.money import format_money


class ContractErrors:
    @staticmethod
    def contract_not_found(contract_id: int) -> Error:
        return Error(
            code="NOT_FOUND", message=f"Contract {contract_id} was not found.", http_status=404
        )

    @staticmethod
    def release_not_found(release_id: int) -> Error:
        return Error(
            code="NOT_FOUND", message=f"Release {release_id} was not found.", http_status=404
        )

    @staticmethod
    def not_started() -> Error:
        return Error(
            code="BMXAA0767E",
            message="The contract must be approved before a release purchase order can be created.",
            http_status=422,
        )

    @staticmethod
    def expired() -> Error:
        return Error(
            code="BMXAA0775E",
            message="The contract is not currently active. Please select a valid contract.",
            http_status=422,
        )

    @staticmethod
    def release_not_allowed() -> Error:
        return Error(
            code="RELEASE_NOT_ALLOWED",
            message="This contract does not allow release creation.",
            http_status=422,
        )

    @staticmethod
    def not_waiting(release_id: int) -> Error:
        return Error(
            code="NOT_WAITING",
            message=f"Release {release_id} is not waiting for approval.",
            http_status=409,
        )

    @staticmethod
    def over_release_cap(max_release_amount: Decimal, excess: Decimal) -> Error:
        return Error(
            code="BMXAA3231E",
            message=(
                "The purchase order cannot be approved. The cost of the release PO exceeds "
                f"the maximum amount of {format_money(max_release_amount)} for a single release "
                f"by {format_money(excess)}."
            ),
            http_status=422,
        )

    @staticmethod
    def over_contract_maximum(max_amount: Decimal, overrun: Decimal) -> Error:
        return Error(
            code="BMXAA3229E",
            message=(
                "The purchase order cannot be approved. The cost of the release PO exceeds "
                f"the maximum value of {format_money(max_amount)} on the contract by "
                f"{format_money(overrun)}."
            ),
            http_status=422,
        )

    @staticmethod
    def overrun_warning(max_amount: Decimal, contract_id: int | None, overrun: Decimal) -> Error:
        return Error(
            code="BMXAA0724W",
            message=(
                "Approving this release PO will exceed the maximum value of "
                f"{format_money(max_amount)} of contract {contract_id} by "
                f"{format_money(overrun)}. Do you want to proceed?"
            ),
            http_status=409,
        )
