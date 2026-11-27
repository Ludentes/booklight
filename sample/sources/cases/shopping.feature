@P1:1
Feature: Buying the vegetables

  @P1:4 @P1:5
  Scenario: The cook buys and stores the vegetables
    Given the list for the day
    When the cook pays at the stall
    Then the vegetables are in the pantry below 8 °C

  @P1:3
  Scenario: Soft beetroot is refused
    Given the beetroot at the stall is soft
    Then the cook asks for firmer roots
