# Tasks

## 1. Foundation

- [x] 1.1 Author the seven slice 1 feature files under `tests/integration/features/` (`approve_release`, `approve_release_rules`, `create_contract`, `create_release`, `release_concurrency`, `audit_trail`, `audit_role`) by copying their Gherkin blocks from the spec's `Acceptance scenarios and open items` section; verify `approve_release.feature` has exactly seven scenarios with the `@maximo_gap` tag and the seven files contain 61 scenarios in total
- [x] 1.2 Create the uv project pinned to Python 3.15.0 in `.python-version` and `pyproject.toml`, with runtime and dev dependencies, Ruff, ty, pytest, import-linter, `.env.example`, and `docker-compose.yml` for Postgres; verify `uv sync` succeeds and `uv run python --version` prints `Python 3.15.0`
- [x] 1.3 Implement `common` Result, Error, Clock, AuditEvent, handler protocols, the logging decorator, timestamp formatting and the vi-VN `format_money` helper with unit tests; verify `uv run pytest tests/unit/test_result.py tests/unit/test_money.py tests/unit/test_serialization.py tests/unit/test_logging_decorator.py` passes
- [x] 1.4 Implement the FastAPI app factory and shared error handlers for `INVALID_INPUT`, `INTERNAL_ERROR` and `Error` results; verify the app factory and error-envelope unit tests pass
- [x] 1.5 Add the architecture import rules and verify `uv run lint-imports` passes with `contract.py` independent of FastAPI, SQLAlchemy and Pydantic

## 2. Domain

- [x] 2.1 Implement the Contract aggregate, Release, enums, balances and the create-release and approve-release rules in `features/contracts/contract.py`, with `ContractErrors`; verify domain unit tests cover R1–R9, D1–D5, inclusive limits, exclusive end and expiry-at-approval, and `uv run lint-imports` passes

## 3. Persistence

- [ ] 3.1 Define the `contracts`, `releases` and `audit_event` tables and imperative mappings, write Alembic revision `0001_slice1_schema` with checks, unique indexes on both primary keys and `releases(contract_id, release_no)`, the no-`details` audit shape and `app_role` grants; add a function-scoped fixture that starts one fresh Testcontainers Postgres per test/scenario and runs the migration; verify the schema assertions pass
- [ ] 3.2 Implement `SqlContractRepository` with `add_contract`, `get_for_update`, `get_release_contract_id`, `add_release`, `update_release`, `add_audit_event` and `commit`; verify repository round-trip and row-lock integration tests pass against Testcontainers Postgres

## 4. Slice 1 Use Cases

- [ ] 4.1 Implement `create_contract` command validation, handler, endpoint, response serialization, audit write and pytest-bdd steps; verify every `create_contract.feature` scenario, the handler unit tests and any INVALID_INPUT error envelope pass
- [ ] 4.2 Implement `create_release` validation, handler, endpoint, audit write and pytest-bdd steps; verify every `create_release.feature` scenario, the handler unit tests and the exact BMXAA0767E, BMXAA0775E and RELEASE_NOT_ALLOWED messages pass
- [ ] 4.3 Implement `approve_release` command, handler, endpoint, response, audit write and pytest-bdd steps; verify every `approve_release.feature` and `approve_release_rules.feature` scenario, the handler unit tests, the exact BMXAA0724W, BMXAA3229E and BMXAA3231E messages, and the approve request body edge test pass
- [ ] 4.4 Implement the pytest-bdd steps for `audit_trail.feature` and verify all scenarios pass: accepted-change audit rows, no audit on rejected or warned approvals, exact eight columns, ignored `X-User` header, and forced audit failure rollback leaving no contract or release row

## 5. Integration and Merge Gate

- [ ] 5.1 Implement pytest-bdd steps for `release_concurrency.feature` against Testcontainers Postgres: two concurrent approvals of 600 on hard max 1000, two concurrent approvals of the same release, and two concurrent release creations on one contract; verify every scenario passes
- [ ] 5.2 Implement pytest-bdd steps for `audit_role.feature` connecting as `app_role`; verify UPDATE and DELETE on `audit_event` fail, INSERT and SELECT succeed, and DELETE on contracts or releases fail
- [ ] 5.3 Before requesting merge, produce a flowchart derived from the implemented code and compare it with flowcharts F01–F22 in `docs/evidence/maximo-contracts-lab/EVIDENCE_REPORT.md` §13 in `docs/verification/slice-1-flowchart-comparison.md`; verify every F01–F22 row is present, F02, F04, F10 (approval half), F11 and F12 are matched or have a recorded deliberate difference, and the rest are marked not applicable with a reason
- [ ] 5.4 Run the full quality gate before merge: `uv run ruff check .`, `uv run ruff format --check .`, `uv run ty check`, `uv run pyright`, `uv run lint-imports` and `uv run pytest`; run `/open-code-review` on the pending change and resolve every verified critical, high or medium finding; verify all pass and the review outcome is recorded
- [ ] 5.5 Verify scenario traceability: `docs/specs/contract-release-service/scenario-traceability.md` has 67 rows covering every capability-scoped OpenSpec delta scenario exactly once, every row names an executable Gherkin scenario or unit test, and the canonical spec counts still match 61 slice 1 scenarios in 7 feature files plus 6 slice 2 scenarios in 1 feature file
