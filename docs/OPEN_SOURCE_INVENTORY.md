# Open-source inventory

Audit date: 2026-11-23. The required repositories were assessed for the first working slice and later milestones. Repository pages, indexed source files, documentation, examples and release pages were inspected through web research. The workspace cannot establish TLS connections to GitHub, npm or PyPI, so full clones, dependency resolution and local compatibility tests were unavailable. Versions below are **observed candidates**, not installed or pinned dependencies. The current running slice contains no copied third-party code or runtime package dependencies.

Decision terms: **select later** means a fit for a defined milestone after package and license verification; **defer** means no present requirement; **reject** means the candidate is inappropriate or unverified for this product. Before integration, recheck the exact release's license, changelog, dependency tree, security advisories and browser/Python compatibility, pin a version, and benchmark with ORACLE data.

## Simulation and remote visualization

### Mesa

| Field | Finding |
| --- | --- |
| Repository / license / version | [mesa/mesa](https://github.com/mesa/mesa) · Apache-2.0 · stable 3.5.0 and 4.0.0a0 development line observed in [PyPI history](https://pypi.org/project/Mesa/). |
| Purpose / selected components | Python agent-based modeling; consider AgentSet, discrete space and data collection for a later research adapter. None installed now. |
| Source, docs, example | [Model implementation](https://github.com/mesa/mesa/blob/main/mesa/model.py) owns agent registration, seeded RNG and execution; [overview and examples](https://github.com/mesa/mesa/blob/main/docs/overview.md) show `shuffle_do`, grids, `DataCollector` and batch runs. |
| Integration / modifications | Defer. Keep ORACLE's tick contracts and snapshot format independent; evaluate a Mesa-backed model through an adapter only if it removes model code without weakening reproducibility. No source modifications or copying. |
| Attribution | Apache-2.0 license and NOTICE obligations if distributed; preserve notices for any adapted code. |
| Activity, compatibility, limits, security | 3.x remains the documented stable line; 4.x is pre-release. Current documentation specifies Python ≥3.12, while this sandbox has 3.11. Mesa's useful general abstractions do not implement ORACLE's resource accounting or persistence. Review optional dependencies and any visualization server exposure before adoption. |
| Maintenance | Re-evaluate after Python upgrade; pin the tested 3.x minor and run seed/replay and profiling tests on representative worlds. |

### COBWEB Online

| Field | Finding |
| --- | --- |
| Repository / license / version | User-supplied [COBWEB-DEVELOPERS-2024/cobweb-online](https://github.com/COBWEB-DEVELOPERS-2024/cobweb-online). Exact repository, license, version and releases could **not be verified** in the available research results. |
| Purpose / selected components | Proposed browser/WebGPU agent simulation reference; none selected. |
| Source, docs, example | No verifiable source tree, official documentation or example for that exact URL was accessible. A [different COBWEB Java repository](https://github.com/COBWEB-DEVELOPERS-2024/COBWEB-main-current-version) describes a 2D agent/resource simulation; it is not evidence for the named browser project. |
| Integration / modifications | Reject for integration until the exact repository can be accessed and audited. No code copied. |
| Attribution | Unknown; license clearance is a hard prerequisite. |
| Activity, compatibility, limits, security | Maturity, WebGPU fallback, code provenance and maintenance are unknown. Treating the Java project as a substitute would be a category error. |
| Maintenance | Retry the URL or obtain a maintained upstream link, then audit source, license, tests and WebGL fallback before reconsidering. |

### Viser

| Field | Finding |
| --- | --- |
| Repository / license / version | [viser-project/viser](https://github.com/viser-project/viser) · Apache-2.0 · v1.1.1 observed in [releases](https://github.com/viser-project/viser/releases). |
| Purpose / selected components | Python-to-browser 3D scene and controls; no current component selected. |
| Source, docs, example | Repository contains `src/viser` and `examples`; [README](https://github.com/viser-project/viser/blob/main/README.md) describes scene primitives, camera and remote client; [client autobuild source](https://github.com/viser-project/viser/blob/main/src/viser/_client_autobuild.py) shows a separately bundled React/R3F client. |
| Integration / modifications | Defer as a research visualization companion; ORACLE's main web interface already owns navigation, permissions and map state. No modifications. |
| Attribution | Preserve Apache-2.0 notices if integrated. |
| Activity, compatibility, limits, security | Active releases include client render-on-demand and path traversal fixes. Remote WebSocket sessions add an auth and exposure boundary. Python scene commands are useful for notebooks but would create a second UI/runtime for the product. |
| Maintenance | Reassess for researcher export or remote inspection only; pin a release and test connection/auth behavior. |

## 3D rendering

### React Three Fiber

| Field | Finding |
| --- | --- |
| Repository / license / version | [pmndrs/react-three-fiber](https://github.com/pmndrs/react-three-fiber) · MIT · npm `@react-three/fiber` 9.8.2 observed. |
| Purpose / selected components | React renderer for Three.js; candidate `Canvas`, instanced geometry and on-demand frame loop for a later 3D explorer. |
| Source, docs, example | [Canvas source](https://github.com/pmndrs/react-three-fiber/blob/master/packages/fiber/src/web/Canvas.tsx) wires Three, pointer events, measurement and frame-loop controls; [package example](https://github.com/pmndrs/react-three-fiber/blob/master/packages/fiber/readme.md) shows scene composition and `useFrame`. |
| Integration / modifications | Select later for terrain/settlement visualization after 2D exploration and data transfer are measured. Render aggregated entities, not one detailed mesh per agent. No copied code. |
| Attribution | Keep MIT copyright and license in third-party notices. |
| Activity, compatibility, limits, security | Active 9.x releases. React, R3F and Three peer versions must be paired. Large scenes can exhaust browser GPU memory; pointer events and user-supplied asset loading require bounds and origin controls. |
| Maintenance | Pin a compatible React 19/R3F/Three set, benchmark frame time and memory, retain 2D fallback. |

### Drei

| Field | Finding |
| --- | --- |
| Repository / license / version | [pmndrs/drei](https://github.com/pmndrs/drei) · MIT · npm `@react-three/drei` 10.7.9 observed. |
| Purpose / selected components | Optional camera controls, helpers and loaders for R3F; only `CameraControls` or `OrbitControls` are plausible initial picks. |
| Source, docs, example | [OrbitControls source](https://github.com/pmndrs/drei/blob/master/src/core/OrbitControls.tsx) sits in the [core tree](https://github.com/pmndrs/drei/tree/master/src/core); [package README](https://github.com/pmndrs/drei) and component examples show camera lifecycle. |
| Integration / modifications | Defer with R3F. Import specific helpers if needed; keep simulation camera state separate from world state. No modifications. |
| Attribution | Preserve MIT notice. |
| Activity, compatibility, limits, security | Actively published, but the package has many dependencies. React 19/R3F v9/Three peer ranges matter. Asset loaders must reject untrusted URLs; broad helper imports and continuous animation can increase bundle and frame cost. |
| Maintenance | Recheck peer matrix and bundle analysis before adding any helper. |

### Three.js

| Field | Finding |
| --- | --- |
| Repository / license / version | [mrdoob/three.js](https://github.com/mrdoob/three.js) · [MIT](https://github.com/mrdoob/three.js/blob/master/LICENSE) · npm 0.187.0 observed. |
| Purpose / selected components | WebGL renderer, geometry and instancing for a later 3D view; none now. |
| Source, docs, example | Repository `src` and `examples`; [renderer source](https://github.com/mrdoob/three.js/blob/master/src/renderers/WebGLRenderer.js), [documentation](https://threejs.org/docs/) and [examples](https://threejs.org/examples/) define the rendering and asset patterns. |
| Integration / modifications | Select later as R3F peer. The engine will emit versioned 2D/3D scene data, never Three objects. No source modifications. |
| Attribution | Keep MIT notice. |
| Activity, compatibility, limits, security | Regular releases; WebGPU support exists but is not ORACLE's baseline. Geometry count, texture sizes, shader compilation and remote assets need explicit budgets. WebGL loss and weak devices require 2D fallback. |
| Maintenance | Pin a release with R3F, test WebGL fallback and GPU memory on target devices. |

## Geospatial and custom visualization

### deck.gl

| Field | Finding |
| --- | --- |
| Repository / license / version | [visgl/deck.gl](https://github.com/visgl/deck.gl) · MIT · v9.4 observed in [official release notes](https://github.com/visgl/deck.gl/blob/master/docs/whats-new.md). |
| Purpose / selected components | High-density spatial layers and aggregation; future candidate `GeoJsonLayer`, `ScatterplotLayer`, aggregation layers. |
| Source, docs, example | [GeoJSON layer source tree](https://github.com/visgl/deck.gl/tree/master/modules/layers/src/geojson-layer), [API example](https://deck.gl/docs/api-reference/layers/geojson-layer) and [WebGPU status](https://deck.gl/docs/developer-guide/webgpu). |
| Integration / modifications | Defer until world coordinates or dataset size justify a GPU layer. Present 2D grid uses Canvas and a few hundred agents. No modifications. |
| Attribution | Preserve MIT notice; basemap/data assets have separate terms. |
| Activity, compatibility, limits, security | Actively released; official docs say WebGPU is still in progress. GPU aggregation can improve large datasets but raises VRAM and fallback concerns. Validate user data and avoid arbitrary remote tile/style URLs. |
| Maintenance | Benchmark against Canvas using ORACLE's actual density layers; pin layer modules, keep CPU/WebGL path. |

### MapLibre GL JS

| Field | Finding |
| --- | --- |
| Repository / license / version | [maplibre/maplibre-gl-js](https://github.com/maplibre/maplibre-gl-js) · BSD-3-Clause · npm 6.19.0 observed. |
| Purpose / selected components | Vector-tile basemaps and interactive georeferenced maps; none for an abstract generated grid. |
| Source, docs, example | [Map source](https://github.com/maplibre/maplibre-gl-js/blob/main/src/ui/map.ts) shows camera, style and control lifecycle; [official examples](https://maplibre.org/maplibre-gl-js/docs/examples/) show layer/source usage. |
| Integration / modifications | Reject for the first model. Reconsider only if a world has real geographic coordinates and licensed tiles. No modifications. |
| Attribution | Retain BSD copyright/conditions/disclaimer; tile provider and style attribution are separate. |
| Activity, compatibility, limits, security | Actively published. Tile hosting, provider terms, worker/CSP configuration and external style URLs are real operational costs. An arbitrary sector grid gains little from geographic projection. |
| Maintenance | Audit tile licenses and CSP if a georeferenced mode is added. |

### D3.js

| Field | Finding |
| --- | --- |
| Repository / license / version | [d3/d3](https://github.com/d3/d3) · ISC · umbrella version 7.9.0 observed; modules version independently. |
| Purpose / selected components | Scales, shape, force and zoom primitives for bespoke analytical views; no current dependency. |
| Source, docs, example | The umbrella [source entry](https://github.com/d3/d3/blob/main/src/index.js) re-exports modules; [d3-scale package](https://github.com/d3/d3-scale/blob/main/package.json) and [examples](https://observablehq.com/@d3/gallery) show scale and chart patterns. |
| Integration / modifications | Defer until network or distribution charts need bespoke interaction. Import individual modules instead of the entire umbrella. No modifications. |
| Attribution | Preserve ISC copyright and permission notice. |
| Activity, compatibility, limits, security | D3 modules are maintained separately. SVG DOM count can dominate performance at large scale; prefer Canvas for dense points. Treat labels/tooltips as untrusted text. |
| Maintenance | Pin module versions, profile DOM and memory on representative data. |

## Interface foundation and motion

### shadcn/ui

| Field | Finding |
| --- | --- |
| Repository / license / version | [shadcn-ui/ui](https://github.com/shadcn-ui/ui) · MIT · CLI releases 4.x; copied components do not form one runtime version. |
| Purpose / selected components | Accessible, customizable primitives. Dialog, select, tooltip and table controls are candidates for a future React client. |
| Source, docs, example | [Registry source](https://github.com/shadcn-ui/ui/blob/main/apps/v4/registry/new-york-v4/ui/_registry.ts) lists per-component dependencies; [registry documentation](https://ui.shadcn.com/docs/registry/registry-item-json) explains source distribution. |
| Integration / modifications | Select later with Next.js. Copy only reviewed components and restyle with ORACLE tokens. Current no-dependency UI uses native controls. |
| Attribution | Preserve MIT notice for copied files and any Radix/base dependencies. |
| Activity, compatibility, limits, security | Active development. Registry components can pull in extra dependencies; component code becomes ORACLE-maintained. Audit dialog focus, keyboard behavior and source provenance before copying. |
| Maintenance | Pin registry commit per imported component; test accessibility and upgrades individually. |

### React Bits

| Field | Finding |
| --- | --- |
| Repository / license / version | [DavidHDev/react-bits](https://github.com/DavidHDev/react-bits) · [MIT + Commons Clause](https://github.com/DavidHDev/react-bits/blob/main/LICENSE.md) · source collection, no verified release version. |
| Purpose / selected components | Animated React components and backgrounds; none selected. |
| Source, docs, example | [Source tree](https://github.com/DavidHDev/react-bits/tree/main/src) has JS/TS variants and demos; [SplitText source](https://github.com/DavidHDev/react-bits/blob/main/src/ts-tailwind/TextAnimations/SplitText/SplitText.tsx) and its demo are representative. |
| Integration / modifications | Reject for this product. Motion should explain simulation state, and ORACLE does not need packaged decorative effects. No code copied. |
| Attribution | Commons Clause restricts resale/redistribution of components as components; commercial application use has specific conditions. Recheck exact terms if reconsidered. |
| Activity, compatibility, limits, security | Active project, but source collections are not a stability contract. Effects can increase motion/CPU use and distract from scientific data. This license is not plain MIT. |
| Maintenance | None planned. |

### Motion Primitives

| Field | Finding |
| --- | --- |
| Repository / license / version | [ibelick/motion-primitives](https://github.com/ibelick/motion-primitives) · MIT · unversioned beta source collection. |
| Purpose / selected components | Copyable state transitions and interaction patterns; no component selected now. |
| Source, docs, example | [Transition panel source](https://github.com/ibelick/motion-primitives/blob/main/components/core/transition-panel.tsx) uses `AnimatePresence` and keyed state; [README](https://github.com/ibelick/motion-primitives) identifies beta status and Tailwind/Motion stack. |
| Integration / modifications | Defer; implement small ORACLE-specific transitions directly through Motion when the React client exists. No modifications. |
| Attribution | Preserve MIT notice if source is copied. |
| Activity, compatibility, limits, security | Beta, significant changes expected. Check focus retention, reduced motion, mount/unmount churn and dependency versions. |
| Maintenance | Review exact component source and pin commit before any adoption. |

### Motion

| Field | Finding |
| --- | --- |
| Repository / license / version | [motiondivision/motion](https://github.com/motiondivision/motion) · MIT for `motion`/`motion/react` (Motion+ is separate) · npm 14.14.0 observed. |
| Purpose / selected components | State-driven UI transitions, panel changes and timeline motion in a future React client. |
| Source, docs, example | [MotionConfig source](https://github.com/motiondivision/motion/blob/main/packages/framer-motion/src/components/MotionConfig/index.tsx) shows inherited transitions and reduced-motion configuration; [official React documentation](https://motion.dev/docs/react) and [accessibility guide](https://motion.dev/docs/react-accessibility) define usage. |
| Integration / modifications | Select later. Use `motion/react` for small state changes; keep the simulation clock authoritative. Current UI uses restrained CSS transitions. No source modifications. |
| Attribution | Retain MIT license; do not mix free core with paid Motion+ source. |
| Activity, compatibility, limits, security | Active releases. Layout transitions and continuous animation can cause unnecessary rendering. Respect reduced motion, avoid injecting untrusted markup into animated tooltips. |
| Maintenance | Pin and profile chosen entry points; unit-test that animations follow actual state. |

## Charts and data grids

### Apache ECharts

| Field | Finding |
| --- | --- |
| Repository / license / version | [apache/echarts](https://github.com/apache/echarts) · Apache-2.0 · 6.1.0 observed in [official changelog](https://echarts.apache.org/en/changelog.html). |
| Purpose / selected components | Interactive analytical time series and distributions once the React client has more than the first two series. |
| Source, docs, example | [Line renderer source](https://github.com/apache/echarts/blob/master/src/chart/line/LineView.ts) handles coordinate, symbol, area and animation paths; [handbook](https://echarts.apache.org/handbook/en/get-started/) and [examples](https://echarts.apache.org/examples/en/index.html). |
| Integration / modifications | Select later. Current SVG chart is driven by recorded metric observations and needs no chart dependency. Import required chart modules, not all chart types. |
| Attribution | Keep Apache-2.0 license/NOTICE and marks guidance. |
| Activity, compatibility, limits, security | Active 6.x maintenance, including progressive rendering fixes. Large charts still need decimation and bounded series. Escape labels/tooltips and prevent user HTML injection. |
| Maintenance | Pin a tested 6.x release; check accessibility, export correctness, payload and render time. |

### TanStack Table

| Field | Finding |
| --- | --- |
| Repository / license / version | [TanStack/table](https://github.com/TanStack/table) · MIT · `@tanstack/table-core` 9.3.1 observed; verify React binding version before integration. |
| Purpose / selected components | Headless sort/filter/pagination and future server-side agent grids. |
| Source, docs, example | [Table core source](https://github.com/TanStack/table/blob/main/packages/table-core/src/core/table.ts) composes features and memoized columns; [vanilla docs](https://tanstack.com/table/latest/docs/vanilla) and [React examples](https://tanstack.com/table/latest/docs/framework/react/examples/basic) show configuration. |
| Integration / modifications | Defer until a larger agent register needs column controls or virtualization. Current ≤500-agent table uses real state and simple local sorting. |
| Attribution | Preserve MIT notice. |
| Activity, compatibility, limits, security | Actively published. Headless Table does not virtualize by itself; coordinate with virtual list and server pagination. Escape cell contents and bound export sizes. |
| Maintenance | Pin compatible `table-core`/React bindings and benchmark large data grids. |

## Current dependency decision

The first slice uses Python 3.11 standard library, browser Canvas/SVG and native controls. This is an environment-driven implementation choice: package registry TLS failures prevented installing or verifying Next.js, FastAPI, PostgreSQL drivers or the selected UI packages. The architecture keeps simulation rules independent of storage and HTTP adapters. A framework migration is a named milestone in [ROADMAP.md](../ROADMAP.md), not a claim that those frameworks are currently running.

