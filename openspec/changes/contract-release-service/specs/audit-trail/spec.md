# Spec Delta

## Purpose

Defines the append-only record of accepted changes to contracts and releases and the limits placed on the application's database role.

## ADDED Requirements

### Requirement: Accepted changes write one audit event in the same transaction

Each accepted contract create, release create and release approval SHALL write one `audit_event` row in the same transaction as the change. A contract create records action CREATE with NULL to APPR; a release create records action CREATE with NULL to WAPPR; an approval records action STATUS_CHANGE with WAPPR to APPR. `entity_id` is the affected row's id, `occurred_at` is the clock in UTC, and `utc_offset` is the contract's offset in minutes.

#### Scenario: Creating a contract writes one contract audit event

- **GIVEN** a valid create-contract request
- **WHEN** the contract is created
- **THEN** exactly one `audit_event` row exists with `entity_type` `contract`, `entity_id` equal to the contract id, `action` `CREATE`, `old_status` NULL and `new_status` `APPR`

#### Scenario: Creating and approving a release write release audit events

- **GIVEN** a valid release created on an active contract and then approved
- **WHEN** both calls succeed
- **THEN** the release has a CREATE row from NULL to WAPPR and a STATUS_CHANGE row from WAPPR to APPR

#### Scenario: Rejected approval and overrun warning write no audit event

- **GIVEN** a release that fails the release cap, and another that returns the BMXAA0724W warning
- **WHEN** each approval call is made
- **THEN** neither call adds an `audit_event` row and neither release changes status

### Requirement: changed_by comes from the optional X-User header

The service SHALL record `changed_by` verbatim from a non-empty `X-User` request header. When the header is absent or blank, `changed_by` SHALL be NULL. No request SHALL be rejected because `X-User` is missing or blank.

#### Scenario: Non-empty X-User is recorded verbatim

- **WHEN** a create-contract request sends `X-User: alice@example.com`
- **THEN** the audit event's `changed_by` is `alice@example.com`

#### Scenario: Missing header records NULL

- **WHEN** a create-contract request sends no `X-User` header
- **THEN** the response is 201 and the audit event's `changed_by` is NULL

#### Scenario: Blank header records NULL

- **WHEN** a create-contract request sends `X-User` with an empty value
- **THEN** the response is 201 and the audit event's `changed_by` is NULL

### Requirement: Slice 1 audit rows have no details

The `audit_event` table in slice 1 SHALL contain only `id`, `entity_type`, `entity_id`, `action`, `old_status`, `new_status`, `changed_by`, `occurred_at` and `utc_offset`. It SHALL NOT have a `details` column. Creation snapshots and confirmed overrun amounts are deferred to a later audit event details table.

#### Scenario: Audit rows carry only who, what and when

- **WHEN** the slice 1 schema is inspected
- **THEN** `audit_event` has no `details` column and its columns are limited to the listed fields

### Requirement: The application role cannot change or delete audit events

The application database role SHALL have only `INSERT` and `SELECT` privileges on `audit_event`; `UPDATE` and `DELETE` SHALL be denied. Migrations SHALL run as a different role. The application role SHALL have no DELETE privilege on contracts or releases.

#### Scenario: Application role cannot update or delete an audit event

- **GIVEN** the application connects as its own database role
- **WHEN** it attempts `UPDATE` or `DELETE` on `audit_event`
- **THEN** Postgres rejects each statement for insufficient privilege

#### Scenario: Application role can insert and select audit events

- **GIVEN** the application connects as its own database role
- **WHEN** it inserts an audit event and then selects it
- **THEN** the insert and select both succeed

#### Scenario: Application role cannot delete contracts or releases

- **GIVEN** the application connects as its own database role
- **WHEN** it attempts `DELETE` on contracts or releases
- **THEN** Postgres rejects the statement for insufficient privilege

### Requirement: Audit failure rolls back the change

If the audit insert fails, the contract or release change SHALL roll back so no accepted change exists without its event.

#### Scenario: Failed audit write leaves no new contract

- **GIVEN** the audit insert for a contract create raises an error
- **WHEN** the create-contract handler runs
- **THEN** the transaction rolls back and no contract row remains
