# Tasks

## 1. Foundation

- [ ] 1.1 Author `tests/integration/features/approve_release.feature` from the supplied version (2) feature plus the exact-maximum scenario; verify the file contains exactly seven scenarios and keeps the `@maximo_gap` tag
- [ ] 1.2 Create the uv project pinned to Python 3.15.0 in `.python-version` and `pyproject.toml`, with runtime and dev dependencies, Ruff, ty, pytest, import-linter, `.env.example`, and `docker-compose.yml` for Postgres; verify `uv sync` succeeds and `uv run python --version` prints `Python 3.15.0`
- [ ] 1.3 Implement `common` Result, Error, Clock, AuditEvent, handler protocols, the logging decorator, timestamp formatting and the vi-VN `format_money` helper with unit tests; verify `uv run pytest tests/unit/test_result.py tests/unit/test_money.py tests/unit/test_serialization.py tests/unit/test_logging_decorator.py` passes
- [ ] 1.4 Implement the FastAPI app factory and shared error handlers for `INVALID_INPUT`, `INTERNAL_ERROR` and `Error` results; verify the app factory and error-envelope unit tests pass
- [ ] 1.5 Add the architecture import rules and verify `uv run lint-imports` passes with `contract.py` independent of FastAPI, SQLAlchemy and Pydantic

## 2. Domain

- [ ] 2.1 Implement the Contract aggregate, Release, enums, balances and the create-release and approve-release rules in `features/contracts/contract.py`, with `ContractErrors`; verify domain unit tests cover R1–R9, D1–D5, inclusive limits, exclusive end and expiry-at-approval, and `uv run lint-imports` passes

## 3. Persistence

- [ ] 3.1 Define the `contracts`, `releases` and `audit_event` tables and imperative mappings, write Alembic revision `0001_slice1_schema` with checks, unique indexes on both primary keys and `releases(contract_id, release_no)`, the no-`details` audit shape and `app_role` grants; verify `uv run alembic upgrade head` on Testcontainers Postgres and schema assertions pass
- [ ] 3.2 Implement `SqlContractRepository` with `add_contract`, `get_for_update`, `get_release_contract_id`, `add_release`, `update_release`, `add_audit_event` and `commit`; verify repository round-trip and row-lock integration tests pass against Testcontainers Postgres

## 4. Slice 1 Use Cases

- [ ] 4.1 Implement `create_contract` command validation, handler, endpoint, response serialization and audit write; verify unit and integration tests for 201 object, type/create_release lock, limits, offsets, UTC window, vi-VN money, optional X-User and no `details` row pass
- [ ] 4.2 Implement `create_release` command validation, handler, endpoint and audit write; verify unit and integration tests for release numbering, amount validation, check order (`NOT_FOUND`, `BMXAA0767E`, `BMXAA0775E`, `RELEASE_NOT_ALLOWED`), active boundaries and audit rows pass
- [ ] 4.3 Author `tests/integration/features/approve_release.feature` with the seven scenarios and implement `approve_release` command, handler, endpoint, response and audit write; verify the seven BDD scenarios and handler unit tests (cap before maximum, hard maximum, exceedable warning and confirmation, waiting releases do not consume, expiry not rechecked, status conflicts) pass
- [ ] 4.4 Verify audit failure rolls back the change: add the forced-audit-failure integration test and confirm no contract or release row remains

## 5. Integration and Merge Gate

- [ ] 5.1 Add concurrency integration tests against Testcontainers Postgres: two concurrent approvals of 600 on hard max 1000, two concurrent approvals of the same release, and two concurrent release creations on one contract; verify the observed outcomes match `release-approval` spec scenarios
- [ ] 5.2 Add database-role integration tests that connect as `app_role` and verify UPDATE and DELETE on `audit_event` fail, INSERT and SELECT succeed, and DELETE on contracts or releases fail
- [ ] 5.3 Before requesting merge, produce a flowchart derived from the implemented code and compare it with flowcharts F01–F22 in `EVIDENCE_REPORT.md` §13 in `docs/verification/slice-1-flowchart-comparison.md`; verify every F01–F22 row is present, F02, F04, F10 (approval half), F11 and F12 are matched or have a recorded deliberate difference, and the rest are marked not applicable with a reason
- [ ] 5.4 Run the full quality gate before merge: `uv run ruff check .`, `uv run ruff format --check .`, `uv run ty check`, `uv run lint-imports` and `uv run pytest`; verify all pass
