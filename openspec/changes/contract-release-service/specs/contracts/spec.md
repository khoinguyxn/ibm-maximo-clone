# Spec Delta

## Purpose

Defines how the API creates and describes a purchase contract with its limits, release routing flag and validity window.

## ADDED Requirements

### Requirement: Create a contract already approved

`POST /contracts` SHALL create a contract with status APPR, a generated bigint `id` that is its only identifier, and return 201 with `id`, `type`, `status`, `create_release`, `max_amount`, `max_release_amount`, `can_exceed`, `start_at`, `end_at` and `utc_offset`. The `contracts.id` primary key SHALL be unique.

#### Scenario: Valid blanket contract is created approved

- **GIVEN** a valid create-contract payload with `type` BLANKET, `create_release` true, `max_amount` 1000, `max_release_amount` 500, `can_exceed` false and a Vietnam validity window
- **WHEN** a client posts it to `POST /contracts`
- **THEN** the response is 201 with `status` `APPR`, a non-null integer `id`, the submitted fields, `utc_offset` 420 and the window serialized in UTC

#### Scenario: Two contracts receive different ids

- **WHEN** two valid contracts are created one after the other
- **THEN** their `id` values are different integers

### Requirement: create_release must match the contract type

`create_release` SHALL be required on every create-contract request. It MUST be true for BLANKET and false for PRICE. PURCHASE MAY send either value. Any other combination SHALL return 422 `INVALID_INPUT`.

#### Scenario: Blanket with false is rejected

- **WHEN** a client posts a BLANKET contract with `create_release` false
- **THEN** the response is 422 with `code` `INVALID_INPUT`

#### Scenario: Price with true is rejected

- **WHEN** a client posts a PRICE contract with `create_release` true
- **THEN** the response is 422 with `code` `INVALID_INPUT`

#### Scenario: Purchase accepts both values

- **WHEN** one PURCHASE contract is created with `create_release` false and another with true
- **THEN** both are created with 201 and keep the submitted value

### Requirement: Both limits are required on every contract type

Every contract SHALL require `max_amount` and `max_release_amount`, each zero or more, with at most two decimal places and at most 9,999,999,999.99. A missing, negative, over-precision or out-of-range value SHALL return 422 `INVALID_INPUT`.

#### Scenario: Missing limit is rejected

- **WHEN** a client posts a contract without `max_release_amount`
- **THEN** the response is 422 with `code` `INVALID_INPUT`

#### Scenario: Negative money is rejected

- **WHEN** a client posts a contract with `max_amount` -1
- **THEN** the response is 422 with `code` `INVALID_INPUT`

#### Scenario: Three decimal places is rejected

- **WHEN** a client posts a contract with `max_release_amount` `100.001`
- **THEN** the response is 422 with `code` `INVALID_INPUT`

#### Scenario: Zero limits are accepted

- **WHEN** a client posts a valid PRICE contract with both limits 0
- **THEN** the response is 201

### Requirement: Validity window requires matching explicit offsets and end after start

`start_at` and `end_at` SHALL be ISO 8601 date-times with an explicit offset. Both offsets MUST be equal and in whole minutes, that shared offset becomes `utc_offset`, and `end_at` MUST be after `start_at`. Naive timestamps, mismatched offsets or a non-later end SHALL return 422 `INVALID_INPUT`.

#### Scenario: Vietnam window is stored and returned in UTC

- **WHEN** a contract is created with `start_at` `2026-12-31T00:00:00+07:00` and `end_at` `2027-01-01T00:00:00+07:00`
- **THEN** the response has `start_at` `"2026-12-30T17:00:00Z"`, `end_at` `"2026-12-31T17:00:00Z"` and `utc_offset` 420

#### Scenario: Naive timestamp is rejected

- **WHEN** a client posts a contract with `start_at` `2026-12-31T00:00:00` and no offset
- **THEN** the response is 422 with `code` `INVALID_INPUT`

#### Scenario: Mismatched offsets are rejected

- **WHEN** a contract has `start_at` at +07:00 and `end_at` at +00:00
- **THEN** the response is 422 with `code` `INVALID_INPUT`

#### Scenario: End not after start is rejected

- **WHEN** a contract has `end_at` equal to `start_at`
- **THEN** the response is 422 with `code` `INVALID_INPUT`

### Requirement: Contract money requests use plain decimals

Create-contract money fields SHALL accept a JSON number or a plain decimal string in đồng units. A locale-formatted string SHALL return 422 `INVALID_INPUT`.

#### Scenario: Plain decimal string is accepted and formatted in the response

- **WHEN** a client posts `max_amount` `"1000.00"` on an otherwise valid contract
- **THEN** the response is 201 with `max_amount` `"1.000,00 ₫"`

#### Scenario: Locale-formatted request string is rejected

- **WHEN** a client posts `max_amount` `"1.000,00 ₫"`
- **THEN** the response is 422 with `code` `INVALID_INPUT`
