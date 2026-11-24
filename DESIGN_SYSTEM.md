# ORACLE design system

## Direction

ORACLE is an instrument for examining a model. The UI uses dark structural surfaces, precise typographic labels, high-density data regions and one cyan action/accent channel. The map and observations carry visual weight. Decorative cards, synthetic charts and unrelated motion are excluded.

Current implementation: [`apps/web/styles.css`](apps/web/styles.css) and [`apps/web/index.html`](apps/web/index.html). The portable immersive replay in [`apps/offline/immersive.css`](apps/offline/immersive.css) extends the same palette into a full-screen world stage. These tokens are framework independent and should be carried into the planned Next.js/Tailwind component layer.

## Foundations

| Role | Token / value | Use |
| --- | --- | --- |
| Application | `--bg: #0a0f15` | Main canvas |
| Navigation | `--sidebar: #0d131b` | Persistent workspace rail |
| Surface | `--surface: #111a23` | Panels and dialogs |
| Raised surface | `--surface-raised: #17222c` | Controls and context |
| Border | `--line: #273540` | Data panel structure |
| Primary text | `--text: #e6edef` | Labels and body |
| Secondary text | `--muted: #90a0a8` | Explanations |
| Quiet text | `--dim: #657780` | Metadata and axes |
| Action / selected | `--cyan: #55d9cf` | Primary buttons, selected layer, running state |
| Water series | `--blue: #7eb8e9` | Water line and layer |
| Food series | `--amber: #e2b77b` | Food line and layer |
| Warning | `--danger: #e18e82` | Death/need pressure |
| Recovery | `--success: #88c9a0` | Recovery state |

Typography uses a system sans stack for reading and a system monospace stack for ticks, seeds, units and axes. Headings use slightly tight tracking. Small uppercase labels are for instrument metadata only; long explanatory text stays in normal case. Values use tabular numbers.

Spacing is based on 4 px increments: 4/8/12/16/24/32. Panels have 6 px corners and 1 px borders. The main page uses 29 px desktop gutters. Surface hierarchy comes from color and rules rather than large shadows; dialogs alone use a deep shadow to separate them from the instrument.

## Components and states

| Component | Default / hover / active | Focus / disabled / loading / error / empty |
| --- | --- | --- |
| Primary command | Cyan fill; brighter on hover; active command reflects server state. | 2 px cyan focus outline; disabled lowers opacity and blocks action; submitting form disables the button and reports progress; errors appear in form or toast. |
| Secondary command | Raised charcoal with border; stronger border on hover; active use expressed by state or selected tab. | Same focus ring; disabled for invalid commands (for example manual step while running); busy state blocks duplicate writes; empty behavior is absent, not a fake click. |
| Navigation item | Quiet text; hover fills surface; active has selected surface and cyan icon. | Keyboard focus visible; unavailable domains render as plain planned labels rather than clickable controls. |
| Map layer | Quiet tab; hover lightens; active tab is cyan and `aria-pressed=true`. | Focus ring; selection absent until a sector is clicked; no fake heatmap values. |
| Data panel | Bordered surface, measured label and unit. | Loading boot state, explicit empty chart/agent/checkpoint state, error toast. Missing metrics never become zero without the model defining zero. |
| Form field | Dark input with bordered surface. | Focus border cyan; native validation and server validation; error message names invalid field. |
| Agent row | Compact register row; hover surface; selected state ties to inspector. | Row focus is visible; Enter/Space opens inspection; empty search result is explicit. |
| Modal | Focused task with concise fields and one primary commit. | Native dialog focus/escape; validation errors inline; busy submit disabled; backdrop separates context. |

The first slice is keyboard usable through native buttons, selects, inputs and dialogs. The Canvas can be focused and its sectors selected with arrow keys; the selected sector appears as text in the inspector. All agents are accessible through the register. Further audits should cover screen-reader announcement of live updates, contrast and table sorting semantics before public deployment.

## Data visualization

- Terrain colors encode biome; the legend lists the represented classes.
- Food/water/population layers derive from tile stocks or living agent count per sector. The layer scale is relative to sector capacity or current density, and the legend explicitly states low/high sector values.
- The resource trajectory displays two comparable **abstract resource-unit** stocks. Axes identify tick range and quantities; the chart note gives provenance and end-of-tick timing.
- Need-stress and low-water signals state their thresholds and counts. They are not presented as causal discoveries.
- Dead agents remain in the register for history, with a distinct status.

## Navigation and responsive behavior

The active navigation is Overview, World builder, Control room, World explorer, Agent observatory and Timeline & snapshots. The builder is a configuration dialog; the other views operate on the same selected world. All later product areas appear as noninteractive planned labels. The command dialog (`Cmd/Ctrl+K`) jumps to real views or actions. World selection persists locally in the browser.

Desktop layout uses a 238 px rail, a 69 px topbar, a large map and a telemetry column. At medium widths, telemetry becomes a row and the inspector stacks. Below 760 px, the rail becomes a dismissible drawer, panels stack and the map remains large enough for monitoring. Mobile supports stepping, status, map inspection, agent register and snapshots. It does not compress a future multi-panel research lab into a tiny screen.

## Design review gate

Before a new chart or module ships: define the question it answers, units, range, source and empty/error states; test a real sparse and dense dataset; check keyboard/reduced-motion behavior; and confirm it does not imply greater model validity than the equations support.

