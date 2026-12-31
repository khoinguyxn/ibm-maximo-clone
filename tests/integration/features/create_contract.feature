Feature: Create a contract
  A contract is created already approved with explicit limits, release routing and a UTC validity window.

  Scenario: A valid blanket contract is created already approved
    Given a create contract request for a BLANKET contract with maximum 1000 and release cap 500 and a Vietnam window
    When I create the contract
    Then the response status is 201
    And the contract status is "APPR"
    And the contract has an id
    And the contract maximum is "1.000,00 ₫"
    And the release cap is "500,00 ₫"
    And the contract window is "2026-12-30T17:00:00Z" to "2026-12-31T17:00:00Z"
    And the contract offset is 420 minutes

  Scenario: Two contracts receive different ids
    Given a create contract request for a BLANKET contract with maximum 1000 and release cap 500
    When I create the contract
    And I create the contract again
    Then the two contracts have different ids

  Scenario: A blanket contract cannot disable release creation
    Given a create contract request for a BLANKET contract with release creation disabled
    When I create the contract
    Then the response status is 422
    And the error code is "INVALID_INPUT"

  Scenario: A price contract cannot enable release creation
    Given a create contract request for a PRICE contract with release creation enabled
    When I create the contract
    Then the response status is 422
    And the error code is "INVALID_INPUT"

  Scenario: A purchase contract with release creation enabled is accepted
    Given a create contract request for a PURCHASE contract with release creation enabled
    When I create the contract
    Then the response status is 201
    And the contract has release creation enabled

  Scenario: A purchase contract with release creation disabled is accepted
    Given a create contract request for a PURCHASE contract with release creation disabled
    When I create the contract
    Then the response status is 201
    And the contract has release creation disabled

  Scenario: A contract without a release cap is rejected
    Given a create contract request for a BLANKET contract without a release cap
    When I create the contract
    Then the response status is 422
    And the error code is "INVALID_INPUT"

  Scenario: A contract with a negative limit is rejected
    Given a create contract request for a BLANKET contract with maximum -1
    When I create the contract
    Then the response status is 422
    And the error code is "INVALID_INPUT"

  Scenario: A contract limit with three decimal places is rejected
    Given a create contract request for a BLANKET contract with release cap 100.001
    When I create the contract
    Then the response status is 422
    And the error code is "INVALID_INPUT"

  Scenario: A contract limit above the storage range is rejected
    Given a create contract request for a BLANKET contract with maximum 10000000000.00
    When I create the contract
    Then the response status is 422
    And the error code is "INVALID_INPUT"

  Scenario: A contract at the storage ceiling is accepted
    Given a create contract request for a PRICE contract with maximum 9999999999.99 and release cap 500
    When I create the contract
    Then the response status is 201
    And the contract maximum is "9.999.999.999,99 ₫"
    And the release cap is "500,00 ₫"

  Scenario: A contract with zero limits is accepted
    Given a create contract request for a PRICE contract with maximum 0 and release cap 0
    When I create the contract
    Then the response status is 201
    And the contract maximum is "0,00 ₫"
    And the release cap is "0,00 ₫"

  Scenario: A plain decimal string contract amount is accepted
    Given a create contract request for a BLANKET contract with maximum "1000.00"
    When I create the contract
    Then the response status is 201
    And the contract maximum is "1.000,00 ₫"

  Scenario: A locale-formatted contract amount is rejected
    Given a create contract request for a BLANKET contract with maximum "1.000,00 ₫"
    When I create the contract
    Then the response status is 422
    And the error code is "INVALID_INPUT"

  Scenario: A contract timestamp without an offset is rejected
    Given a create contract request for a BLANKET contract with naive timestamps
    When I create the contract
    Then the response status is 422
    And the error code is "INVALID_INPUT"

  Scenario: Contract timestamps with different offsets are rejected
    Given a create contract request for a BLANKET contract with start offset +07:00 and end offset +00:00
    When I create the contract
    Then the response status is 422
    And the error code is "INVALID_INPUT"

  Scenario: A contract window that does not end after it starts is rejected
    Given a create contract request for a BLANKET contract whose end equals its start
    When I create the contract
    Then the response status is 422
    And the error code is "INVALID_INPUT"

  Scenario: A half-hour offset is accepted
    Given a create contract request for a BLANKET contract with start offset +05:30 and end offset +05:30
    When I create the contract
    Then the response status is 201
    And the contract offset is 330 minutes

  Scenario: A contract offset with seconds is rejected
    Given a create contract request for a BLANKET contract with start offset +05:30:30 and end offset +05:30:30
    When I create the contract
    Then the response status is 422
    And the error code is "INVALID_INPUT"

  Scenario: A wrong-case contract type is rejected
    Given a create contract request for a BLANKET contract with type "blanket"
    When I create the contract
    Then the response status is 422
    And the error code is "INVALID_INPUT"

  Scenario: An unknown contract type is rejected
    Given a create contract request for a BLANKET contract with type "UNKNOWN"
    When I create the contract
    Then the response status is 422
    And the error code is "INVALID_INPUT"
