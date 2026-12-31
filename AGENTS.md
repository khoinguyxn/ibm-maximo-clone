# Agent Working Rules

Project-specific rules for the contract release service. Generic engineering practices come from the installed superpowers skills; the change lifecycle comes from the OpenSpec skills. A rule already covered there is not repeated here.

## Project Context

- **Project:** Contract Release Service, a Python clone of IBM Maximo 7.6.1.2 release-PO approval controls, in `ibm-maximo-clone`.
- **Stack:** Python 3.15.0 (`.python-version`), FastAPI, Pydantic 2, SQLAlchemy 2.x sync with psycopg 3, Alembic, Postgres 19, pytest, pytest-bdd, Testcontainers, uv, Ruff, ty, import-linter.
- **Primary source:** `src/app/` (`common/`, `database/`, `features/contracts/`); migrations in `migrations/versions/`; tests in `tests/unit/`, `tests/integration/` and `tests/integration/features/`.
- **Architecture record:** canonical spec `docs/specs/contract-release-service/Contract release service spec.md`; active OpenSpec change `openspec/changes/contract-release-service/`; slice 1 plan `docs/superpowers/plans/2026-12-31-contract-release-service.md`; lab evidence copies in `docs/evidence/maximo-contracts-lab/`; domain terms in `GLOSSARY.md`.
- **Format, lint, typecheck, test:** `uv run ruff check .`, `uv run ruff format --check .`, `uv run ty check`, `uv run pyright`, `uv run lint-imports`, `uv run pytest`; `openspec validate contract-release-service --strict`. Integration tests need Docker for Testcontainers.

## Slice Scope and Fixed Choices

- Slice 1 is API-only: `POST /contracts`, `POST /contracts/{id}/releases`, `POST /releases/{id}/approve`, plus `audit_event`. There is no dashboard or UI.
- Do not add slice 2 or later-ticket work without a spec change and user approval: cancel, costs, expiry recheck at approval, idempotency keys, authentication, history view, audit event details table, revisions, receipts, invoices, PR and price integrity, sites, storerooms, Maximo REST behaviour.
- Rules R1–R9 and frozen decisions D1–D5 in the canonical spec are the source of truth. Python is pinned to 3.15.0.
- Money is `Decimal` stored as `numeric(12,2)`. Requests use plain decimal JSON numbers or strings; response and message money uses vi-VN format (`"500.000,00 ₫"`). Timestamps are UTC ISO 8601 ending in `Z`; the contract window requires explicit equal offsets in whole minutes and `end_at` is exclusive.
- `contracts.id` is the only contract key and `releases.id` the release key; `release_no` starts at 1 per contract under the contract row lock. Unique indexes cover both primary keys and `releases(contract_id, release_no)`.
- Slice 1 has no authentication and reads no user header. `audit_event` has exactly eight columns, with no actor or `details`.
- Errors use `{"code", "message"}` with the codes and statuses in the spec.

## Architecture Boundaries

- `src/app/features/contracts/contract.py` is pure domain: no FastAPI, SQLAlchemy, Pydantic or `app.database` imports. `Contract` owns the money, date and status rules through `request_release` and `approve_release`; handlers never assign a status or `approved_at`.
- Each use case is one module (`create_contract.py`, `create_release.py`, `approve_release.py`) owning its Pydantic command, thin handler and FastAPI endpoint. `dependencies.py` is the composition root.
- `features/contracts/repository.py` defines `ContractRepository`; `database/repository.py` is its only SQL implementation. All contract row locking goes through `get_for_update`. No base handler or base repository.
- `database/tables.py` maps the plain dataclasses with SQLAlchemy imperative mapping; `migrations/versions/0001_slice1_schema.py` owns DDL, unique indexes and `app_role` grants. The app connects as `app_role` through `DATABASE_URL`; Alembic runs as the owner through `MIGRATION_DATABASE_URL`.
- Object multiplicities are part of the contract in the spec section `Object cardinalities`: domain, database rows, runtime transactions, features, scenarios, Testcontainers and evidence flowcharts. Update that table before changing a relationship; database constraints, handler rules and fixture scopes enforce it.

## Behaviour Scenarios and Step Definitions

- Feature files live in `tests/integration/features/*.feature`; step definitions live in `tests/integration/features/steps/` and are loaded with pytest-bdd. Copy Gherkin blocks from the spec section `Acceptance scenarios and open items`.
- OpenSpec delta `#### Scenario:` entries are requirement criteria, not feature files; `docs/specs/contract-release-service/scenario-traceability.md` maps every capability-scoped delta scenario to a named canonical Gherkin scenario or unit test. The injected test guardrails (step-definition binding, BMXAA message assertions, fresh Testcontainer per scenario) live in `openspec/config.yaml`.
- `docs/evidence/maximo-contracts-lab/features/purchase_contracts_guardrails.feature` is the 79-scenario Maximo lab record, not a service test suite. Only the spec's service scenarios become executable features; keep the lab feature unchanged as evidence.
- Write scenarios in the business wording of `approve_release.feature`. Keep steps thin delegates: call the JSON API, and read Postgres directly only for committed or remaining amounts, audit rows, schema and database-role assertions.
- Keep production money, date and status rules in `contract.py`, never in step definitions or test helpers. A new scenario goes in the feature file that owns its capability; do not add ad hoc test scripts for behaviour that belongs in a feature.
- `approve_release.feature` carries exactly the seven observed scenarios; additional approval rules go in `approve_release_rules.feature`.

## OpenSpec and Superpowers Reconciliation

OpenSpec owns the change lifecycle, spec deltas, artifact format and task checkboxes. Superpowers skills own how the engineering work is thought through, written, tested, debugged, reviewed and finished. Use the skill where its trigger applies; do not restate its rules here.

| Phase | OpenSpec workflow | Superpowers practice | Output and source of truth |
| --- | --- | --- | --- |
| Frame the problem | `openspec-explore` | `brainstorming`, `grilling`, `domain-modeling` when the trigger applies | Decisions and terms land in the canonical spec and `GLOSSARY.md`; the OpenSpec design only records the technical how |
| Plan the change | `openspec-propose` (or `openspec-update-change` when revising) | `writing-plans` only when tasks need file-level TDD steps | Proposal, delta specs, design and `tasks.md` live in the OpenSpec change; the detailed execution plan is `docs/superpowers/plans/…` and cites the change |
| Implement | `openspec-apply-change` | `test-driven-development`, plus `executing-plans` or `subagent-driven-development` for the plan; `using-git-worktrees` for isolation | Follow the plan task by task; check an OpenSpec box only after that task's verification passes |
| Debug | Stay inside `openspec-apply-change` | `systematic-debugging` or `root-cause-finder` | Add the failing regression check first; fix the owning layer, not the downstream symptom |
| Verify and review | Project quality gate; `openspec-verify-change` only when installed | `verification-before-completion`, `lean-testing`, `requesting-code-review` or `open-code-review`, `/style-review` for Markdown | Evidence and flowchart comparison in merge notes; no success claim without observed output |
| Finish | `openspec-archive-change` only after every task is checked and the user approves archive | `finishing-a-development-branch` | Merged branch, updated `openspec/specs/`, archived change; the user requests archive |

- **Precedence:** user instruction, then AGENTS.md, then OpenSpec for change artifacts and task state, then Superpowers for engineering practice. OpenSpec's artifact format wins for files under `openspec/`; Superpowers quality gates still apply to the work.
- **One task list:** `openspec/changes/contract-release-service/tasks.md` is the only tracker. The superpowers plan is the detailed execution reference for the same numbered work, not a second checklist. If scope changes, update the canonical spec first, revise OpenSpec artifacts with `openspec-update-change`, then the plan in the same change.
- **One design:** brainstorming feeds decisions into the canonical spec and OpenSpec `design.md`. Do not run `openspec-propose` and `writing-plans` as competing design documents; `writing-plans` produces only the execution plan after design approval.
- **Installed core only:** the OpenSpec profile here is the core six plus the `openspec` router. `openspec-verify-change`, `new`, `continue`, `ff`, `bulk-archive` and `onboard` are optional and not installed; changing profile needs `openspec config profile` then `openspec update`. Do not assume an optional workflow is available; use the installed core and the project quality gate.
- **Architecture of this repo:** `docs/specs/contract-release-service/Contract release service spec.md` is the canonical product contract, `openspec/changes/contract-release-service/` is the change state and delta criteria, `docs/specs/contract-release-service/scenario-traceability.md` maps criteria to executable scenarios, and `docs/superpowers/plans/2026-12-31-contract-release-service.md` is the detailed execution plan. Link to these instead of copying their content.
- **Injected guardrails:** task, apply and archive guardrails live in `openspec/config.yaml` so OpenSpec injects them into every run. AGENTS.md keeps project facts, architecture and pointers; change a task or apply guardrail in `openspec/config.yaml`, not here.

## Verification and Merge Gate

- Task, apply and merge guardrails are injected from `openspec/config.yaml`: `/open-code-review` on every pending change before commit/merge with verified critical, high and medium findings resolved, quality gate before checking a task, fresh Postgres Testcontainer per test/scenario, exact BMXAA message assertions, `/style-review` on changed Markdown and the code-derived flowchart comparison against report flowcharts F01–F22 in `docs/verification/slice-1-flowchart-comparison.md`. Change them in `openspec/config.yaml`, not here.
- Run `openspec validate contract-release-service --strict` after changing planning artifacts. The CLI quality commands are listed under Project Context; integration tests need Docker.

## Active Task Branches

Change `contract-release-service` maps each OpenSpec task heading to one integration branch:

| Task heading | Integration branch |
| --- | --- |
| 1. Foundation | `task/01-foundation` |
| 2. Domain | `task/02-domain` |
| 3. Persistence | `task/03-persistence` |
| 4. Slice 1 Use Cases | `task/04-slice-1-use-cases` |
| 5. Integration and Merge Gate | `task/05-integration-and-merge-gate` |

Worktrees stay under `.worktrees/<branch-name>`. Temporary parallel agent branches use `agent/<NN>/<agent>-<purpose>`, with the two-digit task number inherited from the task branch. Defect, spike and maintenance branches use `fix/<slug>`, `spike/<slug>` and `chore/<slug>`. One task heading is one integration branch; checkboxes inside it do not create branches.
<!-- BEGIN agent-style v0.9.0 -->
<!-- SPDX-License-Identifier: CC-BY-4.0 -->
<!-- Adapter: AGENTS.md cross-agent standard -->
<!-- Target path: <repo root>/AGENTS.md -->
<!-- Load class: single-file; install_mode: append-block -->

# agent-style v0.9.0 — AGENTS.md adapter

agent-style is a literature-backed English technical-prose writing ruleset for AI agents. This adapter is the compact rule payload that AGENTS.md-aware tools (Codex, Jules, Zed, Warp, Gemini CLI, VS Code, Aider via `.aider.conf.yml`, and others) load at session start.

## Self-Verification Handshake

When asked "is agent-style active?" or "what writing rules apply here?", answer: `agent-style v0.9.0 active: 21 rules (RULE-01..12 canonical + RULE-A..I field-observed); full bodies at .agent-style/RULES.md.`

## Load Statement

This adapter is loaded as the root `AGENTS.md` file at the repository root. AGENTS.md-aware tools do not auto-import a second file; the compact directives below are what reach context. Full rule bodies at `.agent-style/RULES.md` are a human-readable reference but are not auto-loaded by AGENTS.md consumers.

## The 21 Rules (Compact Directives)

Canonical rules (from Strunk & White 1959, Orwell 1946, Pinker 2014, Gopen & Swan 1990):

- **RULE-01 Curse of knowledge**: Name your intended reader; do not assume they share your tacit knowledge.
- **RULE-02 Passive voice**: Prefer active voice when the agent is known and worth naming.
- **RULE-03 Concrete language**: Prefer concrete, specific terms over abstract category words like "factors" or "aspects"; state a result's pattern and rounded magnitude, say in plain words whether a difference holds, and leave standard deviations, intervals, and full numbers to tables. Never call a difference within noise a gain. Do not stack figures in consecutive sentences, and keep a caption to what the display shows. Report differences in points or percent rather than raw decimals, keep one unit and sign across text, tables, and captions, and add a table when several figures matter and no display holds them.
- **RULE-04 Needless words**: Cut filler phrases like "in order to", "due to the fact that", "may potentially", and needless sentences that announce, restate the method, or repeat a finding. An abstract goes from the problem and its challenge to the approach and findings, and a conclusion stays short.
- **RULE-05 Dying metaphors**: Delete clichés like "pushes the boundaries", "paradigm shift", or "state of the art".
- **RULE-06 Plain English**: Prefer "use" over "leverage", "method" over "methodology", "feature" over "functionality".
- **RULE-07 Positive form**: Prefer "trivial" to "not important", "forgot" to "did not remember"; do not stage "X, not Y" antithesis ("not just X, but Y") for emphasis.
- **RULE-08 Claim calibration**: Calibrate verbs to evidence; do not write "proves" when the evidence is "suggests"; keep qualifiers that change the claim, and cut caveat tails that add nothing.
- **RULE-09 Parallel structure**: Express coordinate ideas in the same grammatical form.
- **RULE-10 Related words together**: Keep subject close to verb and modifier close to modified; split long parentheticals.
- **RULE-11 Stress position**: Place new or important information at the end of the sentence.
- **RULE-12 Long sentences**: Vary sentence length; split a sentence when the reader must hold more than one open clause to reach its point, and let a long sentence stay if it carries one connected thought.

Field-observed rules (maintainer observation of LLM output, 2022-2026):

- **RULE-A Bullet overuse**: Keep prose in paragraphs when ideas connect; bullets only for genuine lists; avoid forced 3-item triads; table cells hold numbers or short labels.
- **RULE-B Dash overuse**: Do not use em or en dashes as casual sentence punctuation; prefer commas, colons, parentheses, or a new sentence; keep semicolons rare.
- **RULE-C Same-starts**: Do not open two or more consecutive sentences with the same word.
- **RULE-D Transitions**: Do not open sentences with additive-only transitions ("Additionally", "Furthermore", "In addition"), and let "Moreover" or "Notably" open at most one sentence in a paragraph; keep words that mark a contrast, cause, or sequence the text already establishes ("However", "Thus", "First"), and never add a cause just to join sentences.
- **RULE-E Summary closers**: Do not end every paragraph with a sentence that restates its point.
- **RULE-F Term consistency**: Once you define a term or abbreviation, keep using it; do not alternate synonyms.
- **RULE-G Title case**: Use title case for section and subsection headings; articles and short prepositions stay lowercase. A full-sentence bold run-in lead takes sentence case.
- **RULE-H Citation discipline (critical)**: Support factual claims with verifiable citation or concrete evidence; never fabricate citations.
- **RULE-I Contractions**: Prefer "it is" / "does not" / "cannot" over "it's" / "doesn't" / "can't" in formal technical prose.

## Escape Hatch

*"Break any of these rules sooner than say anything outright barbarous."* — George Orwell, "Politics and the English Language" (1946), Rule 6. Most rules are defaults to apply with judgment. Depart when the sentence reads better for it, not to vary the pattern. A few are firm (do not invent citations, evidence, or numbers; no placeholders in finished text). Judge a draft by its overall pattern: one that obeys every default in every sentence reads as machine-made.

## House Style

The rules start from classic guides and are tuned to one author, Yue Zhao. A House Style section in `RULES.md` lists that author's habits, drawn from first-author ML papers written before AI writing tools: the moves of an abstract, introduction, results paragraph, and conclusion; about one sentence in four past 30 words, carrying parenthetical glosses; and sparing signposts. Where a style rule conflicts with a habit there, follow the habit, but never against the facts or the firm rules. Read that section in `RULES.md` before drafting a paper or proposal section.

## Full Rule Bodies (Canonical)

Full directive text, BAD/GOOD example pairs, and rationale per rule: see `.agent-style/RULES.md` in this project, or https://raw.githubusercontent.com/yzhao062/agent-style/v0.9.0/RULES.md for the pinned canonical source.
<!-- END agent-style -->
