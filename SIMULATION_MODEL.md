# Simulation model: `survival-grid-1`

This document defines the model that runs in the first vertical slice. It is an illustrative agent/resource system, **not** a calibrated model of a real society or ecosystem.

## State, units and initialization

The world is a rectangular grid, normally 48 × 32 sectors. Each sector is sea or land. Land has a biome (`mountain`, `highland`, `river`, `forest`, `dryland`, `grassland`), an elevation index from 1 to 100, food capacity, freshwater capacity and current food/water stock. Capacity and stock use **abstract resource units**. Three settlements are selected from high-resource land with a minimum separation. Individuals begin within 6.5 sectors of their assigned settlement.

| Biome | Base food capacity | Base water capacity |
| --- | ---: | ---: |
| Mountain | 1 | 2 |
| Highland | 4 | 4 |
| River | 11 | 17 |
| Forest | 12 | 8 |
| Dryland | 3 | 2 |
| Grassland | 8 | 6 |

For each land sector, `food_capacity = max(1, round(base_food × fertility))` and `water_capacity = max(1, round(base_water × water_abundance))`. Initial stocks are capacity minus a seeded integer draw between zero and about one third of capacity. The same seed/configuration generates the same geography, settlements, stocks and agent states. Geography is a smooth deterministic trigonometric field with island, broad basin or fragmented frontier thresholds. The basin also has a meandering freshwater corridor. The three templates set genuinely different geography, fertility, water abundance, regrowth interval and need intensity; users can override the numeric values.

Each individual has an ID, location, assigned settlement, energy/hunger/thirst on a 0–100 model scale, carried food/water units, a selected goal, alive flag and a bounded decision history. Individuals begin with one food and one water unit as an **exogenous initial endowment**. This endowment is not withdrawn from sector stock; initial stock accounting should include this distinction.

## Tick equations

At the beginning of tick `t`, if `t mod regrowth_ticks = 0`, each land sector replenishes one unit of each resource where below capacity:

```text
food[t]  = min(food_capacity,  food[t−1]  + 1)
water[t] = min(water_capacity, water[t−1] + 1)
```

Other ticks leave stocks as they were before agents act. For every living agent, before selecting an action:

```text
hunger = min(100, hunger + round(7 × need_intensity))
thirst = min(100, thirst + round(9 × need_intensity))
energy = max(0, energy − 2)
```

Only one action is chosen per agent per tick. The ordered policy tests urgent water, urgent food, low energy, reserves and exploration. The exact branches and recorded reasons are in [`engine.py`](packages/simulation_core/oracle_sim/engine.py); the main thresholds are:

| Condition | Goal / action | State transition |
| --- | --- | --- |
| Thirst ≥48 and carried water >0 | Secure water / drink | Carried water −1, thirst −56 (floor 0) |
| Thirst ≥38 and local water >0 and carried water <3 | Secure water / collect | Sector water −1, carried water +1 |
| Thirst ≥38 and no carried water | Find water / move | Choose accessible adjacent land by water stock and stable seeded tie break; energy −3 |
| Hunger ≥54 and carried food >0 | Secure food / eat | Carried food −1, hunger −48 (floor 0), energy +9 (cap 100) |
| Hunger ≥42 and local food >0 and carried food <3 | Secure food / forage | Sector food −1, carried food +1 |
| Hunger ≥42 and no carried food | Find food / move | Choose adjacent land by food stock; energy −3 |
| Energy <28, or <64 after supply checks | Recover energy / rest | Energy +15 (cap 100) |
| Carried water or food <2 and local stock exists | Build reserve / collect | Same resource transfer as above |
| Otherwise | Explore nearby land / move | Choose adjacent land by the more urgent resource |

If no adjacent land exists, the move branch rests. The agent dies after its action if hunger or thirst reaches 100 or energy reaches zero. Deaths are permanent in this model. Agents do not reproduce. Contention is sequential: agents later in the tick see depleted stock. The first acting agent rotates with tick to avoid always favoring ID 1. This scheduler is deterministic, although it remains an assumption that affects results.

The decision record stores tick, selected goal, action, policy reason and before/after state. Its reason text reports tested variables and rule conditions; it is not a generated claim about an agent's private thoughts.

## Metric definitions

All metrics are recorded **after** regeneration and actions. The API exposes the same definitions.

| Metric | Definition | Unit |
| --- | --- | --- |
| Living population | Count of agents with `alive = true` | Agents |
| Food stock | Sum of `food` over all sectors | Abstract resource units |
| Water stock | Sum of `water` over all sectors | Abstract resource units |
| Mean energy | Arithmetic mean energy of living agents; 0 if none live | Model energy points |
| Need stress | Living agents with hunger ≥70 **or** thirst ≥70 | Agents |
| Movements | Count of move actions executed in this tick | Actions per tick |
| Foraging | Count of forage actions executed in this tick | Actions per tick |
| Water collections | Count of collect-water actions executed in this tick | Actions per tick |

The UI's `NEED PRESSURE` signal means at least 20% of living agents meet the need-stress definition. `LOW WATER STOCK` means total freshwater stock is below 20% of generated sector capacity. These are **descriptive threshold rules**, not discovered causes or statistically calibrated alerts.

Every fifth tick also records a summary of actual move, forage and water-collection counts. Individual actions remain in each agent's bounded decision history.

## Reproducibility and constraints

`engine_version`, `model_version`, `schema_version`, seed and tick are stored in each state/snapshot. Geography uses a local seeded RNG only during generation. Ticking uses a stable integer-mixing tie break, not global RNG state. A restored snapshot under the same engine/model version yields the same next ticks when no new commands intervene. Tests compare full canonical states after 60 ticks.

The model rejects negative stocks, stocks beyond capacity, duplicate agent IDs, agents at sea, needs outside 0–100 and a metric population/tick that disagrees with state. Histories retain 64 actions per agent, metrics 512 ticks and world events 200 entries. These caps limit memory but mean the in-process state alone is not a complete archival event history.

## Validation scenarios and limitations

Automated scenarios cover same-seed replay, template differences, a forced water collection with exact sector/agent transfer, scarcity without negative stocks, persistence and restoration. A dry frontier with high population can cause survival losses because of scarce local supply; this is an internal behavior check, not empirical validation.

The model has no calibrated climate, hydrology, demographics, households, markets, governance, social network, learning or technology. Sector stocks are simplified and regeneration is fixed rather than physically modeled. The sector grid has no real geographic projection or distance unit. Agent goals are immediate survival rules with one-sector perception. No statistical inference or real-world policy conclusion should be drawn from a single run. Those limits must be addressed with explicit equations, data and external validation before the product can support research claims.

