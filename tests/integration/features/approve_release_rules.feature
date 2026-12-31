Feature: Release approval guardrails
  Limit precedence, overrun confirmation and state rules beyond the seven observed scenarios.

  Scenario: The release cap still applies when the contract can exceed
    Given an approved BLANKET contract with maximum 1000 and release cap 500
    And the contract can exceed its maximum
    When I approve a release of 600 with tax 36 with overrun confirmed
    Then the approval is rejected with "BMXAA3231E"
    And the release is still "WAPPR"

  Scenario: The release cap is checked before the contract maximum
    Given an approved BLANKET contract with maximum 1000 and release cap 500
    And the contract cannot exceed its maximum
    And a release of 500 is approved
    When I approve a release of 600 with tax 36
    Then the approval is rejected with "BMXAA3231E"

  Scenario: Confirmation does not bypass a hard maximum
    Given an approved BLANKET contract with maximum 150 and release cap 100
    And the contract cannot exceed its maximum
    And a release of 100 is approved
    When I approve a release of 100 with tax 6 with overrun confirmed
    Then the approval is rejected with "BMXAA3229E"
    And the release is still "WAPPR"

  Scenario: Confirm flag on a release within both limits still approves
    Given an approved BLANKET contract with maximum 1000 and release cap 1000
    And the contract cannot exceed its maximum
    When I approve a release of 100 with tax 0 with overrun confirmed
    Then the release is "APPR"

  Scenario: Approving the same release twice is a state conflict
    Given an approved BLANKET contract with maximum 1000 and release cap 1000
    When I approve a release of 100 with tax 0
    Then the release is "APPR"
    When I approve that release again
    Then the approval is rejected with "NOT_WAITING"
    And the release is "APPR"

  Scenario: Approving a release that does not exist returns not found
    When I approve a release that does not exist
    Then the approval is rejected with "NOT_FOUND"
