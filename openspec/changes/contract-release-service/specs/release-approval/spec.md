# Spec Delta

## Purpose

Defines how a release is created against a contract and how approval decides between rejection, overrun warning, and approval under the contract's limits.

## ADDED Requirements

### Requirement: Create a waiting release with a per-contract number

`POST /contracts/{id}/releases` SHALL create a release in status WAPPR with a generated bigint `id`, `contract_id` from the path, `release_no` assigned by the server from 1 per contract, `created_at` from the clock, and `approved_at` null. It SHALL return 201 with `id`, `contract_id`, `release_no`, `pretax_amount`, `tax`, `status`, `created_at` and `approved_at`. `(contract_id, release_no)` SHALL be unique.

#### Scenario: First release of a contract gets number 1

- **WHEN** a valid release is created on a contract with no releases
- **THEN** the response is 201 with `status` `WAPPR`, `release_no` 1, a generated `id`, `contract_id` equal to the contract id, and `approved_at` null

#### Scenario: Next release gets the next number

- **WHEN** a second release is created on the same contract
- **THEN** its `release_no` is 2

#### Scenario: Another contract starts again at 1

- **WHEN** a release is created on a different contract
- **THEN** its `release_no` is 1

### Requirement: Release creation checks contract existence and validity in order

After request validation, create release SHALL look up the contract (`404 NOT_FOUND`), then reject a not-started contract with 422 `BMXAA0767E`, an expired contract with 422 `BMXAA0775E`, and a contract with `create_release` false with 422 `RELEASE_NOT_ALLOWED`, in that order. A contract is active while `start_at <= now < end_at`; `end_at` is exclusive.

#### Scenario: Unknown contract is not found

- **WHEN** a release is created for a contract id that does not exist
- **THEN** the response is 404 with `code` `NOT_FOUND`

#### Scenario: Not-started contract is rejected

- **WHEN** a release is created while now is before the contract's `start_at`
- **THEN** the response is 422 with `code` `BMXAA0767E`

#### Scenario: Expired contract is rejected

- **WHEN** a release is created while now is at or after the contract's `end_at`
- **THEN** the response is 422 with `code` `BMXAA0775E`

#### Scenario: Release-disabled contract is rejected

- **WHEN** a release is created on an active contract whose `create_release` is false
- **THEN** the response is 422 with `code` `RELEASE_NOT_ALLOWED`

#### Scenario: Expired price contract reports expiry first

- **GIVEN** an expired PRICE contract, which also has `create_release` false
- **WHEN** a release is created on it
- **THEN** the response is 422 with `code` `BMXAA0775E`, not `RELEASE_NOT_ALLOWED`

#### Scenario: Boundary at start is active and boundary at end is expired

- **WHEN** now equals the contract's `start_at`
- **THEN** release creation is allowed
- **WHEN** now equals the contract's `end_at`
- **THEN** release creation returns 422 `BMXAA0775E`

### Requirement: Release money inputs are required plain decimals

`pretax_amount` and `tax` SHALL both be required on create release. Each MUST be zero or more, have at most two decimal places, be at most 9,999,999,999.99, and be a JSON number or plain decimal string in đồng units. A missing, negative, over-precision, out-of-range or locale-formatted value SHALL return 422 `INVALID_INPUT`.

#### Scenario: Missing tax is rejected

- **WHEN** a create-release request omits `tax`
- **THEN** the response is 422 with `code` `INVALID_INPUT`

#### Scenario: Zero amounts are accepted

- **WHEN** a create-release request sends `pretax_amount` 0 and `tax` 0
- **THEN** the response is 201 and both amounts serialize as `"0,00 ₫"`

#### Scenario: Locale-formatted amount is rejected

- **WHEN** a create-release request sends `pretax_amount` `"500.000,00 ₫"`
- **THEN** the response is 422 with `code` `INVALID_INPUT`

### Requirement: Only waiting releases can be approved

`POST /releases/{id}/approve` SHALL accept an optional `confirm_overrun` boolean defaulting to false. An unknown release SHALL return 404 `NOT_FOUND`. After locking and re-reading the release, a status other than WAPPR SHALL return 409 `NOT_WAITING`. A successful approval SHALL set the release to APPR with `approved_at` from the clock and return 200 with the release.

#### Scenario: Waiting release is approved

- **GIVEN** a WAPPR release within the release cap and contract maximum
- **WHEN** it is approved
- **THEN** the response is 200 with `status` `APPR` and a non-null `approved_at`

#### Scenario: Approving an approved release is a state conflict

- **GIVEN** a release that is already APPR
- **WHEN** it is approved again
- **THEN** the response is 409 with `code` `NOT_WAITING`

#### Scenario: Approving a cancelled release is a state conflict

- **GIVEN** a release whose status is CAN
- **WHEN** it is approved
- **THEN** the response is 409 with `code` `NOT_WAITING`

#### Scenario: Unknown release is not found

- **WHEN** an unknown release id is approved
- **THEN** the response is 404 with `code` `NOT_FOUND`

### Requirement: The release cap is hard and checked before the contract maximum

Approval SHALL reject a release whose `pretax_amount` exceeds `max_release_amount` with 422 `BMXAA3231E` and leave it WAPPR. The cap applies even when `can_exceed` is true, and is checked before the contract maximum (D1, D2). An amount equal to the cap SHALL pass this check.

#### Scenario: Release over the single-release cap is rejected

- **GIVEN** an APPR contract with `max_amount` 1000 and `max_release_amount` 500
- **WHEN** a release of 600 with tax 36 is approved
- **THEN** the response is 422 with `code` `BMXAA3231E` and the release stays WAPPR

#### Scenario: Exceedable contract does not relax the release cap

- **GIVEN** a contract with `can_exceed` true and `max_release_amount` 500
- **WHEN** a release of 600 is approved with `confirm_overrun` true
- **THEN** the response is 422 with `code` `BMXAA3231E`

#### Scenario: When both limits fail the cap code wins

- **GIVEN** committed 900 and a candidate release of 600 on a contract with maximum 1000 and cap 500
- **WHEN** the release is approved
- **THEN** the response is 422 with `code` `BMXAA3231E`

#### Scenario: Release exactly at the cap is approved

- **GIVEN** a contract with maximum 150 and cap 100 that cannot exceed
- **WHEN** a release of 100 with tax 6 is approved
- **THEN** the response is 200 and the release is APPR

### Requirement: The contract maximum is hard when the contract cannot exceed

When `can_exceed` is false, approval SHALL reject when committed amount plus the candidate release's pretax amount exceeds `max_amount` with 422 `BMXAA3229E` and leave the release WAPPR. A total equal to `max_amount` SHALL pass.

#### Scenario: Release over the contract maximum is rejected

- **GIVEN** a contract with maximum 150 and cap 100 that cannot exceed, and 100 already committed
- **WHEN** a release of 100 with tax 6 is approved
- **THEN** the response is 422 with `code` `BMXAA3229E` and the release stays WAPPR

#### Scenario: Release landing exactly on the maximum is approved

- **GIVEN** a contract with maximum 1000 and cap 1000 that cannot exceed, and 500 already committed
- **WHEN** a release of 500 is approved
- **THEN** the response is 200, the release is APPR, committed amount is 1000 and remaining amount is 0

### Requirement: An exceedable contract warns and confirmation approves the overrun

When `can_exceed` is true and committed plus the candidate's pretax amount exceeds `max_amount`, approval with `confirm_overrun` false SHALL return 409 `BMXAA0724W` and change nothing. Repeating with `confirm_overrun` true SHALL re-check all limits and, if only the exceedable maximum is exceeded, return 200 with APPR. Confirmation SHALL NOT bypass the release cap or a hard contract maximum.

#### Scenario: Overrun warns and then approves on confirmation

- **GIVEN** a contract with maximum 350 and cap 250 that can exceed, and 200 already committed
- **WHEN** a release of 200 with tax 12 is approved with `confirm_overrun` false
- **THEN** the response is 409 with `code` `BMXAA0724W` and the release stays WAPPR
- **WHEN** the same approval is sent with `confirm_overrun` true
- **THEN** the response is 200 and the release is APPR

#### Scenario: Confirmation does not bypass the release cap

- **GIVEN** a contract that can exceed and has a release cap of 500
- **WHEN** a release of 600 is approved with `confirm_overrun` true
- **THEN** the response is 422 with `code` `BMXAA3231E` and the release stays WAPPR

#### Scenario: Confirm flag on a release within the maximum still approves

- **WHEN** a release within both limits is approved with `confirm_overrun` true
- **THEN** the response is 200 and the release is APPR

### Requirement: Waiting releases do not consume the contract maximum

Committed amount SHALL count only APPR releases' pretax amounts. WAPPR releases SHALL be uncommitted and SHALL NOT reduce remaining amount. Remaining amount SHALL be `max_amount` minus committed amount, and may be negative on an exceedable contract.

#### Scenario: Approving 500 while 600 is waiting

- **GIVEN** a contract with maximum 1000 and cap 1000 that cannot exceed, a WAPPR release of 600, and a release of 500
- **WHEN** the release of 500 is approved
- **THEN** the response is 200, committed amount is 500, uncommitted amount is 600, remaining amount is 500, and the 600 release stays WAPPR

### Requirement: Approval is serialized per contract under a row lock

Approval SHALL run in one transaction that locks the contract row (`SELECT ... FOR UPDATE`), re-reads the release under READ COMMITTED, sums APPR releases, applies the rules and commits. Creating a release SHALL take the same contract lock so `release_no` values stay unique.

#### Scenario: Two concurrent approvals cannot both breach a hard maximum

- **GIVEN** a contract with maximum 1000 and cap 600 that cannot exceed, and two WAPPR releases of 600
- **WHEN** both are approved concurrently
- **THEN** exactly one returns 200 APPR and the other returns 422 with `code` `BMXAA3229E`

#### Scenario: Two concurrent approvals of the same release

- **GIVEN** one WAPPR release within both limits
- **WHEN** it is approved concurrently twice
- **THEN** exactly one returns 200 APPR and the other returns 409 with `code` `NOT_WAITING`

#### Scenario: Concurrent release creation gets distinct numbers

- **GIVEN** an active contract with `create_release` true and no releases
- **WHEN** two releases are created concurrently on it
- **THEN** both return 201 with `release_no` values 1 and 2, in either order

### Requirement: Approval does not recheck contract expiry

Approval SHALL NOT check contract start or end against the clock (R9). A release created while the contract was active SHALL remain approvable after the contract has expired.

#### Scenario: Release created before expiry is approved after it

- **GIVEN** an APPR contract whose `end_at` is 2026-12-28T17:00:00Z and a WAPPR release of 100 created while it was active
- **WHEN** the release is approved with now at 2026-12-29T09:17:29+07:00
- **THEN** the response is 200 and the release is APPR
