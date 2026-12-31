Feature: Approve a release PO
  Behaviour observed in a Maximo 7.6.1.2 sandbox. All limits compare pretax amounts.

  Scenario: Release over the single-release cap is rejected
    Given an approved BLANKET contract with maximum 1000 and release cap 500
    When I approve a release of 600 with tax 36
    Then the approval is rejected with "BMXAA3231E"

  Scenario: Release over the contract maximum is rejected
    Given an approved PURCHASE contract with maximum 150 and release cap 100
    And the contract cannot exceed its maximum
    And a release of 100 is approved
    When I approve a release of 100 with tax 6
    Then the approval is rejected with "BMXAA3229E"
    And the release is still "WAPPR"

  Scenario: An exceedable contract only warns
    Given an approved BLANKET contract with maximum 350 and release cap 250
    And the contract can exceed its maximum
    And a release of 200 is approved
    When I approve a release of 200 with tax 12
    Then I am warned with "BMXAA0724W"
    When I confirm the warning
    Then the release is "APPR"

  # Native gap: Maximo does not recheck expiry at approval.
  # If you choose to be stricter than Maximo, change the outcome to rejected.
  @maximo_gap
  Scenario: A release created before expiry can be approved after it
    Given an approved BLANKET contract that ends on 2026-12-28
    And a release of 100 was created on 2026-12-28
    When I approve the release on 2026-12-29
    Then the release is "APPR"

  Scenario: An unapproved release does not consume the contract maximum
    Given an approved BLANKET contract with maximum 1000 and release cap 1000
    And the contract cannot exceed its maximum
    And a release of 600 is waiting approval
    When I approve a release of 500
    Then the release is "APPR"
    And the contract has committed cost 500
    And the contract has amount remaining 500
    And the 600 release is still "WAPPR"

  # Evidence: contract 1092 rev 1, PO 1135.
  Scenario: A release exactly at the single-release cap is approved
    Given an approved PURCHASE contract with maximum 150 and release cap 100
    And the contract cannot exceed its maximum
    When I approve a release of 100 with tax 6
    Then the release is "APPR"

  # Evidence: contract 1100, PO 1154 approved at the exact maximum while PO 1155 is APPR.
  Scenario: A release landing exactly on the contract maximum is approved
    Given an approved BLANKET contract with maximum 1000 and release cap 1000
    And the contract cannot exceed its maximum
    And a release of 500 is approved
    When I approve a release of 500
    Then the release is "APPR"
    And the contract has committed cost 1000
    And the contract has amount remaining 0
