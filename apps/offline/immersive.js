(() => {
  "use strict";

  const data = JSON.parse(document.getElementById("oracle-data").textContent);
  const $ = (id) => document.getElementById(id);
  const canvas = $("world-canvas");
  const ctx = canvas.getContext("2d", { alpha: false });
  if (!ctx) return;
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const fmt = (value) => new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 2 }).format(value);
  const escape = (value) => String(value ?? "").replace(/[&<>"']/g, (char) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[char]));
  const clamp = (value, min, max) => Math.max(min, Math.min(max, value));
  const lerp = (a, b, progress) => a + (b - a) * progress;
  const ease = (progress) => progress * progress * (3 - 2 * progress);
  const color = {
    sea: [13, 37, 49],
    mountain: [128, 142, 139],
    highland: [107, 113, 99],
    river: [55, 132, 144],
    forest: [42, 102, 82],
    dryland: [131, 105, 74],
    grassland: [77, 120, 89],
  };
  const layerPeak = {
    food: [232, 189, 123],
    water: [132, 193, 232],
    population: [242, 212, 162],
  };
  const goalFr = {
    "Establish supplies": "Établir les réserves",
    "Secure water": "Assurer l’approvisionnement en eau",
    "Find water": "Trouver de l’eau",
    "Secure food": "Assurer l’alimentation",
    "Find food": "Trouver de la nourriture",
    "Recover energy": "Récupérer de l’énergie",
    "Build water reserve": "Constituer une réserve d’eau",
    "Build food reserve": "Constituer une réserve alimentaire",
    "Explore nearby land": "Explorer les environs",
  };
  const actionFr = {
    initialized: "Initialisation",
    drink: "Boire",
    eat: "Manger",
    collect_water: "Collecter de l’eau",
    forage: "Récolter",
    move: "Se déplacer",
    rest: "Se reposer",
    died: "Décès",
  };
  const biomeFr = {
    sea: "Mer", mountain: "Montagne", highland: "Hautes terres",
    river: "Rivière", forest: "Forêt", dryland: "Terre aride",
    grassland: "Prairie",
  };
  function reasonFr(reason) {
    if (reason === "État initial.") return reason;
    return reason
      .replace(/^Thirst (\d+); carried water (\d+)\.$/, "Soif $1 ; eau transportée $2.")
      .replace(/^Thirst (\d+); local water (\d+)\.$/, "Soif $1 ; eau locale $2.")
      .replace(/^Hunger (\d+); carried food (\d+)\.$/, "Faim $1 ; nourriture transportée $2.")
      .replace(/^Hunger (\d+); local food (\d+)\.$/, "Faim $1 ; nourriture locale $2.")
      .replace(/^Energy (\d+) below rest threshold (\d+)\.$/, "Énergie $1 sous le seuil de repos $2.")
      .replace(/^Energy (\d+) below reserve threshold (\d+)\.$/, "Énergie $1 sous le seuil de réserve $2.")
      .replace(/^Carried water (\d+); local water (\d+)\.$/, "Eau transportée $1 ; eau locale $2.")
      .replace(/^Carried food (\d+); local food (\d+)\.$/, "Nourriture transportée $1 ; nourriture locale $2.")
      .replace(/^Supplies adequate; exploring toward water\.$/, "Réserves suffisantes ; exploration vers l’eau.")
      .replace(/^Supplies adequate; exploring toward food\.$/, "Réserves suffisantes ; exploration vers la nourriture.");
  }
  const widths = { desktop: 960, mobile: 760 };
  const initialZoom = window.innerWidth < widths.mobile ? 1.85 : 1.08;

  const state = {
    tick: 18,
    transition: null,
    playing: false,
    speed: 1,
    layer: "terrain",
    previousLayer: "terrain",
    layerStarted: -1000,
    projection: 1,
    projectionTarget: 1,
    selectedAgent: 0,
    selectedSector: null,
    following: false,
    cameraX: 0,
    cameraY: 0,
    cameraTargetX: 0,
    cameraTargetY: 0,
    zoom: reduceMotion ? initialZoom : initialZoom * .64,
    zoomTarget: initialZoom,
    introStarted: performance.now(),
    nextTickAt: 0,
    dirty: true,
  };
  const maxTick = data.frames.length - 1;
  const tiles = data.tiles;
  const orderedTiles = [...tiles.keys()].sort((a, b) => {
    const depthA = Math.floor(a / data.width) + a % data.width;
    const depthB = Math.floor(b / data.width) + b % data.width;
    return depthA - depthB || a - b;
  });
  const densities = data.frames.map((frame) => {
    const density = new Uint16Array(tiles.length);
    frame.agents.forEach((agent) => {
      if (agent[2]) density[agent[1] * data.width + agent[0]] += 1;
    });
    let max = 1;
    for (const count of density) if (count > max) max = count;
    return { density, max };
  });
  const agentsOnScreen = [];
  const sectorsOnScreen = [];
  const pointers = new Map();
  let gesture = null;
  let suppressTap = false;
  let raf = 0;
  let previousTime = 0;
  let previousDraw = 0;
  let toastTimer = 0;

  function currentAgent(index, tick = state.tick) {
    const row = data.frames[tick].agents[index];
    return {
      id: data.agents[index][0],
      name: data.agents[index][1],
      x: row[0], y: row[1], alive: row[2],
      energy: row[3], hunger: row[4], thirst: row[5],
      food: row[6], water: row[7],
      goal: row[8], action: row[9], reason: row[10],
    };
  }

  function activeFrames(now) {
    if (!state.transition) {
      return { from: data.frames[state.tick], to: data.frames[state.tick], progress: 1, raw: 1 };
    }
    const raw = clamp((now - state.transition.started) / state.transition.duration, 0, 1);
    return {
      from: data.frames[state.transition.from],
      to: data.frames[state.transition.to],
      progress: reduceMotion ? 1 : ease(raw),
      raw,
    };
  }

  function rgb(values, alpha = 1) {
    return `rgba(${values.map((value) => Math.round(value)).join(",")},${alpha})`;
  }

  function mixColor(left, right, amount) {
    return [
      lerp(left[0], right[0], amount),
      lerp(left[1], right[1], amount),
      lerp(left[2], right[2], amount),
    ];
  }

  function layerColor(index, layer, frames, progress) {
    const tile = tiles[index];
    if (tile[0] === "sea") return color.sea;
    if (layer === "terrain") {
      const lift = tile[3] * 0.045;
      return color[tile[0]].map((channel) => channel + lift);
    }
    let value;
    if (layer === "food") {
      value = lerp(frames.from.food[index], frames.to.food[index], progress) / Math.max(1, tile[1]);
    } else if (layer === "water") {
      value = lerp(frames.from.water[index], frames.to.water[index], progress) / Math.max(1, tile[2]);
    } else {
      const fromIndex = state.transition ? state.transition.from : state.tick;
      const toIndex = state.transition ? state.transition.to : state.tick;
      const from = densities[fromIndex];
      const to = densities[toIndex];
      value = Math.sqrt(lerp(
        from.density[index] / from.max,
        to.density[index] / to.max,
        progress,
      ));
    }
    value = clamp(value, 0, 1);
    return mixColor([27, 46, 52], layerPeak[layer], value);
  }

  function tileColor(index, frames, now) {
    const blend = clamp((now - state.layerStarted) / (reduceMotion ? 1 : 430), 0, 1);
    if (blend >= 1 || state.layer === state.previousLayer) {
      return layerColor(index, state.layer, frames, frames.progress);
    }
    return mixColor(
      layerColor(index, state.previousLayer, frames, frames.progress),
      layerColor(index, state.layer, frames, frames.progress),
      ease(blend),
    );
  }

  function project(x, y, elevation = 0, projection = state.projection) {
    return {
      x: lerp(x * 20, (x - y) * 12, projection),
      y: lerp(y * 20, (x + y) * 6 - elevation * 0.29, projection),
    };
  }

  function centerOfWorld() {
    const left = lerp(0, -data.height * 12, state.projection);
    const right = lerp(data.width * 20, data.width * 12, state.projection);
    const top = -32 * state.projection;
    const bottom = lerp(data.height * 20, (data.width + data.height) * 6, state.projection);
    return { x: (left + right) / 2, y: (top + bottom) / 2, spanX: right - left, spanY: bottom - top };
  }

  function projectedAgent(index, frames) {
    const from = frames.from.agents[index];
    const to = frames.to.agents[index];
    const x = lerp(from[0], to[0], frames.progress);
    const y = lerp(from[1], to[1], frames.progress);
    const tileIndex = clamp(Math.floor(y) * data.width + Math.floor(x), 0, tiles.length - 1);
    const elevation = tiles[tileIndex][3];
    const jitterX = ((index * 37) % 7 - 3) * 0.48;
    const jitterY = ((index * 23) % 7 - 3) * 0.48;
    return project(x + 0.5 + jitterX, y + 0.5 + jitterY, elevation);
  }

  function updateCamera(now, elapsed, frames) {
    if (reduceMotion) state.projection = state.projectionTarget;
    else state.projection += (state.projectionTarget - state.projection) * clamp(elapsed / 180, 0, 1);
    if (Math.abs(state.projectionTarget - state.projection) < .002) state.projection = state.projectionTarget;
    if (state.following && state.selectedSector === null) {
      const position = projectedAgent(state.selectedAgent, frames);
      const center = centerOfWorld();
      state.cameraTargetX = position.x - center.x;
      state.cameraTargetY = position.y - center.y;
    }
    const easeFactor = reduceMotion ? 1 : clamp(elapsed / 180, 0, 1);
    state.cameraX += (state.cameraTargetX - state.cameraX) * easeFactor;
    state.cameraY += (state.cameraTargetY - state.cameraY) * easeFactor;
    state.zoom += (state.zoomTarget - state.zoom) * easeFactor;
    if (Math.abs(state.zoomTarget - state.zoom) < .002) state.zoom = state.zoomTarget;
    if (Math.abs(state.cameraTargetX - state.cameraX) < .08) state.cameraX = state.cameraTargetX;
    if (Math.abs(state.cameraTargetY - state.cameraY) < .08) state.cameraY = state.cameraTargetY;
  }

  function ensureCanvasSize() {
    const bounds = canvas.getBoundingClientRect();
    const ratio = Math.min(window.devicePixelRatio || 1, 2);
    const width = Math.max(1, Math.round(bounds.width * ratio));
    const height = Math.max(1, Math.round(bounds.height * ratio));
    if (canvas.width !== width || canvas.height !== height) {
      canvas.width = width;
      canvas.height = height;
    }
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    return { width: bounds.width, height: bounds.height };
  }

  function drawBackground(width, height) {
    const background = ctx.createLinearGradient(0, 0, width, height);
    background.addColorStop(0, "#0a1722");
    background.addColorStop(.48, "#102c36");
    background.addColorStop(1, "#0a1c29");
    ctx.fillStyle = background;
    ctx.fillRect(0, 0, width, height);
    ctx.strokeStyle = "rgba(130,185,192,.07)";
    ctx.lineWidth = 1;
    const spacing = 48;
    ctx.beginPath();
    for (let x = 0; x < width; x += spacing) {
      ctx.moveTo(x + .5, 0);
      ctx.lineTo(x + .5, height);
    }
    for (let y = 0; y < height; y += spacing) {
      ctx.moveTo(0, y + .5);
      ctx.lineTo(width, y + .5);
    }
    ctx.stroke();
  }

  function draw(now, frames) {
    const { width, height } = ensureCanvasSize();
    drawBackground(width, height);
    const center = centerOfWorld();
    const margin = width < 760 ? 32 : 95;
    const fit = Math.min(
      (width - margin * 2) / center.spanX,
      (height - (width < 760 ? 180 : 125)) / center.spanY,
    );
    const scale = Math.max(.18, fit) * state.zoom;
    const anchorX = width < 760 ? width * .52 : width * .62;
    const anchorY = width < 760 ? height * .52 : height * .52;
    const worldToScreen = (point) => ({
      x: anchorX + (point.x - center.x - state.cameraX) * scale,
      y: anchorY + (point.y - center.y - state.cameraY) * scale,
    });
    sectorsOnScreen.length = 0;
    agentsOnScreen.length = 0;

    ctx.save();
    ctx.translate(anchorX, anchorY);
    ctx.scale(scale, scale);
    ctx.translate(-center.x - state.cameraX, -center.y - state.cameraY);

    for (const index of orderedTiles) {
      const tile = tiles[index];
      const x = index % data.width;
      const y = Math.floor(index / data.width);
      const elevation = tile[3];
      const p1 = project(x, y, elevation);
      const p2 = project(x + 1, y, elevation);
      const p3 = project(x + 1, y + 1, elevation);
      const p4 = project(x, y + 1, elevation);
      const centerPoint = project(x + .5, y + .5, elevation);
      sectorsOnScreen[index] = worldToScreen(centerPoint);
      const fill = tileColor(index, frames, now);
      const depth = tile[0] === "sea" ? 0 : elevation * .11 * state.projection;
      if (depth > 1.5) {
        ctx.beginPath();
        ctx.moveTo(p4.x, p4.y);
        ctx.lineTo(p3.x, p3.y);
        ctx.lineTo(p3.x, p3.y + depth);
        ctx.lineTo(p4.x, p4.y + depth);
        ctx.closePath();
        ctx.fillStyle = rgb(fill.map((channel) => channel * .53));
        ctx.fill();
      }
      ctx.beginPath();
      ctx.moveTo(p1.x, p1.y);
      ctx.lineTo(p2.x, p2.y);
      ctx.lineTo(p3.x, p3.y);
      ctx.lineTo(p4.x, p4.y);
      ctx.closePath();
      ctx.fillStyle = rgb(fill);
      ctx.fill();
      ctx.strokeStyle = tile[0] === "sea" ? "rgba(101,174,189,.06)" : "rgba(220,241,228,.11)";
      ctx.lineWidth = tile[0] === "sea" ? .65 : .75;
      ctx.stroke();
      if (state.selectedSector === index) {
        ctx.strokeStyle = "#fff0b0";
        ctx.lineWidth = 2.5;
        ctx.stroke();
      }
      if (state.transition && state.layer !== "population" && tile[0] !== "sea") {
        const leftStock = state.layer === "water" ? frames.from.water[index] : frames.from.food[index];
        const rightStock = state.layer === "water" ? frames.to.water[index] : frames.to.food[index];
        if (leftStock !== rightStock) {
          const intensity = Math.min(.22, Math.abs(rightStock - leftStock) / 10) * Math.sin(Math.PI * frames.raw);
          ctx.fillStyle = rightStock < leftStock
            ? `rgba(235,177,113,${intensity})`
            : `rgba(153,239,210,${intensity})`;
          ctx.fill();
        }
      }
    }

    const fromAgents = frames.from.agents;
    const toAgents = frames.to.agents;
    if (state.transition && !reduceMotion) {
      ctx.lineWidth = 1.15;
      for (let index = 0; index < fromAgents.length; index++) {
        const from = fromAgents[index], to = toAgents[index];
        if (!from[2] || !to[2] || (from[0] === to[0] && from[1] === to[1])) continue;
        const origin = project(from[0] + .5, from[1] + .5, tiles[from[1] * data.width + from[0]][3]);
        const destination = projectedAgent(index, frames);
        ctx.beginPath();
        ctx.moveTo(origin.x, origin.y);
        ctx.lineTo(destination.x, destination.y);
        ctx.strokeStyle = `rgba(143,233,210,${.18 + .34 * frames.progress})`;
        ctx.stroke();
      }
    }
    for (let index = 0; index < toAgents.length; index++) {
      const from = fromAgents[index], to = toAgents[index];
      if (!from[2] && !to[2]) continue;
      const point = projectedAgent(index, frames);
      agentsOnScreen[index] = worldToScreen(point);
      const selected = state.selectedSector === null && state.selectedAgent === index;
      const radius = selected ? 5.2 : 2.4;
      if (selected) {
        ctx.beginPath();
        const ringRadius = 9.2 + (state.playing && !reduceMotion ? Math.sin(now / 150) * 1.8 : 0);
        ctx.arc(point.x, point.y, ringRadius, 0, Math.PI * 2);
        ctx.strokeStyle = "rgba(255,239,169,.7)";
        ctx.lineWidth = 1.2;
        ctx.stroke();
      }
      ctx.beginPath();
      ctx.arc(point.x, point.y, radius, 0, Math.PI * 2);
      ctx.fillStyle = selected ? "#fff1a9" : to[2] ? "#e9f7e4" : "#e68d7e";
      ctx.fill();
    }
    ctx.restore();

    ctx.save();
    for (const settlement of data.settlements) {
      const tile = tiles[settlement.y * data.width + settlement.x];
      const point = worldToScreen(project(settlement.x + .5, settlement.y + .5, tile[3]));
      if (point.x < -100 || point.y < -100 || point.x > width + 100 || point.y > height + 100) continue;
      ctx.beginPath();
      ctx.arc(point.x, point.y, 8, 0, Math.PI * 2);
      ctx.fillStyle = "rgba(8,24,30,.82)";
      ctx.fill();
      ctx.strokeStyle = "#a5e9df";
      ctx.lineWidth = 1.6;
      ctx.stroke();
      ctx.beginPath();
      ctx.arc(point.x, point.y, 2.5, 0, Math.PI * 2);
      ctx.fillStyle = "#baf7e9";
      ctx.fill();
      ctx.font = "650 10px monospace";
      ctx.fillStyle = "#e8f7f2";
      ctx.shadowColor = "#071119";
      ctx.shadowBlur = 7;
      ctx.fillText(settlement.name.toUpperCase(), point.x + 13, point.y + 3);
      ctx.shadowBlur = 0;
    }
    ctx.restore();
    $("fallback-map").hidden = true;
  }

  function selectedAgentMarkup() {
    const agent = currentAgent(state.selectedAgent);
    const history = [];
    for (let tick = state.tick; tick >= Math.max(1, state.tick - 3); tick--) {
      const row = data.frames[tick].agents[state.selectedAgent];
      history.push(`<div class="decision"><small>TX ${String(tick).padStart(4, "0")} / ${escape((actionFr[row[9]] || row[9]).toUpperCase())}</small><p>${escape(reasonFr(row[10]))}</p></div>`);
    }
    return `<div class="inspector-title">
      <div class="inspector-avatar">${escape(agent.name.split(" ").map((part) => part[0]).join(""))}</div>
      <div><h3>${escape(agent.name)}</h3><p>${escape(agent.id)} · SECTEUR ${String(agent.x).padStart(2, "0")}:${String(agent.y).padStart(2, "0")} · ${agent.alive ? "VIVANT" : "DÉCÉDÉ"}</p></div>
      </div>
      <div class="inspector-label">OBJECTIF AU TICK ACTUEL</div><div class="objective">${escape(goalFr[agent.goal] || agent.goal)}</div>
      <div class="inspector-label">BESOINS ET RÉSERVES</div>
      <div class="inspector-values">
        <div class="inspector-value"><span>ÉNERGIE</span><strong>${agent.energy}</strong></div>
        <div class="inspector-value"><span>FAIM</span><strong>${agent.hunger}</strong></div>
        <div class="inspector-value"><span>SOIF</span><strong>${agent.thirst}</strong></div>
        <div class="inspector-value"><span>NOURRITURE</span><strong>${agent.food}</strong></div>
        <div class="inspector-value"><span>EAU</span><strong>${agent.water}</strong></div>
      </div>
      <div class="inspector-label">TRACE DES DÉCISIONS</div>${history.join("") || '<p class="module-note">Aucune décision avant le premier tick.</p>'}`;
  }

  function selectedSectorMarkup() {
    const index = state.selectedSector;
    const tile = tiles[index];
    const x = index % data.width, y = Math.floor(index / data.width);
    const frame = data.frames[state.tick];
    const occupants = frame.agents
      .map((agent, agentIndex) => ({ agent, agentIndex }))
      .filter(({ agent }) => agent[2] && agent[0] === x && agent[1] === y);
    return `<div class="inspector-title">
      <div class="inspector-avatar">⌖</div>
      <div><h3>Secteur ${String(x).padStart(2, "0")}:${String(y).padStart(2, "0")}</h3><p>${escape((biomeFr[tile[0]] || tile[0]).toUpperCase())} · ALTITUDE ${tile[3]} / 100</p></div>
      </div>
      <div class="inspector-label">STOCKS DU SECTEUR</div>
      <div class="inspector-values">
        <div class="inspector-value"><span>NOURRITURE</span><strong>${frame.food[index]}</strong></div>
        <div class="inspector-value"><span>CAPACITÉ</span><strong>${tile[1]}</strong></div>
        <div class="inspector-value"><span>EAU</span><strong>${frame.water[index]}</strong></div>
        <div class="inspector-value"><span>CAPACITÉ</span><strong>${tile[2]}</strong></div>
        <div class="inspector-value"><span>AGENTS</span><strong>${occupants.length}</strong></div>
      </div>
      <div class="inspector-label">INDIVIDUS PRÉSENTS</div>
      ${occupants.slice(0, 7).map(({ agentIndex }) => `<button type="button" class="occupant-button" data-open-agent="${agentIndex}">${escape(data.agents[agentIndex][1])} ↗</button>`).join("") || '<p class="module-note">Aucun agent vivant dans ce secteur.</p>'}`;
  }

  function updateInspector(animate = false) {
    const inspector = $("inspector");
    inspector.innerHTML = state.selectedSector === null ? selectedAgentMarkup() : selectedSectorMarkup();
    if (animate && !reduceMotion) {
      inspector.classList.remove("entering");
      void inspector.offsetWidth;
      inspector.classList.add("entering");
      const card = $("focus-card");
      card.classList.remove("focus-change");
      void card.offsetWidth;
      card.classList.add("focus-change");
    }
    if (state.selectedSector === null) {
      const agent = currentAgent(state.selectedAgent);
      $("focus-name").textContent = agent.name;
      $("focus-reason").textContent = reasonFr(agent.reason);
      document.querySelector(".focus-kicker").textContent = `ENTITÉ SUIVIE / ${String(state.selectedAgent + 1).padStart(3, "0")}`;
    } else {
      const index = state.selectedSector;
      const x = index % data.width, y = Math.floor(index / data.width);
      $("focus-name").textContent = `Secteur ${String(x).padStart(2, "0")}:${String(y).padStart(2, "0")}`;
      $("focus-reason").textContent = `Nourriture ${data.frames[state.tick].food[index]} · Eau ${data.frames[state.tick].water[index]}`;
      document.querySelector(".focus-kicker").textContent = "SECTEUR SÉLECTIONNÉ";
    }
  }

  function updateMetrics(previousTick = null) {
    const current = data.frames[state.tick].metric;
    const previous = previousTick === null ? current : data.frames[previousTick].metric;
    const entries = [
      ["metric-pop", "population"],
      ["metric-food", "food_stock"],
      ["metric-water", "water_stock"],
      ["metric-energy", "mean_energy"],
      ["metric-stress", "stressed_agents"],
    ];
    for (const [id, key] of entries) {
      const element = $(id);
      element.textContent = fmt(current[key]);
      if (current[key] !== previous[key] && !reduceMotion) {
        const card = element.closest(".metric");
        card.classList.remove("changed");
        void card.offsetWidth;
        card.classList.add("changed");
      }
    }
  }

  function chartMarkup() {
    const rows = data.frames.slice(0, state.tick + 1).map((frame) => frame.metric);
    if (rows.length < 2) {
      return '<text x="44" y="90" fill="#71858d" font-size="11">Première mesure enregistrée au tick 0.</text>';
    }
    const values = rows.flatMap((row) => [row.food_stock, row.water_stock]);
    const min = Math.min(...values), max = Math.max(...values);
    const pad = Math.max(1, (max - min) * .15);
    const low = Math.max(0, min - pad), high = max + pad;
    const x = (index) => 44 + index * 560 / (rows.length - 1);
    const y = (value) => 8 + (high - value) * 139 / (high - low);
    const grid = [0, 1, 2, 3].map((index) => {
      const yy = 8 + index * 139 / 3;
      const value = Math.round(high - index * (high - low) / 3);
      return `<line x1="44" x2="606" y1="${yy}" y2="${yy}" stroke="#2c3b44" stroke-dasharray="3 5"/>
        <text x="38" y="${yy + 3}" text-anchor="end" fill="#71858d" font-size="9" font-family="monospace">${fmt(value)}</text>`;
    }).join("");
    const path = (key, stroke) => `<path d="${rows.map((row, index) => `${index ? "L" : "M"}${x(index).toFixed(2)} ${y(row[key]).toFixed(2)}`).join(" ")}" fill="none" stroke="${stroke}" stroke-width="2"/>`;
    return grid + path("food_stock", "#e6bd80") + path("water_stock", "#89c1e9")
      + `<text x="44" y="173" fill="#71858d" font-size="9" font-family="monospace">TX 0000</text>
         <text x="606" y="173" text-anchor="end" fill="#71858d" font-size="9" font-family="monospace">TX ${String(state.tick).padStart(4, "0")}</text>`;
  }

  function updateChart() {
    $("chart-tick").textContent = state.tick;
    $("chart").innerHTML = chartMarkup();
    if (!reduceMotion) $("chart").animate?.([{ opacity: .35 }, { opacity: 1 }], { duration: 280, easing: "ease-out" });
  }

  function updateEvents() {
    const events = data.events.filter((event) => event.tick <= state.tick).slice(-6).reverse();
    $("events").innerHTML = events.map((event) => `<div class="event-row"><span>TX ${String(event.tick).padStart(4, "0")}</span><p>${escape(event.message)}</p></div>`).join("");
  }

  function updateTable() {
    const query = $("agent-search").value.trim().toLowerCase();
    const agents = data.frames[state.tick].agents;
    const rows = agents
      .map((_, index) => ({ index, agent: currentAgent(index) }))
      .filter(({ agent }) => agent.name.toLowerCase().includes(query) || agent.id.includes(query));
    $("agent-count").textContent = `${rows.length} INDIVIDUS`;
    $("agent-rows").innerHTML = rows.slice(0, 70).map(({ index, agent }) => `<tr data-agent="${index}" class="${state.selectedSector === null && state.selectedAgent === index ? "active" : ""}" tabindex="0">
      <td>${escape(agent.name)}</td>
      <td>${String(agent.x).padStart(2, "0")}:${String(agent.y).padStart(2, "0")}</td>
      <td>${escape(agent.alive ? goalFr[agent.goal] || agent.goal : "Décédé")}</td>
      <td>${agent.energy}</td>
      <td class="${agent.hunger >= 70 ? "need-warning" : ""}">${agent.hunger}</td>
      <td class="${agent.thirst >= 70 ? "need-warning" : ""}">${agent.thirst}</td>
      <td>${escape(actionFr[agent.action] || agent.action)}</td>
    </tr>`).join("") || '<tr><td colspan="7">Aucun agent trouvé.</td></tr>';
  }

  function updateTimeline() {
    $("timeline").value = state.tick;
    $("timeline-tick").innerHTML = `${String(state.tick).padStart(4, "0")} <span>/ ${String(maxTick).padStart(4, "0")}</span>`;
    $("scene-tick").textContent = `TICK ${String(state.tick).padStart(4, "0")}`;
    $("step").disabled = state.tick >= maxTick || !!state.transition;
    for (const marker of document.querySelectorAll(".event-marker")) {
      marker.classList.toggle("current", Number(marker.dataset.tick) === state.tick);
    }
  }

  function syncPanels(previousTick = null) {
    updateMetrics(previousTick);
    updateInspector(false);
    updateChart();
    updateEvents();
    updateTable();
    updateTimeline();
  }

  function notifyEvent(tick) {
    const events = data.events.filter((event) => event.tick === tick);
    if (!events.length) return;
    const toast = $("event-toast");
    toast.textContent = `TX ${String(tick).padStart(4, "0")} · ${events[events.length - 1].message}`;
    toast.classList.add("visible");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toast.classList.remove("visible"), 3200);
  }

  function schedule() {
    if (!raf) raf = requestAnimationFrame(renderLoop);
  }

  function hasMotion(now) {
    return !!state.transition
      || state.playing
      || Math.abs(state.cameraTargetX - state.cameraX) > .08
      || Math.abs(state.cameraTargetY - state.cameraY) > .08
      || Math.abs(state.zoomTarget - state.zoom) > .002
      || Math.abs(state.projectionTarget - state.projection) > .002
      || now - state.layerStarted < 440;
  }

  function renderLoop(now) {
    raf = 0;
    const elapsed = clamp(previousTime ? now - previousTime : 16, 1, 60);
    previousTime = now;
    if (state.playing && !state.transition && now >= state.nextTickAt) startTransition(state.tick + 1, now);
    let frames = activeFrames(now);
    if (state.transition && frames.raw >= 1) {
      const previousTick = state.tick;
      state.tick = state.transition.to;
      state.transition = null;
      frames = activeFrames(now);
      syncPanels(previousTick);
      notifyEvent(state.tick);
      if (state.tick >= maxTick) stop();
      else if (state.playing) state.nextTickAt = now + 100 / state.speed;
    }
    updateCamera(now, elapsed, frames);
    const mobile = canvas.clientWidth < widths.mobile;
    if (!mobile || now - previousDraw >= 30 || (!state.playing && !state.transition)) {
      draw(now, frames);
      previousDraw = now;
    }
    if (hasMotion(now)) schedule();
  }

  function startTransition(nextTick, now = performance.now()) {
    if (nextTick > maxTick || state.transition) return;
    if (reduceMotion) {
      const previousTick = state.tick;
      state.tick = nextTick;
      syncPanels(previousTick);
      notifyEvent(state.tick);
      if (state.tick >= maxTick) stop();
      else if (state.playing) state.nextTickAt = now + 980 / state.speed;
      schedule();
      return;
    }
    state.transition = {
      from: state.tick,
      to: nextTick,
      started: now,
      duration: 900 / state.speed,
    };
    $("step").disabled = true;
    $("scene-tick").textContent = `TICK ${String(state.tick).padStart(4, "0")} → ${String(nextTick).padStart(4, "0")}`;
    schedule();
  }

  function stop() {
    state.playing = false;
    document.querySelector(".hero").classList.remove("playing");
    $("play").textContent = "▶";
    $("play").setAttribute("aria-label", "Lancer la lecture");
  }

  function setTick(tick) {
    stop();
    state.transition = null;
    const previous = state.tick;
    state.tick = clamp(tick, 0, maxTick);
    syncPanels(previous);
    schedule();
  }

  function focusWorldPoint(point) {
    state.following = false;
    $("follow").classList.remove("active");
    $("follow").setAttribute("aria-pressed", "false");
    const center = centerOfWorld();
    state.cameraTargetX = point.x - center.x;
    state.cameraTargetY = point.y - center.y;
    state.zoomTarget = Math.max(1.3, state.zoomTarget);
    schedule();
  }

  function selectAgent(index, fly = true) {
    state.selectedAgent = index;
    state.selectedSector = null;
    updateInspector(true);
    updateTable();
    if (fly) {
      const agent = currentAgent(index);
      const elevation = tiles[agent.y * data.width + agent.x][3];
      focusWorldPoint(project(agent.x + .5, agent.y + .5, elevation));
    }
    schedule();
  }

  function selectSector(index, fly = false) {
    state.selectedSector = index;
    updateInspector(true);
    updateTable();
    if (fly) {
      const x = index % data.width, y = Math.floor(index / data.width);
      focusWorldPoint(project(x + .5, y + .5, tiles[index][3]));
    }
    schedule();
  }

  function hitTest(x, y) {
    let bestAgent = null, bestAgentDistance = 17;
    agentsOnScreen.forEach((point, index) => {
      if (!point) return;
      const distance = Math.hypot(x - point.x, y - point.y);
      if (distance < bestAgentDistance) {
        bestAgent = index;
        bestAgentDistance = distance;
      }
    });
    if (bestAgent !== null) {
      selectAgent(bestAgent, true);
      return;
    }
    let bestSector = null, bestDistance = 25;
    sectorsOnScreen.forEach((point, index) => {
      if (!point || tiles[index][0] === "sea") return;
      const distance = Math.hypot(x - point.x, y - point.y);
      if (distance < bestDistance) {
        bestSector = index;
        bestDistance = distance;
      }
    });
    if (bestSector !== null) selectSector(bestSector, true);
  }

  function setupTimelineMarkers() {
    $("timeline-events").innerHTML = data.events
      .filter((event) => event.tick > 0)
      .map((event) => `<button class="event-marker tick-${event.tick}" type="button" data-tick="${event.tick}" title="TX ${event.tick} · ${escape(event.message)}" aria-label="Aller à l’événement du tick ${event.tick}"></button>`)
      .join("");
  }

  function setupSettlements() {
    $("settlement-buttons").innerHTML = data.settlements.map((settlement, index) =>
      `<button type="button" class="settlement-button" data-settlement="${index}"><span>◈</span>${escape(settlement.name.toUpperCase())}</button>`
    ).join("");
  }

  function bindEvents() {
    $("play").addEventListener("click", () => {
      if (state.playing) { stop(); return; }
      if (state.tick >= maxTick) setTick(0);
      state.playing = true;
      document.querySelector(".hero").classList.add("playing");
      $("play").textContent = "Ⅱ";
      $("play").setAttribute("aria-label", "Mettre la lecture en pause");
      state.nextTickAt = performance.now();
      schedule();
    });
    $("step").addEventListener("click", () => {
      stop();
      startTransition(state.tick + 1);
    });
    $("timeline").addEventListener("input", (event) => setTick(Number(event.target.value)));
    $("speed").addEventListener("change", (event) => {
      state.speed = Number(event.target.value);
      if (state.transition) {
        const elapsedFraction = clamp((performance.now() - state.transition.started) / state.transition.duration, 0, 1);
        state.transition.duration = 900 / state.speed;
        state.transition.started = performance.now() - elapsedFraction * state.transition.duration;
      }
      schedule();
    });
    $("timeline-events").addEventListener("click", (event) => {
      const marker = event.target.closest("[data-tick]");
      if (marker) setTick(Number(marker.dataset.tick));
    });
    for (const button of document.querySelectorAll(".layer-button")) {
      button.addEventListener("click", () => {
        if (button.dataset.layer === state.layer) return;
        state.previousLayer = state.layer;
        state.layer = button.dataset.layer;
        state.layerStarted = performance.now();
        for (const candidate of document.querySelectorAll(".layer-button")) {
          const active = candidate === button;
          candidate.classList.toggle("active", active);
          candidate.setAttribute("aria-pressed", String(active));
        }
        schedule();
      });
    }
    for (const [id, target] of [["view-relief", 1], ["view-flat", 0]]) {
      $(id).addEventListener("click", () => {
        state.projectionTarget = target;
        $("view-relief").classList.toggle("active", target === 1);
        $("view-flat").classList.toggle("active", target === 0);
        $("view-relief").setAttribute("aria-pressed", String(target === 1));
        $("view-flat").setAttribute("aria-pressed", String(target === 0));
        state.cameraTargetX = 0;
        state.cameraTargetY = 0;
        schedule();
      });
    }
    $("follow").addEventListener("click", () => {
      if (state.selectedSector !== null) selectAgent(state.selectedAgent, false);
      state.following = !state.following;
      $("follow").classList.toggle("active", state.following);
      $("follow").setAttribute("aria-pressed", String(state.following));
      if (state.following) state.zoomTarget = Math.max(1.4, state.zoomTarget);
      schedule();
    });
    $("zoom-in").addEventListener("click", () => {
      state.zoomTarget = clamp(state.zoomTarget * 1.22, .7, 3);
      schedule();
    });
    $("zoom-out").addEventListener("click", () => {
      state.zoomTarget = clamp(state.zoomTarget / 1.22, .7, 3);
      schedule();
    });
    $("settlement-buttons").addEventListener("click", (event) => {
      const button = event.target.closest("[data-settlement]");
      if (!button) return;
      const settlement = data.settlements[Number(button.dataset.settlement)];
      const index = settlement.y * data.width + settlement.x;
      selectSector(index, true);
      $("hero").scrollIntoView({ behavior: reduceMotion ? "instant" : "smooth", block: "start" });
    });
    $("focus-open").addEventListener("click", () => {
      $("inspector-module").scrollIntoView({ behavior: reduceMotion ? "instant" : "smooth", block: "center" });
    });
    $("inspector").addEventListener("click", (event) => {
      const button = event.target.closest("[data-open-agent]");
      if (button) selectAgent(Number(button.dataset.openAgent));
    });
    $("agent-search").addEventListener("input", updateTable);
    $("agent-rows").addEventListener("click", (event) => {
      const row = event.target.closest("[data-agent]");
      if (!row) return;
      selectAgent(Number(row.dataset.agent));
      $("hero").scrollIntoView({ behavior: reduceMotion ? "instant" : "smooth", block: "start" });
    });
    $("agent-rows").addEventListener("keydown", (event) => {
      if (event.key !== "Enter" && event.key !== " ") return;
      const row = event.target.closest("[data-agent]");
      if (!row) return;
      event.preventDefault();
      row.click();
    });

    canvas.addEventListener("wheel", (event) => {
      event.preventDefault();
      state.zoomTarget = clamp(state.zoomTarget * (event.deltaY < 0 ? 1.1 : .91), .7, 3);
      schedule();
    }, { passive: false });
    canvas.addEventListener("keydown", (event) => {
      if (event.key === "+" || event.key === "=") {
        state.zoomTarget = clamp(state.zoomTarget * 1.2, .7, 3);
      } else if (event.key === "-") {
        state.zoomTarget = clamp(state.zoomTarget / 1.2, .7, 3);
      } else if (["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"].includes(event.key)) {
        state.following = false;
        const amount = 30 / Math.max(.5, state.zoom);
        if (event.key === "ArrowLeft") state.cameraTargetX -= amount;
        if (event.key === "ArrowRight") state.cameraTargetX += amount;
        if (event.key === "ArrowUp") state.cameraTargetY -= amount;
        if (event.key === "ArrowDown") state.cameraTargetY += amount;
      } else return;
      event.preventDefault();
      schedule();
    });

    canvas.addEventListener("pointerdown", (event) => {
      canvas.setPointerCapture(event.pointerId);
      pointers.set(event.pointerId, { x: event.clientX, y: event.clientY });
      if (pointers.size > 1) suppressTap = true;
      gesture = {
        x: event.clientX, y: event.clientY,
        cameraX: state.cameraTargetX, cameraY: state.cameraTargetY,
        zoom: state.zoomTarget,
        distance: null,
        moved: false,
      };
      canvas.classList.add("dragging");
    });
    canvas.addEventListener("pointermove", (event) => {
      if (!pointers.has(event.pointerId) || !gesture) return;
      pointers.set(event.pointerId, { x: event.clientX, y: event.clientY });
      if (pointers.size >= 2) {
        const points = [...pointers.values()];
        const distance = Math.hypot(points[0].x - points[1].x, points[0].y - points[1].y);
        if (!gesture.distance) gesture.distance = distance;
        state.zoomTarget = clamp(gesture.zoom * distance / Math.max(1, gesture.distance), .7, 3);
        gesture.moved = true;
        schedule();
        return;
      }
      const dx = event.clientX - gesture.x, dy = event.clientY - gesture.y;
      if (Math.hypot(dx, dy) > 4) gesture.moved = true;
      if (!gesture.moved) return;
      state.following = false;
      $("follow").classList.remove("active");
      $("follow").setAttribute("aria-pressed", "false");
      const worldWidth = canvas.clientWidth < widths.mobile ? data.width * 20 : data.width * 20;
      const approximateScale = canvas.clientWidth / worldWidth * state.zoom;
      state.cameraTargetX = gesture.cameraX - dx / Math.max(.25, approximateScale);
      state.cameraTargetY = gesture.cameraY - dy / Math.max(.25, approximateScale);
      schedule();
    });
    canvas.addEventListener("pointerup", (event) => {
      const wasMoved = gesture?.moved;
      pointers.delete(event.pointerId);
      if (!pointers.size) canvas.classList.remove("dragging");
      if (!pointers.size && !wasMoved && !suppressTap) {
        const rect = canvas.getBoundingClientRect();
        hitTest(event.clientX - rect.left, event.clientY - rect.top);
      }
      if (!pointers.size) suppressTap = false;
      gesture = null;
    });
    canvas.addEventListener("pointercancel", (event) => {
      pointers.delete(event.pointerId);
      if (!pointers.size) canvas.classList.remove("dragging");
      if (!pointers.size) suppressTap = false;
      gesture = null;
    });
    window.addEventListener("resize", schedule);
    document.addEventListener("visibilitychange", () => {
      if (document.hidden) stop();
      else schedule();
    });
  }

  setupTimelineMarkers();
  setupSettlements();
  syncPanels();
  bindEvents();
  schedule();
})();
