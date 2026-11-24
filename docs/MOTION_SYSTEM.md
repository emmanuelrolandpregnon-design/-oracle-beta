# Motion system

Motion in ORACLE communicates an action, state transition or loading condition. The simulation tick and persisted observations are authoritative; animation may interpolate their display but must never invent intermediate observations.

## Current implementation

| Interaction | Duration / method | Meaning |
| --- | --- | --- |
| Navigation, buttons and tabs | 150–160 ms CSS color/border transition | Confirms hover and selected state |
| Mobile navigation drawer | 220 ms CSS transform | Shows or dismisses navigation |
| Toast arrival | 200 ms opacity/vertical movement | Confirms a completed command or error |
| Loading indicator | 800 ms rotation while the first API load is pending | Indicates pending work, not percent complete |
| Map pan/zoom | Direct Canvas redraw from pointer input | Keeps spatial interaction responsive |
| World tick update | Canvas and SVG redraw from returned API state | Every marker and chart point represents a recorded tick |

The portable [immersive replay](../ORACLE_Immersif.html) adds a cinematic camera entry, smooth plan-to-relief projection, settlement/agent camera travel, moving agent marks and trails between adjacent recorded ticks, resource color transitions, event markers and measured-value emphasis. Its map reads 41 states produced by the Python engine. Agent positions between ticks are explicitly labeled visual interpolation, while numeric cards and chart points update only at recorded tick boundaries. The replay pauses animation when idle and honors reduced-motion preferences.

At normal playback speed, an agent transition lasts 900 ms; a layer change blends over 430 ms; the initial camera entry uses a short zoom and 950 ms title reveal. Camera focus eases toward the selected agent or settlement. On mobile, Canvas drawing is capped near 30 frames/s during playback. These timings affect presentation only and never advance the engine by themselves.

`prefers-reduced-motion: reduce` collapses CSS animation and transition durations. The client has no decorative particle field, synthetic market animation or unrelated hero loop.

## Planned React motion architecture

Motion's `motion/react` API is selected for a future Next.js client after dependencies can be installed and tested. Set `MotionConfig reducedMotion="user"` at the app root. Use CSS for simple hover/focus state and Motion only when keyed state or coordinated panel transitions need it. A camera transition must connect known world/sector coordinates and remain cancelable by user input. Timeline playback interpolation must label the actual discrete tick, never display a fabricated measured value.

| Hierarchy | Proposed timing | Rules |
| --- | --- | --- |
| Immediate command feedback | 80–120 ms | Button press, status mark; no layout shift |
| Local panel transition | 160–220 ms | Inspector and layer changes; preserve focus and scroll |
| Spatial camera transition | 250–420 ms | World-to-sector movement; cancel on drag or zoom |
| Timeline jump | 180–300 ms | Crossfade recorded state at a selected tick; update tick label atomically |
| Loading | Indeterminate only when duration unknown | Never use a fake percent bar |

Prefer opacity and transform over layout and filter animation. Avoid continuous rerender loops when the simulation is paused. Limit render work per animation frame and measure frame time on weak devices. WebGL scenes should render on demand when no visible state changes. Announce important state changes through accessible text independent of motion; disabled animation must preserve the same information.

GSAP, React Bits and Motion Primitives are not part of the first slice. A synchronized timeline library should be added only after an interaction requires it and it passes performance and reduced-motion checks.

