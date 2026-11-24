/* Execute the standalone replay against a minimal Canvas/DOM harness. */
"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const vm = require("node:vm");
const { spawnSync } = require("node:child_process");

const root = path.resolve(__dirname, "..");
const temporary = fs.mkdtempSync(path.join(os.tmpdir(), "oracle-immersive-"));
try {
  const output = path.join(temporary, "immersive.html");
  const generated = spawnSync("python3", ["scripts/export_immersive.py", "--output", output], {
    cwd: root, encoding: "utf8",
  });
  assert.equal(generated.status, 0, generated.stderr);
  const html = fs.readFileSync(output, "utf8");
  const rawData = html.match(/<script type="application\/json" id="oracle-data">([\s\S]*?)<\/script>/)?.[1];
  assert.ok(rawData);
  const data = JSON.parse(rawData);
  assert.equal(data.frames.length, 41);
  assert.equal(data.tiles.length, 48 * 32);
  assert.equal((html.match(/class="tile"/g) || []).length, 48 * 32);
  const script = fs.readFileSync(path.join(root, "apps", "offline", "immersive.js"), "utf8");
  new vm.Script(script, { filename: "immersive.js" });

  const elements = new Map();
  const makeElement = (id = "") => {
    const classes = new Set();
    return {
      id,
      innerHTML: "",
      textContent: "",
      value: "",
      disabled: false,
      hidden: false,
      clientWidth: 980,
      clientHeight: 650,
      width: 0,
      height: 0,
      offsetWidth: 100,
      dataset: {},
      listeners: {},
      classList: {
        add: (name) => classes.add(name),
        remove: (name) => classes.delete(name),
        toggle: (name, force) => {
          if (force ?? !classes.has(name)) classes.add(name);
          else classes.delete(name);
        },
        contains: (name) => classes.has(name),
      },
      addEventListener(name, callback) { this.listeners[name] = callback; },
      setAttribute() {},
      scrollIntoView() {},
      animate() {},
      closest() { return makeElement(); },
      getBoundingClientRect() { return { left: 0, top: 0, width: 980, height: 650 }; },
      setPointerCapture() {},
    };
  };
  const get = (id) => {
    if (!elements.has(id)) elements.set(id, makeElement(id));
    return elements.get(id);
  };
  get("oracle-data").textContent = rawData;
  const methods = [
    "setTransform", "fillRect", "beginPath", "moveTo", "lineTo", "stroke",
    "fill", "closePath", "arc", "save", "restore", "translate", "scale", "fillText",
  ];
  const ctx = Object.fromEntries(methods.map((name) => [name, () => {}]));
  let drawn = 0;
  ctx.fillRect = () => { drawn++; };
  ctx.createLinearGradient = () => ({ addColorStop() {} });
  get("world-canvas").getContext = () => ctx;
  const layerButtons = ["terrain", "food", "water", "population"].map((name) => {
    const element = makeElement();
    element.dataset.layer = name;
    return element;
  });
  const fakeDocument = {
    getElementById: get,
    querySelector(selector) {
      if (selector === ".focus-kicker") return get("focus-kicker");
      if (selector === ".hero") return get("hero");
      return makeElement(selector);
    },
    querySelectorAll(selector) {
      if (selector === ".layer-button") return layerButtons;
      if (selector === ".event-marker") return [];
      return [];
    },
    addEventListener() {},
    hidden: false,
  };
  let clock = 100;
  const queue = [];
  const context = vm.createContext({
    document: fakeDocument,
    window: {
      matchMedia: () => ({ matches: false }),
      devicePixelRatio: 1,
      addEventListener() {},
    },
    performance: { now: () => clock },
    requestAnimationFrame(callback) { queue.push(callback); return queue.length; },
    setTimeout: () => 0,
    clearTimeout() {},
    Intl, Uint16Array, Math, console,
  });
  vm.runInContext(script, context, { filename: "immersive.js" });
  const flush = (time) => {
    clock = time;
    const callbacks = queue.splice(0);
    for (const callback of callbacks) callback(time);
  };
  flush(116);
  assert.ok(drawn > 0, "Canvas scene was not drawn");
  assert.match(get("inspector").innerHTML, /Mira Vale/);
  assert.match(get("chart").innerHTML, /<path/);
  assert.equal(get("metric-food").textContent, new Intl.NumberFormat("fr-FR").format(data.frames[18].metric.food_stock));

  clock = 1000;
  get("step").listeners.click();
  flush(1016);
  flush(1950);
  assert.equal(get("scene-tick").textContent, "TICK 0019");
  assert.equal(get("metric-food").textContent, new Intl.NumberFormat("fr-FR").format(data.frames[19].metric.food_stock));

  layerButtons[2].listeners.click();
  flush(1980);
  assert.ok(layerButtons[2].classList.contains("active"));
  get("view-flat").listeners.click();
  flush(2030);
  assert.ok(get("view-flat").classList.contains("active"));
  console.log("Immersive smoke: real Canvas state, tick transition, metrics, layer and camera controls verified.");
} finally {
  fs.rmSync(temporary, { recursive: true, force: true });
}

