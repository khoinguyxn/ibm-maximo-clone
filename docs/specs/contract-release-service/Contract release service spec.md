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
| Authentication | Later | Ticket: replace the X-User header with a verified user, so the audit trail can be trusted |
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
| Tests | pytest, pytest-bdd, Testcontainers |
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

Match Maximo first, then add stricter rules as deliberate changes. “Docs + lab” means the official-doc verification file supports the rule and the sandbox showed it. That file’s links were not rechecked for this spec.

| ID | Rule | Code | Evidence |
| --- | --- | --- | --- |
| R1 | A release needs an approved contract whose period includes now. Expired is rejected | BMXAA0775E | Docs + lab |
| R2 | A contract that has not started rejects release creation | BMXAA0767E | Docs + lab |
| R3 | One release cannot exceed max\_release\_amount | BMXAA3231E | Docs + lab |
| R4 | committed + this release cannot exceed max\_amount when can\_exceed is false | BMXAA3229E | Docs + lab |
| R5 | Both limits compare pretax, and an amount equal to a limit passes |  | Lab only |
| R6 | When can\_exceed is true, going over max\_amount warns and can be confirmed | BMXAA0724W | Lab only |
| R7 | WAPPR releases do not consume max\_amount |  | Lab only |
| R8 | Cancelling an approved release frees its amount (tested before receipt or invoice) | BMXAA3280E | Lab only |
| R9 | Expiry is not checked again when an existing release is approved |  | Lab only |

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

Business-rule rejections return 422 and state conflicts return 409. Every error, including FastAPI request-validation errors, 404 responses and unexpected faults, uses one body: `{"code": "...", "message": "..."}`. `code` and the HTTP status are the contract; `message` is a descriptive English sentence, names computed amounts where relevant, and is not exact-match tested. Codes beyond the BMXAA codes and `RELEASE_NOT_ALLOWED` are `NOT_FOUND` (404), `INVALID_INPUT` (422), `NOT_WAITING` (409 when approving a release that is not WAPPR), `ALREADY_CANCELLED` (409 when cancelling a CAN release), and `INTERNAL_ERROR` (500 for an unexpected fault).

FastAPI returns its own body for invalid input, so override its validation error handler to match this shape.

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

Slice 1 has no authentication. All POST endpoints are open to anyone. `X-User` is optional: a non-empty value is recorded verbatim as `changed_by`, and when the header is absent or blank `changed_by` is NULL. Authentication later replaces the header with a verified user.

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

Every accepted change to a contract or release leaves a record of who, what and when, written in the same transaction as the change. Maximo itself [tracks status changes by default and offers e-audit](https://www.ibm.com/support/pages/node/1134483) for other attributes.

One append-only table, `audit_event`, covers both slices:

| Field | Content |
| --- | --- |
| id | Primary key |
| entity\_type, entity\_id | `contract` or `release`, and that row’s primary key (`contracts.id` or `releases.id`) |
| action | CREATE, STATUS\_CHANGE |
| old\_status, new\_status | old\_status is NULL on creation |
| changed\_by | Optional `X-User` value from the request; NULL when the header is absent or blank |
| occurred\_at, utc\_offset | UTC timestamp from the clock, plus the contract’s offset in minutes |

Accepted changes write these rows:

- Creating a contract: entity\_type `contract`, action CREATE, NULL to APPR.
- Creating a release: entity\_type `release`, action CREATE, NULL to WAPPR.
- Approving a release: entity\_type `release`, action STATUS\_CHANGE, WAPPR to APPR.
- Cancelling a release (slice 2): entity\_type `release`, action STATUS\_CHANGE, the release’s previous status to CAN.

Slice 1 keeps no `details` column. Creation snapshots and the confirmed overrun amount are deferred to the later ticket “Audit event details table”, which adds a separate detail table like Maximo ContractStatus or POStatus rather than columns or jsonb on `audit_event`.

- If the audit write fails, the change rolls back.
- The application’s database role may only `INSERT` and `SELECT` on `audit_event`. Migrations run as a different role.
- Contracts and releases are never deleted; a cancelled release stays visible. The application role has no DELETE privilege on them.
- Rejected requests change nothing, so they go to the application log, not this table. A 409 BMXAA0724W warning writes nothing.

**Known limit:** until authentication exists, `changed_by` comes from an optional, unverified `X-User` header or is NULL. The trail shows what happened, but cannot prove who did it.

## Acceptance tests and open items

The first slice is done when the seven scenarios in `tests/integration/features/approve_release.feature` pass against a real Postgres in Testcontainers, together with the slice 1 additions below. The feature file is the first plan task, authored from the supplied version (2) plus the exact-maximum scenario; it does not exist yet. No service code or test has been run yet.

| Test | Expected result | Covers |
| --- | --- | --- |
| Release of 600, cap 500 | BMXAA3231E | R3 |
| Approve 100 with 100 committed, max 150, cannot exceed | BMXAA3229E, stays WAPPR | R4 |
| Approve 200 with 200 committed, max 350, can exceed | BMXAA0724W, then APPR on confirm | R6 |
| Release created before expiry, approved after it | APPR, tagged `@maximo_gap` | R9 |
| Approve 500 while 600 waits, max 1000 | APPR, remaining 500 | R7 |
| Release exactly at the cap | APPR | R5 |
| Release landing exactly on the maximum | APPR, remaining 0 | R5 |

Add these tests beyond the seven.

Slice 1 is done when these pass:

- [ ] Creating a release on an expired or not-yet-started contract is rejected (R1, R2)
- [ ] Two concurrent approvals of 600 on a max of 1000 that cannot exceed: one APPR, one BMXAA3229E
- [ ] Two concurrent approvals of the same release: one succeeds, one gets 409 NOT_WAITING
- [ ] Two concurrent release creations on one contract get distinct release numbers 1 and 2
- [ ] Creating a contract, creating a release and approving a release each write one audit event; a rejected approval and a 409 BMXAA0724W warning write none
- [ ] The application’s database role cannot update or delete an audit event

Slice 2 is done when these pass:

- [ ] Cancelling an approved release of 500 returns remaining from 0 to 500 (R8), and the cancel writes its audit event
- [ ] `GET /contracts/{id}/costs` returns committed, uncommitted and remaining, including negative remaining on an exceedable contract
- [ ] Cancelling a WAPPR release sets CAN (D3), and cancelling a CAN release returns 409 ALREADY_CANCELLED

The concurrency tests are our design, since the sandbox tests did not cover concurrent approval.

### Flowchart comparison before merge

Before a slice is proposed for merge, produce a flowchart derived from the implemented code (the decisions, calls, locks and writes actually in the code, not copied from this spec) and compare it with the 22 flowcharts F01–F22 in `EVIDENCE_REPORT.md` §13. Record every in-scope match and every deliberate difference in `docs/verification/slice-1-flowchart-comparison.md` (and a slice 2 file when that slice is built). Slice 1 touches F02, F04, F10 (approval half), F11 and F12; the other flowcharts describe behaviour outside this service and are recorded as not applicable with a one-line reason. This comparison is a merge gate, not a substitute for the tests above.

One fix for the evidence report: its §10 still says no invoice tolerance field was found. Its correction places those tolerances under Security Groups, which was not inspected. This does not affect this service.
