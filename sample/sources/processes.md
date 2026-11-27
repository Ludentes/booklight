# The borscht book: processes

Five processes of a small kitchen that makes borscht. The content is invented.

## Scheme K. Kitchen layout

**Kitchen layout.** Where each step of the borscht happens, from the pantry to the pass; see Kitchen Safety Code, section 3 and section 7 for the cold and the hot ends.

![Kitchen layout](fig/kitchen-layout.svg)

The prep table sits between the pantry and the stove.

## Scheme S. Stove setup

**Stove setup.** How the big stove is connected; the gas and the hood are the kitchen's own installation.

![Stove setup](fig/stove-setup.svg)

## Process 1. Buying the vegetables

> The cook buys the vegetables for the day's borscht at the market stall in the morning,
> checks them and puts them in the pantry.

```mermaid
sequenceDiagram
    autonumber
    participant C as Cook
    participant M as Market stall
    participant P as Pantry
    Note over C,M: The list is written the evening before
    C->>M: Asks for beetroot, cabbage, carrots, onions and potatoes
    M-->>C: Weighs the vegetables and names the price
    alt the beetroot is soft
        C->>M: Refuses the beetroot and asks for firmer roots
    end
    C->>M: Pays
    C->>P: Puts the vegetables in the cool pantry
    Note over C,P: Root vegetables keep for a week in the cold
    C->>P: The vegetables wait for the broth, P2:1
```

## Process 2. Making the broth

**Scheme K before process 2.** The kitchen layout shows where the broth is made and which stove it uses.

> The cook makes a beef broth on the big stove; it simmers for two hours.

```mermaid
sequenceDiagram
    autonumber
    participant C as Cook
    participant S as Stove
    participant P as Pantry
    C->>P: Takes the beef on the bone and the vegetables
    C->>S: Puts the meat in cold water and brings it to the boil
    S-->>C: Foam rises, and the cook skims it off
    C->>S: Simmers for two hours with the lid ajar
    C->>C: Strains the broth and keeps the meat for P3:1
```

## Process 3. Cooking the borscht

> The cook turns the broth into borscht: vegetables in order, the zazharka last, then a rest.

```mermaid
sequenceDiagram
    autonumber
    participant C as Cook
    participant S as Stove
    participant T as Taster
    C->>S: Brings the broth back to the boil
    C->>S: Adds the potatoes, then the cabbage
    C->>S: Fries the zazharka of onion, carrot and beetroot in a separate pan
    C->>S: Adds the zazharka with a spoon of vinegar to keep the colour
    Note over C,S: The vinegar step differs in the implementation: the kitchen uses lemon juice
    S-->>T: Rests for twenty minutes off the heat [later]
    T->>C: Tastes and asks for more salt [not implemented]
    C->>T: Hands the pot to the hall, P4:1 [project]
```

**Pot sizes.** Which pot to use for how many portions; see House Recipe Book, card 2.

![Pot sizes](fig/f1-pot-sizes.svg)

The small pot is for a trial batch.

**Portions by pot.** How many bowls each pot gives.

| Pot | Litres | Bowls |
|---|---|---|
| Small | 3 | 8 |
| Large | 10 | 28 |

## Process 4. Serving

> The cook serves the borscht to the guests in warm bowls.

```mermaid
sequenceDiagram
    autonumber
    participant C as Cook
    participant G as Guest
    C->>G: Ladles the borscht into warm bowls
    C->>G: Adds a spoon of smetana and some dill
    G->>C: Asks for pampushky with garlic
```

## Process 5. Washing up

> At the end of the day the cook washes the pots.

```mermaid
sequenceDiagram
    autonumber
    participant C as Cook
    C->>C: Washes the pot and the ladle
    C->>C: Dries them and hangs them up
```
