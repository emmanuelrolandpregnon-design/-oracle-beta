# API reference

The implemented local API is versioned under `/api/v1`. Machine-readable [OpenAPI 3.1](/openapi.json) is served by the running application at `/openapi.json` from [`apps/api/openapi.py`](apps/api/openapi.py). All paths below are implemented; future route families are listed in [ROADMAP.md](ROADMAP.md).

## General contract

- Requests with bodies use `Content-Type: application/json` and a JSON object of at most 32 KB. Unknown configuration/command fields are rejected.
- Errors use `{"error":{"code":"VALIDATION_ERROR","message":"...","details":{"field":"..."}}}`. Codes include `AUTH_REQUIRED` (401 in invited beta), `VALIDATION_ERROR` (422), `NOT_FOUND` (404), `CONFLICT` (409), `INTEGRITY_ERROR` (409) and `INTERNAL_ERROR` (500).
- IDs for worlds/snapshots are UUIDv4 strings. Agent IDs are scoped to their world (`ag-00001`, etc.). A world lookup never returns an agent or snapshot belonging to another world.
- Local mode has no authentication. The invited beta requires HTTP Basic credentials on all pages and API routes except `/health`; it still has no per-user workspace authorization.
- Time is an integer simulation tick. UTC wall-clock timestamps describe storage operations only.

| Method | Path | Purpose / request | Response |
| --- | --- | --- | --- |
| GET | `/health` | Process and SQLite connection health | `status`, `storage`, `engine_version` |
| GET | `/api/v1/meta` | Templates, engine/model versions, metric definitions, current capabilities | Metadata object |
| GET | `/api/v1/worlds` | List persisted worlds | `items[]` summaries with last observation |
| POST | `/api/v1/worlds` | Validate configuration and generate world | 201, public world state |
| GET | `/api/v1/worlds/{world_id}` | Read latest authoritative state | Config, tiles, settlements, agent summaries, metrics, events, status, versions |
| GET | `/api/v1/worlds/{world_id}/agents?limit=50&offset=0&q=` | Search name/ID; `limit` 1–100 | `items`, `total`, `limit`, `offset` |
| GET | `/api/v1/worlds/{world_id}/agents/{agent_id}` | Read full agent profile | State and at most 64 decision records |
| POST | `/api/v1/worlds/{world_id}/start` | Start automatic ticking; `{}` | Updated world |
| POST | `/api/v1/worlds/{world_id}/resume` | Resume automatic ticking; `{}` | Updated world |
| POST | `/api/v1/worlds/{world_id}/pause` | Pause automatic ticking; `{}` | Updated world |
| POST | `/api/v1/worlds/{world_id}/step` | Advance while paused; `{"ticks":1}` (1–20) | Updated world; 409 if running |
| POST | `/api/v1/worlds/{world_id}/speed` | Set `{"ticks_per_second":2}`; allowed 0.5, 1, 2, 4, 8 | Updated world |
| GET | `/api/v1/worlds/{world_id}/snapshots` | List immutable checkpoints | Snapshot metadata array |
| POST | `/api/v1/worlds/{world_id}/snapshots` | Save `{"name":"Before drought"}` | 201, snapshot ID, tick, hash, version |
| POST | `/api/v1/worlds/{world_id}/snapshots/{snapshot_id}/restore` | Verify/restore; `{}` | Updated paused world; creates safety snapshot first |
| GET | `/api/v1/worlds/{world_id}/audit` | Recent control-operation records | `items[]` |

### World creation fields

`name` (3–60 characters) is required. Optional fields and defaults: `template` (`basin`, `island`, `frontier`), `seed` (41027, integer 1–2,147,483,647), `population` (120, 10–500 for interactive API), `width` (48, 24–80), `height` (32, 18–60), `water_abundance` (template default, 0.2–2), `fertility` (template default, 0.2–2), `regrowth_ticks` (template default, 2–15), `need_intensity` (template default, 0.5–2). The config returned by the API includes all resolved values.

Example request:

```json
{
  "name": "Ardent Basin",
  "template": "basin",
  "seed": 1771,
  "population": 120,
  "water_abundance": 1.25,
  "fertility": 1.2
}
```

The response includes the generated state, not a queued placeholder. A tick persists synchronously before the response returns. Automatic ticks use the local worker. Browser updates currently use polling; there is no WebSocket stream or long-running distributed job API yet.

### Observation provenance

The `metrics[]` series is ordered by tick and contains `population`, `food_stock`, `water_stock`, `mean_energy`, `stressed_agents`, `moves`, `forages`, `water_collections`. `/api/v1/meta` returns the definition and units of each metric. `agents[]` in a world response excludes histories to limit transfer; request a specific agent to see its recorded `goal`, `action`, `reason`, `before` and `after`. The browser does not generate model observations.

### Snapshot behavior

Snapshot metadata includes `content_hash` (SHA-256 of canonical state JSON) and `engine_version`. Restore checks hash, world ownership and version/state invariants. It saves the current state as a `Before restore · tick N` checkpoint, installs the chosen state and pauses it. Restoring a snapshot from another world returns 404.

