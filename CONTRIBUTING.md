# Contributing

ORACLE is currently a local research slice. Changes should keep the simulation engine independent of HTTP, browser and storage adapters.

1. Read [ARCHITECTURE.md](ARCHITECTURE.md) and [SIMULATION_MODEL.md](SIMULATION_MODEL.md) before changing execution order or state.
2. For a new rule, define state ownership, equations/units, decision trace, invariants, version change and at least one integrated behavioral test. Update metric definitions and documentation together.
3. For a new API command, validate fields, enforce status rules, return the common error shape and add an HTTP workflow test. Preserve world scoping.
4. For a new visualization, show the actual source, tick, unit and empty/error state. Do not render synthetic observations as live data.
5. Run the commands in [TESTING.md](TESTING.md). Document any failure or unexecuted gate.
6. Review license/source/maintenance in [docs/OPEN_SOURCE_INVENTORY.md](docs/OPEN_SOURCE_INVENTORY.md) before adding a dependency. Pin a tested version and preserve notices.

Do not place secrets, personal data or licensed external datasets in the repository or generated demo world.

