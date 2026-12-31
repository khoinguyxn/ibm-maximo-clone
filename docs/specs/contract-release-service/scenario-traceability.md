# Scenario Traceability and Step-Definition Translation

The OpenSpec capability deltas under `openspec/changes/contract-release-service/specs/` contain 67 `#### Scenario:` acceptance criteria. The canonical spec `Contract release service spec.md` contains 67 executable Gherkin scenarios in 8 feature blocks: 7 slice 1 feature files with 61 scenarios and 1 slice 2 feature file with 6 scenarios.

## Translation rules

1. **OpenSpec delta scenarios are criteria, not feature files.** They are never copied into `tests/integration/features/`. Each one maps to at least one executable Gherkin scenario in the canonical spec, or to a named unit test when the behaviour is not reachable through the slice 1 API.
2. **Canonical Gherkin blocks are the only `.feature` source.** Copy each spec block verbatim into the matching `tests/integration/features/<name>.feature`; a step line outside a feature file is never invented.
3. **One step line, one step definition.** Each Gherkin step line binds to exactly one pytest-bdd definition in `tests/integration/features/steps/` via `@given`, `@when` or `@then` with `parsers.parse` parameters. One definition serves `0..N` step lines across scenarios. Shared Given phrases are loaded through `tests/integration/features/conftest.py`; shared request and API helpers live in `steps/support.py`.
4. **Steps are thin delegates.** A `Given` builds the named contract or release through `POST /contracts` or `POST /contracts/{id}/releases`, sets the `FixedClock`, or seeds state that the API cannot create. A `When` performs one API call or one documented concurrent operation. A `Then` asserts the HTTP status, error body, response fields or database state. No money, date, status or audit rule lives in a step definition.
5. **Error steps enforce the message contract.** For `BMXAA0767E`, `BMXAA0775E`, `BMXAA3229E`, `BMXAA3231E` and `BMXAA0724W` the rejection and warning steps assert the HTTP status from the spec `Error messages` table, the body `code`, and the exact message template with vi-VN amounts computed from scenario context. `INVALID_INPUT` steps assert 422, code `INVALID_INPUT` and a non-empty message; `INTERNAL_ERROR` steps assert 500 and `Unexpected internal error.`.
6. **Non-API proof is allowed once.** Approving a CAN release (delta scenario `Approving a cancelled release is a state conflict`) cannot be reached through the slice 1 API because cancel belongs to slice 2. It maps to the named domain unit test in the table below; every other delta scenario maps to a Gherkin scenario.
7. **Maintenance.** A new, renamed or removed OpenSpec delta scenario changes this table in the same change. Every capability-scoped delta scenario appears exactly once in the table below and every row points to a named Gherkin scenario or unit test. The name `Approving an approved release is a state conflict` is used once by `api-conventions` and once by `release-approval`, so it has one row under each capability.

## Worked translation

OpenSpec delta scenario `Overrun warns and then approves on confirmation` (requirement `An exceedable contract warns and confirmation approves the overrun` in `release-approval`) maps to `approve_release.feature` scenario `An exceedable contract only warns`:

- Delta `GIVEN a contract with maximum 350 and cap 250 that can exceed, and 200 already committed` becomes `Given an approved BLANKET contract with maximum 350 and release cap 250`, `And the contract can exceed its maximum`, `And a release of 200 is approved`.
- Delta `WHEN a release of 200 with tax 12 is approved with confirm_overrun false` becomes `When I approve a release of 200 with tax 12`.
- Delta `THEN the response is 409 with code BMXAA0724W and the release stays WAPPR` becomes `Then I am warned with "BMXAA0724W"`. The `@then('I am warned with "{code}")` definition asserts 409, the code, the exact message template and that the release row is still WAPPR.
- Delta `WHEN the same approval is sent with confirm_overrun true` becomes `When I confirm the warning` (`@when` re-sends `POST /releases/{id}/approve` with `{"confirm_overrun": true}`).
- Delta `THEN the response is 200 and the release is APPR` becomes `Then the release is "APPR"` (`@then('the release is "{status}")` asserts 200 and the response status).

The same step definitions work for every scenario because the context stores the current contract id, the current release id, earlier releases by amount, and the last response.

## Delta scenario to executable proof

Feature names in this table are under `tests/integration/features/` unless the proof is a unit test under `tests/unit/`. `»` separates the feature file from its scenario title.

### Capability `api-conventions` (13 scenarios)

| OpenSpec delta scenario | Executable proof | Binding module |
| --- | --- | --- |
| Validation failure uses the shared body | `create_contract.feature` » A blanket contract cannot disable release creation; `create_release.feature` » A release without a tax amount is rejected; `tests/integration/test_approve_release_api.py::test_approve_release_request_edge_cases` | `create_contract_steps.py`, `create_release_steps.py`, integration edge test |
| Unknown resource uses the shared body | `create_release.feature` » Creating a release for an unknown contract returns not found; `approve_release_rules.feature` » Approving a release that does not exist returns not found | `create_release_steps.py`, `approve_release_steps.py` |
| Over-cap approval reports the BMXAA code | `approve_release.feature` » Release over the single-release cap is rejected | `approve_release_steps.py` |
| Disallowed release creation reports its own code | `create_release.feature` » A release on a price contract is not allowed | `create_release_steps.py` |
| Approving an approved release is a state conflict | `approve_release_rules.feature` » Approving the same release twice is a state conflict | `approve_release_steps.py` |
| Unconfirmed overrun returns the warning code | `approve_release.feature` » An exceedable contract only warns | `approve_release_steps.py` |
| Over-cap approval returns the catalogue message with HTTP 422 | `approve_release.feature` » Release over the single-release cap is rejected; `test_contract_domain.py::test_error_messages_match_catalogue_templates` | `approve_release_steps.py` |
| Unconfirmed overrun returns the catalogue warning with HTTP 409 | `approve_release.feature` » An exceedable contract only warns; `test_contract_domain.py::test_error_messages_match_catalogue_templates` | `approve_release_steps.py` |
| Positive, negative and zero money formatting | `test_money.py::test_format_money_vi_vn`; `create_contract.feature` » A contract at the storage ceiling is accepted; `create_contract.feature` » A contract with zero limits is accepted; `slice2_cancel_costs.feature` » Remaining amount is negative on an exceedable contract | `test_money.py`, `create_contract_steps.py` |
| Error messages use the same money format | `test_contract_domain.py::test_error_messages_match_catalogue_templates`; `approve_release.feature` » Release over the single-release cap is rejected; `approve_release.feature` » An exceedable contract only warns | `test_contract_domain.py`, `approve_release_steps.py` |
| Contract window serializes in UTC with Z | `create_contract.feature` » A valid blanket contract is created already approved | `create_contract_steps.py` |
| Internal failure uses the shared body | `audit_trail.feature` » An unexpected audit failure rolls back the contract creation | `audit_trail_steps.py` |
| Open POST without any header | `create_contract.feature` » A valid blanket contract is created already approved; `audit_trail.feature` » No user header is required and X-User is ignored | `create_contract_steps.py`, `audit_trail_steps.py` |

### Capability `audit-trail` (9 scenarios)

| OpenSpec delta scenario | Executable proof | Binding module |
| --- | --- | --- |
| Creating a contract writes one contract audit event | `audit_trail.feature` » Creating a contract writes one audit event | `audit_trail_steps.py` |
| Creating and approving a release write release audit events | `audit_trail.feature` » Creating and approving a release writes audit events | `audit_trail_steps.py` |
| Rejected approval and overrun warning write no audit event | `audit_trail.feature` » A rejected approval writes no audit event; `audit_trail.feature` » An overrun warning writes no audit event | `audit_trail_steps.py` |
| Audit rows carry only what and when | `audit_trail.feature` » Audit events have no actor or details column | `audit_trail_steps.py` |
| No user header is required or read | `audit_trail.feature` » No user header is required and X-User is ignored | `audit_trail_steps.py` |
| Application role cannot update or delete an audit event | `audit_role.feature` » The application role cannot update or delete audit events | `audit_role_steps.py` |
| Application role can insert and select audit events | `audit_role.feature` » The application role can insert and select audit events | `audit_role_steps.py` |
| Application role cannot delete contracts or releases | `audit_role.feature` » The application role cannot delete contracts or releases | `audit_role_steps.py` |
| Failed audit write leaves no new contract | `audit_trail.feature` » An unexpected audit failure rolls back the contract creation | `audit_trail_steps.py` |

### Capability `contracts` (15 scenarios)

| OpenSpec delta scenario | Executable proof | Binding module |
| --- | --- | --- |
| Valid blanket contract is created approved | `create_contract.feature` » A valid blanket contract is created already approved | `create_contract_steps.py` |
| Two contracts receive different ids | `create_contract.feature` » Two contracts receive different ids | `create_contract_steps.py` |
| Blanket with false is rejected | `create_contract.feature` » A blanket contract cannot disable release creation | `create_contract_steps.py` |
| Price with true is rejected | `create_contract.feature` » A price contract cannot enable release creation | `create_contract_steps.py` |
| Purchase accepts both values | `create_contract.feature` » A purchase contract with release creation enabled is accepted; `create_contract.feature` » A purchase contract with release creation disabled is accepted | `create_contract_steps.py` |
| Missing limit is rejected | `create_contract.feature` » A contract without a release cap is rejected | `create_contract_steps.py` |
| Negative money is rejected | `create_contract.feature` » A contract with a negative limit is rejected | `create_contract_steps.py` |
| Three decimal places is rejected | `create_contract.feature` » A contract limit with three decimal places is rejected | `create_contract_steps.py` |
| Zero limits are accepted | `create_contract.feature` » A contract with zero limits is accepted | `create_contract_steps.py` |
| Vietnam window is stored and returned in UTC | `create_contract.feature` » A valid blanket contract is created already approved | `create_contract_steps.py` |
| Naive timestamp is rejected | `create_contract.feature` » A contract timestamp without an offset is rejected | `create_contract_steps.py` |
| Mismatched offsets are rejected | `create_contract.feature` » Contract timestamps with different offsets are rejected | `create_contract_steps.py` |
| End not after start is rejected | `create_contract.feature` » A contract window that does not end after it starts is rejected | `create_contract_steps.py` |
| Plain decimal string is accepted and formatted in the response | `create_contract.feature` » A plain decimal string contract amount is accepted | `create_contract_steps.py` |
| Locale-formatted request string is rejected | `create_contract.feature` » A locale-formatted contract amount is rejected | `create_contract_steps.py` |

### Capability `release-approval` (30 scenarios)

| OpenSpec delta scenario | Executable proof | Binding module |
| --- | --- | --- |
| First release of a contract gets number 1 | `create_release.feature` » A release is created waiting for approval | `create_release_steps.py` |
| Next release gets the next number | `create_release.feature` » A second release on the same contract gets the next number | `create_release_steps.py` |
| Another contract starts again at 1 | `create_release.feature` » The first release on another contract starts at one | `create_release_steps.py` |
| Unknown contract is not found | `create_release.feature` » Creating a release for an unknown contract returns not found | `create_release_steps.py` |
| Not-started contract is rejected | `create_release.feature` » A release on a not-started contract is rejected | `create_release_steps.py` |
| Expired contract is rejected | `create_release.feature` » A release on an expired contract is rejected | `create_release_steps.py` |
| Release-disabled contract is rejected | `create_release.feature` » A release on a price contract is not allowed | `create_release_steps.py` |
| Expired price contract reports expiry first | `create_release.feature` » An expired price contract reports expiry before release routing | `create_release_steps.py` |
| Boundary at start is active and boundary at end is expired | `create_release.feature` » The contract start instant is active; `create_release.feature` » The contract end instant is expired | `create_release_steps.py` |
| Missing tax is rejected | `create_release.feature` » A release without a tax amount is rejected | `create_release_steps.py` |
| Zero amounts are accepted | `create_release.feature` » Zero release amounts are accepted | `create_release_steps.py` |
| Locale-formatted amount is rejected | `create_release.feature` » A locale-formatted release amount is rejected | `create_release_steps.py` |
| Waiting release is approved | `approve_release.feature` » A release exactly at the single-release cap is approved | `approve_release_steps.py` |
| Approving an approved release is a state conflict | `approve_release_rules.feature` » Approving the same release twice is a state conflict | `approve_release_steps.py` |
| Approving a cancelled release is a state conflict | `test_contract_domain.py::test_approve_release_rejects_non_wappr_and_rechecks_expiry_not_at_all` (CAN returns `NOT_WAITING`; cancel endpoint is slice 2) | unit test |
| Unknown release is not found | `approve_release_rules.feature` » Approving a release that does not exist returns not found | `approve_release_steps.py` |
| Release over the single-release cap is rejected | `approve_release.feature` » Release over the single-release cap is rejected | `approve_release_steps.py` |
| Exceedable contract does not relax the release cap | `approve_release_rules.feature` » The release cap still applies when the contract can exceed | `approve_release_steps.py` |
| When both limits fail the cap code wins | `approve_release_rules.feature` » The release cap is checked before the contract maximum | `approve_release_steps.py` |
| Release exactly at the cap is approved | `approve_release.feature` » A release exactly at the single-release cap is approved | `approve_release_steps.py` |
| Release over the contract maximum is rejected | `approve_release.feature` » Release over the contract maximum is rejected | `approve_release_steps.py` |
| Release landing exactly on the maximum is approved | `approve_release.feature` » A release landing exactly on the contract maximum is approved | `approve_release_steps.py` |
| Overrun warns and then approves on confirmation | `approve_release.feature` » An exceedable contract only warns | `approve_release_steps.py` |
| Confirmation does not bypass the release cap | `approve_release_rules.feature` » The release cap still applies when the contract can exceed; `approve_release_rules.feature` » Confirmation does not bypass a hard maximum | `approve_release_steps.py` |
| Confirm flag on a release within the maximum still approves | `approve_release_rules.feature` » Confirm flag on a release within both limits still approves | `approve_release_steps.py` |
| Approving 500 while 600 is waiting | `approve_release.feature` » An unapproved release does not consume the contract maximum | `approve_release_steps.py` |
| Two concurrent approvals cannot both breach a hard maximum | `release_concurrency.feature` » Two concurrent approvals cannot both breach a hard maximum | `concurrency_steps.py` |
| Two concurrent approvals of the same release | `release_concurrency.feature` » Two concurrent approvals of the same release approve it once | `concurrency_steps.py` |
| Concurrent release creation gets distinct numbers | `release_concurrency.feature` » Concurrent release creation assigns distinct numbers | `concurrency_steps.py` |
| Release created before expiry is approved after it | `approve_release.feature` » A release created before expiry can be approved after it | `approve_release_steps.py` |
