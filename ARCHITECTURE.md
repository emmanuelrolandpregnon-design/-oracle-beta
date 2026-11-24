# Architecture

## What runs now

ORACLE's first vertical slice is a modular monolith. A deterministic Python simulation package has no HTTP, browser or database dependency. The local HTTP adapter serves a browser instrument and a versioned JSON API. SQLite persists exact world states and checked snapshots. One in-process worker advances running worlds. This is a **local research build**, not a multi-user production deployment.

```mermaid
flowchart LR
    Browser["Browser: Canvas map, SVG metrics, controls"] -->|"HTTP /api/v1"| HTTP["apps/api/server.py"]
    HTTP --> Service["WorldService"]
    Worker["Local tick thread"] --> Service
    Service --> Core["oracle_sim: config · geography · policy · metrics"]
    Service --> DB[("SQLite: worlds · snapshots · audit")]
    Core -. "No web/storage imports" .-> Service
```

| Boundary | Current ownership | Rule |
| --- | --- | --- |
| `packages/simulation_core/oracle_sim/config.py` | Versioned configuration, defaults and bounds | Templates change actual laws and stocks. |
| `geography.py` | 2D land, biome, resource capacity and settlement initialization | Given the same seed/configuration, geometry is the same. |
| `engine.py` | Agent state, policy, action execution, tick ordering and invariants | No network, database, wall clock or LLM calls. |
| `metrics.py` | Metric definitions and end-of-tick observations | Units are abstract model units, never real-world GDP or health claims. |
| `apps/api/service.py` | Transactions, persistence, snapshots, audit and worker scheduling | Serializes mutations; checks version and state before writing. |
| `apps/api/server.py` | HTTP contracts, input limits, errors and static file delivery | Contains no simulation decision rules. |
| `apps/web` | Presentation and user interaction | Map colors and charts derive from API observations; no agent decisions run in browser. |

### Execution model

One synchronous tick has the following order:

1. Advance the integer tick.
2. If due, regenerate one food and one water unit per land sector, each capped by that sector's capacity.
3. Rotate the first acting agent by tick number to reduce fixed-order advantage.
4. For each living agent: increase hunger and thirst, apply metabolic energy cost, perceive own supplies and current/adjacent sectors, select the first applicable rule, execute the action, then record before/after state and the rule reason.
5. Apply death conditions, count actions, compute metrics, and record threshold crossings.
6. Persist the whole resulting state in one database transaction.

Actions and resource changes are sequential and visible to later agents in that tick. After generation, policy tie breaks are a stable function of seed, tick, agent index and destination. No mutable RNG state is used while ticking. This supports exact replay for the same Python engine/model version and ordered execution. It does **not** promise identical results across future algorithm versions or alternate numeric backends.

### State and consistency

The world state owns config, tiles, settlements, agents, retained agent decision histories, metrics and events. It carries `schema_version`, `engine_version`, `model_version`, seed, tick, status and speed. Agents refer to settlement IDs. Every agent position must be on land. Stocks are nonnegative and cannot exceed tile capacity. IDs are unique. The latest metric tick and population must match state. `validate_state` runs on creation, before persistence and before restoration.

The local service uses SQLite `BEGIN IMMEDIATE`, a process lock and WAL mode. A world state write and its operation audit share one transaction. The worker ticks only worlds marked `running`; a restarted process resumes them. Manual stepping is allowed only when paused. UI polling reads the authoritative state approximately every 750 ms while running.

### Snapshot and timeline contract

`snapshots` contains an immutable JSON copy of the world and a SHA-256 digest. Restore verifies the digest, world ID, schema and engine/model version, first saves a safety snapshot of the current world, then installs the selected state as paused. Restoration replaces the active future; independent timeline branches and parallel experiments are not implemented yet. Agent decision history retains the last 64 actions per agent, metrics the last 512 ticks and events the last 200 entries; this is a deliberate first-slice retention bound.

## Production-oriented target

The development environment could not download packages or run PostgreSQL. The following is the intended migration architecture and has **not** been implemented:

```mermaid
flowchart LR
    Next["Next.js / React / TypeScript"] --> API["FastAPI / Pydantic /api/v1"]
    API --> PG[("PostgreSQL metadata + observations")]
    API --> Queue["Authorized run queue"]
    Queue --> Workers["Independent simulation workers"]
    Workers --> Objects[("Object storage: snapshots + exports")]
    Workers --> PG
    Workers --> Stream["WebSocket/SSE update gateway"]
    Stream --> Next
    Analyst["Evidence-based analyst"] -->|"Validated read tools"| API
```

The migration should preserve API semantics and simulation fixtures, not translate simulation rules into JavaScript. PostgreSQL becomes primary storage for users, workspaces, worlds, runs, snapshot metadata, metric definitions/observations and audit records. Large snapshot blobs move to object storage by content hash. Redis is justified only when a real queue or ephemeral coordination need appears. Run workers lease jobs, write checkpoints atomically and support cancellation. A client subscribes to bounded, versioned state deltas with backpressure; a full snapshot remains the recovery path.

### Proposed domain interfaces and ownership

These are contracts for future modules. Only the rows marked **implemented** exist in code.

| Module | State owner and proposed interface | Dependency / status |
| --- | --- | --- |
| World Core | `initialize(config, seed) -> WorldState`; `validate(state)` | Geography and version contracts · **implemented** |
| Agent Engine | `perceive(agent, world)`, `decide(perception)`, `apply(action)` | World/resources · basic rule agent **implemented** |
| Behavior Engine | Policy registry and explicit decision traces | Agent Engine · basic policy **implemented** |
| Memory Engine | Bounded memory records and retrieval | Agent Engine · planned |
| Social Engine | Relationships, interactions, migration | Agents and events · planned |
| Economic Engine | Inventories, transfers, markets and ledger | Agents/resources · planned |
| Political Engine | Institutions, policies, budgets | Economic/social domains · planned |
| Environment Engine | Stocks, regeneration and shocks | World core · basic resource regrowth **implemented** |
| Technology Engine | Research prerequisites, adoption and effects | Economy/social domains · planned |
| Event Engine | Validated trigger, target, duration and effect | World/core domains · simple state events **implemented** |
| Evolution Engine | Tick phase orchestrator | All active domains · basic scheduler **implemented** |
| Metrics Engine | Definitions, observations, units | State after each tick · **implemented** |
| Emergence Engine | Detection rule, evidence, uncertainty | Metric and event history · planned |
| Timeline Engine | Immutable snapshots, restore, replay, branches | World state/store · snapshot/restore **implemented**, branching planned |
| Experiment Engine | Controlled seeds, parameters, repeated runs | Timeline and metrics · planned |
| Oracle Intelligence | Read-only evidence tools, optional LLM | Versioned API and permissions · planned |

Adding a domain requires a state owner, input/output contract, execution phase, invariants, metric definitions, migration and integrated tests. Cross-domain mutations should be commands validated by the receiving owner, never arbitrary writes to another module's state.

### API and security direction

Current API routes are under `/api/v1`; exact contracts appear in [API_REFERENCE.md](API_REFERENCE.md). The future FastAPI adapter should generate OpenAPI from Pydantic request/response schemas, carry typed error contracts, idempotency keys for world creation and run commands, pagination, and WebSocket updates. Auth will be workspace scoped with owner/editor/viewer roles. Every lookup must include workspace ID. Worker jobs must carry signed authorization context. AI may call only an allowlisted read-tool layer; consequential scenario commands require a validated proposal and user confirmation.

The planned analyst tool registry gives each tool a version, typed input/output schema, required workspace role, cost bound and declared side-effect class. Read tools begin with `get_world_state`, `get_agent_profile`, `get_entity_history`, `get_economic_metrics` (only after the economic model exists), `get_event_timeline` and `analyze_emergence` (only after detectors exist). `compare_timelines`, `inspect_supply_chain` and `run_experiment` must wait for their respective validated domains. `run_experiment` is a write operation: the analyst first produces a structured proposal, the application validates variables/seeds/compute cost, and the user confirms before a scoped job is enqueued. Every returned claim must identify run, tick range, entity IDs, metric definition/version and evidence label (`OBSERVED`, `CALCULATED`, `ESTIMATED`, `HYPOTHESIS` or `INTERPRETATION`). No retrieved text or model-generated instruction may grant tool permissions or invent a missing observation.

Current server has a 32 KB JSON body limit, same-origin browser requests, HTML escaping in client content, strict route matching and a content security policy. It has **no authentication, authorization or workspace isolation** and should be used only with non-sensitive local research data. See [SECURITY.md](SECURITY.md).

### Scaling boundary

The first interactive API caps creation at 500 agents. Core-only benchmark scenarios reach 100,000 agents but are not evidence of an interactive capacity: JSON state transfer, per-agent histories, transactional writes and Canvas rendering have different costs. [PERFORMANCE.md](PERFORMANCE.md) records measurements and the gates for moving to columnar state, aggregated rendering, bounded streaming or a separate worker process.

