# Contract Release Context

The language of the contract release service, a clone of the Maximo release-PO approval controls. A **Contract** sets spending limits and a validity window; a **Release** asks to spend part of those limits.

## Language

**Contract**:
An agreement with a spending ceiling, a per-release cap and a validity window against which releases are approved.
_Avoid_: Agreement, PO, purchase order

**Release**:
A request to spend a pretax amount under one **Contract**. A release starts waiting for approval, becomes approved, or is cancelled.
_Avoid_: Release PO, purchase order, PO

**Contract maximum** (`max_amount`):
The total approved pretax amount a **Contract** may carry unless it **can exceed**.
_Avoid_: Maximum amount, ceiling, max

**Release cap** (`max_release_amount`):
The largest pretax amount a single **Release** may carry.
_Avoid_: Maximum release amount, single-release limit, cap

**Can exceed**:
A **Contract** setting that turns an approval over the **Contract maximum** into a warning that needs explicit confirmation instead of a rejection.

**Committed amount**:
The sum of pretax amounts of the **Releases** on a **Contract** that are approved.

**Uncommitted amount**:
The sum of pretax amounts of the **Releases** on a **Contract** that are waiting for approval.

**Remaining amount**:
The **Contract maximum** minus the **Committed amount**. It is negative when an exceedable **Contract** has been overrun.

**Pretax amount**:
A **Release** amount before tax. Both limits compare only the pretax amount.

**Overrun**:
The amount by which the **Committed amount** plus a candidate **Release**'s pretax amount exceeds the **Contract maximum**.

**Active**:
A **Contract** is active when the current instant is at or after its start and strictly before its end.
_Avoid_: Valid, current

**Release number** (`release_no`):
A per-**Contract** sequence number that identifies a **Release** within that contract.
_Avoid_: PO number, release id

**Audit event**:
An append-only record of an accepted change to a **Contract** or **Release**, giving the action, the statuses before and after, and the time. Slice 1 records no actor.
