Feature: Audit event database role
  The application role is append-only on audit events and cannot delete contracts or releases.

  Scenario: The application role cannot update or delete audit events
    Given one audit event exists
    When the application role tries to update an audit event
    Then the statement is rejected for insufficient privilege
    When the application role tries to delete an audit event
    Then the statement is rejected for insufficient privilege

  Scenario: The application role can insert and select audit events
    When the application role inserts an audit event and selects it
    Then the insert and select both succeed

  Scenario: The application role cannot delete contracts or releases
    Given one contract with one release exists
    When the application role tries to delete a contract
    Then the statement is rejected for insufficient privilege
    When the application role tries to delete a release
    Then the statement is rejected for insufficient privilege
