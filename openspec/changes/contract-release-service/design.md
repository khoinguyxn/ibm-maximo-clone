# Design

## Context

The repository has no application code yet. The canonical product decisions are in `docs/specs/contract-release-service/Contract release service spec.md`; the observed Maximo evidence is copied into `docs/evidence/maximo-contracts-lab/` (`EVIDENCE_REPORT.md`, `OFFICIAL_DOC_VERIFICATION.md`, `features/purchase_contracts_guardrails.feature`). This change is slice 1 only: create contract, create release, approve release, and their audit events. Slice 2 (cancel, costs) and the later tickets stay in the spec.

The service is a Python 3.15.0 API on Postgres. The toolchain is uv, FastAPI, SQLAlchemy 2.x, Alembic, Pydantic, pytest, pytest-bdd, Testcontainers, ty, Ruff and import-linter. There is no dashboard or UI.

## Goals / Non-Goals

**Goals:**

- Reproduce release approval rules R1–R9 and frozen decisions D1–D5 as a pure domain aggregate.
- Make concurrent approvals and release creation safe through one contract row lock per transaction.
- Expose the exact slice 1 JSON contract: vi-VN money strings, UTC timestamps ending in `Z`, one error envelope.
- Write append-only audit events in the same transaction and keep the application database role unable to change them.

**Non-Goals:**

- No cancel, costs, expiry recheck at approval, idempotency keys, authentication, history view or audit detail table in this change.
- No revisions, receipts, invoices, PRs, sites, storerooms, Maximo REST behaviour, contract approval lifecycle or UI.

## Decisions

### One contract key and one release key

`contracts.id` is the surrogate primary key and the public contract reference. `releases.id` is the public release reference; `releases.contract_id` is its foreign key; `releases.release_no` is a per-contract integer from 1 with a unique index on `(contract_id, release_no)`. Unique indexes exist on both primary keys.

Alternative considered: a separate immutable `contract_no` business key beside the surrogate `id`. It was rejected for slice 1 because there are no revisions, imports or external document numbers yet, and a second identity adds a sequence, another constraint and a chance for the two values to drift. When revisions arrive, a nullable unique `contract_no` can be added without changing routes, foreign keys or audit rows.

### Synchronous SQLAlchemy and FastAPI

Use synchronous SQLAlchemy 2.x `Session` with psycopg 3 and synchronous FastAPI route handlers. Row-lock transactions read linearly, FastAPI runs sync handlers in its thread pool, and tests can open two real sessions in two threads for concurrency. Async SQLAlchemy with asyncpg was rejected because it adds async session plumbing without a concurrency or throughput requirement in this slice.

### Vertical slices around a pure aggregate

`features/contracts/contract.py` is a plain dataclass module with `Contract` and `Release`, enums, and the rules. It imports only the standard library and `common/` (`Result`, `Error`, `AuditEvent`); it never imports FastAPI, SQLAlchemy or Pydantic. Each use case is one module holding its Pydantic command, handler and FastAPI endpoint. The repository is a `typing.Protocol`; `database/repository.py` implements it with SQLAlchemy and a fake implements it for handler unit tests.

`Contract.request_release(now, pretax_amount, tax)` and `Contract.approve_release(release_id, now, confirm_overrun)` return `Result[Release, Error]`. The aggregate owns the status change and `approved_at`; handlers never assign status. The repository exposes only `add_contract`, `get_for_update`, `get_release_contract_id`, `add_release`, `update_release`, `add_audit_event` and `commit`.

### Locking and isolation

Every write to a contract's money takes the contract row lock. Approval first reads the release's `contract_id` with a scalar query, then `session.get(Contract, contract_id, with_for_update=True)` emits `SELECT ... FOR UPDATE`, loads the releases with `populate_existing=True` so the re-read sees a status committed by the previous lock holder, applies the rules and commits. Create release takes the same lock before assigning `release_no = max(existing) + 1`. The engine uses READ COMMITTED so the committed sum is visible after the lock is granted. Locking approved release rows alone was rejected because there may be none to lock.

The integration concurrency tests call the real handlers through separate sessions in two threads against real Postgres. The fake repository cannot prove locking.

### Object cardinalities are part of the contract

The canonical spec section `Object cardinalities` lists every multiplicity the design must preserve: 1 Contract to 0..N Releases, 1 Release to 1..3 audit events across both slices, 1 accepted mutating request to 1 transaction and 1 audit event, 1 BDD scenario or integration test item to 1 fresh Postgres Testcontainer, 1 Testcontainer to 1 database with 4 tables, 1 feature file to 1 pytest-bdd runner, and 1 evidence report to 22 flowcharts. Migrations and checks enforce the data cardinalities, handler transactions enforce the write cardinalities, and function-scoped fixtures enforce the test isolation cardinalities.

### Delta scenarios are criteria, not feature files

The OpenSpec delta `#### Scenario:` entries are requirement acceptance criteria. They are mapped one-to-one-or-more in `docs/specs/contract-release-service/scenario-traceability.md` to canonical Gherkin scenarios or a named unit test (the CAN-approval case, which slice 1 cannot reach through its API). Only the canonical spec's Gherkin blocks are copied into `tests/integration/features/*.feature`. Every Gherkin step line binds to one pytest-bdd definition; step definitions call the API or read the owner connection for ledger, audit and role assertions, and BMXAA rejection or warning steps assert the HTTP status, code and exact message template from the spec. Delta wording is never duplicated into `.feature` files, so there is one executable scenario set and one traceability map.

### Money, timestamps and errors

Amounts are `Decimal` in đồng units, stored as `numeric(12,2)`. Pydantic accepts a JSON number or plain decimal string and rejects negative, over-precision or over-range values. `common/money.py` holds one deterministic vi-VN formatter (dot grouping, comma decimals, two digits, space plus `₫`, leading minus); Python's process-global `locale` module and a JS-style locale library were rejected because they are platform-dependent, not thread-safe or would make the exact VND two-decimal format uncertain. Responses and messages call the same formatter.

Timestamps are timezone-aware datetimes. Request validators require explicit offsets, equal offsets on both contract window fields and whole minutes, then store UTC; `utc_offset` is the shared offset in minutes. Response serializers emit UTC ISO 8601 ending in `Z`.

Expected failures use `Result` with `Error(code, message, http_status)`. `ContractErrors` in `features/contracts/errors.py` holds the BMXAA and own codes. Endpoints turn an error result into `JSONResponse` with the shared body; FastAPI's `RequestValidationError` handler returns 422 `INVALID_INPUT`; an unexpected exception handler returns 500 `INTERNAL_ERROR`. Exceptions are reserved for unexpected faults.

### Audit in the same transaction

Contract and release tables are mapped to the plain dataclasses with SQLAlchemy imperative mapping (`registry.map_imperatively`). `audit_event` is a Core table; `SqlContractRepository.add_audit_event` inserts one row through the same `Session` and flushes, and the handler commits only after the change and the audit insert succeed. A failure rolls the transaction back.

Slice 1 has no authentication and no user header. Audit rows have no actor (`changed_by`) and no `details` column; the later Authentication ticket adds a verified user and `changed_by` to audit events, and the later audit details ticket adds its separate table. Postgres is the authority for append-only behaviour: the migration creates the `app_role` login role and grants it `SELECT, INSERT` on `audit_event`, `SELECT, INSERT` on `contracts`, `SELECT, INSERT, UPDATE` on `releases`, usage on sequences and no DELETE on any table. Alembic runs as the separate owner role through `MIGRATION_DATABASE_URL`; the app uses `DATABASE_URL`.

## Risks / Trade-offs

- [Concurrency bugs can pass sequential tests] → Keep the two threading tests against Testcontainers Postgres and run them in CI.
- [One fresh Testcontainer per scenario slows the integration suite] → Accept the startup cost for strict isolation: every pytest-bdd scenario gets a function-scoped Postgres container and never shares data, identities or privileges with another scenario.
- [Money formatting drift between responses and messages] → One `format_money` helper, asserted with positive, negative, zero and error-message cases.
- [Lock scope is easy to weaken] → `get_for_update` is the only locking method; approve, create release and later cancel all call it.
- [Role grants depend on Postgres defaults] → The integration test connects as `app_role` and asserts UPDATE/DELETE on `audit_event` and DELETE on contracts/releases fail.
- [Audit detail needs will grow] → Slice 1 deliberately has no `details`; the later ticket adds a separate detail table rather than altering audit semantics.

## Migration Plan

Alembic revision `0001_slice1_schema` creates `contracts`, `releases` and `audit_event`, their constraints and unique indexes, the `app_role` role and its grants. Rollback drops the tables and revokes the role's grants. Local setup is `uv sync` and `docker compose up -d postgres`, with `DATABASE_URL` and `MIGRATION_DATABASE_URL` in `.env`.
