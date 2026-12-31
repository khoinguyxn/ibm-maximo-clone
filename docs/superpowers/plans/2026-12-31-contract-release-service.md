# Contract Release Service Slice 1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use subagent-driven-development or executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the API-only slice 1 contract release service: create an approved contract, create waiting releases, approve releases under the release cap and contract maximum with overrun confirmation, and write append-only audit events against Postgres.

**Architecture:** Python 3.15.0 FastAPI app organised as vertical slices around a pure `Contract` aggregate. Synchronous SQLAlchemy 2.x sessions with psycopg 3 sit behind a `ContractRepository` Protocol; one transaction per handler takes the contract row lock for release creation and approval. Money is `Decimal` stored as `numeric(12,2)` and serialized in vi-VN locale format; `audit_event` is inserted in the same transaction.

**Tech Stack:** Python 3.15.0 (pinned), uv, FastAPI, Pydantic 2, SQLAlchemy 2.x (sync), psycopg 3, Alembic, Postgres 16, pytest, pytest-bdd, Testcontainers, httpx, Ruff, ty, import-linter.

**Spec:** `docs/specs/contract-release-service/Contract release service spec.md` is canonical. Supporting OpenSpec artifacts: `openspec/changes/contract-release-service/` (`proposal.md`, `design.md`, `specs/api-conventions/spec.md`, `specs/contracts/spec.md`, `specs/release-approval/spec.md`, `specs/audit-trail/spec.md`, `tasks.md`).

## Global Constraints

- Python is pinned to **3.15.0** in `.python-version`; `pyproject.toml` declares `requires-python = ">=3.15.0,<3.16"`; `uv.lock` is committed.
- Slice 1 only: `POST /contracts`, `POST /contracts/{id}/releases`, `POST /releases/{id}/approve`, plus their audit events. No UI, dashboard, cancel, costs, idempotency keys, authentication, expiry recheck at approval, history view, audit details table, revisions, receipts, invoices, PRs or Maximo REST behaviour.
- API only. All POST endpoints are open; `X-User` is optional, non-empty values are recorded verbatim as `changed_by`, absent or whitespace-only values become NULL.
- Money is `Decimal` in đồng units, never float, zero or more, at most two decimal places, maximum `9,999,999,999.99`. Request money is a JSON number or plain decimal string such as `500.00`. Response and message money uses vi-VN format: dot thousands, comma decimals, two digits, space plus `₫`, leading minus for negatives (`500000.00` -> `"500.000,00 ₫"`, `-50` -> `"-50,00 ₫"`, `0` -> `"0,00 ₫"`).
- `start_at` and `end_at` are ISO 8601 date-times with explicit equal offsets in whole minutes; the shared offset becomes `utc_offset`; both are stored in UTC; `end_at > start_at`; `end_at` is exclusive; active means `start_at <= now < end_at`. Response timestamps are UTC ISO 8601 ending in `Z`.
- Contract status is `APPR` only in slice 1. Release statuses are `WAPPR`, `APPR`, `CAN`. `contracts.id` is the only contract key and public contract reference. Unique indexes: primary keys on `contracts.id` and `releases.id`, plus unique `(contract_id, release_no)`. `release_no` starts at 1 per contract and is assigned under the contract row lock.
- Approval order after locking: release still `WAPPR` (`409 NOT_WAITING`) -> `pretax_amount <= max_release_amount` (`422 BMXAA3231E`) -> `committed + pretax_amount <= max_amount` (pass) -> if over: `can_exceed` false gives `422 BMXAA3229E`, true and not confirmed gives `409 BMXAA0724W`, confirmed proceeds -> set `APPR` and `approved_at`. Check the release cap before the contract maximum (D1) and keep the cap on exceedable contracts (D2). No contract date check at approval (R9).
- Create-release check order after request validation: contract lookup `404 NOT_FOUND` -> not started `422 BMXAA0767E` -> expired `422 BMXAA0775E` -> `create_release` false `422 RELEASE_NOT_ALLOWED` -> create.
- Every error returns `{"code": "...", "message": "..."}`. Codes: `NOT_FOUND` 404, `INVALID_INPUT` 422, `NOT_WAITING` 409, `ALREADY_CANCELLED` 409 (slice 2), `INTERNAL_ERROR` 500, plus `BMXAA0775E`, `BMXAA0767E`, `BMXAA3231E`, `BMXAA3229E`, `BMXAA0724W`, `RELEASE_NOT_ALLOWED`. `message` is descriptive and is not exact-match tested.
- `audit_event` columns in slice 1 are exactly `id, entity_type, entity_id, action, old_status, new_status, changed_by, occurred_at, utc_offset`; no `details`. Accepted create contract, create release and approve write one row each in the same transaction. Rejected requests and `BMXAA0724W` warnings write none. The application role (`app_role`) has only `SELECT, INSERT` on `audit_event`, no `DELETE` on contracts or releases; migrations run as the owner role through `MIGRATION_DATABASE_URL`; the app connects through `DATABASE_URL`.
- The `Contract` aggregate in `contract.py` imports no FastAPI, SQLAlchemy, Pydantic or `app.database`. Handlers depend on the `ContractRepository` Protocol, never on SQLAlchemy. One use case per module; no base handler or base repository.
- Quality gate: `uv run ruff check .`, `uv run ruff format --check .`, `uv run ty check`, `uv run lint-imports`, `uv run pytest`. Docker is required for Testcontainers integration tests. Every task ends with a commit.
- Before requesting merge, produce a flowchart derived from the implemented code and compare it with F01–F22 in `C:\Users\KHOI-NGUYEN\Documents\MaximoContractsLab\EVIDENCE_REPORT.md` §13 in `docs/verification/slice-1-flowchart-comparison.md`.

## Review Focus

1. **Amount ceiling and overflow** — a user entering the largest allowed amount or more expects the ceiling stored cleanly and anything above it rejected as 422 `INVALID_INPUT`, never a database overflow 500. Tests `test_create_contract_accepts_contract_money_ceiling_and_rejects_above` (Task 7) and `test_create_release_accepts_contract_money_ceiling_and_rejects_above` (Task 8) pin `9,999,999,999.99` accepted and `10,000,000,000.00` rejected.
2. **Time-zone offsets beyond whole hours** — a user in a half-hour zone expects `+05:30` to work while an offset with seconds is rejected. Test `test_create_contract_accepts_half_hour_offset_and_rejects_offset_with_seconds` (Task 7) pins `utc_offset` 330 for `+05:30` and 422 for `+05:30:30`.
3. **Approve request body variants** — a client sending no body or `{}` should get the default `confirm_overrun: false`, while malformed JSON or a non-boolean `confirm_overrun` should get 422 `INVALID_INPUT`, not 500. Tests in `test_approve_release_request_edge_cases` (Task 9) pin all four.
4. **Whitespace in `X-User`** — a whitespace-only header should mean an unknown actor (NULL), while a real value with surrounding spaces is kept verbatim. Tests `test_changed_by_whitespace_only_is_null_and_nonblank_is_verbatim` (Task 7) pin both.
5. **Enum case and typos** — a client sending `"blanket"` or `"UNKNOWN"` for `type` expects 422 `INVALID_INPUT`, not silent coercion. Test `test_create_contract_rejects_unknown_or_wrong_case_type` (Task 7) pins both.

---

### Task 1: Seven-Scenario Acceptance Feature and Python 3.15.0 Project Foundation

**Files:**
- Create: `tests/integration/features/approve_release.feature`, `.python-version`, `pyproject.toml`, `.gitignore`, `.env.example`, `docker-compose.yml`, `README.md`, `.github/workflows/ci.yml`, `src/app/__init__.py`

**Interfaces:**
- Consumes: nothing.
- Produces: the seven-scenario acceptance feature at `tests/integration/features/approve_release.feature` (the first deliverable, before any code), an installed `app` package on Python 3.15.0, uv lockfile, Postgres Compose service, and configured Ruff, pytest, ty and import-linter.

- [ ] **Step 1: Author the seven-scenario acceptance feature first**

Create `tests/integration/features/approve_release.feature` from the supplied version (2) feature plus the exact-maximum scenario:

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

Verify the file contains exactly seven `Scenario:` lines.

- [ ] **Step 2: Create the pinned project**

Write `.python-version` with exactly `3.15.0`. Write `pyproject.toml` with name `contract-release-service`, version `0.1.0`, `requires-python = ">=3.15.0,<3.16"`, the hatchling build backend with `packages = ["src/app"]`, and empty dependency sections to be filled by uv. Create `src/app/__init__.py`.

Run:

```powershell
uv python pin 3.15.0
uv add fastapi "uvicorn[standard]" "sqlalchemy>=2.0" alembic "psycopg[binary]" pydantic
uv add --dev pytest pytest-bdd "testcontainers[postgres]" httpx ruff ty import-linter
uv sync
```

Expected: `uv.lock` exists, `uv run python --version` prints `Python 3.15.0`, and `src/app` is importable with `uv run python -c "import app"`.

- [ ] **Step 3: Add tool, env and CI configuration**

`pyproject.toml` tool sections: Ruff `line-length = 100`, `target-version = "py315"`, lint rules `E,F,I,UP,B`; pytest `testpaths = ["tests"]`, `bdd_features_base_dir = "tests/integration/features"`; import-linter `root_packages = ["app"]` with two forbidden contracts: `app.features.contracts.contract` must not import `fastapi`, `sqlalchemy`, `pydantic`, `app.database`, and `app.features.contracts` must not import `app.database`.

`.env.example` holds `DATABASE_URL=postgresql+psycopg://app_role:app_password@localhost:5432/contracts` and `MIGRATION_DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/contracts`. `.gitignore` excludes `.env`, `.venv`, `__pycache__/`, `.pytest_cache/`, `.ruff_cache/`, `*.pyc`. `docker-compose.yml` defines one `postgres` service using `postgres:16-alpine` with `POSTGRES_USER=postgres`, `POSTGRES_PASSWORD=postgres`, `POSTGRES_DB=contracts`, port `5432:5432`, and a `pg_isready` healthcheck.

`README.md` lists setup (`uv sync`, `docker compose up -d postgres`, `uv run alembic upgrade head` with `MIGRATION_DATABASE_URL`) and the five quality-gate commands. `.github/workflows/ci.yml` runs on `ubuntu-latest` with `astral-sh/setup-uv` using `python-version-file: .python-version`: `uv sync --frozen`, then the five quality-gate commands.

- [ ] **Step 4: Verify configuration**

Run: `uv sync`, `uv run python --version`, `uv run ruff check .`, `uv run lint-imports`.
Expected: sync succeeds, Python prints `Python 3.15.0`, `ruff check` reports no issues, `lint-imports` finds the contracts valid (no imports yet).

- [ ] **Step 5: Commit**

```powershell
git add tests/integration/features/approve_release.feature .python-version pyproject.toml uv.lock .gitignore .env.example docker-compose.yml README.md .github/workflows/ci.yml src/app/__init__.py
git commit -m "test: author slice 1 acceptance feature and scaffold python 3.15 project"
```

---

### Task 2: Common Result, Error, Clock, Audit, Money, Serialization and Logging

**Files:**
- Create: `src/app/common/__init__.py`, `src/app/common/result.py`, `src/app/common/errors.py`, `src/app/common/clock.py`, `src/app/common/audit.py`, `src/app/common/handlers.py`, `src/app/common/money.py`, `src/app/common/serialization.py`, `src/app/common/logging.py`
- Test: `tests/unit/test_result.py`, `tests/unit/test_money.py`, `tests/unit/test_serialization.py`, `tests/unit/test_logging_decorator.py`

**Interfaces:**
- Consumes: nothing.
- Produces:
  - `Result[T, E]` with `ok(value)`, `err(error)`, `is_ok`, `value`, `error`.
  - `@dataclass(frozen=True, slots=True) Error(code: str, message: str, http_status: int)`.
  - `Clock` Protocol with `now() -> datetime`; `SystemClock.now()` returns timezone-aware UTC.
  - `AuditEvent(entity_type, entity_id, action, old_status, new_status, changed_by, occurred_at, utc_offset)` frozen dataclass. `entity_type` is `"contract"` or `"release"`, `action` is `"CREATE"` or `"STATUS_CHANGE"`.
  - `format_money(amount: Decimal) -> str`, `validate_money(value: Decimal) -> Decimal`, `format_timestamp(dt: datetime) -> str`.
  - `logged(method)` decorator that logs handler rejections with code and status and returns the result unchanged.

- [ ] **Step 1: Write failing unit tests**

`tests/unit/test_result.py`:

```python
def test_ok_result_carries_value_and_no_error() -> None:
    result = Result.ok(7)
    assert result.is_ok and result.value == 7 and result.error is None

def test_err_result_carries_error_and_no_value() -> None:
    error = Error(code="X", message="bad", http_status=422)
    result = Result.err(error)
    assert not result.is_ok and result.value is None and result.error == error
```

`tests/unit/test_money.py`:

```python
@pytest.mark.parametrize(("amount", "expected"), [
    (Decimal("500000"), "500.000,00 ₫"),
    (Decimal("-50"), "-50,00 ₫"),
    (Decimal("0"), "0,00 ₫"),
    (Decimal("1000.5"), "1.000,50 ₫"),
    (Decimal("9999999999.99"), "9.999.999.999,99 ₫"),
])
def test_format_money_vi_vn(amount: Decimal, expected: str) -> None:
    assert format_money(amount) == expected

@pytest.mark.parametrize("bad", [Decimal("-1"), Decimal("100.001"), Decimal("10000000000.00")])
def test_validate_money_rejects_negative_precision_and_overflow(bad: Decimal) -> None:
    with pytest.raises(ValueError):
        validate_money(bad)

def test_validate_money_accepts_zero_and_ceiling() -> None:
    assert validate_money(Decimal("0")) == Decimal("0")
    assert validate_money(Decimal("9999999999.99")) == Decimal("9999999999.99")
```

`tests/unit/test_serialization.py` asserts `format_timestamp(datetime(2026, 12, 30, 17, 0, tzinfo=timezone.utc)) == "2026-12-30T17:00:00Z"` and that a `+07:00` datetime is converted to the same UTC string.

`tests/unit/test_logging_decorator.py` calls a decorated method returning `Result.err(Error("BMXAA3229E", "over", 422))` under `caplog` and asserts the log contains `BMXAA3229E` and `422`.

- [ ] **Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/unit/test_result.py tests/unit/test_money.py tests/unit/test_serialization.py tests/unit/test_logging_decorator.py -v`
Expected: FAIL because `app.common` modules do not exist.

- [ ] **Step 3: Implement the common modules**

`validate_money` rejects values below 0, above `Decimal("9999999999.99")`, or not equal to `value.quantize(Decimal("0.01"))`. `format_money` quantizes to two places, groups the integer part with dots, swaps the decimal point for a comma, prefixes `-` for negatives and appends ` ₫`; it is the only money formatter. `format_timestamp` converts to UTC and emits ISO 8601 ending in `Z`. `logged` uses `functools.wraps` and the module logger.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `uv run pytest tests/unit/test_result.py tests/unit/test_money.py tests/unit/test_serialization.py tests/unit/test_logging_decorator.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```powershell
git add src/app/common tests/unit/test_result.py tests/unit/test_money.py tests/unit/test_serialization.py tests/unit/test_logging_decorator.py
git commit -m "feat: add shared result money serialization and logging primitives"
```

---

### Task 3: FastAPI App Factory, Shared Error Handlers and Architecture Rules

**Files:**
- Create: `src/app/main.py`, `src/app/common/errors.py` handler functions, `tests/unit/test_app_errors.py`
- Modify: `pyproject.toml` import-linter contracts if not already complete

**Interfaces:**
- Consumes: `Error`, `Clock`, `SystemClock` from Task 2.
- Produces:
  - `create_app(*, database_url: str | None = None, clock: Clock | None = None) -> FastAPI` storing `app.state.engine`, `app.state.session_factory` and `app.state.clock`. `database_url` defaults to `os.environ["DATABASE_URL"]`; engine uses `isolation_level="READ COMMITTED"` and `pool_pre_ping=True`.
  - `error_response(error: Error) -> JSONResponse` returning `{"code": error.code, "message": error.message}` with `error.http_status`.
  - `validation_exception_handler(request, exc)` returning 422 `{"code": "INVALID_INPUT", "message": ...}`.
  - `unhandled_exception_handler(request, exc)` returning 500 `{"code": "INTERNAL_ERROR", "message": "Unexpected internal error."}`.

- [ ] **Step 1: Write failing unit tests for the shared envelope**

`tests/unit/test_app_errors.py` asserts `error_response(Error("NOT_FOUND", "missing", 404))` has status 404 and body `{"code": "NOT_FOUND", "message": "missing"}`; a `RequestValidationError` handled through the registered handler returns 422 with `code` `INVALID_INPUT` and a non-empty `message`; an unexpected exception returns 500 with `code` `INTERNAL_ERROR`. Use `create_app(database_url="postgresql+psycopg://unused:unused@127.0.0.1:1/unused")` plus a small test-only route added to the app object.

- [ ] **Step 2: Run to verify it fails**

Run: `uv run pytest tests/unit/test_app_errors.py -v`
Expected: FAIL because `app.main` or the handlers are missing.

- [ ] **Step 3: Implement the app factory and handlers**

Create `create_app` with `FastAPI(title="Contract Release Service")`, register `RequestValidationError` and `Exception` handlers, and attach the engine, `sessionmaker(bind=engine, expire_on_commit=False)` and clock to `app.state`. Do not create a module-level `app`; uvicorn will run `app.main:create_app --factory`. Keep the import-linter forbidden contracts passing.

- [ ] **Step 4: Run tests and architecture check**

Run: `uv run pytest tests/unit/test_app_errors.py -v` and `uv run lint-imports`
Expected: PASS.

- [ ] **Step 5: Commit**

```powershell
git add src/app/main.py src/app/common/errors.py tests/unit/test_app_errors.py pyproject.toml
git commit -m "feat: add fastapi app factory and shared error envelope"
```

---

### Task 4: Contract Aggregate, Release and ContractErrors

**Files:**
- Create: `src/app/features/__init__.py`, `src/app/features/contracts/__init__.py`, `src/app/features/contracts/contract.py`, `src/app/features/contracts/errors.py`
- Test: `tests/unit/test_contract_domain.py`

**Interfaces:**
- Consumes: `Result`, `Error`, `format_money`.
- Produces:
  - `ContractType` (`BLANKET`, `PRICE`, `PURCHASE`), `ContractStatus` (`APPR`), `ReleaseStatus` (`WAPPR`, `APPR`, `CAN`) as `StrEnum`.
  - `Release(contract_id, release_no, pretax_amount, tax, status, created_at, approved_at, id=None)`.
  - `Contract(type, status, create_release, max_amount, max_release_amount, can_exceed, start_at, end_at, utc_offset, id=None, releases=...)`.
  - Properties `committed`, `uncommitted`, `remaining` (`remaining = max_amount - committed`; committed sums pretax of APPR releases, uncommitted sums WAPPR).
  - `Contract.create_release(*, now: datetime, pretax_amount: Decimal, tax: Decimal) -> Result[Release, Error]`.
  - `Contract.approve_release(*, release_id: int, now: datetime, confirm_overrun: bool = False) -> Result[Release, Error]`.
  - `ContractErrors` factories returning `Error`: `contract_not_found`, `release_not_found`, `not_started` 422 `BMXAA0767E`, `expired` 422 `BMXAA0775E`, `release_not_allowed` 422 `RELEASE_NOT_ALLOWED`, `not_waiting` 409 `NOT_WAITING`, `over_release_cap` 422 `BMXAA3231E`, `over_contract_maximum` 422 `BMXAA3229E`, `overrun_warning` 409 `BMXAA0724W`. Money in messages uses `format_money`. `ALREADY_CANCELLED` is reserved for slice 2 and is not added in this plan.

- [ ] **Step 1: Write failing domain unit tests**

`tests/unit/test_contract_domain.py` covers these assertions:

- `test_committed_uncommitted_and_negative_remaining`: releases APPR 500, WAPPR 600 on max 1000 give committed 500, uncommitted 600, remaining 500; an exceedable contract with committed 400 and max 350 gives remaining `-50`.
- `test_create_release_rejects_not_started_expired_and_disabled_in_order`: not started gives `BMXAA0767E`; expired gives `BMXAA0775E`; active but `create_release=False` gives `RELEASE_NOT_ALLOWED`; expired PRICE gives `BMXAA0775E`; `now == start_at` succeeds; `now == end_at` gives `BMXAA0775E`.
- `test_create_release_assigns_next_release_no_and_wappr_fields`: `release_no` 1 then 2, status WAPPR, `approved_at` None, `created_at == now`, `contract_id == contract.id`.
- `test_approve_release_cap_is_hard_and_before_maximum`: 600 against cap 500 gives `BMXAA3231E` and stays WAPPR even when `can_exceed=True`; when both cap and maximum fail the code is `BMXAA3231E`; 500 at cap 500 passes when maximum allows.
- `test_approve_release_hard_maximum_and_exact_boundary`: 100 committed max 150 cap 100 approving 100 gives `BMXAA3229E` and stays WAPPR; 500 committed max 1000 cap 1000 approving 500 gives APPR with remaining 0.
- `test_approve_release_exceedable_warns_then_confirms_and_does_not_bypass_cap`: 200 committed max 350 cap 250 approving 200 gives `BMXAA0724W` with status WAPPR and `approved_at` None; the same with `confirm_overrun=True` gives APPR; with cap 500 and release 600 `confirm_overrun=True` gives `BMXAA3231E`; confirm flag within limits approves.
- `test_approve_release_rejects_non_wappr_and_rechecks_expiry_not_at_all`: APPR gives `NOT_WAITING`; unknown release id gives `NOT_FOUND`; an expired contract's existing WAPPR release still becomes APPR on approval (R9) and sets `approved_at == now`.
- `test_error_messages_use_vi_money`: over-cap message contains `500,00 ₫` and `100,00 ₫`; overrun message contains `350,00 ₫` and `50,00 ₫`.

- [ ] **Step 2: Run to verify failure**

Run: `uv run pytest tests/unit/test_contract_domain.py -v`
Expected: FAIL because `app.features.contracts.contract` does not exist.

- [ ] **Step 3: Implement the aggregate and errors**

Keep `contract.py` free of FastAPI, SQLAlchemy, Pydantic and `app.database`. Implement the rules in the order fixed by the spec and the chart. `create_release` appends the new Release to `self.releases` only on success. `approve_release` mutates status and `approved_at` only after every check passes; error results leave state unchanged.

- [ ] **Step 4: Run domain tests and import rules**

Run: `uv run pytest tests/unit/test_contract_domain.py -v` and `uv run lint-imports`
Expected: PASS; import-linter confirms the aggregate is framework-free.

- [ ] **Step 5: Commit**

```powershell
git add src/app/features tests/unit/test_contract_domain.py
git commit -m "feat: add contract aggregate and contract errors"
```

---

### Task 5: Postgres Tables, Imperative Mapping, Migration and Testcontainers Fixture

**Files:**
- Create: `src/app/database/__init__.py`, `src/app/database/tables.py`, `alembic.ini`, `migrations/env.py`, `migrations/script.py.mako`, `migrations/versions/0001_slice1_schema.py`
- Test: `tests/integration/__init__.py`, `tests/integration/conftest.py`, `tests/integration/test_schema.py`

**Interfaces:**
- Consumes: `Contract`, `Release` dataclasses and enums from Task 4.
- Produces:
  - `metadata = MetaData()`; tables `contracts`, `releases`, `audit_event`; `mapper_registry` mapping `Contract` and `Release` imperatively with `Contract.releases` relationship ordered by `release_no`.
  - `tests/integration/conftest.py` session fixtures `postgres_container`, `owner_url`, `app_url`, `owner_engine`, plus autouse `clean_database` that truncates `audit_event, releases, contracts RESTART IDENTITY CASCADE` through the owner engine.
  - Alembic revision `0001_slice1_schema` that creates the schema, the `app_role` LOGIN role with password `app_password`, and grants.

- [ ] **Step 1: Write the failing schema integration test and fixtures**

`tests/integration/conftest.py` starts one `PostgresContainer("postgres:16-alpine", driver="psycopg")` per session, yields, and stops it. `owner_url` comes from `get_connection_url()`. `app_url` is `make_url(owner_url).set(username="app_role", password="app_password")`. The session fixture runs `alembic.command.upgrade(alembic_config("alembic.ini"), "head")` with `MIGRATION_DATABASE_URL=owner_url`.

`tests/integration/test_schema.py`:

```python
def test_schema_tables_columns_and_indexes(owner_engine) -> None:
    insp = inspect(owner_engine)
    assert {"contracts", "releases", "audit_event"} <= set(insp.get_table_names())
    audit_columns = {c["name"] for c in insp.get_columns("audit_event")}
    assert audit_columns == {"id", "entity_type", "entity_id", "action", "old_status",
                             "new_status", "changed_by", "occurred_at", "utc_offset"}
    assert "details" not in audit_columns
    unique_release_indexes = [i for i in insp.get_indexes("releases")
                              if i["unique"] and i["column_names"] == ["contract_id", "release_no"]]
    assert len(unique_release_indexes) == 1
    assert insp.get_pk_constraint("contracts")["constrained_columns"] == ["id"]
    assert insp.get_pk_constraint("releases")["constrained_columns"] == ["id"]
```

- [ ] **Step 2: Run to verify failure**

Run: `uv run pytest tests/integration/test_schema.py -v`
Expected: FAIL because the tables, migration and fixtures do not exist (or Docker is unavailable and the failure names that prerequisite).

- [ ] **Step 3: Implement tables, mapping, Alembic and grants**

Table definitions:

- `contracts`: `id BigInteger Identity() primary key`; `type String(16) not null`; `status String(16) not null`; `create_release Boolean not null`; `max_amount Numeric(12,2) not null`; `max_release_amount Numeric(12,2) not null`; `can_exceed Boolean not null`; `start_at DateTime(timezone=True) not null`; `end_at DateTime(timezone=True) not null`; `utc_offset SmallInteger not null`. Checks: non-negative amounts, `end_at > start_at`, type/create_release lock (`BLANKET` true, `PRICE` false, `PURCHASE` either), status `APPR`. Map type via `Enum(ContractType, native_enum=False, length=16)` so loaded values are enums.
- `releases`: `id BigInteger Identity() primary key`; `contract_id BigInteger ForeignKey("contracts.id") not null`; `release_no Integer not null`; `pretax_amount Numeric(12,2) not null`; `tax Numeric(12,2) not null`; `status String(16) not null`; `created_at DateTime(timezone=True) not null`; `approved_at DateTime(timezone=True) null`. Check status in `WAPPR, APPR, CAN`, non-negative amounts, and create `Index("ux_releases_contract_id_release_no", "contract_id", "release_no", unique=True)`.
- `audit_event`: exactly the nine columns in Global Constraints (`id` Identity primary key, `changed_by` nullable `Text`, `occurred_at` timestamptz, `utc_offset` SmallInteger, the rest not null), checks entity_type and action values, index on `(entity_type, entity_id)`. No `details`.

The Alembic revision mirrors these with `op.create_table`/`op.create_index` and then executes raw SQL:

```sql
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'app_role') THEN
    CREATE ROLE app_role LOGIN PASSWORD 'app_password';
  END IF;
END $$;
GRANT USAGE ON SCHEMA public TO app_role;
GRANT SELECT, INSERT ON contracts TO app_role;
GRANT SELECT, INSERT, UPDATE ON releases TO app_role;
GRANT SELECT, INSERT ON audit_event TO app_role;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO app_role;
```

Downgrade drops the three tables and drops `app_role` if it exists. `migrations/env.py` uses `MIGRATION_DATABASE_URL`, `target_metadata = metadata`, and imports `app.database.tables` so mappings load.

- [ ] **Step 4: Run the schema test**

Run: `uv run pytest tests/integration/test_schema.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```powershell
git add src/app/database alembic.ini migrations tests/integration/__init__.py tests/integration/conftest.py tests/integration/test_schema.py
git commit -m "feat: add slice 1 schema migration and testcontainers fixture"
```

---

### Task 6: SqlContractRepository

**Files:**
- Create: `src/app/features/contracts/repository.py`, `src/app/database/repository.py`
- Test: `tests/integration/test_repository.py`

**Interfaces:**
- Consumes: `Contract`, `Release`, `AuditEvent`, tables and mapping.
- Produces:
  - `ContractRepository` Protocol in `features/contracts/repository.py`: `add_contract(contract) -> Contract`, `get_for_update(contract_id: int) -> Contract | None`, `get_release_contract_id(release_id: int) -> int | None`, `add_release(release: Release) -> Release`, `update_release(release: Release) -> None`, `add_audit_event(event: AuditEvent) -> None`, `commit() -> None`.
  - `SqlContractRepository(session: Session)` implementing the Protocol.

- [ ] **Step 1: Write failing repository integration tests**

`tests/integration/test_repository.py`:

- `test_add_contract_assigns_id_and_round_trips`: add contract, commit; a new session `get_for_update(id)` returns equal fields and `releases == []`.
- `test_get_release_contract_id_returns_id_or_none`: after adding a release, returns its contract id; unknown id returns None.
- `test_add_release_and_update_release_round_trip`: add release WAPPR; domain approve; `update_release`, commit; reload shows APPR and `approved_at`.
- `test_get_for_update_locks_contract_row`: session A calls `get_for_update` without commit; session B in a thread calls `get_for_update` and must still be waiting after a short event wait; after A commits, B returns the contract.
- `test_add_audit_event_inserts_exact_columns`: inserts an `AuditEvent` and a `SELECT` returns the nine expected values.

- [ ] **Step 2: Run to verify failure**

Run: `uv run pytest tests/integration/test_repository.py -v`
Expected: FAIL because `SqlContractRepository` and the Protocol do not exist.

- [ ] **Step 3: Implement the Protocol and SQL repository**

`get_for_update` uses `select(Contract).options(selectinload(Contract.releases)).where(Contract.id == contract_id).with_for_update().execution_options(populate_existing=True)` and returns `scalars(stmt).one_or_none()`. `get_release_contract_id` selects `Release.contract_id` where `Release.id == release_id`. `add_contract`/`add_release` add and flush, returning the object with generated id. `update_release` flushes the dirty session state. `add_audit_event` executes a Core `insert(audit_event).values(...)`. `commit` commits the session. Use only SQLAlchemy here.

- [ ] **Step 4: Run repository tests**

Run: `uv run pytest tests/integration/test_repository.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```powershell
git add src/app/features/contracts/repository.py src/app/database/repository.py tests/integration/test_repository.py
git commit -m "feat: add SQL contract repository with row locking"
```

---

### Task 7: Create Contract Use Case

**Files:**
- Create: `src/app/features/contracts/schemas.py`, `src/app/features/contracts/create_contract.py`, `src/app/dependencies.py`, `tests/unit/fakes.py`, `tests/integration/helpers.py`
- Modify: `src/app/main.py` to include the create-contract router, `tests/integration/conftest.py` to add the app fixtures
- Test: `tests/unit/test_create_contract_handler.py`, `tests/integration/test_create_contract.py`

**Interfaces:**
- Consumes: `Contract`, `ContractErrors`, `ContractRepository`, `Clock`, `format_money`, `format_timestamp`, `Error`, `Result`, `AuditEvent`, `error_response`, `logged`.
- Produces:
  - `CreateContractCommand` Pydantic model with fields `type`, `create_release`, `max_amount`, `max_release_amount`, `can_exceed`, `start_at`, `end_at`; property `utc_offset_minutes`.
  - `ContractResponse` with fields `id`, `type`, `status`, `create_release`, `max_amount`, `max_release_amount`, `can_exceed`, `start_at`, `end_at`, `utc_offset`, and `from_domain(contract)`.
  - `ReleaseResponse` with `id`, `contract_id`, `release_no`, `pretax_amount`, `tax`, `status`, `created_at`, `approved_at`, and `from_domain(release)`.
  - `CreateContractHandler(repository, clock)` with `handle(command, *, changed_by: str | None = None) -> Result[Contract, Error]`.
  - `POST /contracts` returning 201 `ContractResponse` or an error `JSONResponse`; `X-User` optional header.
  - dependencies `get_session`, `get_contract_repository`, `get_clock`, `get_create_contract_handler`.
  - `tests/unit/fakes.py`: `FixedClock` (mutable `now()` value, defaults to a UTC aware datetime) and `FakeContractRepository` implementing `ContractRepository` with in-memory `contracts`, `audit_events`, `committed` flag, id counters, and the same method names as the Protocol.
  - `tests/integration/conftest.py` additional fixtures: `clock` (a `FixedClock`), `app` (`create_app(database_url=app_url, clock=clock)`) and `client` (`TestClient(app)`).
  - test helpers `create_contract(client, **overrides)` and `create_release(client, contract_id, pretax, tax=0)` using valid defaults.

- [ ] **Step 1: Write failing handler and integration tests**

`tests/unit/test_create_contract_handler.py` asserts the handler creates a contract with status APPR, calls `add_contract`, writes one contract CREATE audit event with new status APPR and NULL old status, sets `changed_by` from the argument, and calls `commit`. A handler with a failing audit insert does not commit and propagates the error.

`tests/integration/test_create_contract.py` covers:

- `test_create_contract_returns_201_object_with_vi_money_and_utc_timestamps`: BLANKET, true, 1000.00, 500.00, false, `2026-12-31T00:00:00+07:00` to `2027-01-01T00:00:00+07:00` -> 201; `max_amount` `"1.000,00 ₫"`, `max_release_amount` `"500,00 ₫"`, `start_at` `"2026-12-30T17:00:00Z"`, `end_at` `"2026-12-31T17:00:00Z"`, `utc_offset` 420; second contract gets a different `id`.
- `test_create_contract_rejects_type_flag_mismatch`: BLANKET with false and PRICE with true -> 422 `INVALID_INPUT`; PURCHASE with true and with false -> 201.
- `test_create_contract_rejects_bad_limits_and_missing_limits`: missing `max_release_amount`, `-1`, `"100.001"`, `"1.000,00 ₫"`, `10000000000.00` -> 422 `INVALID_INPUT`.
- `test_create_contract_accepts_contract_money_ceiling_and_zero`: `9,999,999,999.99` and `0` accepted; response money formatted.
- `test_create_contract_rejects_bad_window`: naive start_at, +07:00 vs +00:00 mismatch, end equal to start, end before start -> 422 `INVALID_INPUT`.
- `test_create_contract_accepts_half_hour_offset_and_rejects_offset_with_seconds`: `+05:30` accepted with `utc_offset` 330; `+05:30:30` -> 422 `INVALID_INPUT`.
- `test_create_contract_rejects_unknown_or_wrong_case_type`: `"blanket"` and `"UNKNOWN"` -> 422 `INVALID_INPUT`.
- `test_create_contract_writes_audit_event`: row entity_type `contract`, entity_id id, action `CREATE`, old_status NULL, new_status `APPR`, occurred_at clock UTC, utc_offset 420, changed_by from `X-User`.
- `test_changed_by_whitespace_only_is_null_and_nonblank_is_verbatim`: absent, `""`, `"   "` -> NULL `changed_by`; `" alice "` -> `" alice "`. All requests succeed 201.
- `test_create_contract_audit_list_has_no_details_column`: schema query already covered in Task 5; here read an event row and assert columns are the nine.

- [ ] **Step 2: Run to verify failure**

Run: `uv run pytest tests/unit/test_create_contract_handler.py tests/integration/test_create_contract.py -v`
Expected: FAIL because the command, handler, endpoint, schemas and dependencies do not exist.

- [ ] **Step 3: Implement command validation, handler, endpoint and wiring**

Validation in `CreateContractCommand`: money fields call `validate_money`; `model_validator` enforces `create_release` lock (`BLANKET` true, `PRICE` false, `PURCHASE` either), explicit equal offsets in whole minutes, and `end_at > start_at`. `utc_offset_minutes` is `int(start_at.utcoffset().total_seconds() // 60)`.

Handler stores `start_at`/`end_at` converted to UTC, status `APPR`, calls `add_contract`, writes `AuditEvent(entity_type="contract", entity_id=contract.id, action="CREATE", old_status=None, new_status="APPR", changed_by=changed_by, occurred_at=now, utc_offset=contract.utc_offset)`, then `commit()` and returns `Result.ok(contract)`. Never commit on error. `@logged` wraps `handle`.

Endpoint reads `Header(default=None, alias="X-User")`, maps `None`, `""` and whitespace-only to None while keeping non-blank values verbatim, calls the handler and returns `error_response(result.error)` or `ContractResponse.from_domain(result.value)`. `dependencies.py` yields a `Session` from `request.app.state.session_factory` (rollback on exception), builds `SqlContractRepository` and `SystemClock`/app clock. Register `create_contract.router` in `create_app`.

- [ ] **Step 4: Run the tests**

Run: `uv run pytest tests/unit/test_create_contract_handler.py tests/integration/test_create_contract.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```powershell
git add src/app/features/contracts/schemas.py src/app/features/contracts/create_contract.py src/app/dependencies.py src/app/main.py tests/unit/test_create_contract_handler.py tests/integration/helpers.py tests/integration/test_create_contract.py
git commit -m "feat: add create contract endpoint and audit"
```

---

### Task 8: Create Release Use Case

**Files:**
- Create: `src/app/features/contracts/create_release.py`, `tests/unit/test_create_release_handler.py`, `tests/integration/test_create_release.py`
- Modify: `src/app/dependencies.py`, `src/app/main.py`

**Interfaces:**
- Consumes: `ContractRepository`, `Clock`, `ContractErrors`, `ReleaseResponse`, `AuditEvent`, `error_response`, `logged`, helpers from Task 7.
- Produces:
  - `CreateReleaseCommand` with required `pretax_amount`, `tax` validated by `validate_money`.
  - `CreateReleaseHandler(repository, clock)` with `handle(contract_id: int, command: CreateReleaseCommand, *, changed_by: str | None = None) -> Result[Release, Error]`.
  - `POST /contracts/{contract_id}/releases` returning 201 `ReleaseResponse` or error `JSONResponse`.
  - dependency `get_create_release_handler`.

- [ ] **Step 1: Write failing handler and integration tests**

`tests/unit/test_create_release_handler.py`: unknown contract -> `NOT_FOUND` 404, no audit, no commit; not started/expired/disabled -> domain errors, no add, no audit, no commit; active success -> `add_release`, one release CREATE audit event (old NULL, new WAPPR, entity release, changed_by), `commit`; release_no/status from domain.

`tests/integration/test_create_release.py` covers:

- `test_first_second_and_other_contract_release_numbers`: contract A releases 1 then 2; contract B release 1; response `status` WAPPR, `approved_at` null, generated `id`, `contract_id`, money strings, UTC `created_at`.
- `test_create_release_rejects_missing_or_bad_money`: missing tax, negative, `"100.001"`, locale-formatted `"500.000,00 ₫"`, `10000000000.00` -> 422 `INVALID_INPUT`; `0` and `9,999,999,999.99` accepted.
- `test_create_release_accepts_contract_money_ceiling_and_rejects_above`: as Review Focus.
- `test_create_release_check_order`: unknown contract 404 `NOT_FOUND`; future start 422 `BMXAA0767E`; expired 422 `BMXAA0775E`; active PRICE (create_release false) 422 `RELEASE_NOT_ALLOWED`; expired PRICE 422 `BMXAA0775E`.
- `test_create_release_active_window_boundaries`: clock at `start_at` allowed; clock at `end_at` rejected `BMXAA0775E`.
- `test_create_release_writes_audit_event`: row entity release, CREATE, NULL to WAPPR, changed_by from `X-User`, occurred_at clock, utc_offset contract offset.

- [ ] **Step 2: Run to verify failure**

Run: `uv run pytest tests/unit/test_create_release_handler.py tests/integration/test_create_release.py -v`
Expected: FAIL because the module, handler and route do not exist.

- [ ] **Step 3: Implement the use case and wire it**

Handler: `now = clock.now().astimezone(UTC)`; `contract = repository.get_for_update(contract_id)`; if None return `contract_not_found`; `result = contract.create_release(now=now, pretax_amount=command.pretax_amount, tax=command.tax)`; if error return it; `release = repository.add_release(result.value)`; add `AuditEvent(entity_type="release", entity_id=release.id, action="CREATE", old_status=None, new_status="WAPPR", changed_by=changed_by, occurred_at=now, utc_offset=contract.utc_offset)`; `commit()`; return ok(release). Wrap `handle` in `@logged`. Endpoint returns 201 `ReleaseResponse.from_domain`. Register router.

- [ ] **Step 4: Run the tests**

Run: `uv run pytest tests/unit/test_create_release_handler.py tests/integration/test_create_release.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```powershell
git add src/app/features/contracts/create_release.py src/app/dependencies.py src/app/main.py tests/unit/test_create_release_handler.py tests/integration/test_create_release.py
git commit -m "feat: add create release endpoint and audit"
```

---

### Task 9: Approve Release Use Case and the Seven BDD Scenarios

**Files:**
- Create: `src/app/features/contracts/approve_release.py`, `tests/integration/features/test_approve_release.py`, `tests/integration/features/steps/__init__.py`, `tests/integration/features/steps/approve_release_steps.py`, `tests/integration/features/conftest.py`, `tests/unit/test_approve_release_handler.py`, `tests/integration/test_approve_release_api.py`
- Modify: `src/app/dependencies.py`, `src/app/main.py`

**Interfaces:**
- Consumes: `ContractRepository`, `Clock`, `ContractErrors`, `ReleaseResponse`, `AuditEvent`, `error_response`, `logged`, helpers.
- Produces:
  - `ApproveReleaseCommand` with `confirm_overrun: bool = False`.
  - `ApproveReleaseHandler(repository, clock)` with `handle(release_id: int, command: ApproveReleaseCommand, *, changed_by: str | None = None) -> Result[Release, Error]`.
  - `POST /releases/{release_id}/approve` accepting a JSON body optionally; missing body or `{}` means `confirm_overrun: false`; returns 200 `ReleaseResponse` or error `JSONResponse`.
  - dependency `get_approve_release_handler`.

- [ ] **Step 1: Write the failing BDD steps and runner against the Task 1 feature**

`tests/integration/features/test_approve_release.py` calls `scenarios("approve_release.feature")` and loads the steps module through `pytest_plugins = ["tests.integration.features.steps.approve_release_steps"]` in `tests/integration/features/conftest.py`. The steps use the FastAPI `TestClient` fixture with a mutable `FixedClock`; the default contract window is `2026-12-01T00:00:00+07:00` to `2027-01-31T00:00:00+07:00` at now `2026-12-31T09:00:00+07:00`, unless the scenario states dates. For the expiry scenario: contract start `2026-12-28T00:00:00+07:00`, end `2026-12-29T00:00:00+07:00` (end date 28 December inclusive), release created at `2026-12-28T10:00:00+07:00`, approval at `2026-12-29T09:17:29+07:00`.

Context holds `contract_id`, `release_id`, `release_ids_by_amount`, `response` and clock. Steps map phrases to API calls: `Given an approved ... contract with maximum X and release cap Y` creates the contract via `POST /contracts` with the type, limits, `create_release` true for BLANKET/PURCHASE, and the default window; `And the contract cannot/can exceed its maximum` sets `can_exceed`; `And a release of N is approved` creates then approves a release; `And a release of N is waiting approval` creates it; `When I approve a release of N with tax T` creates the release and calls `POST /releases/{id}/approve`; `Then the approval is rejected with "CODE"` asserts 422 and body code; `Then I am warned with "CODE"` asserts 409 and body code; `When I confirm the warning` repeats the same release approval with `{"confirm_overrun": true}`; `Then the release is "STATUS"` asserts 200 and body status; `And the release is still "STATUS"` checks the last release row in the DB; `And the contract has committed cost N` sums APPR pretax in `releases` for the contract via the owner connection; `And the contract has amount remaining N` is `contracts.max_amount - committed`; `And the N release is still "WAPPR"` checks the release created for that amount via the DB.

Run: `uv run pytest tests/integration/features/test_approve_release.py -v`
Expected: FAIL because the approve route does not exist.

- [ ] **Step 2: Write failing handler and API edge tests**

`tests/unit/test_approve_release_handler.py` asserts: unknown release -> `NOT_FOUND` 404, no commit; domain rejection/warning returns the error and calls no `update_release`, no `add_audit_event`, no `commit`; success calls `update_release`, writes one release `STATUS_CHANGE` audit row (`old_status="WAPPR"`, `new_status="APPR"`, entity release, occurred_at clock, utc_offset contract offset, changed_by), commits, returns APPR with `approved_at == now`; `@logged` logs rejections.

`tests/integration/test_approve_release_api.py` covers:

- `test_approve_release_request_edge_cases`: approving a hard-limit failure with no body and with `{}` both returns the same 422 `BMXAA3229E` (default `confirm_overrun` false); malformed JSON and `{"confirm_overrun": "yes"}` return 422 `INVALID_INPUT`; an overrun with `{}` returns 409 `BMXAA0724W`.
- `test_approving_twice_returns_not_waiting`: first approval 200 APPR, second 409 `NOT_WAITING`; approved_at unchanged.
- `test_unknown_release_approval_returns_not_found`: 404 `NOT_FOUND`.
- `test_approval_writes_status_change_audit_and_warning_writes_none`: success adds one STATUS_CHANGE row; a `BMXAA0724W` warning adds none; another rejected approval adds none.
- `test_approve_message_uses_vi_money_and_changed_by`: `X-User` stored verbatim; over-cap message names vi-VN amounts.

Run: `uv run pytest tests/unit/test_approve_release_handler.py tests/integration/test_approve_release_api.py -v`
Expected: FAIL.

- [ ] **Step 3: Implement the handler, endpoint and wiring**

Handler:

```python
now = clock.now().astimezone(UTC)
contract_id = repository.get_release_contract_id(release_id)
if contract_id is None:
    return Result.err(ContractErrors.release_not_found(release_id))
contract = repository.get_for_update(contract_id)
if contract is None:
    return Result.err(ContractErrors.release_not_found(release_id))
result = contract.approve_release(release_id=release_id, now=now, confirm_overrun=command.confirm_overrun)
if result.error is not None:
    return result
release = result.value
repository.update_release(release)
repository.add_audit_event(AuditEvent(entity_type="release", entity_id=release.id, action="STATUS_CHANGE", old_status="WAPPR", new_status="APPR", changed_by=changed_by, occurred_at=now, utc_offset=contract.utc_offset))
repository.commit()
return Result.ok(release)
```

Wrap `handle` in `@logged`. Endpoint declares an optional body defaulting to `ApproveReleaseCommand()` so a missing body or `{}` gives `confirm_overrun=False`; FastAPI's validation produces 422 `INVALID_INPUT` for wrong types. Register the router and add `get_approve_release_handler` in `dependencies.py`.

- [ ] **Step 4: Run the unit, API and BDD tests**

Run: `uv run pytest tests/unit/test_approve_release_handler.py tests/integration/test_approve_release_api.py tests/integration/features/test_approve_release.py -v`
Expected: PASS, including all seven scenarios and the `@maximo_gap` scenario.

- [ ] **Step 5: Commit**

```powershell
git add src/app/features/contracts/approve_release.py src/app/dependencies.py src/app/main.py tests/unit/test_approve_release_handler.py tests/integration/test_approve_release_api.py tests/integration/features
git commit -m "feat: add release approval endpoint with seven bdd scenarios"
```

---

### Task 10: Audit Failure Rollback Integration Tests

**Files:**
- Test: `tests/integration/test_audit_failure.py`
- Modify: the handler/session dependency only if the tests expose a rollback defect

**Interfaces:**
- Consumes: the app factory, the session dependency and the real Postgres fixture.
- Produces: proof that a failed audit insert rolls back the contract and release changes.

- [ ] **Step 1: Write the failing-then-passing integration tests**

Using the owner engine, create a PL/pgSQL trigger function that raises `EXCEPTION 'audit unavailable'` and attach it as `BEFORE INSERT ON audit_event`. With `TestClient(app, raise_server_exceptions=False)`:

- `test_create_contract_rolls_back_when_audit_insert_fails`: POST a valid contract returns 500 with body `{"code": "INTERNAL_ERROR", ...}` and `SELECT count(*) FROM contracts` is 0.
- `test_approve_release_rolls_back_when_audit_insert_fails`: first create contract and release with the trigger absent, install the trigger, POST approve returns 500 `INTERNAL_ERROR`; the release row is still WAPPR with `approved_at` NULL and the audit row count is unchanged.

Drop the trigger and function after each test in a fixture finalizer.

- [ ] **Step 2: Run the tests**

Run: `uv run pytest tests/integration/test_audit_failure.py -v`
Expected: PASS. If rows remain after the failed request, fix the session dependency to roll back on exceptions and ensure `commit()` is called only after `add_audit_event` succeeds; rerun until PASS.

- [ ] **Step 3: Commit**

```powershell
git add tests/integration/test_audit_failure.py src/app/dependencies.py src/app/features/contracts/create_contract.py src/app/features/contracts/create_release.py src/app/features/contracts/approve_release.py
git commit -m "test: prove audit failure rolls back changes"
```

---

### Task 11: Concurrency Integration Tests

**Files:**
- Test: `tests/integration/test_concurrency.py`
- Modify: the repository, aggregate or handlers only if the tests expose a locking defect

**Interfaces:**
- Consumes: `app.state.session_factory`, `ApproveReleaseHandler`, `CreateReleaseHandler`, `SqlContractRepository`, `FixedClock`, and API helpers for seeding contracts and releases.
- Produces: threaded real-Postgres tests proving serialization per contract.

- [ ] **Step 1: Write the concurrency tests**

Use `threading.Barrier(2)` and `ThreadPoolExecutor(max_workers=2)`. Each thread opens its own session with `with app.state.session_factory() as session:` and constructs `ApproveReleaseHandler(SqlContractRepository(session), clock)` or `CreateReleaseHandler(...)`. Each worker waits on the barrier immediately before `.handle(...)`.

- `test_two_concurrent_approvals_cannot_both_breach_hard_maximum`: seed a contract maximum 1000, cap 600, `can_exceed=False` and two WAPPR releases of 600. Run both approvals concurrently. Assert exactly one result is ok with APPR and the other is an error with code `BMXAA3229E` and `http_status == 422`; assert the DB has exactly one APPR release.
- `test_two_concurrent_approvals_of_same_release`: seed one WAPPR release of 100 within limits. Run both approvals of that release id. Assert exactly one ok APPR and one error `NOT_WAITING` 409.
- `test_concurrent_release_creations_get_distinct_numbers`: seed an active contract with `create_release=True`. Run two `CreateReleaseHandler.handle(contract_id, CreateReleaseCommand(pretax_amount=Decimal("100"), tax=Decimal("0")))` calls concurrently. Assert both succeed and the returned `release_no` set is `{1, 2}`.

- [ ] **Step 2: Run to verify and fix if needed**

Run: `uv run pytest tests/integration/test_concurrency.py -v`
Expected: PASS. If both approvals pass or both releases get the same number, verify `get_for_update` uses `with_for_update()` and `populate_existing=True`, create release uses `get_for_update`, and the engine isolation is READ COMMITTED; fix and rerun.

- [ ] **Step 3: Commit**

```powershell
git add tests/integration/test_concurrency.py src/app/database/repository.py src/app/features/contracts/contract.py src/app/features/contracts/create_release.py src/app/features/contracts/approve_release.py
git commit -m "test: verify contract row lock under concurrent requests"
```

---

### Task 12: Application Database Role Integration Tests

**Files:**
- Test: `tests/integration/test_audit_role.py`
- Modify: `migrations/versions/0001_slice1_schema.py` only if grants are missing

**Interfaces:**
- Consumes: `app_url`, `owner_engine`, `clean_database`.
- Produces: proof that `app_role` is append-only on `audit_event` and cannot delete contracts or releases.

- [ ] **Step 1: Write the role tests**

Create an engine from `app_url` and use `sqlalchemy.text`:

- `test_app_role_cannot_update_or_delete_audit_event`: insert one audit row via owner connection or API; with the app-role engine, `UPDATE audit_event SET changed_by='x'` and `DELETE FROM audit_event` each raise `ProgrammingError` matching `permission denied`; the row remains.
- `test_app_role_can_insert_and_select_audit_event`: with the app-role engine, `INSERT INTO audit_event (entity_type, entity_id, action, old_status, new_status, changed_by, occurred_at, utc_offset) VALUES ('contract', 1, 'CREATE', NULL, 'APPR', NULL, now(), 420)` succeeds and a matching `SELECT` returns it.
- `test_app_role_cannot_delete_contracts_or_releases`: run `DELETE FROM contracts` and `DELETE FROM releases` as app role; both raise `ProgrammingError` matching `permission denied`.

Run: `uv run pytest tests/integration/test_audit_role.py -v`
Expected: PASS.

- [ ] **Step 2: Fix grants if needed and rerun**

If any privilege test fails, reconcile the migration grants with Global Constraints and rerun until PASS.

- [ ] **Step 3: Commit**

```powershell
git add tests/integration/test_audit_role.py migrations/versions/0001_slice1_schema.py
git commit -m "test: verify application role audit privileges"
```

---

### Task 13: Code-Derived Flowchart and Evidence Report Comparison

**Files:**
- Create: `docs/verification/slice-1-flowchart-comparison.md`
- Read: implemented `contract.py`, handlers, `database/repository.py`, `dependencies.py`, migration, and `C:\Users\KHOI-NGUYEN\Documents\MaximoContractsLab\EVIDENCE_REPORT.md` §13

**Interfaces:**
- Consumes: the implemented slice 1 code and report flowcharts F01–F22.
- Produces: a merge-gate verification document; no product behaviour changes.

- [ ] **Step 1: Produce the code-derived flowchart**

Read the implementation files. In the document, draw a Mermaid `flowchart TD` of the code as written for all three endpoints, showing every decision and side effect: request validation, `create_release` checks in order, approval lock and release re-read, WAPPR check, cap check, maximum check, `can_exceed`, `confirm_overrun`, status write, audit insert and commit, plus the error codes at each branch. Write it from the code, not from the spec or the report.

- [ ] **Step 2: Compare against all 22 report flowcharts**

Add a table with one row for each F01–F22. Columns: Report flowchart, What the report shows, Code-derived service behaviour, Status (`Match`, `Deliberate difference`, or `Not applicable`), Evidence (test name or code path). Slice 1 scope expects F02, F04, F10 (approval half), F11 and F12 to be analysed; record deliberate differences such as D1 cap-before-maximum, D2 cap on exceedable contracts, D5 `RELEASE_NOT_ALLOWED`, our `409 NOT_WAITING` state conflict and the max/overrun API two-step. Mark the other flowcharts not applicable with a one-line reason. Do not claim a match without checking the report section and the code.

- [ ] **Step 3: Verify completeness**

Run a quick check that all IDs `F01` through `F22` appear exactly once in the comparison table and that the Mermaid diagram names all three slice 1 routes. Expected: 22 rows and no missing ID.

- [ ] **Step 4: Commit**

```powershell
git add docs/verification/slice-1-flowchart-comparison.md
git commit -m "docs: add code-derived flowchart comparison before merge"
```

---

### Task 14: Final Quality Gate

**Files:**
- No new files; fix any failures in the owning files and commit them.

**Interfaces:**
- Consumes: all prior tasks.
- Produces: observed passing checks for merge readiness.

- [ ] **Step 1: Run the full gate**

Run in order (Docker required):

```powershell
uv sync --frozen
uv run ruff check .
uv run ruff format --check .
uv run ty check
uv run lint-imports
uv run pytest
openspec validate contract-release-service --strict
```

Expected: every command exits 0; pytest runs the unit, architecture/import, BDD seven-scenario, audit, role and concurrency tests against real Postgres; OpenSpec change is valid.

- [ ] **Step 2: Commit any fixes and confirm clean state**

If any fix was needed, commit it with a message naming the failing check. Run `git status --short`; expected clean tracked state after commits.

- [ ] **Step 3: Report merge readiness**

Report the commands run with observed results and link the code-derived flowchart comparison. Do not mark the change complete or archive it until the user approves the completed slice and the report comparison is reviewed.
