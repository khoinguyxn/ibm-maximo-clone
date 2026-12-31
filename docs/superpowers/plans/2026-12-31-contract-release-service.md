# Contract Release Service Slice 1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use subagent-driven-development or executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the API-only slice 1 contract release service: create an approved contract, create waiting releases, approve releases under the release cap and contract maximum with overrun confirmation, and write append-only audit events against Postgres.

**Architecture:** Python 3.15.0 FastAPI app organised as vertical slices around a pure `Contract` aggregate. Synchronous SQLAlchemy 2.x sessions with psycopg 3 sit behind a `ContractRepository` Protocol; one transaction per handler takes the contract row lock for release creation and approval. Money is `Decimal` stored as `numeric(12,2)` and serialized in vi-VN locale format; `audit_event` is inserted in the same transaction.

**Tech Stack:** Python 3.15.0 (pinned), uv, FastAPI, Pydantic 2, SQLAlchemy 2.x (sync), psycopg 3, Alembic, Postgres 19, pytest, pytest-bdd, Testcontainers, httpx, Ruff, ty, import-linter.

**Spec:** `docs/specs/contract-release-service/Contract release service spec.md` is canonical. Supporting OpenSpec artifacts: `openspec/changes/contract-release-service/` (`proposal.md`, `design.md`, `specs/api-conventions/spec.md`, `specs/contracts/spec.md`, `specs/release-approval/spec.md`, `specs/audit-trail/spec.md`, `tasks.md`).

## Global Constraints

- Python is pinned to **3.15.0** in `.python-version`; `pyproject.toml` declares `requires-python = ">=3.15.0,<3.16"`; `uv.lock` is committed.
- Slice 1 only: `POST /contracts`, `POST /contracts/{id}/releases`, `POST /releases/{id}/approve`, plus their audit events. No UI, dashboard, cancel, costs, idempotency keys, authentication, expiry recheck at approval, history view, audit details table, revisions, receipts, invoices, PRs or Maximo REST behaviour.
- API only. All POST endpoints are open; slice 1 has no authentication and reads no user header. Requests carry no actor.
- Money is `Decimal` in đồng units, never float, zero or more, at most two decimal places, maximum `9,999,999,999.99`. Request money is a JSON number or plain decimal string such as `500.00`. Response and message money uses vi-VN format: dot thousands, comma decimals, two digits, space plus `₫`, leading minus for negatives (`500000.00` -> `"500.000,00 ₫"`, `-50` -> `"-50,00 ₫"`, `0` -> `"0,00 ₫"`).
- `start_at` and `end_at` are ISO 8601 date-times with explicit equal offsets in whole minutes; the shared offset becomes `utc_offset`; both are stored in UTC; `end_at > start_at`; `end_at` is exclusive; active means `start_at <= now < end_at`. Response timestamps are UTC ISO 8601 ending in `Z`.
- Contract status is `APPR` only in slice 1. Release statuses are `WAPPR`, `APPR`, `CAN`. `contracts.id` is the only contract key and public contract reference. Unique indexes: primary keys on `contracts.id` and `releases.id`, plus unique `(contract_id, release_no)`. `release_no` starts at 1 per contract and is assigned under the contract row lock.
- Approval order after locking: release still `WAPPR` (`409 NOT_WAITING`) -> `pretax_amount <= max_release_amount` (`422 BMXAA3231E`) -> `committed + pretax_amount <= max_amount` (pass) -> if over: `can_exceed` false gives `422 BMXAA3229E`, true and not confirmed gives `409 BMXAA0724W`, confirmed proceeds -> set `APPR` and `approved_at`. Check the release cap before the contract maximum (D1) and keep the cap on exceedable contracts (D2). No contract date check at approval (R9).
- Create-release check order after request validation: contract lookup `404 NOT_FOUND` -> not started `422 BMXAA0767E` -> expired `422 BMXAA0775E` -> `create_release` false `422 RELEASE_NOT_ALLOWED` -> create.
- Every error returns `{"code": "...", "message": "..."}` with the HTTP status and exact message template in the spec section `Error messages`. BMXAA messages use the Maximo message-catalogue wording with vi-VN amounts substituted; `INVALID_INPUT` wording is validation-generated and is not fixed beyond non-empty. Codes and statuses: `NOT_FOUND` 404, `INVALID_INPUT` 422, `NOT_WAITING` 409, `ALREADY_CANCELLED` 409 (slice 2), `INTERNAL_ERROR` 500, `BMXAA0775E` 422, `BMXAA0767E` 422, `BMXAA3231E` 422, `BMXAA3229E` 422, `BMXAA0724W` 409, `RELEASE_NOT_ALLOWED` 422. `BMXAA3279E` wrapper and `BMXAA3280E` success confirmation are not returned.
- `audit_event` columns in slice 1 are exactly `id, entity_type, entity_id, action, old_status, new_status, occurred_at, utc_offset`; no `changed_by`, actor or `details`. Accepted create contract, create release and approve write one row each in the same transaction. Rejected requests and `BMXAA0724W` warnings write none. The application role (`app_role`) has only `SELECT, INSERT` on `audit_event`, no `DELETE` on contracts or releases; migrations run as the owner role through `MIGRATION_DATABASE_URL`; the app connects through `DATABASE_URL`.
- The `Contract` aggregate in `contract.py` imports no FastAPI, SQLAlchemy, Pydantic or `app.database`. Handlers depend on the `ContractRepository` Protocol, never on SQLAlchemy. One use case per module; no base handler or base repository.
- Follow the canonical spec section `Object cardinalities` for every multiplicity: 1 Contract to 0..N Releases, 1 Release to 1..3 audit events across the two slices, 1 BDD scenario to 1 fresh Postgres Testcontainer, 1 Testcontainer to 1 database with 4 tables, 8 service feature files to 67 scenarios, and 1 evidence report to 22 flowcharts. Update that table before changing a relationship.
- Scenario translation: the 67 OpenSpec delta scenarios are criteria mapped in `docs/specs/contract-release-service/scenario-traceability.md` to canonical Gherkin scenarios or named unit tests; only the canonical Gherkin blocks become `.feature` files, each step line binds to exactly one pytest-bdd definition, and BMXAA error steps assert HTTP status, code and the exact message template.
- Quality gate: `uv run ruff check .`, `uv run ruff format --check .`, `uv run ty check`, `uv run pyright`, `uv run lint-imports`, `uv run pytest`. Docker is required for Testcontainers integration tests. Before each commit, run `/open-code-review` on the pending change and resolve every verified critical, high or medium finding; record any uncertain finding and why it was not changed. Every task ends with a commit.
- Test isolation: every integration test and every pytest-bdd scenario runs against its own fresh Postgres Testcontainer. The fixture is function-scoped; no container is shared across scenarios and no truncate cleanup is used to fake isolation.
- Before requesting merge, produce a flowchart derived from the implemented code and compare it with F01–F22 in `docs/evidence/maximo-contracts-lab/EVIDENCE_REPORT.md` §13 in `docs/verification/slice-1-flowchart-comparison.md`.

## Review Focus

1. **Amount ceiling and overflow** — a user entering the largest allowed amount or more expects the ceiling stored cleanly and anything above it rejected as 422 `INVALID_INPUT`, never a database overflow 500. The `create_contract.feature` scenarios "A contract at the storage ceiling is accepted" and "A contract limit above the storage range is rejected", and the `create_release.feature` scenario "A release above the storage range is rejected", pin `9,999,999,999.99` accepted and `10,000,000,000.00` rejected (Tasks 7 and 8).
2. **Time-zone offsets beyond whole hours** — a user in a half-hour zone expects `+05:30` to work while an offset with seconds is rejected. The `create_contract.feature` scenarios "A half-hour offset is accepted" and "A contract offset with seconds is rejected" (Task 7) pin `utc_offset` 330 for `+05:30` and 422 for `+05:30:30`.
3. **Approve request body variants** — a client sending no body or `{}` should get the default `confirm_overrun: false`, while malformed JSON or a non-boolean `confirm_overrun` should get 422 `INVALID_INPUT`, not 500. Test `test_approve_release_request_edge_cases` (Task 9) pins all four.
4. **Confirmation must not bypass a hard maximum** — a client sending `confirm_overrun: true` on a non-exceedable contract that would exceed the maximum expects 422 `BMXAA3229E` and a release that stays WAPPR, not approval. The `approve_release_rules.feature` scenario "Confirmation does not bypass a hard maximum" (Task 9) pins it.
5. **Enum case and typos** — a client sending `"blanket"` or `"UNKNOWN"` for `type` expects 422 `INVALID_INPUT`, not silent coercion. The `create_contract.feature` scenarios "A wrong-case contract type is rejected" and "An unknown contract type is rejected" (Task 7) pin both.

---

### Task 1: Acceptance Feature Files and Python 3.15.0 Project Foundation

**Files:**
- Create: `tests/integration/features/approve_release.feature`, `tests/integration/features/approve_release_rules.feature`, `tests/integration/features/create_contract.feature`, `tests/integration/features/create_release.feature`, `tests/integration/features/release_concurrency.feature`, `tests/integration/features/audit_trail.feature`, `tests/integration/features/audit_role.feature`, `.python-version`, `pyproject.toml`, `.gitignore`, `.env.example`, `docker-compose.yml`, `README.md`, `.github/workflows/ci.yml`, `src/app/__init__.py`

**Interfaces:**
- Consumes: nothing.
- Produces: the seven slice 1 acceptance feature files copied verbatim from the spec's Gherkin blocks (the first deliverables, before any code; `approve_release.feature` is the seven-scenario first feature), an installed `app` package on Python 3.15.0, uv lockfile, Postgres Compose service, and configured Ruff, pytest, ty and import-linter.

- [ ] **Step 1: Author the slice 1 acceptance feature files first**

Create `tests/integration/features/approve_release.feature`, `approve_release_rules.feature`, `create_contract.feature`, `create_release.feature`, `release_concurrency.feature`, `audit_trail.feature` and `audit_role.feature` by copying their Gherkin blocks verbatim from the spec section `Acceptance scenarios and open items` (each under its matching heading). Do not copy `slice2_cancel_costs.feature` in slice 1.

Verify `approve_release.feature` contains exactly seven `Scenario:` lines and the `@maximo_gap` tag, and the seven slice 1 feature files contain 61 `Scenario:` lines in total. No step definitions or service code exist yet.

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

`.env.example` holds `DATABASE_URL=postgresql+psycopg://app_role:app_password@localhost:5432/contracts` and `MIGRATION_DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/contracts`. `.gitignore` excludes `.env`, `.venv`, `__pycache__/`, `.pytest_cache/`, `.ruff_cache/`, `*.pyc`. `docker-compose.yml` defines one `postgres` service using `postgres:19-alpine` with `POSTGRES_USER=postgres`, `POSTGRES_PASSWORD=postgres`, `POSTGRES_DB=contracts`, port `5432:5432`, and a `pg_isready` healthcheck.

`README.md` lists setup (`uv sync`, `docker compose up -d postgres`, `uv run alembic upgrade head` with `MIGRATION_DATABASE_URL`) and the five quality-gate commands. `.github/workflows/ci.yml` runs on `ubuntu-latest` with `astral-sh/setup-uv` using `python-version-file: .python-version`: `uv sync --frozen`, then the five quality-gate commands.

- [ ] **Step 4: Verify configuration**

Run: `uv sync`, `uv run python --version`, `uv run ruff check .`, `uv run lint-imports`.
Expected: sync succeeds, Python prints `Python 3.15.0`, `ruff check` reports no issues, `lint-imports` finds the contracts valid (no imports yet).

- [ ] **Step 5: Commit**

```powershell
git add tests/integration/features/approve_release.feature tests/integration/features/approve_release_rules.feature tests/integration/features/create_contract.feature tests/integration/features/create_release.feature tests/integration/features/release_concurrency.feature tests/integration/features/audit_trail.feature tests/integration/features/audit_role.feature .python-version pyproject.toml uv.lock .gitignore .env.example docker-compose.yml README.md .github/workflows/ci.yml src/app/__init__.py
git commit -m "test: author slice 1 acceptance features and scaffold python 3.15 project"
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
  - `AuditEvent(entity_type, entity_id, action, old_status, new_status, occurred_at, utc_offset)` frozen dataclass. `entity_type` is `"contract"` or `"release"`, `action` is `"CREATE"` or `"STATUS_CHANGE"`.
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
- Create: `src/app/main.py`, `src/app/http_errors.py`, `tests/unit/test_app_errors.py`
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

Create `create_app` with `FastAPI(title="Contract Release Service")`, register `RequestValidationError` and `Exception` handlers from `app.http_errors`, and attach the engine, `sessionmaker(bind=engine, expire_on_commit=False)` and clock to `app.state`. Keep `app.common.errors` framework-free so pure domain modules can import `Error`. Do not create a module-level `app`; uvicorn will run `app.main:create_app --factory`. Keep the import-linter forbidden contracts passing.

- [ ] **Step 4: Run tests and architecture check**

Run: `uv run pytest tests/unit/test_app_errors.py -v` and `uv run lint-imports`
Expected: PASS.

- [ ] **Step 5: Commit**

```powershell
git add src/app/main.py src/app/http_errors.py tests/unit/test_app_errors.py pyproject.toml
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
  - `Contract.request_release(*, now: datetime, pretax_amount: Decimal, tax: Decimal) -> Result[Release, Error]`.
  - `Contract.approve_release(*, release_id: int, now: datetime, confirm_overrun: bool = False) -> Result[Release, Error]`.
  - `ContractErrors` factories returning `Error` with the exact templates from the spec section `Error messages`: `contract_not_found` (404 `Contract {contract_id} was not found.`), `release_not_found` (404 `Release {release_id} was not found.`), `not_started` 422 `BMXAA0767E`, `expired` 422 `BMXAA0775E`, `release_not_allowed` 422 `RELEASE_NOT_ALLOWED` (`This contract does not allow release creation.`), `not_waiting` 409 `NOT_WAITING` (`Release {release_id} is not waiting for approval.`), `over_release_cap` 422 `BMXAA3231E` (`{max_release_amount}` and `{excess}`), `over_contract_maximum` 422 `BMXAA3229E` (`{max_amount}` and `{overrun}`), `overrun_warning` 409 `BMXAA0724W` (`{max_amount}`, `{contract_id}` and `{overrun}`). Money placeholders use `format_money`. `ALREADY_CANCELLED` is reserved for slice 2 and is not added in this plan.

- [ ] **Step 1: Write failing domain unit tests**

`tests/unit/test_contract_domain.py` covers these assertions:

- `test_committed_sums_only_approved_releases`, `test_uncommitted_sums_only_waiting_releases`, `test_remaining_is_max_amount_minus_committed`, `test_remaining_can_be_negative_for_exceedable_contract` and `test_empty_contract_has_zero_balances_and_full_remaining`: releases APPR 500, WAPPR 600 on max 1000 give committed 500, uncommitted 600, remaining 500; an exceedable contract with committed 400 and max 350 gives remaining `-50`.
- `test_request_release_rejections_use_expected_code_and_leave_releases_unchanged` and `test_request_release_succeeds_at_start_at`: not started gives `BMXAA0767E`; expired gives `BMXAA0775E`; active but `create_release=False` gives `RELEASE_NOT_ALLOWED`; expired PRICE gives `BMXAA0775E`; `now == start_at` succeeds; `now == end_at` gives `BMXAA0775E`.
- `test_request_release_assigns_first_release_no_and_wappr_fields` and `test_request_release_assigns_next_release_no`: `release_no` 1 then 2, status WAPPR, `approved_at` None, `created_at == now`, `contract_id == contract.id`.
- `test_approve_release_rejects_over_release_cap_even_on_exceedable_contract`, `test_approve_release_checks_release_cap_before_contract_maximum` and `test_approve_release_accepts_release_at_exact_release_cap`: 600 against cap 500 gives `BMXAA3231E` and stays WAPPR even when `can_exceed=True`; when both cap and maximum fail the code is `BMXAA3231E`; 500 at cap 500 passes when maximum allows.
- `test_approve_release_rejects_over_hard_maximum` and `test_approve_release_accepts_release_at_exact_contract_maximum`: 100 committed max 150 cap 100 approving 100 gives `BMXAA3229E` and stays WAPPR; 500 committed max 1000 cap 1000 approving 500 gives APPR with remaining 0.
- `test_approve_release_warns_on_exceedable_overrun_without_changing_state`, `test_approve_release_confirms_exceedable_overrun`, `test_approve_release_confirmation_does_not_bypass_release_cap` and `test_approve_release_accepts_confirmed_release_within_limits`: 200 committed max 350 cap 250 approving 200 gives `BMXAA0724W` with status WAPPR and `approved_at` None; the same with `confirm_overrun=True` gives APPR; with cap 500 and release 600 `confirm_overrun=True` gives `BMXAA3231E`; confirm flag within limits approves.
- `test_approve_release_rejects_non_waiting_release`, `test_approve_release_rejects_unknown_release` and `test_approve_release_does_not_check_contract_dates`: APPR and CAN both give `NOT_WAITING`; unknown release id gives `NOT_FOUND`; an expired contract's existing WAPPR release still becomes APPR on approval (R9) and sets `approved_at == now`.
- `test_release_cap_error_message_matches_catalogue`, `test_contract_maximum_error_message_matches_catalogue`, `test_overrun_warning_message_matches_catalogue`, `test_request_release_static_error_messages_match_catalogue`, `test_release_not_allowed_error_message_matches_catalogue` and `test_contract_error_factories_use_exact_templates`: cap 500 / release 600 gives exact `The purchase order cannot be approved. The cost of the release PO exceeds the maximum amount of 500,00 ₫ for a single release by 100,00 ₫.`; max 150 / committed 100 / release 100 gives exact `The purchase order cannot be approved. The cost of the release PO exceeds the maximum value of 150,00 ₫ on the contract by 50,00 ₫.`; max 350 / committed 200 / release 200 / contract id 1 gives exact `Approving this release PO will exceed the maximum value of 350,00 ₫ of contract 1 by 50,00 ₫. Do you want to proceed?`; `BMXAA0767E` and `BMXAA0775E` use their exact static catalogue sentences.

Each test uses separate `# Arrange`, `# Act`, and `# Assert` sections; equivalent cases use `pytest.mark.parametrize`.

- [ ] **Step 2: Run to verify failure**

Run: `uv run pytest tests/unit/test_contract_domain.py -v`
Expected: FAIL because `app.features.contracts.contract` does not exist.

- [ ] **Step 3: Implement the aggregate and errors**

Keep `contract.py` free of FastAPI, SQLAlchemy, Pydantic and `app.database`. Implement the rules in the order fixed by the spec and the chart. `request_release` appends the new Release to `self.releases` only on success. `approve_release` mutates status and `approved_at` only after every check passes; error results leave state unchanged.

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
  - `tests/integration/conftest.py` function-scoped fixtures `postgres_container`, `owner_url`, `app_url`, `owner_engine`, one fresh Postgres container per test and per pytest-bdd scenario. There is no shared container and no `clean_database` truncate fixture.
  - Alembic revision `0001_slice1_schema` that creates the schema, the `app_role` LOGIN role with password `app_password`, and grants.

- [ ] **Step 1: Write the failing schema integration test and fixtures**

Each test function, and therefore each pytest-bdd scenario, starts its own `PostgresContainer("postgres:19-alpine", driver="psycopg")` in the function-scoped `postgres_container` fixture, yields the container, and stops it at teardown. `owner_url` comes from `get_connection_url()`. `app_url` is `make_url(owner_url).set(username="app_role", password="app_password")`. Each fresh container runs `alembic.command.upgrade(alembic_config("alembic.ini"), "head")` with `MIGRATION_DATABASE_URL=owner_url`; `owner_engine` is disposed at teardown. No scenario ever reaches a container started by another scenario, so tests do not truncate tables or reset identities between scenarios.

`tests/integration/test_schema.py`:

```python
def test_schema_tables_columns_and_indexes(owner_engine) -> None:
    insp = inspect(owner_engine)
    assert {"contracts", "releases", "audit_event"} <= set(insp.get_table_names())
    audit_columns = {c["name"] for c in insp.get_columns("audit_event")}
    assert audit_columns == {"id", "entity_type", "entity_id", "action", "old_status",
                             "new_status", "occurred_at", "utc_offset"}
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
- `audit_event`: exactly the eight columns in Global Constraints (`id` Identity primary key, `old_status` nullable, `occurred_at` timestamptz, `utc_offset` SmallInteger, the rest not null), checks entity_type and action values, index on `(entity_type, entity_id)`. No `changed_by`, actor or `details`.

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
- Create: `src/app/features/contracts/schemas.py`, `src/app/features/contracts/create_contract.py`, `src/app/dependencies.py`, `tests/unit/fakes.py`, `tests/integration/features/steps/__init__.py`, `tests/integration/features/steps/support.py`, `tests/integration/features/steps/create_contract_steps.py`, `tests/integration/features/conftest.py`, `tests/integration/features/test_create_contract.py`
- Modify: `src/app/main.py` to include the create-contract router; `tests/integration/conftest.py` to add the app fixtures
- Test: `tests/unit/test_create_contract_handler.py`, `tests/integration/features/create_contract.feature` (authored in Task 1)

**Interfaces:**
- Consumes: `Contract`, `ContractErrors`, `ContractRepository`, `Clock`, `format_money`, `format_timestamp`, `Error`, `Result`, `AuditEvent`, `error_response` from `app.http_errors`, `logged`.
- Produces:
  - `CreateContractCommand` Pydantic model with fields `type`, `create_release`, `max_amount`, `max_release_amount`, `can_exceed`, `start_at`, `end_at`; property `utc_offset_minutes`.
  - `ContractResponse` with fields `id`, `type`, `status`, `create_release`, `max_amount`, `max_release_amount`, `can_exceed`, `start_at`, `end_at`, `utc_offset`, and `from_domain(contract)`.
  - `ReleaseResponse` with `id`, `contract_id`, `release_no`, `pretax_amount`, `tax`, `status`, `created_at`, `approved_at`, and `from_domain(release)`.
  - `CreateContractHandler(repository, clock)` with `handle(command) -> Result[Contract, Error]`.
  - `POST /contracts` returning 201 `ContractResponse` or an error `JSONResponse`; no user header is declared or read.
  - dependencies `get_session`, `get_contract_repository`, `get_clock`, `get_create_contract_handler`.
  - `tests/unit/fakes.py`: `FixedClock` (mutable `now()` value, defaults to a UTC aware datetime) and `FakeContractRepository` implementing `ContractRepository` with in-memory `contracts`, `audit_events`, `committed` flag, id counters, and the same method names as the Protocol.
  - `tests/integration/conftest.py` additional function-scoped fixtures: `clock` (a `FixedClock`), `app` (`create_app(database_url=app_url, clock=clock)`) and `client` (`TestClient(app)`). Each scenario gets a fresh `clock`, `app` and `client` bound to that scenario's own Postgres container.
  - `tests/integration/features/steps/support.py`: shared request builders, API call helpers and context helpers. `tests/integration/features/steps/create_contract_steps.py`: step definitions for `create_contract.feature`. `tests/integration/features/conftest.py` lists `pytest_plugins = ["tests.integration.features.steps.create_contract_steps"]` and grows by one step module per BDD task. `tests/integration/features/test_create_contract.py` calls `scenarios("create_contract.feature")`.

- [ ] **Step 1: Write failing handler unit tests and create-contract step definitions**

`tests/unit/test_create_contract_handler.py` asserts the handler creates a contract with status APPR, calls `add_contract`, writes one contract CREATE audit event with new status APPR and NULL old status, and calls `commit`. A handler with a failing audit insert does not commit and propagates the error.

Create the integration app fixtures (`clock`, `app`, `client`), the pytest-bdd wiring, and step definitions covering every phrase in `create_contract.feature`: request builders for BLANKET/PRICE/PURCHASE (defaults maximum 1000, release cap 500, Vietnam window `2026-12-31T00:00:00+07:00` to `2027-01-01T00:00:00+07:00`, `can_exceed` false); creating the contract through `POST /contracts`; repeating the same request to assert two different ids; plain decimal-string amounts and zero-limit cases; response status, error code, contract status, id, formatted limits and window, offset minutes, and release creation enabled/disabled. Steps are thin API delegates and contain no domain policy.

Run: `uv run pytest tests/unit/test_create_contract_handler.py tests/integration/features/test_create_contract.py -v`
Expected: FAIL because the command, handler, endpoint and dependencies do not exist.

- [ ] **Step 2: Implement command validation, handler, endpoint and wiring**

Validation in `CreateContractCommand`: money fields call `validate_money`; `model_validator` enforces `create_release` lock (`BLANKET` true, `PRICE` false, `PURCHASE` either), explicit equal offsets in whole minutes, and `end_at > start_at`. `utc_offset_minutes` is `int(start_at.utcoffset().total_seconds() // 60)`.

Handler stores `start_at`/`end_at` converted to UTC, status `APPR`, calls `add_contract`, writes `AuditEvent(entity_type="contract", entity_id=contract.id, action="CREATE", old_status=None, new_status="APPR", occurred_at=now, utc_offset=contract.utc_offset)`, then `commit()` and returns `Result.ok(contract)`. Never commit on error. `@logged` wraps `handle`.

Endpoint calls the handler with the body only and returns `error_response(result.error)` or `ContractResponse.from_domain(result.value)`. `dependencies.py` yields a `Session` from `request.app.state.session_factory` (rollback on exception), builds `SqlContractRepository` and `SystemClock`/app clock. Register `create_contract.router` in `create_app`.

- [ ] **Step 3: Run the handler unit tests and the create-contract feature**

Run: `uv run pytest tests/unit/test_create_contract_handler.py tests/integration/features/test_create_contract.py -v`
Expected: PASS for all `create_contract.feature` scenarios.

- [ ] **Step 4: Commit**

```powershell
git add src/app/features/contracts/schemas.py src/app/features/contracts/create_contract.py src/app/dependencies.py src/app/main.py tests/unit/fakes.py tests/unit/test_create_contract_handler.py tests/integration/conftest.py tests/integration/features/conftest.py tests/integration/features/steps tests/integration/features/test_create_contract.py
git commit -m "feat: add create contract endpoint and bdd steps"
```

---
### Task 8: Create Release Use Case

**Files:**
- Create: `src/app/features/contracts/create_release.py`, `tests/unit/test_create_release_handler.py`, `tests/integration/features/steps/create_release_steps.py`, `tests/integration/features/test_create_release.py`
- Modify: `src/app/dependencies.py`, `src/app/main.py`, `tests/integration/features/conftest.py` (register the new step module)
- Test: `tests/integration/features/create_release.feature` (authored in Task 1)

**Interfaces:**
- Consumes: `ContractRepository`, `Clock`, `ContractErrors`, `ReleaseResponse`, `AuditEvent`, `error_response` from `app.http_errors`, `logged`, the Task 7 fixtures and `steps/support.py` helpers.
- Produces:
  - `CreateReleaseCommand` with required `pretax_amount`, `tax` validated by `validate_money`.
  - `CreateReleaseHandler(repository, clock)` with `handle(contract_id: int, command: CreateReleaseCommand) -> Result[Release, Error]`.
  - `POST /contracts/{contract_id}/releases` returning 201 `ReleaseResponse` or error `JSONResponse`; no user header.
  - dependency `get_create_release_handler`.
  - `tests/integration/features/steps/create_release_steps.py` step definitions and `test_create_release.py` calling `scenarios("create_release.feature")`.

- [ ] **Step 1: Write failing handler unit tests and create-release step definitions**

`tests/unit/test_create_release_handler.py`: unknown contract -> `NOT_FOUND` 404, no audit, no commit; not started/expired/disabled -> domain errors, no add, no audit, no commit; active success -> `add_release`, one release CREATE audit event (old NULL, new WAPPR, entity release), `commit`; release_no/status from domain.

Step definitions cover every phrase in `create_release.feature`: approved BLANKET and PRICE contracts (using `steps/support.py` to call `POST /contracts`), "another approved ... contract", waiting and approved releases via `POST /contracts/{id}/releases`, the service clock (`FixedClock` on the app), creating a release with tax, "another release", missing tax, locale-formatted or out-of-range amounts, expired/not-started/PRICE/unknown contract cases, and the start/end boundary with the clock. Steps assert the 201 response fields or the error status and code; they contain no domain rules. Register the step module in `tests/integration/features/conftest.py`.

Run: `uv run pytest tests/unit/test_create_release_handler.py tests/integration/features/test_create_release.py -v`
Expected: FAIL because the module, handler and route do not exist.

- [ ] **Step 2: Implement the use case and wire it**

Handler: `now = clock.now().astimezone(UTC)`; `contract = repository.get_for_update(contract_id)`; if None return `contract_not_found`; `result = contract.request_release(now=now, pretax_amount=command.pretax_amount, tax=command.tax)`; if error return it; `release = repository.add_release(result.value)`; add `AuditEvent(entity_type="release", entity_id=release.id, action="CREATE", old_status=None, new_status="WAPPR", occurred_at=now, utc_offset=contract.utc_offset)`; `commit()`; return ok(release). Wrap `handle` in `@logged`. Endpoint returns 201 `ReleaseResponse.from_domain`. Register the router and dependency.

- [ ] **Step 3: Run the handler unit tests and the create-release feature**

Run: `uv run pytest tests/unit/test_create_release_handler.py tests/integration/features/test_create_release.py -v`
Expected: PASS for all `create_release.feature` scenarios.

- [ ] **Step 4: Commit**

```powershell
git add src/app/features/contracts/create_release.py src/app/dependencies.py src/app/main.py tests/unit/test_create_release_handler.py tests/integration/features/conftest.py tests/integration/features/steps/create_release_steps.py tests/integration/features/test_create_release.py
git commit -m "feat: add create release endpoint and bdd steps"
```

---
### Task 9: Approve Release Use Case and Approval Feature Files

**Files:**
- Create: `src/app/features/contracts/approve_release.py`, `tests/integration/features/steps/approve_release_steps.py`, `tests/integration/features/test_approve_release.py`, `tests/integration/features/test_approve_release_rules.py`, `tests/unit/test_approve_release_handler.py`, `tests/integration/test_approve_release_api.py`
- Modify: `src/app/dependencies.py`, `src/app/main.py`, `tests/integration/features/conftest.py` (register the new step module)
- Test: `tests/integration/features/approve_release.feature` and `tests/integration/features/approve_release_rules.feature` (authored in Task 1)

**Interfaces:**
- Consumes: `ContractRepository`, `Clock`, `ContractErrors`, `ReleaseResponse`, `AuditEvent`, `error_response` from `app.http_errors`, `logged`, Task 7 and 8 fixtures and `steps/support.py` helpers.
- Produces:
  - `ApproveReleaseCommand` with `confirm_overrun: bool = False`.
  - `ApproveReleaseHandler(repository, clock)` with `handle(release_id: int, command: ApproveReleaseCommand) -> Result[Release, Error]`.
  - `POST /releases/{release_id}/approve` accepting a JSON body optionally; missing body or `{}` means `confirm_overrun: false`; returns 200 `ReleaseResponse` or error `JSONResponse`; no user header.
  - dependency `get_approve_release_handler`.
  - `tests/integration/features/steps/approve_release_steps.py` step definitions; `test_approve_release.py` calls `scenarios("approve_release.feature")`; `test_approve_release_rules.py` calls `scenarios("approve_release_rules.feature")`.

- [ ] **Step 1: Write the failing BDD steps and runners**

Step definitions cover every phrase in `approve_release.feature` and `approve_release_rules.feature`: creating approved BLANKET/PURCHASE contracts through `POST /contracts`; "the contract cannot/can exceed its maximum"; approved and waiting releases via `POST /contracts/{id}/releases`; "When I approve a release of N with tax T", "with overrun confirmed", "When I confirm the warning", "When I approve that release again", "When I approve a release that does not exist"; rejections and warnings asserting status and code; release status and absence of approval time from the response or DB; committed cost and remaining amount from the owner Postgres connection; "the 600 release is still WAPPR" by release amount; the expiry scenario with contract ending 2026-12-28, release created 2026-12-28T10:00:00+07:00 and approval at 2026-12-29T09:17:29+07:00. Steps are thin API delegates; domain rules stay in `contract.py`.

Run: `uv run pytest tests/integration/features/test_approve_release.py tests/integration/features/test_approve_release_rules.py -v`
Expected: FAIL because the approve route does not exist.

- [ ] **Step 2: Write failing handler unit tests and the approve body edge test**

`tests/unit/test_approve_release_handler.py` asserts: unknown release -> `NOT_FOUND` 404, no commit; domain rejection/warning returns the error and calls no `update_release`, no `add_audit_event`, no `commit`; success calls `update_release`, writes one release `STATUS_CHANGE` audit row (`old_status="WAPPR"`, `new_status="APPR"`, entity release, occurred_at clock, utc_offset contract offset), commits, returns APPR with `approved_at == now`; `@logged` logs rejections.

`tests/integration/test_approve_release_api.py` holds only the request-body edge cases that are not feature phrases: `test_approve_release_request_edge_cases` sends an approval with no body and with `{}` on a hard-maximum failure and expects 422 `BMXAA3229E` and its exact spec message both times (default `confirm_overrun` false); malformed JSON and `{"confirm_overrun": "yes"}` expect 422 `INVALID_INPUT`; an overrun approval with `{}` expects 409 `BMXAA0724W` and its exact catalogue message with the computed vi-VN amounts.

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
repository.add_audit_event(AuditEvent(entity_type="release", entity_id=release.id, action="STATUS_CHANGE", old_status="WAPPR", new_status="APPR", occurred_at=now, utc_offset=contract.utc_offset))
repository.commit()
return Result.ok(release)
```

Wrap `handle` in `@logged`. Endpoint declares an optional body defaulting to `ApproveReleaseCommand()` so a missing body or `{}` gives `confirm_overrun=False`; FastAPI's validation produces 422 `INVALID_INPUT` for wrong types. Register the router and `get_approve_release_handler`; add the step module to `tests/integration/features/conftest.py`.

- [ ] **Step 4: Run the unit, edge and BDD tests**

Run: `uv run pytest tests/unit/test_approve_release_handler.py tests/integration/test_approve_release_api.py tests/integration/features/test_approve_release.py tests/integration/features/test_approve_release_rules.py -v`
Expected: PASS, including all seven `approve_release.feature` scenarios (with the `@maximo_gap` scenario) and all `approve_release_rules.feature` scenarios.

- [ ] **Step 5: Commit**

```powershell
git add src/app/features/contracts/approve_release.py src/app/dependencies.py src/app/main.py tests/unit/test_approve_release_handler.py tests/integration/test_approve_release_api.py tests/integration/features/conftest.py tests/integration/features/steps/approve_release_steps.py tests/integration/features/test_approve_release.py tests/integration/features/test_approve_release_rules.py
git commit -m "feat: add release approval endpoint and bdd steps"
```

---
### Task 10: Audit Trail Behaviour and Rollback via BDD

**Files:**
- Create: `tests/integration/features/steps/audit_trail_steps.py`, `tests/integration/features/test_audit_trail.py`
- Modify: `tests/integration/features/conftest.py` (register the new step module); the session dependency or handlers only if the rollback scenario exposes a defect
- Test: `tests/integration/features/audit_trail.feature` (authored in Task 1)

**Interfaces:**
- Consumes: `app`, `client`, `owner_engine`, `clock`, the Task 7 API helpers and the shared step phrases from `create_contract_steps.py` and `approve_release_steps.py`.
- Produces: step definitions for `audit_trail.feature` and `test_audit_trail.py` calling `scenarios("audit_trail.feature")`.

- [ ] **Step 1: Write the audit-trail step definitions**

Cover every phrase in `audit_trail.feature`: querying `audit_event` as the owner for the contract or release just created and asserting the single CREATE or STATUS_CHANGE row, old and new status, `occurred_at` and `utc_offset`; remembering the total row count and asserting it unchanged after a rejection or `BMXAA0724W` warning; sending `X-User` on the next request and ignoring it; inspecting `information_schema.columns` for exactly the eight slice 1 columns; forcing audit inserts to fail by creating a PL/pgSQL `BEFORE INSERT ON audit_event` trigger function that raises, with cleanup dropping the trigger and function; asserting `contracts` has no row after the failed create. Register the step module in `tests/integration/features/conftest.py`.

Run: `uv run pytest tests/integration/features/test_audit_trail.py -v`
Expected: PASS. If the rollback scenario fails, fix the session dependency to roll back on exceptions and keep `commit()` after a successful `add_audit_event`; rerun until PASS.

- [ ] **Step 2: Commit**

```powershell
git add tests/integration/features/conftest.py tests/integration/features/steps/audit_trail_steps.py tests/integration/features/test_audit_trail.py src/app/dependencies.py src/app/features/contracts/create_contract.py src/app/features/contracts/create_release.py src/app/features/contracts/approve_release.py
git commit -m "test: add audit trail bdd steps and rollback proof"
```

---
### Task 11: Concurrency Feature via BDD

**Files:**
- Create: `tests/integration/features/steps/concurrency_steps.py`, `tests/integration/features/test_release_concurrency.py`
- Modify: `tests/integration/features/conftest.py` (register the new step module); repository, aggregate or handlers only if the feature exposes a locking defect
- Test: `tests/integration/features/release_concurrency.feature` (authored in Task 1)

**Interfaces:**
- Consumes: `app.state.session_factory`, `ApproveReleaseHandler`, `CreateReleaseHandler`, `SqlContractRepository`, `FixedClock`, and the API helpers for seeding contracts and releases.
- Produces: step definitions for `release_concurrency.feature` and `test_release_concurrency.py` calling `scenarios("release_concurrency.feature")`.

- [ ] **Step 1: Write the concurrency step definitions**

Cover every phrase in `release_concurrency.feature`. Seed contracts and releases through the API helpers. Run concurrent operations with `threading.Barrier(2)` and `ThreadPoolExecutor(max_workers=2)`; each thread opens its own session with `with app.state.session_factory() as session:` and constructs `ApproveReleaseHandler(SqlContractRepository(session), clock)` or `CreateReleaseHandler(...)`, waiting on the barrier before `.handle(...)`. Assert "one approval succeeds and one is rejected with CODE" by sorting the two results, and assert database state (`exactly one release is "APPR"`, release numbers `{1, 2}`) through the owner connection.

Run: `uv run pytest tests/integration/features/test_release_concurrency.py -v`
Expected: PASS. If both approvals pass, both fail, or both creations get the same number, verify `get_for_update` uses `with_for_update()` and `populate_existing=True`, release creation uses `get_for_update`, and the engine is READ COMMITTED; fix and rerun.

- [ ] **Step 2: Commit**

```powershell
git add tests/integration/features/conftest.py tests/integration/features/steps/concurrency_steps.py tests/integration/features/test_release_concurrency.py src/app/database/repository.py src/app/features/contracts/contract.py src/app/features/contracts/create_release.py src/app/features/contracts/approve_release.py
git commit -m "test: add concurrency bdd steps for contract row locking"
```

---
### Task 12: Application Database Role via BDD

**Files:**
- Create: `tests/integration/features/steps/audit_role_steps.py`, `tests/integration/features/test_audit_role.py`
- Modify: `tests/integration/features/conftest.py` (register the new step module); `migrations/versions/0001_slice1_schema.py` only if grants are missing
- Test: `tests/integration/features/audit_role.feature` (authored in Task 1)

**Interfaces:**
- Consumes: `app_url`, `owner_engine`, `client`.
- Produces: step definitions for `audit_role.feature` and `test_audit_role.py` calling `scenarios("audit_role.feature")`.

- [ ] **Step 1: Write the database-role step definitions**

Create an engine from `app_url` for the application-role steps and use `sqlalchemy.text`. Cover every phrase in `audit_role.feature`: seed one audit event and one contract with a release through the API or owner connection; application-role `UPDATE audit_event SET new_status='APPR'` and `DELETE FROM audit_event` raise `ProgrammingError` matching `permission denied` and the row remains; application-role `INSERT INTO audit_event (entity_type, entity_id, action, old_status, new_status, occurred_at, utc_offset) VALUES ('contract', 1, 'CREATE', NULL, 'APPR', now(), 420)` and a matching `SELECT` succeed; application-role `DELETE FROM contracts` and `DELETE FROM releases` raise `ProgrammingError` matching `permission denied`. Register the step module in `tests/integration/features/conftest.py`.

Run: `uv run pytest tests/integration/features/test_audit_role.py -v`
Expected: PASS. If a privilege scenario fails, reconcile the grants in the migration with Global Constraints and rerun.

- [ ] **Step 2: Commit**

```powershell
git add tests/integration/features/conftest.py tests/integration/features/steps/audit_role_steps.py tests/integration/features/test_audit_role.py migrations/versions/0001_slice1_schema.py
git commit -m "test: add audit role bdd steps for app_role privileges"
```

---
### Task 13: Code-Derived Flowchart and Evidence Report Comparison

**Files:**
- Create: `docs/verification/slice-1-flowchart-comparison.md`
- Read: implemented `contract.py`, handlers, `database/repository.py`, `dependencies.py`, migration, and `docs/evidence/maximo-contracts-lab/EVIDENCE_REPORT.md` §13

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
uv run pyright
uv run lint-imports
uv run pytest
openspec validate contract-release-service --strict
```

Expected: every command exits 0; pytest runs the unit tests and all seven slice 1 feature files (61 scenarios, including the seven-scenario `approve_release.feature`) against real Postgres; OpenSpec change is valid. Also confirm `docs/specs/contract-release-service/scenario-traceability.md` has one row for each of the 67 OpenSpec delta scenarios, each pointing to a named Gherkin scenario or unit test. Before requesting merge, run `/open-code-review` on the pending change and resolve every verified critical, high or medium finding; record any uncertain finding and why it was not changed.

- [ ] **Step 2: Commit any fixes and confirm clean state**

If any fix was needed, commit it with a message naming the failing check. Run `git status --short`; expected clean tracked state after commits.

- [ ] **Step 3: Report merge readiness**

Report the commands run with observed results and link the code-derived flowchart comparison. Do not mark the change complete or archive it until the user approves the completed slice and the report comparison is reviewed.
