# First-slice execution evidence

Recorded 2026-11-23 against the running local HTTP process on port 8000 with a fresh `.oracle/preview.db`. The process seeded the labeled example **Kestrel Basin** from seed 41027, generated 120 agents and advanced the real model to tick 18.

The live HTTP workflow performed these operations in order:

| Operation | Observed result |
| --- | --- |
| `GET /api/v1/worlds/{id}` | Tick 18, 120 living agents, four recorded events (creation and action summaries). |
| `POST /snapshots` | Saved baseline checkpoint at tick 18. |
| `POST /resume` and waited 1.2 seconds | Status `running`; worker advanced world to tick 21. |
| `POST /pause` | Status `paused` at tick 21. |
| `GET /agents/ag-00001` | 21 actual decision records with policy reasons and before/after states. |
| `POST /snapshots/{id}/restore` | Restored tick 18, paused. |
| `GET /snapshots` | Two immutable checkpoints: selected baseline and automatic pre-restore safety checkpoint. |
| `GET /openapi.json` | OpenAPI version `3.1.0`. |

The automated suite subsequently passed 15 Python tests across engine, HTTP, persistence, checksum enforcement, local worker scheduling, example seeding, seed sweeps, online backup and portable replay exports. Node smoke checks rendered all five server UI views and exercised the immersive Canvas replay’s tick, metric, layer and camera controls from recorded Python state. [Raw benchmark data](benchmark-results.json) and [service measurements](service-benchmark.json) are committed beside this evidence. No browser automation or visual screenshot was used as a success criterion.

