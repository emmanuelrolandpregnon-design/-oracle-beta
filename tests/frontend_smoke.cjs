/* Render all first-slice views against a real Python-generated world. */
"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const vm = require("node:vm");
const { spawnSync } = require("node:child_process");

const root = path.resolve(__dirname, "..");
const temporary = fs.mkdtempSync(path.join(os.tmpdir(), "oracle-front-"));
try {
  const output = path.join(temporary, "world.json");
  const python = spawnSync("python3", [
    "-m", "oracle_sim.cli", "--name", "Render World", "--template", "basin",
    "--seed", "91", "--population", "20", "--ticks", "4", "--output", output,
  ], {
    cwd: root,
    env: { ...process.env, PYTHONPATH: path.join(root, "packages", "simulation_core") },
    encoding: "utf8",
  });
  assert.equal(python.status, 0, python.stderr);
  const world = JSON.parse(fs.readFileSync(output, "utf8"));
  const source = fs.readFileSync(path.join(root, "apps", "web", "app.js"), "utf8");
  assert.match(source, /\binitialize\(\);\s*$/);
  const context = vm.createContext({ console, Intl, document: {}, window: {} });
  vm.runInContext(source.replace(/\binitialize\(\);\s*$/, ""), context, { filename: "app.js" });
  context.fixture = world;
  vm.runInContext(`
    state.world = fixture;
    state.worlds = [{ id: fixture.id, name: fixture.name, template: "basin",
      seed: fixture.config.seed, tick: fixture.tick, status: fixture.status,
      latest_metrics: fixture.metrics.at(-1) }];
    state.meta = { templates: { basin: { label: "River Basin" } } };
  `, context);
  for (const name of ["renderOverview", "renderControl", "renderExplorer", "renderAgents", "renderRecords"]) {
    const html = vm.runInContext(`${name}()`, context);
    assert.ok(html.length > 600, `${name} produced too little UI`);
    assert.match(html, /Render World/i, `${name} did not render the real world name`);
    assert.doesNotMatch(html, /\sstyle=/, `${name} contains inline styling blocked by CSP`);
  }
  const control = vm.runInContext("renderControl()", context);
  assert.match(control, /world-canvas/);
  assert.ok(
    control.includes(new Intl.NumberFormat("en-US").format(world.metrics.at(-1).food_stock)),
    "Control room omitted the observed food stock",
  );
  context.fixtureAgent = world.agents[0];
  vm.runInContext("state.selectedAgent = fixtureAgent; state.selectedAgentId = fixtureAgent.id", context);
  const inspector = vm.runInContext("agentInspector()", context);
  assert.match(inspector, /<progress/);
  assert.match(inspector, /Decision trace/);
  assert.doesNotMatch(inspector, /\sstyle=/);
  world.name = '<img src=x onerror=alert(1)>';
  const escaped = vm.runInContext("renderControl()", context);
  assert.doesNotMatch(escaped, /<img src=x onerror/);
  assert.match(escaped, /&lt;img/);
  console.log("Frontend smoke: 5 real-state views rendered; map/chart data and HTML escaping verified.");
} finally {
  fs.rmSync(temporary, { recursive: true, force: true });
}

