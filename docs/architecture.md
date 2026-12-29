# Architecture

From the outside to the inside, in the levels of the [C4 model](https://c4model.com). A change that makes one of these
diagrams wrong also changes the diagram, in the same pull request.

This is one part of EdgeSimPy.WEB. The whole system is in [EdgeSimPy.WEB.Sys](https://github.com/ArielMAJ/EdgeSimPy.WEB.Sys/blob/main/docs/architecture.md).

## 1. Context

```mermaid
flowchart LR
    orch["Orch"] -->|"what an account asks"| logger["Logger<br/><i>FastAPI, this repository</i>"]
    api["API, the simulator"] -->|"how each run goes"| logger
    logger --> database[("PostgreSQL")]
```

It keeps names, counts, status and summaries. The files stay in the storage, and only their paths are here. The code of
the algorithms is small, so it is in the database.

## 2. Components

```mermaid
flowchart TD
    request(["Request"]) --> dependencies["dependencies, rate_limits<br/><i>key, account, requests per minute</i>"]
    dependencies --> entrypoints["entrypoints<br/><i>one for each kind of thing</i>"]
    entrypoints --> things["ScenarioService<br/>RunService<br/>AlgorithmService"]
    entrypoints --> sharing["SharingService<br/><i>who sees what</i>"]
    entrypoints --> publication["PublicationService<br/><i>what waits for an admin</i>"]
    entrypoints --> admin["LimitsService, GrantService, PeopleService<br/><i>for admins</i>"]
    things --> sharing
    things --> quota["QuotaService<br/><i>can this account have one more?</i>"]
    quota --> admin
    things --> models["models<br/><i>SQLAlchemy</i>"]
    sharing --> models
    publication --> things
    publication --> sharing
    publication --> models
    admin --> models
    models --> database[("PostgreSQL")]
```

## 3. How a limit is kept

Many requests at the same time would all count the same number, and all pass. So the ones of an account wait for each
other in the database.

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant Logger
    participant Database as PostgreSQL
    A->>Logger: one more run
    B->>Logger: one more run
    Logger->>Database: lock of this account, for A
    Note over Logger,Database: B waits
    Logger->>Database: how many are there? Saves the one of A
    Note over Logger,Database: The lock ends with the transaction
    Logger->>Database: how many are there? Now it counts A
    Logger-->>B: refused, the limit was reached
```

## 4. Data

```mermaid
erDiagram
    accounts ||--o{ scenarios : owns
    accounts ||--o{ algorithms : owns
    accounts ||--o{ runs : owns
    accounts ||--o{ run_starts : "started"
    algorithms ||--|{ algorithm_versions : has
    algorithms ||--o{ publications : "asks for"
    scenarios ||--o{ runs : "is used by"
    algorithms |o--o{ runs : "is used by"
    shares }o--|| scenarios : "opens to an email"
    shares }o--|| algorithms : "opens to an email"
    shares }o--|| runs : "opens to an email"
```

- Only versions and publications have a key of the database to their algorithm. The other lines are ids that the services
  check, so that a run keeps making sense after its scenario is deleted.
- `algorithms.is_instant` is of the algorithm, and each run is answered with it. The first runs of the algorithms that come
  with the system have only their id, and are found by it.
- `limits` has each change of the limits of the system, and `grants` what an admin gave to an email.
- `run_starts` counts the runs of a day, also of the ones that were deleted.

## 5. From a change to production

```mermaid
flowchart LR
    branch["Branch"] -->|"pull request, tests"| dev
    dev -->|"release pull request, tests with the whole system"| main
    main --> vercel["Vercel"]
    main --> tag["Tag and GitHub release"]
```
