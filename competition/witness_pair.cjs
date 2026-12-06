const assert = require("node:assert/strict");
const { spawnSync } = require("node:child_process");
const { join } = require("node:path");

const [, , python, wheelCache, base, adapter] = process.argv;
if (process.argv.length !== 6 || !base?.trim() || !adapter?.trim() || base === adapter) {
  throw new Error("Supply Python, wheel cache, base model name, and distinct adapter name");
}
if (!process.env.MINISTRAL_LOOPBACK_URL || process.env.WITNESS_PROPOSALS) {
  throw new Error("Paired scoring requires a live loopback endpoint and no saved proposals");
}

function run(model) {
  const result = spawnSync(process.execPath, [
    join(__dirname, "package_witness.cjs"), python, wheelCache, "--score-gate", "--vllm",
    "--check-trigger",
  ], {
    encoding: "utf8", env: { ...process.env, WITNESS_MODEL: model },
    stdio: ["ignore", "pipe", "inherit"],
  });
  if (result.error) throw result.error;
  assert.equal(result.status, 0, `${model} scoring failed`);
  const rows = result.stdout.trim().split("\n").map((line) => JSON.parse(line));
  assert.equal(new Set(rows.map(({ id }) => id)).size, rows.length);
  assert.ok(rows.length >= 12 && rows.every(({ model: verdict }) => typeof verdict?.detects === "boolean"));
  return rows;
}

const baseRows = run(base);
const adapterRows = run(adapter);
assert.deepEqual(baseRows.map(({ id }) => id), adapterRows.map(({ id }) => id));
const rows = baseRows.map((row, i) => {
  const candidate = adapterRows[i];
  assert.deepEqual(row.positive, candidate.positive);
  assert.deepEqual(row.neutral, candidate.neutral);
  return { id: row.id, base: { input: row.input, ...row.model }, adapter: { input: candidate.input, ...candidate.model } };
});
const basePassed = rows.filter((row) => row.base.detects).length;
const adapterPassed = rows.filter((row) => row.adapter.detects).length;
process.stdout.write(`${JSON.stringify({
  base, adapter, seed: Number(process.env.WITNESS_SEED ?? "42"), cases: rows.length,
  basePassed, adapterPassed,
  gains: rows.filter((row) => !row.base.detects && row.adapter.detects).map(({ id }) => id),
  regressions: rows.filter((row) => row.base.detects && !row.adapter.detects).map(({ id }) => id),
  rows,
}, null, 2)}\n`);
