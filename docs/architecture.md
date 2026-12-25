# Architecture

From the outside to the inside, in the levels of the [C4 model](https://c4model.com). A change that makes one of these
diagrams wrong also changes the diagram, in the same pull request.

This is one part of EdgeSimPy.WEB. The whole system is in [EdgeSimPy.WEB.Sys](https://github.com/ArielMAJ/EdgeSimPy.WEB.Sys/blob/main/docs/architecture.md).

## 1. Context

```mermaid
flowchart LR
    orch["Orch"] -->|"run this, with links to its files"| api["API<br/><i>FastAPI and EdgeSimPy, this repository</i>"]
    api -->|"downloads the scenario, uploads the results"| storage[("Storage")]
    api -->|"running, finished or failed"| logger["Logger"]
    api -->|"code of people"| sandbox["Sandbox"]
```

It has no database, and knows nothing about who is running each simulation besides a number.

## 2. Components

```mermaid
flowchart TD
    request(["Request of Orch"]) --> entrypoints["entrypoints<br/><i>algorithms, check, runs</i>"]
    entrypoints --> checker["simulation/checker<br/><i>would this code run?</i>"]
    entrypoints --> runs["RunService<br/><i>how many at once, and for how long</i>"]
    runs --> reporter["RunReporter"]
    runs -->|"algorithms that come with it"| worker["simulation/worker<br/><i>a new process</i>"]
    runs -->|"algorithm of a person"| person["person_run<br/><i>moves the files, doubts the answer</i>"]
    person --> guest["simulation/guest<br/><i>inside the sandbox</i>"]
    worker --> simulate["simulation/simulate<br/><i>EdgeSimPy, and the recording</i>"]
    guest --> simulate
    reporter --> logger["Logger"]
    worker --> storage[("Storage")]
    person --> storage
```

Each simulation has a process of its own because EdgeSimPy keeps its state in globals, and two of them would mix.

## 3. How the code of a person runs

```mermaid
sequenceDiagram
    participant Orch
    participant API
    participant Logger
    participant Storage
    participant Sandbox
    Orch->>API: code, settings, links
    API->>Logger: it is running
    API->>Storage: downloads the scenario
    API->>Sandbox: scenario and code, and nothing else
    Note over Sandbox: No network, keys, addresses or links,<br/>with a limit of time and memory
    Sandbox-->>API: results
    Note over API: Checks the format and the size of everything
    API->>Storage: uploads the results
    API->>Logger: finished, with a summary
```

| | In your computer | Online |
| --- | --- | --- |
| Sandbox | A container without network | A virtual machine for each run, destroyed at the end |
| When Orch gets its answer | At once, and the run goes on | When the run ends |

## 4. From a change to production

```mermaid
flowchart LR
    branch["Branch"] -->|"pull request, tests"| dev
    dev -->|"release pull request, tests with the whole system"| main
    main --> vercel["Vercel"]
    main --> tag["Tag and GitHub release"]
```
