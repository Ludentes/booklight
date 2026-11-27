Feature: Making the broth

  @P2:1-2
  Scenario: The meat goes into cold water
    Given beef on the bone
    Then it starts in cold water and comes to the boil

  @P2:note @P2:3
  Scenario: The foam is skimmed off
    Then no foam is left on the broth

  @wip @P2:5
  Scenario: The broth is strained
    Then the broth is clear
