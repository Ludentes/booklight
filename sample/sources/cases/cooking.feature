Feature: Cooking the borscht

  @P3:2–4 @p3-pot
  Scenario: The vegetables go in, in order
    Given the broth is boiling
    When the potatoes, the cabbage and the zazharka go in
    Then the borscht keeps its colour

  @P3:1
  Scenario: The broth comes back to the boil
    Then the pot boils before the vegetables go in
