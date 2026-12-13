const { readFileSync } = require("node:fs");
const { triggerPrompt } = require("./release_witness.cjs");

for (const line of readFileSync(process.argv[2], "utf8").split("\n")) {
  if (!line.trim()) continue;
  const job = JSON.parse(line);
  const rule = `${job.rule} A neutral input is ${JSON.stringify(job.neutral)}.`;
  process.stdout.write(`${JSON.stringify({ id: job.id, prompt: triggerPrompt({ ...job, rule }).join("\n") })}\n`);
}
