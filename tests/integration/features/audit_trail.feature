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

