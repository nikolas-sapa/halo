const assert = require("node:assert/strict");

const operations = ["begin", "timeout", "0", "1", "2", "3"];
const limit = 7;
const cases = [
  ["watch_guard", "A correct pad press during playback may advance the sequence.",
    "if (state.phase !== \"input\")", "if (state.phase !== \"input\" && state.phase !== \"watch\")"],
  ["early_clear", "The round may clear one press too early.",
    "if (pos >= state.sequence.length)", "if (pos >= state.sequence.length - 1)"],
  ["last_life", "A miss with one life left may return to playback instead of ending the run.",
    "const over = lives <= 0", "const over = lives < 0"],
  ["dirty_retry", "A successful retry after a miss may incorrectly get credit for a clean round.",
    "clean: state.clean", "clean: true"],
];
const smoke = ["0", "begin", "0", "2", "begin", "0", "1"];
const controls = [["0"], ["begin", "0"], ["begin", "timeout", "begin", "timeout"], smoke];

function load(source) {
  return import(`data:text/javascript;base64,${Buffer.from(source).toString("base64")}`);
}

function trace(rules, actions) {
  let state = rules.startRun(2, [0, 1]);
  return actions.map((action) => {
    const step = action === "begin" ? { state: rules.beginInput(state) }
      : action === "timeout" ? rules.timeout(state) : rules.press(state, Number(action));
    state = step.state;
    return step;
  });
}

async function proposal(url, description) {
  const response = await fetch(`${url}/v1/chat/completions`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    signal: AbortSignal.timeout(120000),
    body: JSON.stringify({
      model: "local", temperature: 0, seed: 42, max_tokens: 160,
      messages: [{ role: "user", content: [
        "Generate one regression test trace, at most seven actions, that distinguishes the described bug.",
        "The memory game starts in playback, two lives, with pad sequence 0 then 1.",
        "Pressing a pad during playback is ignored. 'begin' finishes playback and opens input.",
        "During input, correct presses advance and the last correct press clears the round.",
        "A wrong press or 'timeout' costs one life. If any lives remain, playback starts over.",
        "After a miss, a later clear in the same round is not clean. Outside input a timeout is ignored.",
        `Suspected bug: ${description}`,
        "Return JSON with actions, each one of begin, timeout, 0, 1, 2, 3 as strings.",
      ].join("\n") }],
      response_format: { type: "json_object", schema: {
        type: "object", required: ["actions"], additionalProperties: false,
        properties: { actions: { type: "array", minItems: 1, maxItems: limit,
          items: { type: "string", enum: operations } } },
      } },
    }),
  });
  if (!response.ok) throw new Error(`Inference HTTP ${response.status}`);
  const body = await response.json();
  try {
    return JSON.parse(body.choices[0].message.content)?.actions;
  } catch (error) {
    if (error instanceof TypeError || error instanceof SyntaxError) return null;
    throw error;
  }
}

async function main() {
  const root = process.env.ECHO_WITNESS_ROOT;
  const model = process.env.MINISTRAL_LOOPBACK_URL;
  for (const url of [root, ...(model ? [model] : [])]) {
    if (!/^http:\/\/127\.0\.0\.1:\d+$/.test(url ?? "")) throw new Error("Use loopback origins only");
  }
  const response = await fetch(`${root}/GH-Arcade/games/echo/judge.ts`);
  if (!response.ok) throw new Error(`Vite HTTP ${response.status}`);
  const source = (await response.text()).split("\n//# sourceMappingURL=")[0];
  const upstream = await load(source);
  for (const [index, [id, description, before, after]] of cases.entries()) {
    const count = source.split(before).length - 1;
    assert.equal(count, id === "watch_guard" ? 2 : 1, `Mutation anchor for ${id}`);
    const variant = await load(source.replace(before, after));
    const score = (actions) => {
      if (!Array.isArray(actions) || !actions.length || actions.length > limit
        || !actions.every((action) => operations.includes(action))) return { valid: false, detects: false };
      const normal = trace(upstream, actions);
      const changed = trace(variant, actions);
      const first = normal.findIndex((step, i) => JSON.stringify(step) !== JSON.stringify(changed[i]));
      return first < 0 ? { valid: true, detects: false }
        : { valid: true, detects: true, action: first + 1, normal: normal[first], changed: changed[first] };
    };
    assert.equal(score(controls[index]).detects, true);
    assert.equal(score(["begin"]).detects, false);
    const actions = model ? await proposal(model, description) : null;
    process.stdout.write(`${JSON.stringify({
      id, smoke: score(smoke), actions, model: model ? score(actions) : null,
    })}\n`);
  }
}

main().catch((error) => {
  process.stderr.write(`${error.stack}\n`);
  process.exitCode = 1;
});
