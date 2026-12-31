Feature: Concurrent release operations
  One contract row lock serializes approvals and release creation for that contract.

  Scenario: Two concurrent approvals cannot both breach a hard maximum
    Given an approved BLANKET contract with maximum 1000 and release cap 600
    And the contract cannot exceed its maximum
    And two releases of 600 are waiting approval
    When the two releases are approved concurrently
    Then one approval succeeds and one is rejected with "BMXAA3229E"
    And exactly one release is "APPR"

  Scenario: Two concurrent approvals of the same release approve it once
    Given an approved BLANKET contract with maximum 1000 and release cap 1000
    And a release of 100 is waiting approval
    When that release is approved concurrently twice
    Then one approval succeeds and one is rejected with "NOT_WAITING"
    And the release is "APPR"

  Scenario: Concurrent release creation assigns distinct numbers
    Given an approved BLANKET contract with maximum 1000 and release cap 500
    When two releases of 100 are created concurrently
    Then both creations succeed
    And the release numbers are 1 and 2 in either order
