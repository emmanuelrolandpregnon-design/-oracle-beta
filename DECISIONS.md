# Architecture decisions

## ADR-001 — Keep the first slice runnable without downloaded packages

**Status:** accepted for local build, revisit at the next foundation milestone. The empty workspace has Python 3.11 and Node 22 but no installed FastAPI/Next/PostgreSQL, Docker or browser. GitHub/npm/PyPI TLS requests failed. The first slice uses Python's standard library HTTP/SQLite stack and native browser Canvas/SVG. This yields a fully executable workflow and tests in the actual environment. It delays the requested Next.js/FastAPI/PostgreSQL stack and multi-user capability. [ROADMAP.md](ROADMAP.md) defines the migration gate.

## ADR-002 — Make the simulation core pure and seeded

**Status:** accepted. `oracle_sim` imports no web or storage modules. Generation uses a local seeded RNG; ticks use a stable seed/tick/agent/destination tie break. Ordered decisions and explicit model versions make snapshots and replay inspectable. The custom policy serves the constrained first model. Mesa remains a candidate for future adapter work after Python compatibility and domain fit are verified.

## ADR-003 — Persist whole state and checked snapshots locally

**Status:** accepted only for the first interactive cap of 500 agents. A world tick and operation audit commit transactionally to SQLite; snapshots store canonical JSON with SHA-256. This simplifies correct restoration and tests. Full JSON rewrites, in-row blobs and single-process locking limit scale. PostgreSQL metadata, independent workers and object-store snapshots are the specified migration.

## ADR-004 — Use a 2D sector map as the first explorer

**Status:** accepted. The world model is an abstract grid, so Canvas directly represents its sectors, stocks, density and agent positions. It avoids a geographic projection and 3D dependencies before either adds analytical value. A future 3D client must consume the same state contract and meet frame, GPU memory and fallback gates.

## ADR-005 — Exclude LLMs from agent ticks

**Status:** accepted. Decisions are rules with recorded state and reasons. Optional language understanding and analytical explanation belong behind validated application tools after the model and permissions are established. This bounds cost and preserves replay semantics.

## ADR-006 — Treat model metrics as abstract observations

**Status:** accepted. The survival model's stock, stress and energy have explicit model units. Charts cite tick and source; alerts state thresholds. No output is labeled GDP, real-world unemployment, causation or a calibrated forecast. New domain metrics require equations, units and validation cases before UI labels are added.

## ADR-007 — Deploy the first external beta as one protected service

**Status:** prepared, not publicly deployed. The existing Python HTTP process serves the client and runs the simulation worker, so a single Railway Free service with a 0.5 GB persistent volume can host it without splitting components or migrating SQLite. A shared HTTP Basic credential over provider HTTPS limits access to one invited test group; it does not provide personal accounts or tenant isolation. The Docker image copies only required source and the generated replay, and the process drops root privileges after making the volume writable. Local mode remains unchanged. Free-tier sleep suspends tick execution until a request wakes the service. The decision is documented in [docs/DEPLOYMENT_BETA.md](docs/DEPLOYMENT_BETA.md) and must be reviewed after actual hosted tests.

