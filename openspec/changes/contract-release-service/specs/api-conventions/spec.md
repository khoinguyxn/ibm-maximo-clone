# Spec Delta

## Purpose

Defines the shared HTTP and JSON conventions that every contract release endpoint follows, so clients can handle errors, money and timestamps uniformly.

## ADDED Requirements

### Requirement: Error responses share one body

The service SHALL return every error response as a JSON object containing `code` and `message`, including request-validation failures and 404 responses. `code`, the HTTP status and the message templates in the canonical spec's `Error messages` table are the contract; `INVALID_INPUT` wording is validation-generated and is not fixed beyond being non-empty.

#### Scenario: Validation failure uses the shared body

- **WHEN** a client sends a request that fails schema validation
- **THEN** the response is 422 with a JSON body whose `code` is `INVALID_INPUT` and whose `message` is a non-empty string

#### Scenario: Unknown resource uses the shared body

- **WHEN** a client calls an endpoint for a contract or release id that does not exist
- **THEN** the response is 404 with a JSON body whose `code` is `NOT_FOUND`

### Requirement: Business-rule rejections return 422 with their named code

The service SHALL reject a business-rule violation with HTTP 422 and an error code naming the rule: `BMXAA0775E`, `BMXAA0767E`, `BMXAA3231E`, `BMXAA3229E`, or `RELEASE_NOT_ALLOWED`.

#### Scenario: Over-cap approval reports the BMXAA code

- **WHEN** a release over the single-release cap is approved
- **THEN** the response is 422 with `code` `BMXAA3231E`

#### Scenario: Disallowed release creation reports its own code

- **WHEN** a release is created on a contract whose `create_release` is false
- **THEN** the response is 422 with `code` `RELEASE_NOT_ALLOWED`

### Requirement: State conflicts and overrun warnings return 409

The service SHALL return HTTP 409 with `NOT_WAITING` when approving a release that is not WAPPR, and `BMXAA0724W` when an overrun on an exceedable contract is not yet confirmed.

#### Scenario: Approving an approved release is a state conflict

- **WHEN** a client approves a release whose status is APPR or CAN
- **THEN** the response is 409 with `code` `NOT_WAITING`

#### Scenario: Unconfirmed overrun returns the warning code

- **WHEN** a release would exceed an exceedable contract's maximum and `confirm_overrun` is false
- **THEN** the response is 409 with `code` `BMXAA0724W`

### Requirement: Maximo error messages follow the message catalogue

For `BMXAA0724W`, `BMXAA0767E`, `BMXAA0775E`, `BMXAA3229E` and `BMXAA3231E` the service SHALL return the exact message template from the canonical spec's `Error messages` table, with computed amounts formatted in vi-VN đồng style and the matching HTTP status. The service SHALL NOT return Maximo's `BMXAA3279E` wrapper or `BMXAA3280E` success message as an error body.

#### Scenario: Over-cap approval returns the catalogue message with HTTP 422

- **GIVEN** a contract with release cap 500 and a waiting release of 600 pretax
- **WHEN** the release is approved
- **THEN** the response is 422 with `code` `BMXAA3231E` and `message` `The purchase order cannot be approved. The cost of the release PO exceeds the maximum amount of 500,00 ₫ for a single release by 100,00 ₫.`

#### Scenario: Unconfirmed overrun returns the catalogue warning with HTTP 409

- **GIVEN** contract 1 has maximum 350, committed 200 and a waiting release of 200 pretax
- **WHEN** the release is approved without confirmation
- **THEN** the response is 409 with `code` `BMXAA0724W` and `message` `Approving this release PO will exceed the maximum value of 350,00 ₫ of contract 1 by 50,00 ₫. Do you want to proceed?`

### Requirement: Money is formatted for the Vietnamese locale

The service SHALL format every money value in JSON responses and human-readable messages for the Vietnamese locale (vi-VN): dot thousands separators, comma decimal separator, exactly two fraction digits, then a space and `₫`, with a leading minus sign for negative values. The locale is fixed to vi-VN in slice 1.

#### Scenario: Positive, negative and zero money formatting

- **WHEN** the service serializes money values 500000.00, -50 and 0
- **THEN** they appear as `"500.000,00 ₫"`, `"-50,00 ₫"` and `"0,00 ₫"`

#### Scenario: Error messages use the same money format

- **WHEN** an approval message names an exceeded maximum or an overrun amount
- **THEN** each amount in `message` uses the vi-VN format

### Requirement: Timestamps serialize as UTC ISO 8601 ending in Z

The service SHALL serialize every timestamp response value as UTC ISO 8601 ending in `Z`.

#### Scenario: Contract window serializes in UTC with Z

- **WHEN** a contract is created with start_at `2026-12-31T00:00:00+07:00` and end_at `2027-01-01T00:00:00+07:00`
- **THEN** the response has `start_at` `"2026-12-30T17:00:00Z"` and `end_at` `"2026-12-31T17:00:00Z"`

### Requirement: Unexpected faults return the shared body

An unexpected exception SHALL return HTTP 500 with the shared error body and `code` `INTERNAL_ERROR`.

#### Scenario: Internal failure uses the shared body

- **WHEN** an unexpected exception escapes a handler
- **THEN** the response is 500 with a JSON body whose `code` is `INTERNAL_ERROR` and whose `message` is a non-empty string

### Requirement: Slice 1 POST endpoints require no authentication

In slice 1 the service SHALL accept every POST endpoint call without authentication headers, cookies or any user header. It SHALL NOT read or require `X-User` or any other actor field.

#### Scenario: Open POST without any header

- **WHEN** a client posts an otherwise valid create-contract request with no authorization or user header
- **THEN** the request succeeds with 201
