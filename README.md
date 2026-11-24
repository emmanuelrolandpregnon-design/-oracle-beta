# ORACLE

**A living-world simulation instrument.** Create a seeded artificial world, watch autonomous individuals make recorded decisions, inspect resource changes, and save or restore exact checkpoints.

This repository contains a **working first vertical slice** of ORACLE. It is a local research application with one documented survival/resource model. Economy, institutions, parallel timelines, experiments, 3D and AI analysis are planned, not represented as working features.

## Run locally

Requirements: Python 3.11 or newer. No downloaded packages, database server or build step are needed for the current slice.

```bash
bash scripts/run_local.sh --example
```

Open `http://127.0.0.1:8000`. `--example` creates one real, reproducible **Kestrel Basin** world at seed 41027, advances it 18 ticks and saves a baseline checkpoint if the database is empty. The example is explicitly labeled in the UI. It is persisted to `.oracle/oracle.db`; subsequent launches keep the same worlds. Omit `--example` for an empty workspace.

For a preview/server container, bind to all interfaces:

```bash
ORACLE_HOST=0.0.0.0 bash scripts/run_local.sh --example
```

The active views are Overview, Control room, World explorer, Agent observatory and Timeline & snapshots. Choose a template and initial conditions, generate a world, run/pause/step it, switch map layers, select a sector or agent, inspect its recorded reasons, and save/restore a checkpoint. The interface reads real API state; no chart or control is simulated in the browser.

### Invited external beta

The current application can run as one password-protected Python service with a persistent SQLite volume. The deployment plan and exact Railway Free setup are in [docs/DEPLOYMENT_BETA.md](docs/DEPLOYMENT_BETA.md). This workspace has **not** been published; no external URL has been verified. Local development keeps its existing unauthenticated behavior. The beta entrypoint requires a username, a password of at least 24 characters and a separate demonstration database.

### Portable recorded replay

If a hosted sandbox preview is unavailable, open [ORACLE_Immersif.html](ORACLE_Immersif.html). It is a self-contained French-language replay of 41 **actual Python-engine states**, with an animated relief map, moving agents, camera controls, timeline, resource layers and inspection. It requires no server or network. It is a recorded replay; world creation and new simulation runs remain in the full application. Regenerate it with `python3 scripts/export_immersive.py --output ORACLE_Immersif.html`. A simpler [2D archive](ORACLE_Apercu.html) remains available.

## Run the engine without the web application

```bash
PYTHONPATH=packages/simulation_core python3 -m oracle_sim.cli \
  --name "Island study" --template island --seed 73 \
  --population 100 --ticks 30 --output island-state.json
```

The CLI prints the latest metric observation and events. Same seed, configuration, model version and execution order reproduce the same simulated state. `island-state.json` is a complete local state export; it can be large.

## Verify and measure

```bash
PYTHONPATH=packages/simulation_core:. python3 -m unittest discover -s tests -v
node --check apps/web/app.js
node tests/frontend_smoke.cjs
python3 scripts/benchmark.py --output docs/benchmark-results.json
python3 scripts/benchmark_service.py
```

The current suite has 19 engine, HTTP, persistence, worker, backup, replay-export and beta-entrypoint tests. A [live HTTP workflow](docs/EXECUTION_EVIDENCE.md) verified the running worker, agent history and checkpoint restoration. The core was measured from 100 through 100,000 agents; only 10–500 are supported by the interactive API. See [TESTING.md](TESTING.md) and [PERFORMANCE.md](PERFORMANCE.md) for evidence and limits.

## Backup

```bash
python3 scripts/backup.py --db .oracle/oracle.db --output backups/oracle-backup.db
```

The utility performs a consistent online SQLite backup, verifies database integrity and reports a SHA-256 digest. It refuses to overwrite an existing backup. Recovery should be rehearsed by opening the backup at a separate path before replacing a working database.

## Layout

```text
apps/api/                 Local HTTP adapter, application service, OpenAPI
apps/web/                 Browser instrument, Canvas map, SVG chart, styles
packages/simulation_core/ Pure seeded simulation package
scripts/                  Local runner, backup and benchmark tools
tests/                    Engine, HTTP and persistence workflow tests
docs/                     Open-source audit, motion system, raw benchmark data
```

Major documents: [architecture](ARCHITECTURE.md), [simulation equations and limits](SIMULATION_MODEL.md), [data model](DATA_MODEL.md), [API](API_REFERENCE.md), [design system](DESIGN_SYSTEM.md), [competitive audit](COMPETITIVE_ANALYSIS.md), [open-source inventory](docs/OPEN_SOURCE_INVENTORY.md), [security](SECURITY.md), [roadmap](ROADMAP.md) and [decisions](DECISIONS.md).

## Current limits

The workspace was empty, and outbound package registry/GitHub TLS access failed during this build. Python 3.11, Node 22, SQLite and browser-native APIs were available; Docker, PostgreSQL, FastAPI, Next.js and a browser automation binary were not. The project therefore runs with a standard-library HTTP adapter and a browser-native client. The requested production stack is designed in [ARCHITECTURE.md](ARCHITECTURE.md) and is the next foundation milestone.

Local mode has no authentication. The invited beta adds one shared HTTP Basic credential but no tenant isolation; both modes should contain non-sensitive artificial worlds only. The model is deliberately simple and uncalibrated. It does not support real-world policy inference. Browser end-to-end, accessibility and frame-rate tests could not be executed in this sandbox; those gates remain open.

