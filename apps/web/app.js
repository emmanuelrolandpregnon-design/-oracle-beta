/* ORACLE first-slice client. Every displayed observation comes from /api/v1. */
"use strict";

const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
const icon = (name, extra = "") => `<svg class="icon ${extra}" aria-hidden="true"><use href="#i-${name}"></use></svg>`;
const esc = (value) => String(value ?? "").replace(/[&<>"']/g, (char) => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
}[char]));
const num = (value) => new Intl.NumberFormat("en-US").format(value ?? 0);
const compact = (value) => new Intl.NumberFormat("en-US", { notation: "compact", maximumFractionDigits: 1 }).format(value ?? 0);
const tickLabel = (tick) => String(tick ?? 0).padStart(4, "0");
const titleCase = (value) => String(value).replaceAll("_", " ").replace(/\b\w/g, (match) => match.toUpperCase());

const state = {
  meta: null,
  worlds: [],
  world: null,
  view: "control",
  layer: "terrain",
  selectedTile: null,
  selectedAgentId: null,
  selectedAgent: null,
  snapshots: [],
  audit: [],
  agentQuery: "",
  agentPage: 0,
  sortKey: "id",
  sortDir: 1,
  zoom: 1,
  panX: 0,
  panY: 0,
  busy: false,
};
let mapResizeObserver = null;
let mapGeometry = null;
let lastPoll = 0;

const views = [
  { id: "overview", label: "Overview", icon: "grid", group: "WORKSPACE" },
  { id: "control", label: "Control room", icon: "pulse", group: "WORLD INSTRUMENTS" },
  { id: "explorer", label: "World explorer", icon: "map", group: "WORLD INSTRUMENTS" },
  { id: "agents", label: "Agent observatory", icon: "users", group: "WORLD INSTRUMENTS" },
  { id: "records", label: "Timeline & snapshots", icon: "clock", group: "WORLD INSTRUMENTS" },
];
const planned = [
  "Economy", "Society", "Institutions", "Environment", "Technology",
  "Emergence Observatory", "Experiment Lab", "Civilization Autopsy",
  "Oracle Intelligence", "Reports", "Settings",
];
const layerNames = {
  terrain: "Terrain",
  food: "Food stock",
  water: "Water stock",
  population: "Population",
};
const layerColors = {
  terrain: "#55d9cf", food: "#e0bc7d", water: "#7eb8e9", population: "#edcba2",
};

async function api(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
  });
  let data;
  try { data = await response.json(); }
  catch { throw new Error(`Unexpected server response (${response.status}).`); }
  if (!response.ok) throw new Error(data?.error?.message || `Request failed (${response.status}).`);
  return data;
}

function toast(message, kind = "success") {
  const box = document.createElement("div");
  box.className = `toast ${kind === "error" ? "error" : ""}`;
  box.textContent = message;
  $("#toast-stack").append(box);
  setTimeout(() => box.remove(), 4200);
}

function renderNav() {
  let group = "";
  let html = "";
  for (const view of views) {
    if (view.group !== group) {
      group = view.group;
      html += `<div class="nav-label">${group}</div>`;
    }
    html += `<button class="nav-item ${state.view === view.id ? "active" : ""}" data-view="${view.id}" type="button" ${!state.world && view.id !== "overview" ? "disabled" : ""}>
      ${icon(view.icon)}<span>${view.label}</span>${view.id === "records" && state.snapshots.length ? `<span class="nav-count">${state.snapshots.length}</span>` : ""}
    </button>`;
    if (view.id === "overview") {
      html += `<button class="nav-item" data-action="new-world" type="button">${icon("plus")}<span>World builder</span></button>`;
    }
  }
  html += `<div class="nav-separator"></div><div class="nav-label">PLANNED DOMAINS</div>`;
  html += planned.map((label) => `<div class="nav-planned"><span>${label}</span><span>PLANNED</span></div>`).join("");
  $("#side-nav").innerHTML = html;
}

function renderWorldSelect() {
  const select = $("#world-select");
  select.innerHTML = `<option value="">Select world</option>${state.worlds.map((world) =>
    `<option value="${esc(world.id)}">${esc(world.name)}</option>`).join("")}`;
  select.value = state.world?.id || "";
  $("#breadcrumb-world").textContent = state.world?.name || "Worlds";
  $("#breadcrumb-view").textContent = views.find((view) => view.id === state.view)?.label || "Overview";
}

async function loadWorlds(preferredId = null) {
  const result = await api("/api/v1/worlds");
  state.worlds = result.items;
  const stored = preferredId || localStorage.getItem("oracle-world-id");
  const chosen = state.worlds.find((world) => world.id === stored) || state.worlds[0];
  if (chosen) await selectWorld(chosen.id, false);
  else {
    state.world = null;
    state.view = "overview";
    render();
  }
}

async function selectWorld(worldId, renderAfter = true) {
  if (!worldId) return;
  state.world = await api(`/api/v1/worlds/${encodeURIComponent(worldId)}`);
  localStorage.setItem("oracle-world-id", worldId);
  state.selectedTile = null;
  state.selectedAgentId = null;
  state.selectedAgent = null;
  state.agentPage = 0;
  state.zoom = 1;
  state.panX = 0;
  state.panY = 0;
  await loadRecords();
  if (renderAfter) render();
}

async function loadRecords() {
  if (!state.world) return;
  const id = encodeURIComponent(state.world.id);
  const [snapshots, audit] = await Promise.all([
    api(`/api/v1/worlds/${id}/snapshots`),
    api(`/api/v1/worlds/${id}/audit`),
  ]);
  state.snapshots = snapshots.items;
  state.audit = audit.items;
}

async function loadAgent(agentId) {
  if (!state.world || !agentId) return;
  state.selectedAgent = await api(`/api/v1/worlds/${encodeURIComponent(state.world.id)}/agents/${encodeURIComponent(agentId)}`);
  state.selectedAgentId = agentId;
}

function setView(view) {
  if (!views.some((item) => item.id === view)) return;
  if (!state.world && view !== "overview") return;
  state.view = view;
  $("#app-shell").classList.remove("menu-open");
  render();
  $("#main").focus({ preventScroll: true });
  window.scrollTo({ top: 0, behavior: "instant" });
}

function render() {
  const searchWasFocused = document.activeElement?.id === "agent-search";
  const searchSelection = searchWasFocused ? document.activeElement.selectionStart : null;
  const scrollY = window.scrollY;
  if (mapResizeObserver) { mapResizeObserver.disconnect(); mapResizeObserver = null; }
  mapGeometry = null;
  renderNav();
  renderWorldSelect();
  const main = $("#main");
  if (!state.world && state.view !== "overview") state.view = "overview";
  main.innerHTML = {
    overview: renderOverview,
    control: renderControl,
    explorer: renderExplorer,
    agents: renderAgents,
    records: renderRecords,
  }[state.view]();
  const canvas = $("#world-canvas");
  if (canvas) setupMap(canvas);
  if (searchWasFocused) {
    const search = $("#agent-search");
    if (search) {
      search.focus({ preventScroll: true });
      if (searchSelection !== null) search.setSelectionRange(searchSelection, searchSelection);
    }
  }
  window.scrollTo(0, scrollY);
}

function header(eyebrow, heading, description, actions = "") {
  return `<div class="page-head"><div class="page-heading"><span class="eyebrow">${eyebrow}</span><h1>${heading}</h1><p>${description}</p></div>${actions ? `<div class="page-actions">${actions}</div>` : ""}</div>`;
}

function statusPill(world) {
  return `<span class="status-pill ${world.status}"><span class="status-dot"></span>${world.status}</span>`;
}

function renderOverview() {
  const world = state.world;
  if (!state.worlds.length) {
    return `<div class="page">${header("ORACLE / WORKSPACE", "Create a world. Observe what emerges.", "Your workspace has no worlds yet. Generate a seeded environment to begin the first study.")}
      <section class="panel empty-state"><div class="empty-icon">${icon("map")}</div><h2>No worlds in this workspace</h2><p>Start with an island, river basin or dry frontier. Each template changes geography and resource rules.</p><button class="button button-primary" data-action="new-world" type="button">${icon("plus")} Create your first world</button></section></div>`;
  }
  const latest = world?.metrics?.at(-1);
  return `<div class="page">
    ${header("ORACLE / WORKSPACE", "World archive", "Every world below is a persisted simulation with a recorded seed and model version.",
      `<button class="button button-primary" type="button" data-action="new-world">${icon("plus")} Create world</button>`)}
    <div class="overview-grid">
      <section class="panel"><div class="panel-head"><div><h2>My worlds</h2><p>${state.worlds.length} PERSISTED ${state.worlds.length === 1 ? "WORLD" : "WORLDS"}</p></div></div>
        <div class="catalog-list">${state.worlds.map((item) => `<button type="button" class="world-card ${item.id === world?.id ? "active" : ""}" data-world-id="${esc(item.id)}">
          <div class="world-card-icon">${icon("map")}</div><div><h3>${esc(item.name)}</h3><p>${esc(state.meta?.templates[item.template]?.label || item.template)} · SEED ${num(item.seed)}${item.origin === "example" ? " · EXAMPLE" : ""}</p></div>
          <div class="world-card-meta"><strong>TX ${tickLabel(item.tick)}</strong>${item.status.toUpperCase()}</div></button>`).join("")}</div>
      </section>
      <section class="panel"><div class="panel-head"><div><h2>Selected world</h2><p>${world ? esc(world.name.toUpperCase()) : "SELECT A WORLD"}</p></div><span class="panel-head-spacer"></span>${world ? statusPill(world) : ""}</div>
        ${world ? `<div class="summary-stats">
          <div class="summary-stat"><span>Living population</span><strong>${num(latest.population)}</strong><small>AGENTS</small></div>
          <div class="summary-stat"><span>Current tick</span><strong>${tickLabel(world.tick)}</strong><small>MODEL STEPS</small></div>
          <div class="summary-stat"><span>Food stock</span><strong>${compact(latest.food_stock)}</strong><small>RESOURCE UNITS</small></div>
          <div class="summary-stat"><span>Water stock</span><strong>${compact(latest.water_stock)}</strong><small>RESOURCE UNITS</small></div>
        </div><div class="records-note">Generated from seed ${num(world.config.seed)} with model ${esc(world.model_version)}. Values are direct end-of-tick observations.</div>` : ""}
      </section>
    </div>
    ${world ? `<div class="overview-bottom"><section class="panel"><div class="panel-head"><div><h2>Continue observing</h2><p>RETURN TO THE ACTIVE INSTRUMENT</p></div><span class="panel-head-spacer"></span><button class="text-link" data-view="control" type="button">Open control room ${icon("arrow")}</button></div>
      <div class="trajectory-body"><div class="chart-caption">${chartLegend()}<span>Last ${Math.min(world.metrics.length, 40)} recorded ticks</span></div><div class="chart-wrap">${lineChart(world.metrics)}</div></div>
      <div class="chart-note">Food and water stocks are the sum of units stored on land sectors. Source: simulation state, engine ${esc(world.engine_version)}.</div></section></div>` : ""}
  </div>`;
}

function metricDelta(world, key) {
  const observations = world.metrics;
  if (observations.length < 2) return `<span class="metric-change">BASELINE</span>`;
  const delta = +(observations.at(-1)[key] - observations.at(-2)[key]).toFixed(2);
  const sign = delta > 0 ? "+" : "";
  return `<span class="metric-change ${delta > 0 ? "up" : delta < 0 ? "down" : ""}">${sign}${num(delta)} / TICK</span>`;
}

function telemetryItem(world, key, label, unit, note) {
  const value = world.metrics.at(-1)[key];
  return `<div class="telemetry-item"><div class="telemetry-top"><span>${label}</span>${metricDelta(world, key)}</div>
    <div class="telemetry-value">${num(value)}<small>${unit}</small></div><div class="telemetry-bottom"><span>${note}</span><span>TX ${tickLabel(world.tick)}</span></div></div>`;
}

function pressureSignal(world) {
  const current = world.metrics.at(-1);
  const ratio = current.population ? current.stressed_agents / current.population : 0;
  const capacity = world.tiles.reduce((total, tile) => total + tile.water_capacity, 0);
  const waterRatio = capacity ? current.water_stock / capacity : 0;
  if (ratio >= .2) {
    return `<div class="telemetry-signal warning"><div class="signal-head">${icon("alert")} NEED PRESSURE</div><p>${num(current.stressed_agents)} of ${num(current.population)} living agents have hunger or thirst at least 70. Threshold: 20% of population.</p></div>`;
  }
  if (waterRatio < .2) {
    return `<div class="telemetry-signal warning"><div class="signal-head">${icon("alert")} LOW WATER STOCK</div><p>Freshwater stock is ${Math.round(waterRatio * 100)}% of generated sector capacity. Threshold: 20%.</p></div>`;
  }
  return `<div class="telemetry-signal"><div class="signal-head">${icon("target")} NO THRESHOLD SIGNAL</div><p>Need stress is ${Math.round(ratio * 100)}% of living agents. Water stock is ${Math.round(waterRatio * 100)}% of sector capacity.</p></div>`;
}

function renderControl() {
  const world = state.world;
  const land = world.tiles.filter((tile) => tile.biome !== "sea").length;
  const actions = `${statusPill(world)}${world.origin === "example" ? `<a class="button" href="/immersive" target="_blank" rel="noopener">${icon("map")} Immersive replay</a>` : ""}<button class="button" data-view="records" type="button">${icon("clock")} Checkpoints</button>`;
  return `<div class="page">
    ${header(`ACTIVE WORLD / ${world.origin === "example" ? "EXAMPLE SCENARIO" : "USER SCENARIO"} / SEED ${num(world.config.seed)}`, esc(world.name),
      `${esc(state.meta?.templates[world.config.template]?.label || world.config.template)} · ${num(land)} land sectors · ${num(world.config.population)} initial agents · ${esc(world.model_version)}`, actions)}
    <div class="control-strip">
      <button class="button button-primary primary-control" type="button" data-action="${world.status === "running" ? "pause" : "resume"}">${icon(world.status === "running" ? "pause" : "play")}${world.status === "running" ? "Pause" : "Run world"}</button>
      <button class="button" type="button" data-action="step" ${world.status === "running" ? "disabled" : ""}>${icon("step")} Step +1</button>
      <div class="control-separator"></div>
      <label class="speed-label">RATE <select id="speed-select" aria-label="Simulation speed">${[.5, 1, 2, 4, 8].map((value) => `<option value="${value}" ${world.speed === value ? "selected" : ""}>${value} tick${value === 1 ? "" : "s"}/s</option>`).join("")}</select></label>
      <span class="control-spacer"></span>
      <span class="control-note">${world.status === "running" ? "STATE WRITES AFTER EACH TICK" : "PAUSED · SAFE TO INSPECT"}</span>
      <div class="control-separator"></div>
      <button class="button button-quiet" type="button" data-action="snapshot">${icon("camera")} Save state</button>
      <div class="clock-block ${world.status}"><span>SIMULATION TICK</span><strong>${tickLabel(world.tick)}</strong></div>
    </div>
    <div class="instrument-grid">
      ${mapPanel(world)}
      <aside class="panel telemetry-panel"><div class="panel-head"><div><h2>World telemetry</h2><p>END-OF-TICK OBSERVATIONS</p></div><span class="live-tag">${world.status === "running" ? "LIVE" : "RECORDED"}</span></div>
        <div class="telemetry-list">
          ${telemetryItem(world, "population", "Living population", "agents", "Surviving individuals")}
          ${telemetryItem(world, "food_stock", "Food stock", "units", "Available on land")}
          ${telemetryItem(world, "water_stock", "Water stock", "units", "Available on land")}
          ${telemetryItem(world, "stressed_agents", "Need stress", "agents", "Hunger or thirst ≥ 70")}
        </div>${pressureSignal(world)}
      </aside>
    </div>
    <div class="lower-grid">
      <section class="panel"><div class="panel-head"><div><h2>Resource trajectory</h2><p>RECORDED STOCK / ${Math.min(world.metrics.length, 40)} TICKS</p></div><span class="panel-head-spacer"></span><span class="panel-kicker">SOURCE: WORLD STATE</span></div>
        <div class="trajectory-body"><div class="chart-caption">${chartLegend()}<span>Units: abstract resource units</span></div><div class="chart-wrap">${lineChart(world.metrics)}</div></div>
        <div class="chart-note">Each point is observed after agent actions and resource regrowth. Scale adjusts to the visible period.</div>
      </section>
      <section class="panel"><div class="panel-head"><div><h2>Event record</h2><p>RECENT WORLD AND CONTROL EVENTS</p></div><span class="panel-head-spacer"></span><button class="text-link" data-view="records" type="button">All records ${icon("arrow")}</button></div>
        <div class="event-list">${eventRows(world.events.slice(-6).reverse())}</div>
      </section>
    </div>
  </div>`;
}

function mapPanel(world, explorer = false) {
  const land = world.tiles.filter((tile) => tile.biome !== "sea").length;
  const layerTabs = Object.entries(layerNames).map(([id, label]) =>
    `<button class="layer-tab ${state.layer === id ? "active" : ""}" type="button" data-layer="${id}" aria-pressed="${state.layer === id}">${label}</button>`).join("");
  return `<section class="panel map-panel">
    <div class="panel-head"><div><h2>${explorer ? "World explorer" : "Geography & population"}</h2><p>2D SECTOR GRID / ${world.config.width} × ${world.config.height}</p></div><span class="panel-head-spacer"></span><div class="layer-tabs" role="group" aria-label="Map layer">${layerTabs}</div></div>
    <div class="map-shell"><canvas id="world-canvas" role="img" tabindex="0" aria-label="Interactive map of simulated terrain, resources and agents. Use arrow keys to select sectors."></canvas>
      <div class="map-top-label"><span>◉</span> ${esc(world.name.toUpperCase())} <span>/</span> ${esc(layerNames[state.layer].toUpperCase())}</div>
      <div class="map-zoom"><button class="icon-button" type="button" data-action="zoom-in" aria-label="Zoom in">${icon("plus")}</button><button class="icon-button" type="button" data-action="zoom-out" aria-label="Zoom out">${icon("minus")}</button><button class="icon-button" type="button" data-action="zoom-reset" aria-label="Reset map view">${icon("reset")}</button></div>
      <div class="map-scale">SECTOR GRID</div><div id="map-selection-container">${mapSelection()}</div>
    </div>
    <div class="map-footer">${mapLegend()}<span class="map-footer-spacer"></span><span>${num(land)} LAND SECTORS</span><button type="button" data-view="${explorer ? "agents" : "explorer"}">${explorer ? "Inspect agents" : "Open explorer"} ${icon("arrow")}</button></div>
  </section>`;
}

function mapLegend() {
  if (state.layer === "terrain") return [
    ["forest", "Forest"], ["grassland", "Grassland"], ["highland", "Highland"], ["river", "River"],
  ].map(([id, label]) => `<span class="legend-item"><span class="legend-swatch swatch-${id}"></span>${label}</span>`).join("");
  return `<span class="legend-item"><span class="legend-swatch swatch-low"></span>Low</span><span class="legend-item"><span class="legend-swatch swatch-${state.layer}"></span>High</span><span>${state.layer === "population" ? "LIVING AGENTS / SECTOR" : "SHARE OF SECTOR CAPACITY"}</span>`;
}

function mapSelection() {
  if (!state.selectedTile || !state.world) return "";
  const world = state.world;
  const tile = world.tiles[state.selectedTile.y * world.config.width + state.selectedTile.x];
  if (!tile) return "";
  const occupants = world.agents.filter((agent) => agent.alive && agent.x === tile.x && agent.y === tile.y);
  const selectedAgent = occupants.find((agent) => agent.id === state.selectedAgentId);
  return `<div class="map-selection"><div class="selection-title"><span>${selectedAgent ? esc(selectedAgent.name) : `Sector ${String(tile.x).padStart(2, "0")}:${String(tile.y).padStart(2, "0")}`}</span><button type="button" data-action="clear-selection" aria-label="Close selection">${icon("x", "small")}</button></div>
    <p>${titleCase(tile.biome)} · ${occupants.length} living ${occupants.length === 1 ? "agent" : "agents"} in sector</p>
    <div class="selection-values"><span>FOOD ${tile.food}/${tile.food_capacity}</span><span>WATER ${tile.water}/${tile.water_capacity}</span></div>
    ${selectedAgent ? `<button class="text-link" type="button" data-action="open-agent">Inspect decision history ${icon("arrow")}</button>` : occupants.length ? `<button class="text-link" type="button" data-agent-id="${esc(occupants[0].id)}">Select ${esc(occupants[0].name)} ${icon("arrow")}</button>` : ""}
  </div>`;
}

function chartLegend() {
  return `<span class="legend-item"><span class="legend-swatch swatch-food"></span>Food stock</span><span class="legend-item"><span class="legend-swatch swatch-water"></span>Water stock</span>`;
}

function lineChart(allMetrics) {
  const metrics = allMetrics.slice(-40);
  if (metrics.length < 2) return `<div class="empty-inline">No trajectory yet. Step or run the world to record the first observation.</div>`;
  const width = 650, height = 170, left = 45, right = 12, top = 8, bottom = 25;
  const values = metrics.flatMap((row) => [row.food_stock, row.water_stock]);
  let low = Math.min(...values), high = Math.max(...values);
  const pad = Math.max(1, (high - low) * .13);
  low = Math.max(0, low - pad);
  high += pad;
  const x = (index) => left + index * (width - left - right) / (metrics.length - 1);
  const y = (value) => top + (high - value) * (height - top - bottom) / (high - low);
  const grid = [0, 1, 2, 3].map((step) => {
    const value = low + (high - low) * (3 - step) / 3;
    const lineY = y(value);
    return `<line x1="${left}" y1="${lineY}" x2="${width-right}" y2="${lineY}" stroke="#2a3941" stroke-width="1" stroke-dasharray="3 5"/><text x="${left-7}" y="${lineY+3}" text-anchor="end" fill="#72848d" font-family="monospace" font-size="9">${compact(value)}</text>`;
  }).join("");
  const series = [
    ["food_stock", "#e2b77b"],
    ["water_stock", "#7eb8e9"],
  ].map(([key, color]) => {
    const path = metrics.map((row, index) => `${index ? "L" : "M"}${x(index).toFixed(2)} ${y(row[key]).toFixed(2)}`).join(" ");
    const last = metrics.at(-1);
    return `<path d="${path}" fill="none" stroke="${color}" stroke-width="2" vector-effect="non-scaling-stroke"/><circle cx="${x(metrics.length - 1)}" cy="${y(last[key])}" r="3.5" fill="${color}" stroke="#111a23" stroke-width="2"><title>${key.replace("_", " ")}: ${num(last[key])} at tick ${last.tick}</title></circle>`;
  }).join("");
  return `<svg viewBox="0 0 ${width} ${height}" preserveAspectRatio="none" role="img" aria-label="Food and water stock from tick ${metrics[0].tick} to tick ${metrics.at(-1).tick}">
    ${grid}<line x1="${left}" y1="${height-bottom}" x2="${width-right}" y2="${height-bottom}" stroke="#40515a"/>
    ${series}<text x="${left}" y="${height-6}" fill="#72848d" font-family="monospace" font-size="9">TX ${tickLabel(metrics[0].tick)}</text><text x="${width-right}" y="${height-6}" text-anchor="end" fill="#72848d" font-family="monospace" font-size="9">TX ${tickLabel(metrics.at(-1).tick)}</text>
  </svg>`;
}

function eventRows(events) {
  if (!events.length) return `<div class="empty-inline">No events have been recorded.</div>`;
  return events.map((event) => `<div class="event-row"><time>TX ${tickLabel(event.tick)}</time><span class="event-dot ${esc(event.type)}"></span><div><strong>${titleCase(event.type)}</strong><p>${esc(event.message)}</p></div></div>`).join("");
}

function renderExplorer() {
  const world = state.world;
  return `<div class="page">
    ${header(`WORLD EXPLORER / ${esc(world.name.toUpperCase())}`, "Read the terrain", "Select a sector to inspect its current resources and occupants. Layers show recorded state, not a basemap.",
      `<button class="button" type="button" data-view="control">${icon("pulse")} Control room</button>`)}
    <div class="explorer-grid">
      <aside class="panel layer-panel"><div class="panel-head"><div><h2>Layers</h2><p>STATE AT TX ${tickLabel(world.tick)}</p></div></div>
        ${Object.entries(layerNames).map(([id, label]) => `<button class="layer-option ${state.layer === id ? "active" : ""}" type="button" data-layer="${id}"><span class="layer-symbol layer-${id}"></span>${label}</button>`).join("")}
        <p class="layer-panel-note">Pan by dragging. Scroll to zoom. The grid is an abstract model coordinate system.</p>
      </aside>
      ${mapPanel(world, true)}
      <aside class="panel sector-panel"><div class="panel-head"><div><h2>Sector inspection</h2><p>CLICK A SECTOR ON THE MAP</p></div></div>${sectorDetails()}</aside>
    </div>
  </div>`;
}

function sectorDetails() {
  const world = state.world;
  if (!state.selectedTile) return `<div class="inspector-empty">${icon("target")}<strong>No sector selected</strong><p>Choose a cell on the map to inspect its biome, current resource stocks and living agents.</p></div>`;
  const tile = world.tiles[state.selectedTile.y * world.config.width + state.selectedTile.x];
  if (!tile) return "";
  const occupants = world.agents.filter((agent) => agent.alive && agent.x === tile.x && agent.y === tile.y);
  return `<div class="sector-body"><div><div class="sector-coordinate">${String(tile.x).padStart(2, "0")}:${String(tile.y).padStart(2, "0")}</div><div class="sector-biome">${titleCase(tile.biome)}</div></div>
    <div class="sector-grid"><div class="sector-row"><span>Elevation</span><strong>${tile.elevation} / 100</strong></div><div class="sector-row"><span>Food stock</span><strong>${tile.food} / ${tile.food_capacity}</strong></div><div class="sector-row"><span>Water stock</span><strong>${tile.water} / ${tile.water_capacity}</strong></div></div>
    <div class="sector-occupants"><h3>Living agents · ${occupants.length}</h3>${occupants.slice(0, 7).map((agent) => `<button type="button" class="occupant-link" data-agent-id="${esc(agent.id)}">${esc(agent.name)} →</button>`).join("") || `<p class="muted">No agents in this sector.</p>`}${occupants.length > 7 ? `<p class="muted">+ ${occupants.length - 7} more</p>` : ""}</div></div>`;
}

function sortedAgents() {
  let agents = state.world.agents;
  const query = state.agentQuery.trim().toLowerCase();
  if (query) agents = agents.filter((agent) => agent.name.toLowerCase().includes(query) || agent.id.toLowerCase().includes(query));
  return [...agents].sort((a, b) => {
    const av = a[state.sortKey], bv = b[state.sortKey];
    const comparison = typeof av === "number" ? av - bv : String(av).localeCompare(String(bv));
    return (comparison || a.id.localeCompare(b.id)) * state.sortDir;
  });
}

function agentRows(agents) {
  if (!agents.length) return `<tr><td colspan="8" class="empty-inline">No agents match this search.</td></tr>`;
  return agents.map((agent) => `<tr data-agent-id="${esc(agent.id)}" tabindex="0" aria-label="Inspect ${esc(agent.name)}" class="${state.selectedAgentId === agent.id ? "selected" : ""}">
    <td><strong>${esc(agent.name)}</strong><span class="agent-id">${esc(agent.id)}</span></td>
    <td class="mono">${String(agent.x).padStart(2, "0")}:${String(agent.y).padStart(2, "0")}</td>
    <td>${agent.alive ? esc(agent.goal) : `<span class="status-dead">Deceased</span>`}</td>
    <td class="mono">${agent.energy}</td><td class="mono ${agent.hunger >= 70 ? "need-high" : ""}">${agent.hunger}</td>
    <td class="mono ${agent.thirst >= 70 ? "need-high" : ""}">${agent.thirst}</td>
    <td class="mono">${agent.food} / ${agent.water}</td><td>${titleCase(agent.last_action)}</td>
  </tr>`).join("");
}

function renderAgents() {
  const world = state.world;
  const agents = sortedAgents();
  const perPage = 40;
  const pages = Math.max(1, Math.ceil(agents.length / perPage));
  state.agentPage = Math.min(state.agentPage, pages - 1);
  const shown = agents.slice(state.agentPage * perPage, (state.agentPage + 1) * perPage);
  return `<div class="page">
    ${header(`AGENT OBSERVATORY / ${esc(world.name.toUpperCase())}`, "Individual lives, recorded",
      "Inspect an agent’s needs, supplies, chosen goal and actual decision history. Policies are rules, not inferred thoughts.",
      `<button class="button" data-view="explorer" type="button">${icon("map")} Locate on map</button>`)}
    <div class="agents-grid">
      <section class="panel"><div class="panel-head"><div><h2>Population register</h2><p>${num(world.agents.length)} INITIAL AGENTS · ${num(world.metrics.at(-1).population)} LIVING</p></div><span class="panel-head-spacer"></span><span class="panel-kicker">TX ${tickLabel(world.tick)}</span></div>
        <div class="table-tools"><label class="table-search">${icon("search")}<input id="agent-search" type="search" placeholder="Search by name or ID" value="${esc(state.agentQuery)}" aria-label="Search agents"></label><span id="agent-count">${num(agents.length)} MATCHES</span></div>
        <div class="table-scroll"><table class="agent-table"><thead><tr>
          <th><button type="button" data-sort="name">Agent</button></th><th>Sector</th><th>Current goal</th>
          <th><button type="button" data-sort="energy">Energy</button></th><th><button type="button" data-sort="hunger">Hunger</button></th>
          <th><button type="button" data-sort="thirst">Thirst</button></th><th>F / W</th><th>Last action</th>
        </tr></thead><tbody id="agent-table-body">${agentRows(shown)}</tbody></table></div>
        <div class="table-footer"><span id="agent-range">${agents.length ? `${state.agentPage * perPage + 1}–${Math.min((state.agentPage + 1) * perPage, agents.length)} of ${num(agents.length)}` : "0 of 0"} agents</span>
          <div class="pagination"><button data-action="agent-prev" type="button" ${state.agentPage === 0 ? "disabled" : ""}>Previous</button><span>${state.agentPage + 1} / ${pages}</span><button data-action="agent-next" type="button" ${state.agentPage >= pages - 1 ? "disabled" : ""}>Next</button></div></div>
      </section>
      <aside class="panel inspector" id="agent-inspector">${agentInspector()}</aside>
    </div>
  </div>`;
}

function needBar(label, value) {
  const kind = label.toLowerCase();
  const alert = (kind === "energy" && value <= 25) || (kind !== "energy" && value >= 70);
  return `<div class="need-row"><span>${label}</span><progress class="need-progress ${kind} ${alert ? "alert" : ""}" value="${Math.min(100, value)}" max="100" aria-label="${label} ${value} of 100"></progress><strong>${value}</strong></div>`;
}

function agentInspector() {
  const agent = state.selectedAgent;
  if (!agent) return `<div class="inspector-empty">${icon("users")}<strong>Select an agent</strong><p>Choose a row to inspect its state and the rule that led to each recorded action.</p></div>`;
  const history = [...agent.history].reverse().slice(0, 10);
  return `<div class="inspector-head"><div class="avatar">${esc(agent.name.split(" ").map((part) => part[0]).join(""))}</div><h2>${esc(agent.name)}</h2><p>${esc(agent.id)} · SECTOR ${String(agent.x).padStart(2, "0")}:${String(agent.y).padStart(2, "0")} · ${agent.alive ? "LIVING" : "DECEASED"}</p></div>
    <div class="inspector-section"><h3>Current objective</h3><div class="objective">${esc(agent.goal)}</div></div>
    <div class="inspector-section"><h3>Internal state / 0–100 model points</h3>
      ${needBar("Energy", agent.energy)}${needBar("Hunger", agent.hunger)}${needBar("Thirst", agent.thirst)}</div>
    <div class="inspector-section"><h3>Carried supplies</h3><div class="supply-row"><div class="supply-box"><span>FOOD UNITS</span><strong>${agent.food}</strong></div><div class="supply-box"><span>WATER UNITS</span><strong>${agent.water}</strong></div></div></div>
    <div class="inspector-section"><h3>Decision trace · latest ${history.length}</h3><div class="decision-list">${history.map((decision) => `<div class="decision"><div><time>TX ${tickLabel(decision.tick)}</time><strong>${titleCase(decision.action)}</strong></div><p>${esc(decision.reason)}</p></div>`).join("") || `<div class="empty-inline">No actions have been recorded. Advance the simulation.</div>`}</div></div>`;
}

function updateAgentTable() {
  if (state.view !== "agents") return;
  const agents = sortedAgents();
  const perPage = 40;
  const pages = Math.max(1, Math.ceil(agents.length / perPage));
  state.agentPage = Math.min(state.agentPage, pages - 1);
  $("#agent-table-body").innerHTML = agentRows(agents.slice(state.agentPage * perPage, (state.agentPage + 1) * perPage));
  $("#agent-count").textContent = `${num(agents.length)} MATCHES`;
  $("#agent-range").textContent = agents.length ? `${state.agentPage * perPage + 1}–${Math.min((state.agentPage + 1) * perPage, agents.length)} of ${num(agents.length)} agents` : "0 of 0 agents";
  $(".pagination").innerHTML = `<button data-action="agent-prev" type="button" ${state.agentPage === 0 ? "disabled" : ""}>Previous</button><span>${state.agentPage + 1} / ${pages}</span><button data-action="agent-next" type="button" ${state.agentPage >= pages - 1 ? "disabled" : ""}>Next</button>`;
}

function renderRecords() {
  const world = state.world;
  return `<div class="page">
    ${header(`TIMELINE / ${esc(world.name.toUpperCase())}`, "Checkpoints & operations",
      "Save a precise state and restore it later. Restoring creates a safety checkpoint of the current state first.",
      `<button class="button button-primary" type="button" data-action="snapshot">${icon("camera")} Save checkpoint</button>`)}
    <div class="records-grid">
      <section class="panel"><div class="panel-head"><div><h2>Saved checkpoints</h2><p>${num(state.snapshots.length)} IMMUTABLE SNAPSHOTS</p></div><span class="panel-head-spacer"></span><span class="panel-kicker">CURRENT TX ${tickLabel(world.tick)}</span></div>
        ${state.snapshots.length ? `<div class="snapshot-list">${state.snapshots.map((snapshot) => `<div class="snapshot-row"><div class="snapshot-icon">${icon("database")}</div><div><strong>${esc(snapshot.name)}</strong><span>TX ${tickLabel(snapshot.tick)} · ${esc(snapshot.engine_version)} · SHA256 ${esc(snapshot.content_hash.slice(0, 8))}</span></div><button class="button" type="button" data-snapshot-id="${esc(snapshot.id)}">Restore</button></div>`).join("")}</div>` : `<div class="empty-state compact"><div class="empty-icon">${icon("camera")}</div><h2>No checkpoints yet</h2><p>Save the world at its current tick to create a restorable state.</p></div>`}
        <div class="records-note">Snapshots contain the world configuration, resources, agents, retained histories, observations and model versions. The SHA-256 digest is checked before restoration.</div>
      </section>
      <section class="panel"><div class="panel-head"><div><h2>Operation audit</h2><p>RECENT COMMANDS</p></div></div>
        <div class="audit-list">${state.audit.length ? state.audit.slice(0, 20).map((item) => `<div class="audit-row"><strong>${titleCase(item.operation)}</strong><span>TX ${tickLabel(item.tick)} · ${esc(item.created_at.replace("T", " ").slice(0, 19))} UTC</span></div>`).join("") : `<div class="empty-inline">No operations recorded.</div>`}</div>
      </section>
    </div>
  </div>`;
}

function mapColor(tile, layer, density, maxDensity) {
  if (tile.biome === "sea") return "#102c37";
  if (layer === "terrain") return ({
    mountain: "#858982", highland: "#747565", river: "#3f7a83",
    forest: "#305d4d", dryland: "#836e52", grassland: "#587359",
  })[tile.biome] || "#415e59";
  const value = layer === "food" ? tile.food / Math.max(1, tile.food_capacity)
    : layer === "water" ? tile.water / Math.max(1, tile.water_capacity)
      : density / Math.max(1, maxDensity);
  const base = [27, 45, 51];
  const peak = layer === "food" ? [226, 183, 123] : layer === "water" ? [126, 184, 233] : [237, 203, 162];
  const strength = layer === "population" ? Math.sqrt(value) : value;
  return `rgb(${base.map((channel, index) => Math.round(channel + (peak[index] - channel) * strength)).join(",")})`;
}

function setupMap(canvas) {
  const shell = canvas.parentElement;
  const context = canvas.getContext("2d", { alpha: false });
  if (!context) return;
  const renderCanvas = () => {
    if (!state.world || !canvas.isConnected) return;
    const world = state.world;
    const ratio = Math.min(window.devicePixelRatio || 1, 2);
    const width = shell.clientWidth, height = shell.clientHeight;
    canvas.width = Math.max(1, Math.round(width * ratio));
    canvas.height = Math.max(1, Math.round(height * ratio));
    context.setTransform(ratio, 0, 0, ratio, 0, 0);
    context.fillStyle = "#0b202b";
    context.fillRect(0, 0, width, height);
    const columns = world.config.width, rows = world.config.height;
    const scale = Math.min((width - 35) / columns, (height - 35) / rows) * state.zoom;
    const offsetX = (width - columns * scale) / 2 + state.panX;
    const offsetY = (height - rows * scale) / 2 + state.panY;
    mapGeometry = { scale, offsetX, offsetY, width, height };
    const density = new Map();
    for (const agent of world.agents) {
      if (!agent.alive) continue;
      const key = agent.y * columns + agent.x;
      density.set(key, (density.get(key) || 0) + 1);
    }
    const maxDensity = Math.max(1, ...density.values());
    for (let index = 0; index < world.tiles.length; index++) {
      const tile = world.tiles[index];
      const px = offsetX + tile.x * scale, py = offsetY + tile.y * scale;
      if (px > width || py > height || px + scale < 0 || py + scale < 0) continue;
      context.fillStyle = mapColor(tile, state.layer, density.get(index) || 0, maxDensity);
      context.fillRect(px, py, Math.ceil(scale + .25), Math.ceil(scale + .25));
      if (state.layer === "terrain" && tile.biome !== "sea") {
        context.fillStyle = `rgba(238,236,203,${Math.min(.14, tile.elevation / 900)})`;
        context.fillRect(px, py, Math.ceil(scale), Math.ceil(scale));
      }
    }
    if (scale > 6) {
      context.strokeStyle = "rgba(196,229,220,.055)";
      context.lineWidth = 1;
      context.beginPath();
      for (let x = 0; x <= columns; x += 4) {
        const xx = Math.round(offsetX + x * scale) + .5;
        context.moveTo(xx, offsetY); context.lineTo(xx, offsetY + rows * scale);
      }
      for (let y = 0; y <= rows; y += 4) {
        const yy = Math.round(offsetY + y * scale) + .5;
        context.moveTo(offsetX, yy); context.lineTo(offsetX + columns * scale, yy);
      }
      context.stroke();
    }
    context.strokeStyle = "rgba(150,218,216,.6)";
    context.lineWidth = Math.max(.75, Math.min(1.3, scale * .1));
    context.beginPath();
    for (const tile of world.tiles) {
      if (tile.biome === "sea") continue;
      const x = tile.x, y = tile.y;
      const px = offsetX + x * scale, py = offsetY + y * scale;
      const north = y === 0 || world.tiles[(y - 1) * columns + x].biome === "sea";
      const south = y === rows - 1 || world.tiles[(y + 1) * columns + x].biome === "sea";
      const west = x === 0 || world.tiles[y * columns + x - 1].biome === "sea";
      const east = x === columns - 1 || world.tiles[y * columns + x + 1].biome === "sea";
      if (north) { context.moveTo(px, py); context.lineTo(px + scale, py); }
      if (south) { context.moveTo(px, py + scale); context.lineTo(px + scale, py + scale); }
      if (west) { context.moveTo(px, py); context.lineTo(px, py + scale); }
      if (east) { context.moveTo(px + scale, py); context.lineTo(px + scale, py + scale); }
    }
    context.stroke();
    if (state.layer !== "population") {
      for (const agent of world.agents) {
        if (!agent.alive) continue;
        const px = offsetX + (agent.x + .5) * scale, py = offsetY + (agent.y + .5) * scale;
        if (px < 0 || py < 0 || px > width || py > height) continue;
        const radius = Math.max(1.3, Math.min(2.4, scale * .19));
        context.beginPath(); context.arc(px, py, radius, 0, Math.PI * 2);
        context.fillStyle = agent.id === state.selectedAgentId ? "#fff4bc" : "rgba(230,246,224,.72)";
        context.fill();
      }
    }
    for (const settlement of world.settlements) {
      const px = offsetX + (settlement.x + .5) * scale, py = offsetY + (settlement.y + .5) * scale;
      if (px < -20 || py < -20 || px > width + 20 || py > height + 20) continue;
      context.beginPath(); context.arc(px, py, 7, 0, Math.PI * 2);
      context.fillStyle = "rgba(13,29,36,.82)"; context.fill();
      context.lineWidth = 1.6; context.strokeStyle = "#a8e4dc"; context.stroke();
      context.beginPath(); context.arc(px, py, 2.2, 0, Math.PI * 2);
      context.fillStyle = "#c7eee4"; context.fill();
      context.font = "600 9px monospace";
      context.fillStyle = "#eff8ef";
      context.shadowColor = "#07141a"; context.shadowBlur = 6;
      context.fillText(settlement.name.toUpperCase(), px + 12, py + 3);
      context.shadowBlur = 0;
    }
    if (state.selectedTile) {
      const px = offsetX + state.selectedTile.x * scale, py = offsetY + state.selectedTile.y * scale;
      context.strokeStyle = "#fff2bd"; context.lineWidth = 2;
      context.strokeRect(px + 1, py + 1, scale - 2, scale - 2);
    }
  };
  renderCanvas();
  mapResizeObserver = new ResizeObserver(renderCanvas);
  mapResizeObserver.observe(shell);
  let drag = null;
  canvas.addEventListener("pointerdown", (event) => {
    canvas.setPointerCapture(event.pointerId);
    drag = { x: event.clientX, y: event.clientY, panX: state.panX, panY: state.panY, moved: false };
  });
  canvas.addEventListener("pointermove", (event) => {
    if (!drag) return;
    const dx = event.clientX - drag.x, dy = event.clientY - drag.y;
    if (Math.hypot(dx, dy) > 3) drag.moved = true;
    if (drag.moved) {
      state.panX = drag.panX + dx;
      state.panY = drag.panY + dy;
      renderCanvas();
    }
  });
  canvas.addEventListener("pointercancel", () => { drag = null; });
  canvas.addEventListener("pointerup", (event) => {
    if (!drag || !mapGeometry) return;
    const wasMoved = drag.moved;
    drag = null;
    if (wasMoved) return;
    const box = canvas.getBoundingClientRect();
    const x = Math.floor((event.clientX - box.left - mapGeometry.offsetX) / mapGeometry.scale);
    const y = Math.floor((event.clientY - box.top - mapGeometry.offsetY) / mapGeometry.scale);
    if (x < 0 || y < 0 || x >= state.world.config.width || y >= state.world.config.height) return;
    selectSector(x, y);
  });
  function selectSector(x, y) {
    state.selectedTile = { x, y };
    const occupant = state.world.agents.find((agent) => agent.alive && agent.x === x && agent.y === y);
    state.selectedAgentId = occupant?.id || null;
    $("#map-selection-container").innerHTML = mapSelection();
    if (state.view === "explorer") $(".sector-panel").innerHTML = `<div class="panel-head"><div><h2>Sector inspection</h2><p>STATE AT TX ${tickLabel(state.world.tick)}</p></div></div>${sectorDetails()}`;
    canvas.setAttribute("aria-label", `Sector ${x}:${y}, ${state.world.tiles[y * state.world.config.width + x].biome}. Use arrow keys to select sectors.`);
    renderCanvas();
  }
  canvas.addEventListener("keydown", (event) => {
    const directions = { ArrowUp: [0, -1], ArrowRight: [1, 0], ArrowDown: [0, 1], ArrowLeft: [-1, 0] };
    if (!(event.key in directions)) return;
    event.preventDefault();
    const origin = state.selectedTile || state.world.settlements[0];
    const [dx, dy] = directions[event.key];
    const x = Math.min(state.world.config.width - 1, Math.max(0, origin.x + dx));
    const y = Math.min(state.world.config.height - 1, Math.max(0, origin.y + dy));
    selectSector(x, y);
  });
  canvas.addEventListener("wheel", (event) => {
    event.preventDefault();
    state.zoom = Math.min(3.5, Math.max(1, +(state.zoom * (event.deltaY < 0 ? 1.12 : .89)).toFixed(2)));
    renderCanvas();
  }, { passive: false });
  canvas._renderMap = renderCanvas;
}

async function mutate(action, payload = {}) {
  if (!state.world || state.busy) return;
  state.busy = true;
  const command = $(`#main [data-action="${action}"]`);
  if (command) {
    command.disabled = true;
    command.setAttribute("aria-busy", "true");
  }
  try {
    const id = encodeURIComponent(state.world.id);
    state.world = await api(`/api/v1/worlds/${id}/${action}`, {
      method: "POST", body: JSON.stringify(payload),
    });
    const item = state.worlds.find((world) => world.id === state.world.id);
    if (item) Object.assign(item, {
      status: state.world.status, tick: state.world.tick, speed: state.world.speed,
      latest_metrics: state.world.metrics.at(-1),
    });
    if (state.selectedAgentId && state.view === "agents") await loadAgent(state.selectedAgentId);
    render();
  } catch (error) {
    toast(error.message, "error");
  } finally {
    if (command?.isConnected) {
      command.disabled = false;
      command.removeAttribute("aria-busy");
    }
    state.busy = false;
  }
}

async function refreshWorld() {
  if (!state.world || state.world.status !== "running" || state.busy) return;
  try {
    const fresh = await api(`/api/v1/worlds/${encodeURIComponent(state.world.id)}`);
    if (fresh.tick !== state.world.tick || fresh.status !== state.world.status) {
      state.world = fresh;
      if (state.selectedAgentId && state.view === "agents") await loadAgent(state.selectedAgentId);
      render();
    }
  } catch (error) {
    toast(error.message, "error");
  }
}

function openBuilder() {
  const dialog = $("#builder-dialog");
  const templates = state.meta?.templates || {};
  $("#template-grid").innerHTML = Object.entries(templates).map(([id, value]) =>
    `<button type="button" class="template-option ${id === "basin" ? "active" : ""}" data-template="${id}" aria-pressed="${id === "basin"}"><span class="template-check"></span><strong>${esc(value.label)}</strong><p>${esc(value.description)}</p></button>`).join("");
  const form = $("#builder-form");
  form.reset();
  form.dataset.template = "basin";
  form.elements.name.value = "";
  applyTemplate("basin");
  $("#builder-error").hidden = true;
  dialog.showModal();
  form.elements.name.focus();
}

function applyTemplate(templateId) {
  const config = state.meta.templates[templateId];
  if (!config) return;
  const form = $("#builder-form");
  form.dataset.template = templateId;
  for (const key of ["water_abundance", "fertility", "regrowth_ticks", "need_intensity"]) {
    form.elements[key].value = config[key];
  }
  $$(".template-option").forEach((button) => {
    const active = button.dataset.template === templateId;
    button.classList.toggle("active", active);
    button.setAttribute("aria-pressed", String(active));
  });
  updateRangeOutputs();
}

function updateRangeOutputs() {
  const form = $("#builder-form");
  $("#water-output").textContent = `${Number(form.elements.water_abundance.value).toFixed(2)}×`;
  $("#fertility-output").textContent = `${Number(form.elements.fertility.value).toFixed(2)}×`;
  $("#need-output").textContent = `${Number(form.elements.need_intensity.value).toFixed(2)}×`;
}

function openSnapshot() {
  if (!state.world) return;
  const dialog = $("#snapshot-dialog");
  $("#snapshot-form").reset();
  $("#snapshot-form").elements.name.value = `Checkpoint · tick ${state.world.tick}`;
  $("#snapshot-tick-label").textContent = `TICK ${tickLabel(state.world.tick)} / ${state.world.name.toUpperCase()}`;
  $("#snapshot-error").hidden = true;
  dialog.showModal();
  $("#snapshot-form").elements.name.focus();
}

function commandItems() {
  return [
    ...views.filter((view) => state.world || view.id === "overview").map((view) => ({ id: view.id, label: view.label, icon: view.icon, kind: "view" })),
    { id: "new-world", label: "Create a new world", icon: "plus", kind: "action" },
    ...(state.world ? [{ id: "snapshot", label: "Save current state", icon: "camera", kind: "action" }] : []),
  ];
}

function renderCommands() {
  const query = $("#command-input").value.trim().toLowerCase();
  const items = commandItems().filter((item) => item.label.toLowerCase().includes(query));
  $("#command-results").innerHTML = `<div class="command-list">${items.map((item) => `<button class="command-item" type="button" data-command-kind="${item.kind}" data-command-id="${item.id}">${icon(item.icon)}${esc(item.label)}${icon("arrow", "small")}</button>`).join("") || `<div class="empty-inline">No matching actions.</div>`}</div>`;
}

function runCommand(kind, id) {
  $("#command-dialog").close();
  if (kind === "view") setView(id);
  else if (id === "new-world") openBuilder();
  else if (id === "snapshot") openSnapshot();
}

function openCommands() {
  $("#command-input").value = "";
  renderCommands();
  $("#command-dialog").showModal();
  $("#command-input").focus();
}

async function handleMainClick(event) {
  const target = event.target.closest("[data-action], [data-view], [data-layer], [data-world-id], [data-agent-id], [data-sort], [data-snapshot-id]");
  if (!target || target.disabled) return;
  if (target.dataset.view) { setView(target.dataset.view); return; }
  if (target.dataset.layer) {
    state.layer = target.dataset.layer;
    render();
    return;
  }
  if (target.dataset.worldId) {
    try { await selectWorld(target.dataset.worldId); setView("control"); }
    catch (error) { toast(error.message, "error"); }
    return;
  }
  if (target.dataset.agentId) {
    try {
      await loadAgent(target.dataset.agentId);
      if (state.view !== "agents" && target.classList.contains("occupant-link")) setView("agents");
      else if (state.view === "agents") {
        $("#agent-inspector").innerHTML = agentInspector();
        updateAgentTable();
      } else {
        $("#map-selection-container").innerHTML = mapSelection();
        $("#world-canvas")?._renderMap();
      }
    } catch (error) { toast(error.message, "error"); }
    return;
  }
  if (target.dataset.sort) {
    if (state.sortKey === target.dataset.sort) state.sortDir *= -1;
    else { state.sortKey = target.dataset.sort; state.sortDir = 1; }
    updateAgentTable();
    return;
  }
  if (target.dataset.snapshotId) {
    const snapshot = state.snapshots.find((item) => item.id === target.dataset.snapshotId);
    if (!snapshot) return;
    if (!window.confirm(`Restore "${snapshot.name}" at tick ${snapshot.tick}?\n\nA safety checkpoint of the current state will be saved first.`)) return;
    try {
      state.world = await api(`/api/v1/worlds/${encodeURIComponent(state.world.id)}/snapshots/${encodeURIComponent(snapshot.id)}/restore`, { method: "POST", body: "{}" });
      state.selectedAgent = null; state.selectedAgentId = null; state.selectedTile = null;
      await loadRecords();
      render();
      toast(`Restored to tick ${snapshot.tick}. A safety checkpoint was saved.`);
    } catch (error) { toast(error.message, "error"); }
    return;
  }
  const action = target.dataset.action;
  if (action === "new-world") openBuilder();
  else if (action === "resume") mutate("resume");
  else if (action === "pause") mutate("pause");
  else if (action === "step") mutate("step", { ticks: 1 });
  else if (action === "snapshot") openSnapshot();
  else if (action === "open-agent") {
    if (!state.selectedAgentId) return;
    try { await loadAgent(state.selectedAgentId); setView("agents"); }
    catch (error) { toast(error.message, "error"); }
  }
  else if (action === "clear-selection") {
    state.selectedTile = null; state.selectedAgentId = null;
    $("#map-selection-container").innerHTML = "";
    if (state.view === "explorer") $(".sector-panel").innerHTML = `<div class="panel-head"><div><h2>Sector inspection</h2><p>CLICK A SECTOR ON THE MAP</p></div></div>${sectorDetails()}`;
    $("#world-canvas")?._renderMap();
  }
  else if (action === "zoom-in" || action === "zoom-out" || action === "zoom-reset") {
    if (action === "zoom-reset") { state.zoom = 1; state.panX = 0; state.panY = 0; }
    else state.zoom = Math.max(1, Math.min(3.5, +(state.zoom * (action === "zoom-in" ? 1.25 : .8)).toFixed(2)));
    $("#world-canvas")?._renderMap();
  }
  else if (action === "agent-prev" || action === "agent-next") {
    state.agentPage += action === "agent-next" ? 1 : -1;
    updateAgentTable();
  }
}

function bindEvents() {
  $("#new-world-top").addEventListener("click", openBuilder);
  $("#command-trigger").addEventListener("click", openCommands);
  $("#command-input").addEventListener("input", renderCommands);
  $("#command-results").addEventListener("click", (event) => {
    const item = event.target.closest("[data-command-id]");
    if (item) runCommand(item.dataset.commandKind, item.dataset.commandId);
  });
  $("#world-select").addEventListener("change", async (event) => {
    try { await selectWorld(event.target.value); }
    catch (error) { toast(error.message, "error"); }
  });
  $("#side-nav").addEventListener("click", (event) => {
    const view = event.target.closest("[data-view]");
    if (view && !view.disabled) setView(view.dataset.view);
    const action = event.target.closest("[data-action]");
    if (action?.dataset.action === "new-world") {
      $("#app-shell").classList.remove("menu-open");
      openBuilder();
    }
  });
  $("#main").addEventListener("click", handleMainClick);
  $("#main").addEventListener("keydown", (event) => {
    const row = event.target.closest("tr[data-agent-id]");
    if (row && (event.key === "Enter" || event.key === " ")) {
      event.preventDefault();
      row.click();
    }
  });
  $("#main").addEventListener("change", (event) => {
    if (event.target.id === "speed-select") mutate("speed", { ticks_per_second: Number(event.target.value) });
  });
  $("#main").addEventListener("input", (event) => {
    if (event.target.id === "agent-search") {
      state.agentQuery = event.target.value;
      state.agentPage = 0;
      updateAgentTable();
    }
  });
  $("#mobile-menu").addEventListener("click", () => $("#app-shell").classList.add("menu-open"));
  $("#mobile-shade").addEventListener("click", () => $("#app-shell").classList.remove("menu-open"));
  document.addEventListener("click", (event) => {
    const close = event.target.closest("[data-close]");
    if (close) $(`#${close.dataset.close}`).close();
    const template = event.target.closest("[data-template]");
    if (template) applyTemplate(template.dataset.template);
  });
  document.addEventListener("keydown", (event) => {
    if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
      event.preventDefault(); openCommands();
    }
  });
  $("#builder-form").addEventListener("input", (event) => {
    if (event.target.type === "range") updateRangeOutputs();
  });
  $("#builder-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    const errorBox = $("#builder-error");
    errorBox.hidden = true;
    const payload = {
      name: form.elements.name.value,
      template: form.dataset.template,
      seed: Number(form.elements.seed.value),
      population: Number(form.elements.population.value),
      water_abundance: Number(form.elements.water_abundance.value),
      fertility: Number(form.elements.fertility.value),
      regrowth_ticks: Number(form.elements.regrowth_ticks.value),
      need_intensity: Number(form.elements.need_intensity.value),
    };
    const submit = $("#create-submit");
    submit.disabled = true;
    submit.setAttribute("aria-busy", "true");
    try {
      const created = await api("/api/v1/worlds", { method: "POST", body: JSON.stringify(payload) });
      $("#builder-dialog").close();
      await loadWorlds(created.id);
      setView("control");
      toast(`World "${created.name}" generated from seed ${created.config.seed}.`);
    } catch (error) {
      errorBox.textContent = error.message;
      errorBox.hidden = false;
    } finally {
      submit.disabled = false;
      submit.removeAttribute("aria-busy");
    }
  });
  $("#snapshot-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const errorBox = $("#snapshot-error");
    errorBox.hidden = true;
    const submit = $("#snapshot-form button[type='submit']");
    submit.disabled = true;
    submit.setAttribute("aria-busy", "true");
    try {
      const name = event.currentTarget.elements.name.value;
      const snapshot = await api(`/api/v1/worlds/${encodeURIComponent(state.world.id)}/snapshots`, {
        method: "POST", body: JSON.stringify({ name }),
      });
      $("#snapshot-dialog").close();
      await loadRecords();
      render();
      toast(`Saved "${snapshot.name}" at tick ${snapshot.tick}.`);
    } catch (error) {
      errorBox.textContent = error.message;
      errorBox.hidden = false;
    } finally {
      submit.disabled = false;
      submit.removeAttribute("aria-busy");
    }
  });
}

async function initialize() {
  bindEvents();
  try {
    state.meta = await api("/api/v1/meta");
    $("#engine-version").textContent = `V${state.meta.engine_version}`;
    if (state.meta.deployment === "invited_beta") {
      $("#workspace-title").textContent = "Shared beta workspace";
      $("#workspace-subtitle").textContent = "Invited demonstration";
      $("#deployment-description").textContent = "Deterministic survival model · Shared data for invited testers";
    }
    await loadWorlds();
    if (state.world) setView("control");
    else render();
    setInterval(async () => {
      if (document.hidden || Date.now() - lastPoll < 600) return;
      lastPoll = Date.now();
      await refreshWorld();
    }, 750);
  } catch (error) {
    $("#main").innerHTML = `<div class="page"><div class="empty-state"><div class="empty-icon">${icon("alert")}</div><h2>Unable to load ORACLE</h2><p>${esc(error.message)}</p><button class="button" id="retry-connection" type="button">Retry connection</button></div></div>`;
    $("#retry-connection").addEventListener("click", () => location.reload());
  }
}

initialize();

