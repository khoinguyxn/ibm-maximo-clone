Feature: Create a release
  A release is created waiting for approval against an active, release-enabled contract.

  Scenario: A release is created waiting for approval
    Given an approved BLANKET contract with maximum 1000 and release cap 500
    When I create a release of 100 with tax 6
    Then the response status is 201
    And the release is "WAPPR"
    And the release number is 1
    And the release has no approval time
    And the release pretax amount is "100,00 ₫"
    And the release tax is "6,00 ₫"

  Scenario: A second release on the same contract gets the next number
    Given an approved BLANKET contract with maximum 1000 and release cap 500
    And a release of 100 is waiting approval
    When I create another release of 50 with tax 0
    Then the response status is 201
    And the release number is 2

  Scenario: The first release on another contract starts at one
    Given an approved BLANKET contract with maximum 1000 and release cap 500
    And another approved BLANKET contract with maximum 1000 and release cap 500
    When I create a release of 100 with tax 0
    Then the response status is 201
    And the release number is 1

  Scenario: A release without a tax amount is rejected
    Given an approved BLANKET contract with maximum 1000 and release cap 500
    When I create a release with only a pretax amount of 100
    Then the response status is 422
    And the error code is "INVALID_INPUT"

  Scenario: Zero release amounts are accepted
    Given an approved BLANKET contract with maximum 1000 and release cap 500
    When I create a release of 0 with tax 0
    Then the response status is 201
    And the release is "WAPPR"
    And the release pretax amount is "0,00 ₫"
    And the release tax is "0,00 ₫"

  Scenario: A locale-formatted release amount is rejected
    Given an approved BLANKET contract with maximum 1000 and release cap 500
    When I create a release with pretax amount "500.000,00 ₫" and tax 0
    Then the response status is 422
    And the error code is "INVALID_INPUT"

  Scenario: A release above the storage range is rejected
    Given an approved BLANKET contract with maximum 1000 and release cap 500
    When I create a release of 10000000000.00 with tax 0
    Then the response status is 422
    And the error code is "INVALID_INPUT"

  Scenario: A release on an expired contract is rejected
    Given an approved BLANKET contract that ends on 2026-12-28
    And the service clock is "2026-12-29T09:00:00+07:00"
    When I create a release of 100 with tax 0
    Then the response status is 422
    And the error code is "BMXAA0775E"

  Scenario: A release on a not-started contract is rejected
    Given an approved BLANKET contract that starts on 2027-01-05
    And the service clock is "2026-12-31T09:00:00+07:00"
    When I create a release of 100 with tax 0
    Then the response status is 422
    And the error code is "BMXAA0767E"

  Scenario: A release on a price contract is not allowed
    Given an approved PRICE contract with maximum 1000 and release cap 500
    When I create a release of 100 with tax 0
    Then the response status is 422
    And the error code is "RELEASE_NOT_ALLOWED"

  Scenario: An expired price contract reports expiry before release routing
    Given an approved PRICE contract that ends on 2026-12-28
    And the service clock is "2026-12-29T09:00:00+07:00"
    When I create a release of 100 with tax 0
    Then the response status is 422
    And the error code is "BMXAA0775E"

  Scenario: Creating a release for an unknown contract returns not found
    When I create a release for a contract that does not exist
    Then the response status is 404
    And the error code is "NOT_FOUND"

  Scenario: The contract start instant is active
    Given an approved BLANKET contract that starts at "2026-12-31T00:00:00+07:00" and ends at "2027-01-01T00:00:00+07:00"
    And the service clock is "2026-12-31T00:00:00+07:00"
    When I create a release of 100 with tax 0
    Then the response status is 201

  Scenario: The contract end instant is expired
    Given an approved BLANKET contract that starts at "2026-12-31T00:00:00+07:00" and ends at "2027-01-01T00:00:00+07:00"
    When the service clock is "2027-01-01T00:00:00+07:00"
    And I create a release of 100 with tax 0
    Then the response status is 422
    And the error code is "BMXAA0775E"
