# Roadmap

Status date: 2026-11-23. The first working vertical slice is implemented and verified locally. This file separates code that exists from planned product scope.

| Milestone | Status | Exit condition |
| --- | --- | --- |
| Phase 0: audit and direction | **Substantial, with research access limit** | Repository was empty; competitor matrix, open-source inventory, architecture, model and design docs exist. Exact package source clones were unavailable because outbound TLS/package access failed. Recheck versions and licenses before integration. |
| Phase 1: foundation | **Local foundation only** | Modular Python core, versioned local API, web instrument, SQLite transactions, backup utility, CI and automated tests run. Next.js, FastAPI, PostgreSQL, auth and production monitoring remain unbuilt. |
| Phase 2: first living world | **First model complete within stated scope** | Validated creation, seeded terrain/resources/agents, actual autonomous decisions, state changes, metrics, run/pause/step, inspection/history, checked snapshot/restore all work end to end. |
| Phase 3: autonomous behavior | Planned | Add explicit local interactions, bounded memory, social relationships and action explanations that reference recorded policy inputs. |
| Phase 4: economy and society | Planned | Introduce conserved inventory transfers, production/consumption, market clearing and documented inequality/network metrics; integrate with resource stress. |
| Phase 5: institutions and environment | Planned | Typed policies, budgets, environmental shocks and technology prerequisites with cross-domain validation scenarios. |
| Phase 6: timelines and experiments | Planned | Immutable branches from snapshots, repeated seeded runs, controlled comparisons, variance/intervals and failed-run reporting. |
| Phase 7: evidence-based analyst | Planned | Structured read tools, traceable observations, uncertainty labels, validation of proposed actions and permission checks. |
| Phase 8: advanced visualization | Planned | Rendered 3D and large spatial/network views only after 2D interaction, payload and frame benchmarks justify them; preserve Lite Mode. |
| Phase 9: scale and production | Planned | Auth/workspace isolation, PostgreSQL/object storage, independent workers, WebSocket streaming, backups, monitoring, deployment/load/security validation. |

## Next milestone: durable application foundation

1. Restore package access in a development environment and pin a tested Python/Node dependency set. Re-audit selected libraries from [the inventory](docs/OPEN_SOURCE_INVENTORY.md).
2. Keep the pure Python engine and current API contract tests. Move HTTP delivery to FastAPI/Pydantic with generated OpenAPI and typed errors. Move the first-slice browser instrument to Next.js/React/TypeScript while preserving its data provenance and interactions.
3. Add PostgreSQL migrations and workspace-scoped auth. Store world metadata/observations relationally and snapshots in object storage. Prove exact snapshot compatibility and recovery on migration.
4. Move automatic ticks to an authorized worker with durable leases, cancellation and bounded update streaming. Add concurrent-run and failure-restart tests.
5. Run browser/accessibility and weak-device performance tests before adding new domain simulation features.
6. Choose the licensing and third-party notice policy before distributing ORACLE outside the workspace.

The next simulation milestone after this foundation is **resource trade between agents with a balanced transfer ledger**. It should include a supply constraint, recorded counterparties, an explainable policy, a metric with units, invariant tests and a visible agent/economy view. This is a tractable bridge from individual survival to the broader economy without claiming a full market system prematurely.

