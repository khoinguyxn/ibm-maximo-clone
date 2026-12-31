from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from app.common.errors import Error
from app.common.result import Result
from app.features.contracts.errors import ContractErrors


class ContractType(StrEnum):
    BLANKET = "BLANKET"
    PRICE = "PRICE"
    PURCHASE = "PURCHASE"


class ContractStatus(StrEnum):
    APPR = "APPR"


class ReleaseStatus(StrEnum):
    WAPPR = "WAPPR"
    APPR = "APPR"
    CAN = "CAN"


@dataclass
class Release:
    contract_id: int | None
    release_no: int
    pretax_amount: Decimal
    tax: Decimal
    status: ReleaseStatus
    created_at: datetime
    approved_at: datetime | None
    id: int | None = None


@dataclass
class Contract:
    type: ContractType
    status: ContractStatus
    create_release: bool
    max_amount: Decimal
    max_release_amount: Decimal
    can_exceed: bool
    start_at: datetime
    end_at: datetime
    utc_offset: int
    id: int | None = None
    releases: list[Release] = field(default_factory=list[Release])

    def _total(self, status: ReleaseStatus) -> Decimal:
        return sum(
            (release.pretax_amount for release in self.releases if release.status == status),
            Decimal("0"),
        )

    @property
    def committed(self) -> Decimal:
        return self._total(ReleaseStatus.APPR)

    @property
    def uncommitted(self) -> Decimal:
        return self._total(ReleaseStatus.WAPPR)

    @property
    def remaining(self) -> Decimal:
        return self.max_amount - self.committed

    def _failed(self, error: Error) -> Result[Release, Error]:
        return Result[Release, Error](value=None, error=error)

    def request_release(
        self, *, now: datetime, pretax_amount: Decimal, tax: Decimal
    ) -> Result[Release, Error]:
        if now < self.start_at:
            return self._failed(ContractErrors.not_started())
        if now >= self.end_at:
            return self._failed(ContractErrors.expired())
        if not self.create_release:
            return self._failed(ContractErrors.release_not_allowed())
        release = Release(
            contract_id=self.id,
            release_no=max((r.release_no for r in self.releases), default=0) + 1,
            pretax_amount=pretax_amount,
            tax=tax,
            status=ReleaseStatus.WAPPR,
            created_at=now,
            approved_at=None,
        )
        self.releases.append(release)
        return Result[Release, Error](value=release, error=None)

    def approve_release(
        self, *, release_id: int, now: datetime, confirm_overrun: bool = False
    ) -> Result[Release, Error]:
        release = next((r for r in self.releases if r.id == release_id), None)
        if release is None:
            return self._failed(ContractErrors.release_not_found(release_id))
        if release.status != ReleaseStatus.WAPPR:
            return self._failed(ContractErrors.not_waiting(release_id))
        if release.pretax_amount > self.max_release_amount:
            excess = release.pretax_amount - self.max_release_amount
            return self._failed(ContractErrors.over_release_cap(self.max_release_amount, excess))
        overrun = self.committed + release.pretax_amount - self.max_amount
        if overrun > 0:
            if not self.can_exceed:
                return self._failed(ContractErrors.over_contract_maximum(self.max_amount, overrun))
            if not confirm_overrun:
                return self._failed(
                    ContractErrors.overrun_warning(self.max_amount, self.id, overrun)
                )
        release.status = ReleaseStatus.APPR
        release.approved_at = now
        return Result[Release, Error](value=release, error=None)
