# Contract Release Service (Maximo Clone)

A planning-first clone of IBM Maximo 7.6.1.2 purchase-contract release-PO approval controls, specified as a Python 3.15.0 API on Postgres. This repository currently holds the finalized specification, OpenSpec change, implementation plan, and lab evidence. No service code has been written yet.

## Status

- **Slice 1 (next):** create contract, create release, approve release, and audit events.
- **Slice 2 (later):** cancel release and contract costs.
- **Planned stack:** Python 3.15.0, FastAPI, SQLAlchemy 2.x, Alembic, Postgres, Pydantic, pytest-bdd, Testcontainers, uv, Ruff, ty, import-linter.

## Start Here

- [Contract release service spec](docs/specs/contract-release-service/Contract%20release%20service%20spec.md): canonical rules, API, exact error messages, object cardinalities, and copy-ready Gherkin scenarios.
- [OpenSpec change](openspec/changes/contract-release-service/): proposal, design, capability deltas, and task checklist.
- [Scenario traceability](docs/specs/contract-release-service/scenario-traceability.md): maps every delta scenario to a Gherkin scenario or unit test.
- [Implementation plan](docs/superpowers/plans/2026-12-31-contract-release-service.md): slice 1 task-by-task execution plan.
- [Evidence](docs/evidence/maximo-contracts-lab/): Maximo sandbox evidence report, official documentation verification, and 79-scenario lab feature.
- [AGENTS.md](AGENTS.md): project rules for coding agents; [GLOSSARY.md](GLOSSARY.md): domain terms.

## Setup

1. `uv sync` installs the pinned Python 3.15.0 toolchain and dependencies.
2. `docker compose up -d postgres` starts Postgres 19.
3. Set `MIGRATION_DATABASE_URL` (see [.env.example](.env.example)) and run `uv run alembic upgrade head`.
4. Run the quality gates: `uv run ruff check .`, `uv run ruff format --check .`, `uv run ty check`, `uv run pyright`, `uv run lint-imports`, `uv run pytest`.

## Scope

Slice 1 is API-only, with no dashboard or UI. Out of scope until later tickets: cancel, costs, expiry recheck at approval, idempotency keys, authentication, history view, audit details table, revisions, receipts, invoices, PR and price integrity, sites, storerooms, and Maximo REST behaviour.

The service reproduces Maximo's observed release-approval limits: the per-release cap and contract maximum compare pretax amounts, `can_exceed` turns an overrun into a confirmation warning, waiting releases do not consume the contract maximum, and approval is serialized with a contract row lock. Deliberate service decisions D1–D5 are recorded in the spec.
