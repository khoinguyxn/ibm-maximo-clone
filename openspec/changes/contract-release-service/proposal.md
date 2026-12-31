# Proposal

## Why

Contract release spending controls exist today only as observed IBM Maximo 7.6.1.2 sandbox behaviour and lab evidence. We need a standalone, API-only service that reproduces the slice 1 release approval controls so downstream systems can rely on a tested contract before slice 2 and later tickets are built.

## What Changes

- Add a Python 3.15.0 service on FastAPI and Postgres, organised as vertical slices around a pure `Contract` aggregate.
- Add slice 1 endpoints: `POST /contracts`, `POST /contracts/{id}/releases`, and `POST /releases/{id}/approve`.
- Enforce the release cap and contract maximum on pretax amounts, `can_exceed` warning and confirmation, contract date checks on release creation, and the approval transaction lock, following evidence rules R1–R9 and frozen decisions D1–D5.
- Format money for the Vietnamese locale (vi-VN), return one shared error body with named codes, and keep all POST endpoints open with no authentication or user header in slice 1.
- Write append-only `audit_event` rows for accepted contract creation, release creation and approval, without a `details` column in slice 1.
- Pin Python to 3.15.0 through `.python-version` and `requires-python`.
- Keep slice 2 (cancel, costs), the audit details table, expiry recheck at approval, idempotency keys, authentication, the history view, revisions, receipts, invoices, PR and price integrity, Maximo REST behaviour, and any dashboard or UI out of this change.

## Capabilities

### New Capabilities

- `api-conventions`: shared JSON error envelope and code mapping, Vietnamese money formatting, UTC timestamp serialization, and open POST endpoints in slice 1.
- `contracts`: creating an approved contract with its type, release routing flag, limits and validity window.
- `release-approval`: creating a waiting release and approving it under the release cap and contract maximum, including overrun confirmation, concurrency and expiry behaviour.
- `audit-trail`: append-only audit events for accepted changes and the application database role restrictions.

### Modified Capabilities

None. This repository has no existing OpenSpec capabilities.

## Impact

- New application code under `src/app`, migrations under `migrations`, and tests under `tests`.
- New runtime and test dependencies managed by uv from `pyproject.toml` and `uv.lock`.
- Three new slice 1 API endpoints; no UI, dashboard or frontend.
- New Postgres tables `contracts`, `releases` and `audit_event`, with unique indexes on both primary keys and on `releases(contract_id, release_no)`.
- Canonical product and flow decisions remain in `docs/specs/contract-release-service/Contract release service spec.md`; the detailed execution plan is `docs/superpowers/plans/2026-12-31-contract-release-service.md`.
