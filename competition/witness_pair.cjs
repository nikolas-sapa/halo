const assert = require("node:assert/strict");
const { spawnSync } = require("node:child_process");
const { join } = require("node:path");

const [, , python, wheelCache, base, adapter, split] = process.argv;
const v2 = split === "--v2";
const v3 = split === "--v3";
const final = split === "--final" || v2 || v3;
if (!(process.argv.length === 6 || (process.argv.length === 7 && final))
  || !base?.trim() || !adapter?.trim() || base.trim() === adapter.trim()) {
  throw new Error("Supply Python, wheel cache, distinct base and adapter names, and optionally --final, --v2 or --v3");
}
if (!process.env.MINISTRAL_LOOPBACK_URL || process.env.WITNESS_PROPOSALS) {
  throw new Error("Paired scoring requires a live loopback endpoint and no saved proposals");
}

function run(flags, env) {
  const result = spawnSync(process.execPath, [
    join(__dirname, "package_witness.cjs"), python, wheelCache, ...flags,
  ], {
    encoding: "utf8", env, stdio: ["ignore", "pipe", "inherit"],
  });
  if (result.error) throw result.error;
  assert.equal(result.status, 0, `${flags[0]} failed for ${env.WITNESS_MODEL ?? "controls"}`);
  const rows = result.stdout.trim().split("\n").map((line) => JSON.parse(line));
  assert.equal(new Set(rows.map(({ id }) => id)).size, rows.length);
  return rows;
}

const controlEnv = { ...process.env };
delete controlEnv.MINISTRAL_LOOPBACK_URL;
delete controlEnv.WITNESS_MODEL;
const controls = final ? run([v3 ? "--v3-controls" : v2 ? "--v2-controls" : "--final-controls"], controlEnv) : null;
if (final) {
  assert.equal(controls.length, 10);
  assert.equal(new Set(controls.map((row) => row.package)).size, v2 || v3 ? 6 : 7);
}
const flags = [v3 ? "--score-v3" : v2 ? "--score-v2" : final ? "--score-final" : "--score-gate", "--vllm", "--check-trigger"];
const baseRows = run(flags, { ...process.env, WITNESS_MODEL: base });
const adapterRows = run(flags, { ...process.env, WITNESS_MODEL: adapter });
assert.ok(baseRows.length >= (final ? 10 : 12));
assert.deepEqual(baseRows.map(({ id }) => id), adapterRows.map(({ id }) => id));
if (final) assert.deepEqual(baseRows.map(({ id }) => id), controls.map(({ id }) => id));
const rows = baseRows.map((row, i) => {
  const candidate = adapterRows[i];
  assert.deepEqual(row.positive, candidate.positive);
  assert.deepEqual(row.neutral, candidate.neutral);
  assert.equal(typeof row.model?.detects, "boolean");
  assert.equal(typeof candidate.model?.detects, "boolean");
  if (final) {
    assert.equal(row.package, controls[i].package);
    assert.equal(candidate.package, controls[i].package);
    assert.deepEqual(row.positive, controls[i].positive);
    assert.deepEqual(row.neutral, controls[i].neutral);
  }
  return { id: row.id, ...(final ? { package: row.package } : {}),
    base: { input: row.input, ...row.model }, adapter: { input: candidate.input, ...candidate.model } };
});
const basePassed = rows.filter((row) => row.base.detects).length;
const adapterPassed = rows.filter((row) => row.adapter.detects).length;
const gains = rows.filter((row) => !row.base.detects && row.adapter.detects);
const gainPackages = [...new Set(gains.map((row) => row.package))];
process.stdout.write(`${JSON.stringify({
  base, adapter, seed: Number(process.env.WITNESS_SEED ?? "42"), cases: rows.length,
  basePassed, adapterPassed,
  gains: gains.map(({ id }) => id),
  regressions: rows.filter((row) => row.base.detects && !row.adapter.detects).map(({ id }) => id),
  ...(v2 || v3 ? { split: split.slice(2) } : {}),
  ...(final ? { gainPackages, advances: adapterPassed - basePassed >= 2 && gainPackages.length >= 2 } : {}),
  rows,
}, null, 2)}\n`);
