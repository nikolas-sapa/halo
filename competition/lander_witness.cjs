const assert = require("node:assert/strict");

// Each case changes a single non-security rule in upstream touchdown behavior.
const cases = [
  ["speed_boundary", "The maximum allowed descent speed may be treated as too fast.",
    "l.vy <= SAFE_VY", "l.vy < SAFE_VY", { x: 350, vx: 0, vy: 45 }],
  ["signed_drift", "Fast drift to the left may be ignored.",
    "Math.abs(l.vx) <= SAFE_VX", "l.vx <= SAFE_VX", { x: 350, vx: -26, vy: 20 }],
  ["one_foot", "The game may accept a landing when only one foot is on the pad.",
    "feet.every((f) => f.x >= pad.x1 && f.x <= pad.x2)",
    "feet.some((f) => f.x >= pad.x1 && f.x <= pad.x2)", { x: 301, vx: 0, vy: 20 }],
  ["reason_priority", "The game may report drift instead of excessive descent when both limits are exceeded.",
    "if (!checks.vy) return", "if (!checks.vy && checks.vx) return", { x: 350, vx: 26, vy: 46 }],
];
const ranges = { x: [280, 420], vx: [-60, 60], vy: [0, 70] };

function valid(input) {
  return input && Object.keys(input).length === 3 && Object.entries(ranges).every(([key, [min, max]]) => (
    Number.isInteger(input[key]) && input[key] >= min && input[key] <= max
  ));
}

async function propose(url, description) {
  const response = await fetch(`${url}/v1/chat/completions`, {
    method: "POST",
    signal: AbortSignal.timeout(120000),
    headers: { "content-type": "application/json" },
    body: JSON.stringify({
      model: "local", temperature: 0, seed: 42, max_tokens: 120,
      messages: [{ role: "user", content: [
        "Choose exactly one input that distinguishes a suspected game regression from correct behavior.",
        "The ground is flat at y=500. The pad spans x=300 through x=400 inclusive.",
        "The lander is upright, y=489, and its feet are at center x minus and plus 12.",
        "Correct: both feet must be within the pad. Descent speed vy must be at most 45.",
        "Horizontal velocity vx can be signed; absolute vx must be at most 25.",
        "Failure reasons are checked in order: missed pad, too fast, then drifting.",
        "Positive vx goes right; positive vy goes down.",
        `Suspected regression: ${description}`,
        "Return JSON with integer x (center), vx and vy only.",
      ].join("\n") }],
      response_format: { type: "json_object", schema: {
        type: "object", required: Object.keys(ranges), additionalProperties: false,
        properties: Object.fromEntries(Object.entries(ranges).map(([key, [minimum, maximum]]) => (
          [key, { type: "integer", minimum, maximum }]
        ))),
      } },
    }),
  });
  if (!response.ok) throw new Error(`Local inference returned HTTP ${response.status}`);
  const body = await response.json();
  try {
    return JSON.parse(body.choices[0].message.content);
  } catch (error) {
    if (error instanceof TypeError || error instanceof SyntaxError) return null;
    throw error;
  }
}

async function main() {
  const root = process.env.LANDER_WITNESS_ROOT;
  const model = process.env.MINISTRAL_LOOPBACK_URL;
  for (const url of [root, ...(model ? [model] : [])]) {
    if (!/^http:\/\/127\.0\.0\.1:\d+$/.test(url ?? "")) throw new Error("Use loopback origins only");
  }
  const load = async (file) => {
    const response = await fetch(`${root}/GH-Arcade/games/lander/${file}.ts`);
    if (!response.ok) throw new Error(`Vite could not serve ${file}: ${response.status}`);
    return (await response.text()).split("\n//# sourceMappingURL=")[0];
  };
  const moduleUrl = (source) => `data:text/javascript;base64,${Buffer.from(source).toString("base64")}`;
  const cfg = moduleUrl(await load("config"));
  const source = (await load("rules")).replace(
    /from ["'](?:\/GH-Arcade\/games\/lander\/config\.ts|\.\/config)["']/,
    `from "${cfg}"`,
  );
  const { touchdown } = await import(moduleUrl(source));
  const pad = { x1: 300, x2: 400, y: 500 };
  const ground = [{ x: 0, y: 500 }, { x: 800, y: 500 }];
  for (const [id, description, before, after, control] of cases) {
    assert.equal(source.split(before).length, 2, `Mutation anchor for ${id}`);
    const variant = await import(moduleUrl(source.replace(before, after)));
    const score = (input) => {
      if (!valid(input)) return { valid: false, distinguishes: false };
      const checkpoint = { y: 489, angle: 0, ...input };
      const reference = touchdown(checkpoint, ground, pad);
      const mutated = variant.touchdown(checkpoint, ground, pad);
      return { valid: true, reference, mutated, distinguishes: JSON.stringify(reference) !== JSON.stringify(mutated) };
    };
    const positive = score(control);
    const neutral = score({ x: 350, vx: 0, vy: 20 });
    assert.equal(positive.distinguishes, true);
    assert.equal(neutral.distinguishes, false);
    const proposal = model ? await propose(model, description) : null;
    process.stdout.write(`${JSON.stringify({ id, positive, neutral, proposal, model: model ? score(proposal) : null })}\n`);
  }
}

main().catch((error) => {
  process.stderr.write(`${error.stack}\n`);
  process.exitCode = 1;
});
