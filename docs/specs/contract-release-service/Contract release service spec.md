# Contract release service spec

Dec 30, 2026 · @Khoi Nguyen

## Scope

Build one service that approves release POs against a contract without breaking its limits. The behaviour copies what was observed in a Maximo 7.6.1.2 sandbox. The first implementation plan covers slice 1 only. The service is API-only: there is no dashboard or UI.

| Slice | Order | Delivers |
| --- | --- | --- |
| Create contract | 1 | A contract with limits and dates, created already approved |
| Create release | 1 | A release waiting for approval |
| Approve release | 1 | The three limit outcomes: reject, warn, approve |
| Cancel release | 2 | Frees the approved amount |
| Contract costs | 2 | Committed, uncommitted and remaining amounts |
| Expiry recheck at approval | Later | Ticket: reject approval after expiry, closing the R9 gap that slice 1 copies from Maximo |
| Idempotency keys | Later | Ticket: honour Idempotency-Key on create release and create contract, before any client retries on its own |
| Authentication | Later | Ticket: add a verified user and record `changed_by` on audit events, so the audit trail can show who acted |
| History view | Later | Ticket: an endpoint that returns a contract’s audit events |
| Audit event details table | Later | Ticket: separate detail table for creation snapshots and the confirmed overrun amount |

Out of scope: revisions, receipts, invoices, PR and price integrity, Maximo REST API behaviour, sites, storerooms, the contract approval lifecycle, dashboards and any UI. Redis, Kafka (outbox) and GCP come in a later phase.

## Technical and architecture stack

The service is a Python API on Postgres, organised as vertical slices around a pure domain model.

| Area | Choice |
| --- | --- |
| Language | Python 3.15.0, pinned in `.python-version` |
| API | FastAPI |
| Database | Postgres |
| ORM and migrations | SQLAlchemy 2.x, Alembic |
| Type hints | Built-in generics and `typing`, checked by ty |
| Lint and format | Ruff |
| Package and project manager | uv |
| Validation | Pydantic, for request and response schemas |
| Tests | pytest, pytest-bdd, Testcontainers (one fresh Postgres container per scenario) |
| Later phase | Redis, Kafka (outbox), GCP (Cloud Run, Cloud SQL) |

| Practice | How it applies here |
| --- | --- |
| Vertical slice architecture | One file per use case, following the .NET template |
| Domain-driven design | The Contract aggregate enforces the money rules |
| Spec-driven design | This spec changes before the behaviour does |
| Behaviour-driven development | `.feature` files are the executable acceptance tests |
| Test-driven development | Write the failing test before the code |

Type hints are not enforced at runtime. ty checks them before the code runs, and Pydantic checks incoming data while it runs. The aggregate in contract.py imports no FastAPI, SQLAlchemy or Pydantic.

**Local setup and CI:** `uv sync` installs dependencies, Docker Compose runs Postgres, and `DATABASE_URL` holds the connection string. GitHub Actions runs Ruff, ty, import-linter and pytest on every push.

## Vertical slice layout

The layout follows the .NET vertical slice template: folders by feature, and one file per use case.

```text
src/app/
  main.py               # app and routers (Program.cs)
  dependencies.py       # composition root (DependencyInjection.cs)
  common/               # Result, Error, Clock, logging decorator, handler protocols
  database/             # session, table mappings, SQL repository, migrations
  features/contracts/
    contract.py         # Contract aggregate and Release
    errors.py           # ContractErrors, with the BMXAA codes
    repository.py       # ContractRepository protocol
    create_contract.py  # Command, Handler, endpoint
    create_release.py
    approve_release.py
    cancel_release.py
    get_costs.py        # Query, Handler, endpoint
tests/
  unit/                 # handlers with a fake repository
  integration/          # HTTP and Postgres in Testcontainers
    features/           # .feature files and BDD steps
  architecture/         # import rules
```

| In the .NET template | In this service |
| --- | --- |
| Static class holding Command, Validator, Handler, Endpoint | One module holding the same parts |
| FluentValidation validator | Pydantic model |
| `Result` and `Error` for expected failures | A small generic `Result` dataclass; exceptions only for unexpected faults |
| `ICommandHandler`, `IQueryHandler` (CQRS) | `typing.Protocol` |
| Scrutor assembly scanning | FastAPI `Depends` and explicit router registration |
| Validation and logging decorators | Logging decorator only; FastAPI validates the input |
| `IDateTimeProvider` | `Clock` protocol |
| EF entity configurations | SQLAlchemy imperative mapping, so the aggregate stays plain |
| `DbContext` injected into handlers, no repository | `ContractRepository` injected into handlers |
| NetArchTest | import-linter |

The repository is a deliberate departure from the template. It keeps the row lock in one method and lets unit tests use a fake. A slice never imports another slice; both may use `contract.py`, `errors.py` and `common/`.

Authentication, caching, rate limiting, idempotency, domain events and observability are left out until a requirement needs them.

## Design principles and patterns

Use a pattern only where the service already has the problem it solves.

| Pattern | Where it is used |
| --- | --- |
| Dependency injection | Handlers receive the repository and clock through `Depends`, wired in `dependencies.py` |
| Repository | `ContractRepository.get_for_update` locks the contract and loads its releases; approve and cancel first look up the contract id from the release id |
| Unit of work | The SQLAlchemy session; no class of our own |
| Command and query | One handler per use case |
| Decorator | Logging around handlers |
| Aggregate | Releases change only through `Contract` |

| OOP principle | Rule in this code |
| --- | --- |
| Encapsulation | Approval goes through `contract.approve_release(...)`; handlers never set a status |
| Abstraction | Handlers depend on protocols, not SQLAlchemy |
| Polymorphism | The SQL and fake repositories are interchangeable |
| Composition over inheritance | No base handler or base repository classes |

| Principle | Rule in this code |
| --- | --- |
| Single responsibility | The handler coordinates, the aggregate decides, the repository stores |
| Open/closed | A new use case is a new file plus its router registration |
| Liskov substitution | The fake repository keeps the same contract as the SQL one, apart from locking |
| Interface segregation | The repository exposes only methods a handler calls |
| Dependency inversion | `repository.py` defines the protocol; `database/` implements it |
| DRY | Money rules live only in `contract.py`; small repetition between slices is fine |
| KISS | No mediator, event bus or generic repository |
| YAGNI | No Strategy or subclass per contract type until the types behave differently |

The fake repository cannot prove locking, so concurrency is tested only against real Postgres.

## Domain model

The Contract is the aggregate root: every change to committed money goes through it. Its module is pure Python, with no FastAPI or SQLAlchemy imports.

| Entity | Field | Type and rule |
| --- | --- | --- |
| Contract | id | bigint generated identity, primary key, the only contract identifier; used in URLs, foreign keys and audit rows |
| Contract | type | BLANKET, PRICE or PURCHASE |
| Contract | status | APPR; the only value slice 1 writes and returns |
| Contract | create\_release | boolean: true on BLANKET, false on PRICE, chosen on PURCHASE; supplied explicitly on create and validated against the type |
| Contract | max\_amount | numeric(12,2), required |
| Contract | max\_release\_amount | numeric(12,2), required |
| Contract | can\_exceed | boolean, required |
| Contract | start\_at, end\_at, utc\_offset | timestamptz in UTC; utc\_offset is smallint minutes, 420 for Vietnam |
| Release | id | bigint generated identity, primary key |
| Release | contract\_id, release\_no | contract\_id is the foreign key to contracts.id; release\_no is an integer unique per contract, assigned by the server from 1 under the contract lock |
| Release | pretax\_amount, tax | numeric(12,2), required, zero or more; limits use pretax only |
| Release | status | WAPPR, APPR or CAN |
| Release | created\_at, approved\_at | timestamptz in UTC; approved\_at is NULL until approval and is not changed by cancel |

Unique indexes: the primary key on `contracts.id`, the primary key on `releases.id`, and a unique index on `releases(contract_id, release_no)`. Contracts and releases are never deleted. One identifier is enough for now: `contracts.id` is both the internal key and the public contract reference. A separate contract number or revision key can be added later when revisions arrive.

Amounts are `Decimal`, never float. Three values are calculated, not stored:

- **committed** = sum of pretax on APPR releases (CLOSE also counts, if that status is added)
- **uncommitted** = sum of pretax on WAPPR releases
- **remaining** = max\_amount − committed; it can be negative on an exceedable contract

Whether a contract is expired or not yet started comes from comparing start\_at and end\_at with an injected clock in UTC, so tests can set “now”. start\_at and end\_at are supplied as ISO 8601 date-times with an explicit offset; both must carry the same offset, which becomes utc\_offset in minutes, and both are converted to UTC. A contract is active while start\_at ≤ now < end\_at; end\_at is exclusive. A contract covering all of 31 December in Vietnam runs from 2026-12-30T17:00:00Z to 2026-12-31T17:00:00Z. A future-start contract is still created APPR; creating a release against it fails with BMXAA0767E.

## Business rules with evidence level

Match Maximo first, then add stricter rules as deliberate changes. “Docs + lab” means the official-doc verification file supports the rule and the sandbox showed it. That file’s links were not rechecked for this spec. The lab evidence is copied into `docs/evidence/maximo-contracts-lab/`: `EVIDENCE_REPORT.md`, `OFFICIAL_DOC_VERIFICATION.md` and `features/purchase_contracts_guardrails.feature` (79 lab-verified Maximo scenarios; only this service’s slice scenarios below are implemented as pytest-bdd features).

| ID | Rule | Code | Evidence |
| --- | --- | --- | --- |
| R1 | A release needs an approved contract whose period includes now. Expired is rejected | BMXAA0775E (422) | Docs + lab |
| R2 | A contract that has not started rejects release creation | BMXAA0767E (422) | Docs + lab |
| R3 | One release cannot exceed max\_release\_amount | BMXAA3231E (422) | Docs + lab |
| R4 | committed + this release cannot exceed max\_amount when can\_exceed is false | BMXAA3229E (422) | Docs + lab |
| R5 | Both limits compare pretax, and an amount equal to a limit passes |  | Lab only |
| R6 | When can\_exceed is true, going over max\_amount warns and can be confirmed | BMXAA0724W (409) | Lab only |
| R7 | WAPPR releases do not consume max\_amount |  | Lab only |
| R8 | Cancelling an approved release frees its amount (tested before receipt or invoice) | BMXAA3280E (Maximo 200 success message; not a service error code) | Lab only |
| R9 | Expiry is not checked again when an existing release is approved |  | Lab only |

The HTTP status in parentheses is the service response for that Maximo code. `BMXAA0724W` is a warning carried in a 409 error body; the other Maximo error codes are 422.

These are our own decisions, frozen for this service and not observed Maximo behaviour:

| ID | Decision | Rationale |
| --- | --- | --- |
| D1 | Check the release cap before the contract maximum | Fixes which error wins when both limits fail |
| D2 | The release cap still applies on an exceedable contract | An exceedable maximum relaxes only the contract maximum |
| D3 | A WAPPR release can be cancelled | Needed by slice 2 |
| D4 | Both limits are required on every contract, including PRICE | Keeps null handling out of slice 1 |
| D5 | A release on a contract without create\_release gets 422 RELEASE\_NOT\_ALLOWED | Our own code; Maximo’s message on this path was not observed |

## API

Five endpoints cover both slices. Slice 1 adds the first three; slice 2 adds cancel and costs. A rejected request changes nothing.

| Endpoint | Request | Success | Failures |
| --- | --- | --- | --- |
| `POST /contracts` | type, create\_release, max\_amount, max\_release\_amount, can\_exceed, start\_at, end\_at (ISO 8601 date-time with offset) | 201, contract | 422 INVALID\_INPUT |
| `POST /contracts/{id}/releases` | pretax\_amount, tax | 201, WAPPR release | 404 NOT\_FOUND; 422 INVALID\_INPUT, BMXAA0775E, BMXAA0767E or RELEASE\_NOT\_ALLOWED |
| `POST /releases/{id}/approve` | optional `confirm_overrun`, default false | 200, APPR release | 404 NOT\_FOUND; 422 INVALID\_INPUT; 409 NOT\_WAITING; 409 BMXAA0724W; 422 BMXAA3231E or BMXAA3229E |
| `POST /releases/{id}/cancel` | none | 200, CAN release | 404 NOT\_FOUND; 409 ALREADY\_CANCELLED |
| `GET /contracts/{id}/costs` | none | 200, committed, uncommitted, remaining | 404 NOT\_FOUND |

Business-rule rejections return 422 and state conflicts return 409. Every error, including FastAPI request-validation errors, 404 responses and unexpected faults, uses one body: `{"code": "...", "message": "..."}`. `code`, the HTTP status and the message templates under `Error messages` below are the contract; `INVALID_INPUT` wording is generated by validation and is not fixed beyond being non-empty. Codes beyond the BMXAA codes and `RELEASE_NOT_ALLOWED` are `NOT_FOUND` (404), `INVALID_INPUT` (422), `NOT_WAITING` (409 when approving a release that is not WAPPR), `ALREADY_CANCELLED` (409 when cancelling a CAN release), and `INTERNAL_ERROR` (500 for an unexpected fault).

FastAPI returns its own body for invalid input, so override its validation error handler to match this shape.

### Error messages

The Maximo codes below use the wording from the message catalogue in `docs/evidence/maximo-contracts-lab/EVIDENCE_REPORT.md` §14. Maximo's observed `USD` amount style becomes this service's vi-VN đồng format: dot thousands separators, comma decimals, exactly two fraction digits, and a trailing space plus `₫`. Amounts and ids are computed by the service and substituted into the templates. For every code except `INVALID_INPUT` the table gives the exact message template, or the two entity-specific alternatives for `NOT_FOUND`; the HTTP status is the one shown.

| Code | HTTP | Message template |
| --- | --- | --- |
| `BMXAA0724W` | 409 | `Approving this release PO will exceed the maximum value of {max_amount} of contract {contract_id} by {overrun}. Do you want to proceed?` |
| `BMXAA0767E` | 422 | `The contract must be approved before a release purchase order can be created.` |
| `BMXAA0775E` | 422 | `The contract is not currently active. Please select a valid contract.` |
| `BMXAA3229E` | 422 | `The purchase order cannot be approved. The cost of the release PO exceeds the maximum value of {max_amount} on the contract by {overrun}.` |
| `BMXAA3231E` | 422 | `The purchase order cannot be approved. The cost of the release PO exceeds the maximum amount of {max_release_amount} for a single release by {excess}.` |
| `RELEASE_NOT_ALLOWED` | 422 | `This contract does not allow release creation.` |
| `NOT_FOUND` | 404 | `Contract {contract_id} was not found.` or `Release {release_id} was not found.` |
| `NOT_WAITING` | 409 | `Release {release_id} is not waiting for approval.` |
| `ALREADY_CANCELLED` | 409 | `Release {release_id} is already cancelled.` |
| `INVALID_INPUT` | 422 | The human-readable validation summary from Pydantic; its wording is not fixed beyond being non-empty. |
| `INTERNAL_ERROR` | 500 | `Unexpected internal error.` |

The placeholders are:

- `{contract_id}` and `{release_id}` are the integer primary keys from the URL or the created row.
- `{max_amount}` and `{max_release_amount}` are the contract limits.
- `{overrun}` is the committed amount before this approval plus this release's `pretax_amount` minus `max_amount`; it is positive when the message is produced.
- `{excess}` is this release's `pretax_amount` minus `max_release_amount`; it is positive when the message is produced.

Exact message examples:

- `BMXAA3231E` with `max_release_amount` 500 and `pretax_amount` 600: `The purchase order cannot be approved. The cost of the release PO exceeds the maximum amount of 500,00 ₫ for a single release by 100,00 ₫.`
- `BMXAA3229E` with `max_amount` 150, committed 100 and `pretax_amount` 100: `The purchase order cannot be approved. The cost of the release PO exceeds the maximum value of 150,00 ₫ on the contract by 50,00 ₫.`
- `BMXAA0724W` with `max_amount` 350, committed 200, `pretax_amount` 200 and contract id 1: `Approving this release PO will exceed the maximum value of 350,00 ₫ of contract 1 by 50,00 ₫. Do you want to proceed?`
- `BMXAA0767E`: `The contract must be approved before a release purchase order can be created.`
- `BMXAA0775E`: `The contract is not currently active. Please select a valid contract.`
- `NOT_FOUND` for contract 42: `Contract 42 was not found.`

Maximo wraps release-approval failures in `BMXAA3279E` (`Could not change PO 1114 status to APPR.`), which this service never returns. It returns the detail code directly as HTTP 422 with `BMXAA3231E` or `BMXAA3229E`. `BMXAA3280E` (`PO 1155 status changed to CAN.`) is Maximo's informational success confirmation for HTTP 200 cancel; slice 2 cancel returns HTTP 200 with the CAN release object and no `BMXAA3280E` error message.

The response objects are:

- Contract: `id`, `type`, `status`, `create_release`, `max_amount`, `max_release_amount`, `can_exceed`, `start_at`, `end_at`, `utc_offset`.
- Release: `id`, `contract_id`, `release_no`, `pretax_amount`, `tax`, `status`, `created_at`, `approved_at`.
- Costs: `committed`, `uncommitted`, `remaining`.

An overrun on an exceedable contract is a two-step call. The first request returns 409 with BMXAA0724W and writes nothing. The client then sends the same request with `confirm_overrun: true`, and all limits are checked again. A confirmed overrun sets APPR. The overrun amount is not stored in slice 1; it moves to the later audit event details ticket.

### Input rules and check order

- `type` is BLANKET, PRICE or PURCHASE. `create_release` is required on every create: BLANKET must send true, PRICE must send false, and PURCHASE may send either. Any other combination is 422 INVALID\_INPUT. Both limits are required on every type (D4).
- Money in requests is a JSON number or a plain decimal string in đồng units, for example `500.00` or `"500.00"`. Amounts must be zero or more, have at most two decimal places and be at most 9,999,999,999.99, the numeric(12,2) range. Locale-formatted strings are rejected as 422 INVALID\_INPUT.
- `pretax_amount` and `tax` are both required on create release. Zero is allowed; tax is not defaulted.
- `start_at` and `end_at` must include an explicit offset; naive timestamps are rejected as 422 INVALID\_INPUT. Both offsets must be equal, and the shared offset in whole minutes becomes `utc_offset`. `end_at` must be after `start_at`.
- Create release checks, in order after request validation: contract lookup (404 NOT\_FOUND), not started (422 BMXAA0767E), expired (422 BMXAA0775E), `create_release` false (422 RELEASE\_NOT\_ALLOWED), then create. An expired PRICE contract therefore reports BMXAA0775E. The date errors cannot both apply because `end_at` is after `start_at`.
- Approval follows the order in the transaction diagram below and does not check contract dates or contract status (R9).

### Serialization

Money is formatted for the Vietnamese locale (vi-VN) in every response and human-readable message: dot thousands separators, comma as decimal separator, exactly two fraction digits, then a space and `₫`; negative values take a leading minus sign. Examples: `500000.00` becomes `"500.000,00 ₫"`, `-50` becomes `"-50,00 ₫"`, and zero becomes `"0,00 ₫"`. The locale is fixed to vi-VN in slice 1; there is no locale-selection header. Stored and computed values remain `Decimal` in đồng units; only the JSON output is formatted. Timestamps are UTC ISO 8601 strings ending in `Z` (for example `2026-12-31T17:00:00Z`); `utc_offset` is an integer number of minutes.

Slice 1 has no authentication and no user header. All POST endpoints are open to anyone, and requests carry no actor. The later Authentication ticket adds a verified user and actor recording.

## Approval transaction and concurrency

One database transaction locks the contract row, so two approvals on one contract run one after the other.

![Diagram: Every check runs after the contract row is locked (release approval transaction)](images/chart-9391902ea4774244.png)

+ Lock the contract row (highlighted)
+ Re-read release: still WAPPR?
+ Pretax within release cap?
+ Committed + pretax within max?
+ Can the contract exceed?
+ Overrun confirmed?
+ Set APPR and commit
+ 409 not waiting 🔴
+ 422 BMXAA3231E 🔴
+ 422 BMXAA3229E 🔴
+ 409 BMXAA0724W 🔴
+ Lock the contract row → Re-read release: still WAPPR?
+ Re-read release: still WAPPR? → Pretax within release cap?
+ Pretax within release cap? → Committed + pretax within max?
+ Committed + pretax within max? → Can the contract exceed?: no, it goes over
+ Can the contract exceed? → Overrun confirmed?
+ Overrun confirmed? → Set APPR and commit
+ Re-read release: still WAPPR? → 409 not waiting: no
+ Pretax within release cap? → 422 BMXAA3231E: no
+ Can the contract exceed? → 422 BMXAA3229E: no
+ Overrun confirmed? → 409 BMXAA0724W: no
+ Committed + pretax within max? → Set APPR and commit: yes

1. Load the release to get its `contract_id`.
2. Lock the contract with `SELECT ... FOR UPDATE` (`session.get(..., with_for_update=True)`).
3. Re-read the release with `populate_existing=True`; a second approval now sees APPR and gets 409.
4. Sum APPR releases, apply the rules, then commit.

Use READ COMMITTED, so the sum sees what the previous lock holder committed. Locking the approved release rows is not enough, because there may be none to lock. Cancel takes the same contract lock.

Creating a release takes the same lock, so two requests cannot get the same `release_no`.

## Auditability

Every accepted change to a contract or release leaves a record of what happened and when, written in the same transaction as the change. Maximo itself [tracks status changes by default and offers e-audit](https://www.ibm.com/support/pages/node/1134483) for other attributes.

One append-only table, `audit_event`, covers both slices:

| Field | Content |
| --- | --- |
| id | Primary key |
| entity\_type, entity\_id | `contract` or `release`, and that row’s primary key (`contracts.id` or `releases.id`) |
| action | CREATE, STATUS\_CHANGE |
| old\_status, new\_status | old\_status is NULL on creation |
| occurred\_at, utc\_offset | UTC timestamp from the clock, plus the contract’s offset in minutes |

Accepted changes write these rows:

- Creating a contract: entity\_type `contract`, action CREATE, NULL to APPR.
- Creating a release: entity\_type `release`, action CREATE, NULL to WAPPR.
- Approving a release: entity\_type `release`, action STATUS\_CHANGE, WAPPR to APPR.
- Cancelling a release (slice 2): entity\_type `release`, action STATUS\_CHANGE, the release’s previous status to CAN.

Slice 1 keeps no actor and no `details` column. There is no `changed_by`, `details` or other extra field. Creation snapshots and the confirmed overrun amount are deferred to the later ticket “Audit event details table”, which adds a separate detail table like Maximo ContractStatus or POStatus rather than columns or jsonb on `audit_event`.

- If the audit write fails, the change rolls back.
- The application’s database role may only `INSERT` and `SELECT` on `audit_event`. Migrations run as a different role.
- Contracts and releases are never deleted; a cancelled release stays visible. The application role has no DELETE privilege on them.
- Rejected requests change nothing, so they go to the application log, not this table. A 409 BMXAA0724W warning writes nothing.

**Known limit:** slice 1 records no actor. It has no authentication and reads no user header, so the trail shows what happened and when, but not who did it. The later Authentication ticket adds a verified user and a `changed_by` field on audit events.

## Object cardinalities

These are the multiplicities the service, its database, its runtime and its verification assets guarantee. `1` means exactly one, `0..1` means optional, `0..N` means zero or more and `1..N` means one or more. A relationship not listed here is not assumed. Cardinalities are enforced by the command validation, database constraint or fixture scope named in the rule column.

### Domain and persistence

| Object A | Object B | Cardinality | Rule and enforcement |
| --- | --- | --- | --- |
| Contract aggregate | Release entity | 1 : 0..N | Each release belongs to exactly one contract and changes only through its contract; `releases.contract_id` is a NOT NULL foreign key. |
| Contract | type | 1 : 1 | Exactly one of BLANKET, PRICE or PURCHASE. |
| Contract type | create\_release | 1 : 1 | BLANKET maps to true, PRICE maps to false, PURCHASE maps to either boolean. Enforced by command validation and a database check. |
| Contract | scalar attributes | 1 : 1 each | Every contract has exactly one id, status (APPR), create\_release, max\_amount, max\_release\_amount, can\_exceed, start\_at, end\_at and utc\_offset. No contract attribute is nullable in slice 1. |
| Release | scalar attributes | 1 : 1 each, approved\_at 0..1 | Every release has exactly one id, contract\_id, release\_no, pretax\_amount, tax, status, created\_at and approved\_at slot. approved\_at is NULL until approval, non-null after approval, and unchanged by cancel. |
| Contract | release\_no values | 1 : 1..N | A contract with N releases has release\_no values exactly 1..N with no gaps or duplicates; `(contract_id, release_no)` is unique and assigned under the contract row lock. |
| Release | status | 1 : 1 | Exactly one of WAPPR, APPR or CAN. Slice 1 allows WAPPR to APPR at most once; slice 2 adds WAPPR to CAN and APPR to CAN at most once each; CAN is terminal. |
| Contract | derived totals | 1 : 1 each | Every contract has exactly one derived committed, uncommitted and remaining Decimal. Committed sums APPR pretax amounts, uncommitted sums WAPPR pretax amounts, remaining is max\_amount minus committed and may be negative. |
| `contracts` row | `releases` rows | 1 : 0..N | Foreign key releases.contract\_id to contracts.id: many releases to one contract. Contracts and releases are never deleted; the application role has no DELETE on them. |
| Table row | primary key value | 1 : 1 | contracts.id and releases.id are bigint identity primary keys; each primary key index is unique. |
| `releases` row | `(contract_id, release_no)` | 1 : 1 | Unique index `ux_releases_contract_id_release_no`; each row has one pair and each pair identifies one release. |
| `audit_event` row | target entity | N : 1 logical | Each row targets exactly one entity through `(entity_type, entity_id)`; the key is polymorphic so there is no database foreign key. Each contract row has exactly 1 CREATE audit row. Each release row has 1 CREATE plus 0..1 STATUS\_CHANGE in slice 1 (1..2 rows) and 1 CREATE plus 0..2 STATUS\_CHANGE in slice 2 (1..3 rows). |
| Database | tables | 1 : 4 | One database has three domain tables (contracts, releases, audit\_event) plus `alembic_version` with one row at the single head revision. No other application tables exist in this scope. |
| Database schema roles | application roles | 1 database : 2 roles | One owner/migration login runs Alembic; one `app_role` login serves the application. `app_role` has SELECT and INSERT on contracts; SELECT, INSERT and UPDATE on releases; SELECT and INSERT on audit\_event; and USAGE and SELECT on sequences. It has zero UPDATE and DELETE privileges on audit\_event and zero DELETE privileges on contracts and releases. |

### Runtime and API

| Object A | Object B | Cardinality | Rule and enforcement |
| --- | --- | --- | --- |
| Service instance | API surface | 1 : 3 slice 1 endpoints (5 total) | Slice 1 has `POST /contracts`, `POST /contracts/{id}/releases` and `POST /releases/{id}/approve`; slice 2 adds `POST /releases/{id}/cancel` and `GET /contracts/{id}/costs`. Each endpoint maps to exactly one use-case module and one handler or query class. |
| FastAPI app instance | runtime components | 1 : 1 each | One app has one SQLAlchemy engine, one session factory, one clock and three slice 1 routers. Each request opens exactly one Session, one repository and one handler instance. |
| Accepted create-contract request | rows written | 1 : 1 contract + 1 audit\_event | Exactly one new contracts row and one contract CREATE audit row are committed in one transaction. |
| Accepted create-release request | rows written | 1 : 1 release + 1 audit\_event | Exactly one new releases row and one release CREATE audit row are committed in one transaction. |
| Accepted approve request | rows written | 1 : 1 release update + 1 audit\_event | Exactly one releases row changes from WAPPR to APPR with approved\_at set, and one release STATUS\_CHANGE audit row is committed in the same transaction. |
| Rejected or warned request | rows changed | 1 : 0 | No contract or release row changes, zero audit rows are written and zero transactions commit. This includes 409 BMXAA0724W warnings. |
| Contract row lock | concurrent transactions | 1 : 0..N waiting | At most one transaction holds the FOR UPDATE lock on a contract row at a time; any number of others wait. Each approve, create-release and slice 2 cancel call takes exactly one contract lock; create-contract takes zero. |
| Error response | code and HTTP status | 1 : 1 | Each error response carries exactly one code and one HTTP status; each code maps to exactly one status; several codes may share a status. |
| Slice 1 request | actor or user header | 1 : 0 | No authentication, user header or audit actor exists in slice 1; all three POST endpoints accept requests without headers. |

### Tests, BDD and evidence objects

| Object A | Object B | Cardinality | Rule and enforcement |
| --- | --- | --- | --- |
| Service spec | feature blocks and scenarios | 1 : 8 : 67 | The spec holds 8 Gherkin feature blocks with 67 scenarios: slice 1 has 7 feature files and 61 scenarios; slice 2 has 1 feature file and 6 scenarios. |
| Feature file | scenarios | 1 : 1..N | approve\_release 7, approve\_release\_rules 6, create\_contract 21, create\_release 14, release\_concurrency 3, audit\_trail 7, audit\_role 3 and slice2\_cancel\_costs 6. |
| Scenario | steps | 1 : 2..N | Every scenario has at least one When and one Then. Each step line maps to exactly one step definition; one step definition may serve 0..N step lines across scenarios. |
| Scenario or integration test item | Postgres Testcontainer | 1 : 1 | Every pytest-bdd scenario and every plain integration test item gets exactly one fresh Postgres container; one container serves exactly one scenario or test item and is stopped at teardown. Shared containers are zero and truncation between scenarios is zero. |
| Unit test | Postgres Testcontainer | 1 : 0 | Unit tests use the fake repository and clock and never start a container. |
| Scenario | app, client, clock | 1 : 1 each | Each scenario gets one FastAPI app, one TestClient and one FixedClock bound to that scenario's own container; steps share only those fixtures. |
| Testcontainer | database and tables | 1 : 1 : 4 | Each container has one fresh Postgres database with four tables (three domain tables plus alembic\_version), starts with zero application rows and is disposed with its scenario. |
| Feature file | pytest runner | 1 : 1 | Each feature file has exactly one `scenarios(...)` runner module. One step-definition module may serve 1..N feature files; `approve_release_steps` serves two. |
| Evidence folder | files | 1 : 3 | `docs/evidence/maximo-contracts-lab/` holds EVIDENCE\_REPORT.md, OFFICIAL\_DOC\_VERIFICATION.md and features/purchase\_contracts\_guardrails.feature. |
| Lab feature | lab scenarios | 1 : 79 | The copied lab feature is evidence only; it has 79 scenarios and is never executed as the service suite. |
| Evidence report | flowcharts | 1 : 22 | The report contains exactly 22 flowcharts F01–F22; every scenario ID appears under exactly one flowchart. |
| Flowchart comparison document | report flowcharts | 1 document per slice : 22 rows | The slice 1 comparison has exactly one row for each F01–F22, each marked Match, Deliberate difference or Not applicable. |
| OpenSpec change | planning artifacts | 1 : 7 authored artifacts | One change `contract-release-service` has one proposal, one design, one tasks file and four capability spec files (`.openspec.yaml` is tool metadata); its five task headings map 1 : 1 to five integration branches. |

## Acceptance scenarios and open items

The Gherkin blocks below are the acceptance scenarios. Each block is ready to copy into the file named in its heading under `tests/integration/features/`, then translated into step definitions in `tests/integration/features/steps/`. Steps use the business wording of `approve_release.feature`: they drive the JSON API through the HTTP client, and read Postgres directly only for amounts, audit rows, schema and role assertions that the API does not expose. The OpenSpec delta scenarios are requirement criteria mapped to these executable scenarios and tests in `docs/specs/contract-release-service/scenario-traceability.md`; see `Scenario traceability and step-definition translation` below.

Slice 1 is done when every scenario in `approve_release.feature`, `approve_release_rules.feature`, `create_contract.feature`, `create_release.feature`, `release_concurrency.feature`, `audit_trail.feature` and `audit_role.feature` passes against a real Postgres in Testcontainers. Each scenario runs in its own fresh Postgres Testcontainer, started and stopped per scenario; no database is shared or truncated between scenarios. Slice 2 is done when every scenario in `slice2_cancel_costs.feature` passes. `approve_release.feature` is the first plan task; no service code or test has been run yet. The concurrency scenarios are our design, since the sandbox tests did not cover concurrent approval.

### `tests/integration/features/approve_release.feature`

```gherkin
Feature: Approve a release PO
  Behaviour observed in a Maximo 7.6.1.2 sandbox. All limits compare pretax amounts.

  Scenario: Release over the single-release cap is rejected
    Given an approved BLANKET contract with maximum 1000 and release cap 500
    When I approve a release of 600 with tax 36
    Then the approval is rejected with "BMXAA3231E"

  Scenario: Release over the contract maximum is rejected
    Given an approved PURCHASE contract with maximum 150 and release cap 100
    And the contract cannot exceed its maximum
    And a release of 100 is approved
    When I approve a release of 100 with tax 6
    Then the approval is rejected with "BMXAA3229E"
    And the release is still "WAPPR"

  Scenario: An exceedable contract only warns
    Given an approved BLANKET contract with maximum 350 and release cap 250
    And the contract can exceed its maximum
    And a release of 200 is approved
    When I approve a release of 200 with tax 12
    Then I am warned with "BMXAA0724W"
    When I confirm the warning
    Then the release is "APPR"

  # Native gap: Maximo does not recheck expiry at approval.
  # If you choose to be stricter than Maximo, change the outcome to rejected.
  @maximo_gap
  Scenario: A release created before expiry can be approved after it
    Given an approved BLANKET contract that ends on 2026-12-28
    And a release of 100 was created on 2026-12-28
    When I approve the release on 2026-12-29
    Then the release is "APPR"

  Scenario: An unapproved release does not consume the contract maximum
    Given an approved BLANKET contract with maximum 1000 and release cap 1000
    And the contract cannot exceed its maximum
    And a release of 600 is waiting approval
    When I approve a release of 500
    Then the release is "APPR"
    And the contract has committed cost 500
    And the contract has amount remaining 500
    And the 600 release is still "WAPPR"

  # Evidence: contract 1092 rev 1, PO 1135.
  Scenario: A release exactly at the single-release cap is approved
    Given an approved PURCHASE contract with maximum 150 and release cap 100
    And the contract cannot exceed its maximum
    When I approve a release of 100 with tax 6
    Then the release is "APPR"

  # Evidence: contract 1100, PO 1154 approved at the exact maximum while PO 1155 is APPR.
  Scenario: A release landing exactly on the contract maximum is approved
    Given an approved BLANKET contract with maximum 1000 and release cap 1000
    And the contract cannot exceed its maximum
    And a release of 500 is approved
    When I approve a release of 500
    Then the release is "APPR"
    And the contract has committed cost 1000
    And the contract has amount remaining 0
```

### `tests/integration/features/approve_release_rules.feature`

```gherkin
Feature: Release approval guardrails
  Limit precedence, overrun confirmation and state rules beyond the seven observed scenarios.

  Scenario: The release cap still applies when the contract can exceed
    Given an approved BLANKET contract with maximum 1000 and release cap 500
    And the contract can exceed its maximum
    When I approve a release of 600 with tax 36 with overrun confirmed
    Then the approval is rejected with "BMXAA3231E"
    And the release is still "WAPPR"

  Scenario: The release cap is checked before the contract maximum
    Given an approved BLANKET contract with maximum 1000 and release cap 500
    And the contract cannot exceed its maximum
    And a release of 500 is approved
    When I approve a release of 600 with tax 36
    Then the approval is rejected with "BMXAA3231E"

  Scenario: Confirmation does not bypass a hard maximum
    Given an approved BLANKET contract with maximum 150 and release cap 100
    And the contract cannot exceed its maximum
    And a release of 100 is approved
    When I approve a release of 100 with tax 6 with overrun confirmed
    Then the approval is rejected with "BMXAA3229E"
    And the release is still "WAPPR"

  Scenario: Confirm flag on a release within both limits still approves
    Given an approved BLANKET contract with maximum 1000 and release cap 1000
    And the contract cannot exceed its maximum
    When I approve a release of 100 with tax 0 with overrun confirmed
    Then the release is "APPR"

  Scenario: Approving the same release twice is a state conflict
    Given an approved BLANKET contract with maximum 1000 and release cap 1000
    When I approve a release of 100 with tax 0
    Then the release is "APPR"
    When I approve that release again
    Then the approval is rejected with "NOT_WAITING"
    And the release is "APPR"

  Scenario: Approving a release that does not exist returns not found
    When I approve a release that does not exist
    Then the approval is rejected with "NOT_FOUND"
```

### `tests/integration/features/create_contract.feature`

```gherkin
Feature: Create a contract
  A contract is created already approved with explicit limits, release routing and a UTC validity window.

  Scenario: A valid blanket contract is created already approved
    Given a create contract request for a BLANKET contract with maximum 1000 and release cap 500 and a Vietnam window
    When I create the contract
    Then the response status is 201
    And the contract status is "APPR"
    And the contract has an id
    And the contract maximum is "1.000,00 ₫"
    And the release cap is "500,00 ₫"
    And the contract window is "2026-12-30T17:00:00Z" to "2026-12-31T17:00:00Z"
    And the contract offset is 420 minutes

  Scenario: Two contracts receive different ids
    Given a create contract request for a BLANKET contract with maximum 1000 and release cap 500
    When I create the contract
    And I create the contract again
    Then the two contracts have different ids

  Scenario: A blanket contract cannot disable release creation
    Given a create contract request for a BLANKET contract with release creation disabled
    When I create the contract
    Then the response status is 422
    And the error code is "INVALID_INPUT"

  Scenario: A price contract cannot enable release creation
    Given a create contract request for a PRICE contract with release creation enabled
    When I create the contract
    Then the response status is 422
    And the error code is "INVALID_INPUT"

  Scenario: A purchase contract with release creation enabled is accepted
    Given a create contract request for a PURCHASE contract with release creation enabled
    When I create the contract
    Then the response status is 201
    And the contract has release creation enabled

  Scenario: A purchase contract with release creation disabled is accepted
    Given a create contract request for a PURCHASE contract with release creation disabled
    When I create the contract
    Then the response status is 201
    And the contract has release creation disabled

  Scenario: A contract without a release cap is rejected
    Given a create contract request for a BLANKET contract without a release cap
    When I create the contract
    Then the response status is 422
    And the error code is "INVALID_INPUT"

  Scenario: A contract with a negative limit is rejected
    Given a create contract request for a BLANKET contract with maximum -1
    When I create the contract
    Then the response status is 422
    And the error code is "INVALID_INPUT"

  Scenario: A contract limit with three decimal places is rejected
    Given a create contract request for a BLANKET contract with release cap 100.001
    When I create the contract
    Then the response status is 422
    And the error code is "INVALID_INPUT"

  Scenario: A contract limit above the storage range is rejected
    Given a create contract request for a BLANKET contract with maximum 10000000000.00
    When I create the contract
    Then the response status is 422
    And the error code is "INVALID_INPUT"

  Scenario: A contract at the storage ceiling is accepted
    Given a create contract request for a PRICE contract with maximum 9999999999.99 and release cap 500
    When I create the contract
    Then the response status is 201
    And the contract maximum is "9.999.999.999,99 ₫"
    And the release cap is "500,00 ₫"

  Scenario: A contract with zero limits is accepted
    Given a create contract request for a PRICE contract with maximum 0 and release cap 0
    When I create the contract
    Then the response status is 201
    And the contract maximum is "0,00 ₫"
    And the release cap is "0,00 ₫"

  Scenario: A plain decimal string contract amount is accepted
    Given a create contract request for a BLANKET contract with maximum "1000.00"
    When I create the contract
    Then the response status is 201
    And the contract maximum is "1.000,00 ₫"

  Scenario: A locale-formatted contract amount is rejected
    Given a create contract request for a BLANKET contract with maximum "1.000,00 ₫"
    When I create the contract
    Then the response status is 422
    And the error code is "INVALID_INPUT"

  Scenario: A contract timestamp without an offset is rejected
    Given a create contract request for a BLANKET contract with naive timestamps
    When I create the contract
    Then the response status is 422
    And the error code is "INVALID_INPUT"

  Scenario: Contract timestamps with different offsets are rejected
    Given a create contract request for a BLANKET contract with start offset +07:00 and end offset +00:00
    When I create the contract
    Then the response status is 422
    And the error code is "INVALID_INPUT"

  Scenario: A contract window that does not end after it starts is rejected
    Given a create contract request for a BLANKET contract whose end equals its start
    When I create the contract
    Then the response status is 422
    And the error code is "INVALID_INPUT"

  Scenario: A half-hour offset is accepted
    Given a create contract request for a BLANKET contract with start offset +05:30 and end offset +05:30
    When I create the contract
    Then the response status is 201
    And the contract offset is 330 minutes

  Scenario: A contract offset with seconds is rejected
    Given a create contract request for a BLANKET contract with start offset +05:30:30 and end offset +05:30:30
    When I create the contract
    Then the response status is 422
    And the error code is "INVALID_INPUT"

  Scenario: A wrong-case contract type is rejected
    Given a create contract request for a BLANKET contract with type "blanket"
    When I create the contract
    Then the response status is 422
    And the error code is "INVALID_INPUT"

  Scenario: An unknown contract type is rejected
    Given a create contract request for a BLANKET contract with type "UNKNOWN"
    When I create the contract
    Then the response status is 422
    And the error code is "INVALID_INPUT"
```

### `tests/integration/features/create_release.feature`

```gherkin
Feature: Create a release
  A release is created waiting for approval against an active, release-enabled contract.

  Scenario: A release is created waiting for approval
    Given an approved BLANKET contract with maximum 1000 and release cap 500
    When I create a release of 100 with tax 6
    Then the response status is 201
    And the release is "WAPPR"
    And the release number is 1
    And the release has no approval time
    And the release pretax amount is "100,00 ₫"
    And the release tax is "6,00 ₫"

  Scenario: A second release on the same contract gets the next number
    Given an approved BLANKET contract with maximum 1000 and release cap 500
    And a release of 100 is waiting approval
    When I create another release of 50 with tax 0
    Then the response status is 201
    And the release number is 2

  Scenario: The first release on another contract starts at one
    Given an approved BLANKET contract with maximum 1000 and release cap 500
    And another approved BLANKET contract with maximum 1000 and release cap 500
    When I create a release of 100 with tax 0
    Then the response status is 201
    And the release number is 1

  Scenario: A release without a tax amount is rejected
    Given an approved BLANKET contract with maximum 1000 and release cap 500
    When I create a release with only a pretax amount of 100
    Then the response status is 422
    And the error code is "INVALID_INPUT"

  Scenario: Zero release amounts are accepted
    Given an approved BLANKET contract with maximum 1000 and release cap 500
    When I create a release of 0 with tax 0
    Then the response status is 201
    And the release is "WAPPR"
    And the release pretax amount is "0,00 ₫"
    And the release tax is "0,00 ₫"

  Scenario: A locale-formatted release amount is rejected
    Given an approved BLANKET contract with maximum 1000 and release cap 500
    When I create a release with pretax amount "500.000,00 ₫" and tax 0
    Then the response status is 422
    And the error code is "INVALID_INPUT"

  Scenario: A release above the storage range is rejected
    Given an approved BLANKET contract with maximum 1000 and release cap 500
    When I create a release of 10000000000.00 with tax 0
    Then the response status is 422
    And the error code is "INVALID_INPUT"

  Scenario: A release on an expired contract is rejected
    Given an approved BLANKET contract that ends on 2026-12-28
    And the service clock is "2026-12-29T09:00:00+07:00"
    When I create a release of 100 with tax 0
    Then the response status is 422
    And the error code is "BMXAA0775E"

  Scenario: A release on a not-started contract is rejected
    Given an approved BLANKET contract that starts on 2027-01-05
    And the service clock is "2026-12-31T09:00:00+07:00"
    When I create a release of 100 with tax 0
    Then the response status is 422
    And the error code is "BMXAA0767E"

  Scenario: A release on a price contract is not allowed
    Given an approved PRICE contract with maximum 1000 and release cap 500
    When I create a release of 100 with tax 0
    Then the response status is 422
    And the error code is "RELEASE_NOT_ALLOWED"

  Scenario: An expired price contract reports expiry before release routing
    Given an approved PRICE contract that ends on 2026-12-28
    And the service clock is "2026-12-29T09:00:00+07:00"
    When I create a release of 100 with tax 0
    Then the response status is 422
    And the error code is "BMXAA0775E"

  Scenario: Creating a release for an unknown contract returns not found
    When I create a release for a contract that does not exist
    Then the response status is 404
    And the error code is "NOT_FOUND"

  Scenario: The contract start instant is active
    Given an approved BLANKET contract that starts at "2026-12-31T00:00:00+07:00" and ends at "2027-01-01T00:00:00+07:00"
    And the service clock is "2026-12-31T00:00:00+07:00"
    When I create a release of 100 with tax 0
    Then the response status is 201

  Scenario: The contract end instant is expired
    Given an approved BLANKET contract that starts at "2026-12-31T00:00:00+07:00" and ends at "2027-01-01T00:00:00+07:00"
    When the service clock is "2027-01-01T00:00:00+07:00"
    And I create a release of 100 with tax 0
    Then the response status is 422
    And the error code is "BMXAA0775E"
```

### `tests/integration/features/release_concurrency.feature`

```gherkin
Feature: Concurrent release operations
  One contract row lock serializes approvals and release creation for that contract.

  Scenario: Two concurrent approvals cannot both breach a hard maximum
    Given an approved BLANKET contract with maximum 1000 and release cap 600
    And the contract cannot exceed its maximum
    And two releases of 600 are waiting approval
    When the two releases are approved concurrently
    Then one approval succeeds and one is rejected with "BMXAA3229E"
    And exactly one release is "APPR"

  Scenario: Two concurrent approvals of the same release approve it once
    Given an approved BLANKET contract with maximum 1000 and release cap 1000
    And a release of 100 is waiting approval
    When that release is approved concurrently twice
    Then one approval succeeds and one is rejected with "NOT_WAITING"
    And the release is "APPR"

  Scenario: Concurrent release creation assigns distinct numbers
    Given an approved BLANKET contract with maximum 1000 and release cap 500
    When two releases of 100 are created concurrently
    Then both creations succeed
    And the release numbers are 1 and 2 in either order
```

### `tests/integration/features/audit_trail.feature`

```gherkin
Feature: Audit trail
  Accepted changes write one audit event in the same transaction; slice 1 records what happened and when, with no actor or details.

  Scenario: Creating a contract writes one audit event
    Given a create contract request for a BLANKET contract with maximum 1000 and release cap 500 and a Vietnam window
    When I create the contract
    Then the contract has one "CREATE" audit event to status "APPR" with no old status
    And the audit event records offset 420 minutes

  Scenario: Creating and approving a release writes audit events
    Given an approved BLANKET contract with maximum 1000 and release cap 1000
    And a release of 100 is waiting approval
    When I approve that release
    Then the release has one "CREATE" audit event to status "WAPPR" with no old status
    And the release has one "STATUS_CHANGE" audit event from "WAPPR" to "APPR"
    And each audit event records offset 420 minutes

  Scenario: A rejected approval writes no audit event
    Given an approved BLANKET contract with maximum 1000 and release cap 500
    And a release of 600 is waiting approval
    And I remember the audit event count
    When I approve that release
    Then the approval is rejected with "BMXAA3231E"
    And the audit event count is unchanged

  Scenario: An overrun warning writes no audit event
    Given an approved BLANKET contract with maximum 350 and release cap 250
    And the contract can exceed its maximum
    And a release of 200 is approved
    And a release of 200 is waiting approval
    And I remember the audit event count
    When I approve that release with tax 12
    Then I am warned with "BMXAA0724W"
    And the audit event count is unchanged

  Scenario: No user header is required and X-User is ignored
    Given a create contract request for a BLANKET contract with maximum 1000 and release cap 500
    And the request sends header "X-User" with value "alice"
    When I create the contract
    Then the response status is 201
    And the audit event columns are exactly the eight slice 1 fields

  Scenario: Audit events have no actor or details column
    Given the slice 1 schema is migrated
    When I inspect the audit_event columns
    Then the audit event columns are exactly "id", "entity_type", "entity_id", "action", "old_status", "new_status", "occurred_at", "utc_offset"

  Scenario: An unexpected audit failure rolls back the contract creation
    Given audit inserts are forced to fail
    And a create contract request for a BLANKET contract with maximum 1000 and release cap 500
    When I create the contract
    Then the response status is 500
    And the error code is "INTERNAL_ERROR"
    And no contract exists

```

### `tests/integration/features/audit_role.feature`

```gherkin
Feature: Audit event database role
  The application role is append-only on audit events and cannot delete contracts or releases.

  Scenario: The application role cannot update or delete audit events
    Given one audit event exists
    When the application role tries to update an audit event
    Then the statement is rejected for insufficient privilege
    When the application role tries to delete an audit event
    Then the statement is rejected for insufficient privilege

  Scenario: The application role can insert and select audit events
    When the application role inserts an audit event and selects it
    Then the insert and select both succeed

  Scenario: The application role cannot delete contracts or releases
    Given one contract with one release exists
    When the application role tries to delete a contract
    Then the statement is rejected for insufficient privilege
    When the application role tries to delete a release
    Then the statement is rejected for insufficient privilege
```

### `tests/integration/features/slice2_cancel_costs.feature`

```gherkin
@slice2
Feature: Cancel releases and read contract costs
  Slice 2 frees committed amounts on cancellation and reports the contract ledger.

  Scenario: Cancelling an approved release frees its committed amount
    Given an approved BLANKET contract with maximum 1000 and release cap 1000
    And two releases of 500 are approved
    And the contract has committed cost 1000
    And the contract has amount remaining 0
    When I cancel one approved release
    Then the response status is 200
    And the cancelled release is "CAN"
    And the contract has committed cost 500
    And the contract has amount remaining 500
    And the cancelled release has one "STATUS_CHANGE" audit event from "APPR" to "CAN"

  Scenario: Cancelling a waiting release sets it to cancelled
    Given an approved BLANKET contract with maximum 1000 and release cap 1000
    And a release of 100 is waiting approval
    When I cancel that release
    Then the response status is 200
    And the cancelled release is "CAN"
    And the contract has committed cost 0
    And the contract has amount remaining 1000

  Scenario: Cancelling a cancelled release is a state conflict
    Given an approved BLANKET contract with maximum 1000 and release cap 1000
    And a release of 100 is cancelled
    When I cancel that release again
    Then the response status is 409
    And the error code is "ALREADY_CANCELLED"

  Scenario: Contract costs report committed, uncommitted and remaining
    Given an approved BLANKET contract with maximum 1000 and release cap 1000
    And a release of 500 is approved
    And a release of 600 is waiting approval
    When I request the contract costs
    Then the response status is 200
    And the committed cost is "500,00 ₫"
    And the uncommitted cost is "600,00 ₫"
    And the amount remaining is "500,00 ₫"

  Scenario: Remaining amount is negative on an exceedable contract
    Given an approved BLANKET contract with maximum 350 and release cap 250
    And the contract can exceed its maximum
    And a release of 200 is approved
    And a release of 200 is waiting approval
    When I approve that release with tax 12
    And I confirm the warning
    Then the release is "APPR"
    When I request the contract costs
    Then the response status is 200
    And the committed cost is "400,00 ₫"
    And the uncommitted cost is "0,00 ₫"
    And the amount remaining is "-50,00 ₫"

  Scenario: Costs for an unknown contract return not found
    When I request the costs of a contract that does not exist
    Then the response status is 404
    And the error code is "NOT_FOUND"
```

### Scenario traceability and step-definition translation

The OpenSpec delta specs hold 67 `#### Scenario:` acceptance criteria. They are not copied into `.feature` files and are not translated directly into code. The canonical Gherkin blocks above are the only source for `tests/integration/features/*.feature`; each Gherkin step line maps to exactly one pytest-bdd `@given`, `@when` or `@then` step definition, and one definition may serve many scenarios. `docs/specs/contract-release-service/scenario-traceability.md` maps every delta scenario to one or more executable Gherkin scenarios or, when a delta scenario is not reachable through the slice 1 API (for example approving a CAN release), to a named unit test. A new or changed delta scenario updates that mapping in the same change.

Step definitions receive parameters through `parsers.parse` and are thin delegates: a `Given` builds state through the API using `steps/support.py` or reads the seeded database through the owner connection; a `When` performs exactly one API call or one documented concurrency action; a `Then` asserts status, body code and message, response fields or the database ledger/audit state. For every BMXAA code the rejection and warning steps assert the HTTP status from the spec `Error messages` table, the body `code`, and the exact message template with vi-VN amounts computed from the scenario context. `INVALID_INPUT` steps assert 422, `code: INVALID_INPUT` and a non-empty `message`; `INTERNAL_ERROR` steps assert 500 and the fixed message. No production money, date, status or audit rule lives in a step definition.

### Flowchart comparison before merge

Before a slice is proposed for merge, produce a flowchart derived from the implemented code (the decisions, calls, locks and writes actually in the code, not copied from this spec) and compare it with the 22 flowcharts F01–F22 in `docs/evidence/maximo-contracts-lab/EVIDENCE_REPORT.md` §13. Record every in-scope match and every deliberate difference in `docs/verification/slice-1-flowchart-comparison.md` (and a slice 2 file when that slice is built). Slice 1 touches F02, F04, F10 (approval half), F11 and F12; the other flowcharts describe behaviour outside this service and are recorded as not applicable with a one-line reason. This comparison is a merge gate, not a substitute for the tests above.

One fix for the evidence report: its §10 still says no invoice tolerance field was found. Its correction places those tolerances under Security Groups, which was not inspected. This does not affect this service.
