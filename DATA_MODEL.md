# Data model

## Implemented local schema

The first slice uses a SQLite development adapter. It stores canonical world JSON so the independent engine can be executed and checkpointed without an ORM or external service. This is intentionally a small local model, not the normalized production schema.

| Table | Fields and constraints | Index / lifecycle |
| --- | --- | --- |
| `worlds` | UUIDv4 text `id` primary key; `name`; canonical `state_json`; integer `tick`; `status ∈ {paused,running}`; integer `revision`; UTC `created_at`, `updated_at`. | `updated_at DESC`; inserted on world creation, updated atomically per tick/command. |
| `snapshots` | UUIDv4 text `id`; `world_id` FK; name; tick; engine version; SHA-256 content hash; immutable canonical state JSON; UTC creation time. | `(world_id,tick DESC)`; created by save or before restore; never updated. |
| `audit_log` | Integer ID; `world_id` FK; operation, tick, details JSON, UTC time. | `(world_id,id DESC)`; control operations recorded, automatic tick writes omitted to avoid a high-frequency audit flood. |

`worlds.state_json` contains `schema_version`, `engine_version`, `model_version`, configuration, seed, geography, settlements, agents, retained decision histories, metrics and events. `ag-xxxxx` and `st-x` identifiers are unique **within a world**. A snapshot hash covers the entire canonical JSON. SQLite foreign keys, WAL mode, busy timeout and a process lock are enabled. The service can reopen the database and resume worlds marked running.

Retention inside active state: 64 decisions per agent, 512 metric ticks, 200 world events. Old state data falls out of the active JSON; snapshots preserve what was retained when captured. There is no complete event-sourced archive yet. A full JSON rewrite per tick and in-row snapshot blobs are unsuitable for large multi-user worlds.

## Proposed PostgreSQL domain schema

This section is a design target; these tables and migrations **do not exist** yet. IDs should be UUIDs generated server-side. `workspace_id` on tenant-owned records supports enforced isolation. Every mutable row has timestamps and an optimistic version; run artifacts have explicit schema/model versions. Core indexes listed are minimum candidates and must be validated against real queries.

| Entity | Key fields and relationships | Constraint / likely index / lifecycle |
| --- | --- | --- |
| `User` | `id`, external auth subject, display name, status | Unique auth subject; disabled/active; no password stored if OIDC is used. |
| `Workspace` | `id`, owner user ID, name, status | Unique scoped slug; active/archived; membership table defines roles. |
| `World` | `id`, workspace ID, name, current configuration ID, status | Index `(workspace_id,updated_at)`; draft/ready/archived. |
| `WorldConfiguration` | `id`, world ID, revision, schema/model version, seed, validated JSON parameters | Unique `(world_id,revision)`; immutable after a run starts. |
| `Region` | `id`, world ID, parent region ID, geometry reference, climate | Index `(world_id,parent_region_id)` and spatial index if georeferenced. |
| `Settlement` | `id`, world/region IDs, coordinate, name, initial capacity | Index `(world_id,region_id)`; created at initialization, versioned through events. |
| `Resource` | `id`, world/region ID, kind, location, capacity, regeneration law | Valid kind and nonnegative capacity; state stock lives in run snapshots/deltas. |
| `Agent` | `id`, world ID, type, birth/death ticks, static attributes, current state projection | Index `(world_id,type)` and `(world_id,location)`; lifecycle recorded in run events. |
| `Organization` | `id`, world ID, kind, members/ownership references, capital rules | Index `(world_id,kind)`; formation/dissolution events. |
| `Institution` | `id`, world ID, jurisdiction, powers, budget account | Index `(world_id,jurisdiction)`; policy versions and audit trail. |
| `Relationship` | `id`, world ID, source entity, target entity, kind, valid tick range | FK to typed entity registry or constrained polymorphic reference; `(world_id,source,kind)` index. |
| `Memory` | `id`, world ID, holder entity, source event, content/provenance, decay law | Index `(world_id,holder,tick)`; bounded retention or archive. |
| `Technology` | `id`, world ID, prerequisite graph, resource costs, adoption rules | Unique `(world_id,code)`; discovered/adopted/retired. |
| `Market` | `id`, world ID, region, product ID, clearing rule | Index `(world_id,region,product_id)`; active/closed. |
| `Product` | `id`, world ID, unit, inputs, outputs, transport/storage rules | Unique `(world_id,code)`; definition versioned with model. |
| `Transaction` | `id`, run ID, tick, buyer/seller, product, quantity, price, ledger reference | Quantity/price nonnegative; `(run_id,tick)` index. A separate balanced `LedgerEntry` table is required for accounting. |
| `Event` | `id`, run ID, tick, type, target, validated payload, provenance | `(run_id,tick,id)` index; append only, typed schema per event. |
| `Simulation` | `id`, world ID, configuration ID, engine/model version | Defines a study; one-to-many runs. |
| `SimulationRun` | `id`, simulation ID, seed, status, worker lease, started/ended time | Index `(simulation_id,status)`; queued/running/paused/completed/failed/cancelled. |
| `SimulationSnapshot` | `id`, run ID, tick, object key, digest, schema/engine/model version, size | Unique `(run_id,tick,digest)`; immutable object, metadata in PostgreSQL. |
| `Timeline` | `id`, world ID, root run/snapshot ID, name | Index `(world_id,created_at)`; parent study container. |
| `TimelineBranch` | `id`, timeline ID, parent branch/snapshot ID, intervention spec, resulting run ID | Valid parent snapshot; immutable branch origin, execution status mutable. |
| `Experiment` | `id`, workspace/world ID, question, hypothesis, variables, controls, seed plan, measurement definitions | Versioned immutable protocol once launched. |
| `ExperimentRun` | `id`, experiment ID, simulation run ID, repetition, parameter set, status | Unique `(experiment_id,repetition,parameter_hash)`; retain failed runs. |
| `MetricDefinition` | `id`, model version, key, equation, unit, aggregation and provenance | Unique `(model_version,key)`; immutable after observations reference it. |
| `MetricObservation` | `run_id`, tick, definition ID, entity/region scope, numeric value, quality flag | Unique `(run_id,tick,definition_id,scope)`; partition by run/time, aggregate old high-frequency points. |
| `EmergenceDetection` | `id`, run ID, tick, rule/method version, observation refs, uncertainty, alternatives | Index `(run_id,tick,type)`; append only with retraction/supersession link. |
| `AIAnalysis` | `id`, workspace/run ID, request, tool-call refs, evidence refs, response, model version | Append only; label observed/calculated/hypothesis claims. |
| `AuditLog` | `id`, workspace ID, actor, operation, entity, before/after hashes, time | Append only, bounded retention and protected access. |

The relational schema should carry configuration and metadata, not every mutable agent field for every tick. Workers hold a bounded working state and write event batches, periodic snapshots and aggregated observations. Snapshot blobs/exports move to object storage with content-addressed names and checksum verification. Redis can coordinate leases or short-lived subscriptions when required; it is not authoritative state. A graph database is deferred until relationship queries show a measurable benefit over indexed PostgreSQL edges.

## Migration and validation policy

1. Introduce explicit PostgreSQL migrations before the first multi-user release. Never silently reinterpret a stored `model_version`.
2. Migrate metadata separately from simulation state blobs. A state migration must be versioned, reversible where possible, checked by hashes and tested on copied snapshots.
3. Enforce tenant scope in every SQL query and worker job. Database constraints are a second line of defense, not a replacement for authorization.
4. Keep metric equations/units versioned; do not combine incompatible observations in one chart or statistical estimate.
5. Define backup, restore and object orphan cleanup procedures before production deployment.

