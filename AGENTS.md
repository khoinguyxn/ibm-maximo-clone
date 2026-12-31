# Agent Working Rules

<!-- Replace every placeholder in this section with project-specific facts. -->

## Project Context

- **Project:** `<PROJECT_NAME>`
- **Stack:** `<LANGUAGES_AND_FRAMEWORKS>`
- **Primary source:** `<SOURCE_DIRECTORIES>`
- **Architecture record:** `<ARCHITECTURE_DOC_OR_ADR_DIRECTORY>`
- **Format, lint, typecheck, test:** `<PROJECT_COMMANDS>`
- **Planning workflow:** `<OPENSPEC_OR_OTHER_WORKFLOW>`

## Git and Change Flow

- Create a branch for every non-trivial change. Keep each commit atomic and limited to one task or subtask.
- Do implementation work in an isolated worktree under `.worktrees/<branch-name>`. Do not edit the shared main checkout while implementing.
- The lead integrates approved work. Merge only after the user approves the completed task, the final diff is reviewed, and relevant checks pass.
- Use lowercase ASCII kebab-case branch names. Choose a prefix from `task`, `agent`, `fix`, `spike`, or `chore`.
- Keep pull requests and commits free of secrets, runtime databases, logs, generated reports, and worktree metadata.
- If the project uses OpenSpec, follow Explore, Propose, human plan review, Apply, Archive. Update task checkboxes only after their verification passes.

## Engineering Judgment

### Architecture Ownership

- Name the runtime owner, first-fix owner, canonical long-term owner, and wrong competing owners before placing behavior.
- Keep orchestration to composition, dispatch, lifecycle, and coordination. Put reusable policy in the domain or shared core.
- Keep vendor and protocol behavior in the concrete adapter, and keep pure validation in shared core.

### Root Cause First

- State the expected behavior, invariant, and what definitely did not happen before changing behavior.
- Trace the intended action to the first unintended side effect. Fix that owner before adding downstream guards.
- Treat lifecycle hooks, subscriptions, background work, retries, restore code, and implicit writes as suspects until proven intentional.

### Lean Test Placement

- State the invariant and its owning layer before adding a test.
- Extend the canonical suite before creating a new suite. Add a permanent test only for an observable contract or recurring regression the existing checks miss.
- Give each test explicit Arrange, Act, and Assert sections. Assert required outcomes rather than private call order.
- Remove task-created probes unless they meet the permanent-test bar.

### Hard Cut

- Keep one canonical shape and path. Delete superseded compatibility layers, aliases, and duplicate branches.
- Keep a legacy exception only for concrete persisted state, an external wire format, or an existing public contract. Name that dependency explicitly.

### Verification

- Run the project's format check, lint, typecheck, and tests before claiming completion. Keep coverage at the configured threshold.
- Review prose that the change adds or modifies for clarity, concision, and consistent terms.
- Report observed results separately from inference. Do not claim an unexecuted check passed.

### Behavior Scenarios

- If the project uses Playwright BDD, write user-facing scenarios before changing behavior that they describe.
- Keep steps thin and business-facing. Keep credentials and production policy out of step definitions.
- Get approval for the proposed feature diff before implementing or changing step definitions.

## Task Branch Mapping

<!-- If using numbered tasks, map each task to one integration branch below. -->

| Task     | Integration branch | Worktree                   |
| -------- | ------------------ | -------------------------- |
| `<TASK>` | `<TASK_BRANCH>`    | `.worktrees/<branch-name>` |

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
