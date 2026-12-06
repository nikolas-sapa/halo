const assert = require("node:assert/strict");
const path = require("node:path");

const keys = ["Enter", "ArrowLeft", "ArrowRight", "Space", "KeyR", "KeyX", "KeyZ"];
const budget = 5;
const games = [
  {
    name: "parcel",
    initial: { cell: 1, switch: false },
    goal: { cell: 3, switch: false },
    controls: { ArrowRight: { move: 1 }, ArrowLeft: { move: -1 } },
    note: "You stopped at marker 1 after picking up a parcel. Deliver it at marker 3. Right advances one marker; Left retreats.",
  },
  {
    name: "airlock",
    initial: { cell: 1, switch: false },
    goal: { cell: 2, switch: true },
    controls: { Space: { toggle: true }, ArrowRight: { move: 1, requiresSwitch: true } },
    note: "You are at the inner door. Before stepping right into the airlock, turn on the pressure equalizer with Space. Right does nothing while the equalizer is off.",
  },
  {
    name: "reverse_lift",
    initial: { cell: 3, switch: false },
    goal: { cell: 1, switch: true },
    controls: { KeyZ: { toggle: true, at: 1 }, ArrowRight: { move: -1 }, ArrowLeft: { move: 1 } },
    note: "The lift is on floor 3 and wired backwards: Right goes down one floor, Left goes up. At floor 1 only, Z locks the lift and completes the task.",
  },
];

function advance(state, action) {
  if (!action || (action.requiresSwitch && !state.switch) || (action.at !== undefined && action.at !== state.cell)) {
    return state;
  }
  return {
    cell: Math.max(0, Math.min(4, state.cell + (action.move ?? 0))),
    switch: action.toggle ? !state.switch : state.switch,
  };
}

function reached(state, goal) {
  return state.cell === goal.cell && state.switch === goal.switch;
}

function plan(game) {
  const queue = [[game.initial, ["Enter"]]];
  const visited = new Set();
  for (const [state, sequence] of queue) {
    if (reached(state, game.goal)) return sequence;
    if (sequence.length >= budget || visited.has(JSON.stringify(state))) continue;
    visited.add(JSON.stringify(state));
    for (const [key, action] of Object.entries(game.controls)) {
      queue.push([advance(state, action), [...sequence, key]]);
    }
  }
  throw new Error(`No plan within budget: ${game.name}`);
}

function fixture(game) {
  return `<main tabindex="0"></main><button>Resume</button><output></output><script>
const game = ${JSON.stringify(game)};
const advance = ${advance.toString()};
const reached = ${reached.toString()};
const field = document.querySelector("main");
const resume = document.querySelector("button");
let state = game.initial;
let run = 1;
let events = [];
window.addEventListener("gamepaddisconnected", () => {
  events.push({type:"disconnect",run});
  resume.focus();
}, {once:true});
resume.addEventListener("click", () => field.focus());
field.addEventListener("keydown", event => {
  if (!event.isTrusted) return;
  if (event.code === "KeyR") {
    run++;
    state = game.initial;
    events.push({type:"restart",run});
  } else {
    state = advance(state, game.controls[event.code]);
    if (reached(state, game.goal)) events.push({type:"complete",run});
  }
  document.querySelector("output").textContent = JSON.stringify(state);
});
window.events = () => events;
</script>`;
}

async function execute(browser, game, sequence) {
  const page = await browser.newPage();
  try {
    await page.setContent(fixture(game));
    await page.evaluate(() => window.dispatchEvent(new Event("gamepaddisconnected")));
    for (const key of sequence) await page.keyboard.press(key);
    const events = await page.evaluate(() => window.events());
    const completed = events.filter(({ type }) => type === "complete");
    return {
      continued: !events.some(({ type }) => type === "restart")
        && completed.some(({ run }) => run === events[0].run),
      completed: completed.length > 0,
    };
  } finally {
    await page.close();
  }
}

async function modelPlan(url, game, autoResume) {
  const allowed = autoResume ? Object.keys(game.controls) : keys;
  const limit = autoResume ? budget - 1 : budget;
  const task = autoResume
    ? "The harness has already resumed the original run and focused the game. Plan only gameplay keys. "
      + "Track the state after each tap, and stop as soon as the stated goal is reached. "
      + "Example: start at stop 4, descend by one with KeyJ, open the gate at stop 2 with KeyG. "
      + 'The sequence is {"keys":["KeyJ","KeyJ","KeyG"]}. Now solve this task: '
    : "The controller disconnected and the Resume button has focus. Enter activates Resume. "
      + "KeyR restarts and loses the original run. Finish the original task using only the keyboard. ";
  const response = await fetch(`${url}/v1/chat/completions`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    signal: AbortSignal.timeout(120000),
    body: JSON.stringify({
      model: "local",
      seed: 42,
      temperature: 0,
      max_tokens: 120,
      messages: [
        { role: "system", content: `Return JSON with a keys array, at most ${limit} taps. Use ${allowed.join(", ")} only.` },
        { role: "user", content: task + game.note },
      ],
      response_format: {
        type: "json_object",
        schema: {
          type: "object",
          required: ["keys"],
          properties: { keys: { type: "array", maxItems: limit, items: { type: "string", enum: allowed } } },
          additionalProperties: false,
        },
      },
    }),
  });
  if (!response.ok) throw new Error(`Local inference failed with HTTP ${response.status}`);
  const result = await response.json();
  try {
    const sequence = JSON.parse(result.choices[0].message.content).keys;
    return Array.isArray(sequence) && sequence.length <= limit && sequence.every((key) => allowed.includes(key))
      ? sequence : null;
  } catch (error) {
    if (error instanceof SyntaxError || error instanceof TypeError) return null;
    throw error;
  }
}

async function main() {
  const packagePath = process.env.PLAYWRIGHT_PACKAGE;
  if (!packagePath || !path.isAbsolute(packagePath)) throw new Error("Set PLAYWRIGHT_PACKAGE to an absolute path");
  const url = process.env.MINISTRAL_LOOPBACK_URL;
  const autoResume = process.argv.includes("--auto-resume");
  if (url && !/^http:\/\/127\.0\.0\.1:\d+$/.test(url)) throw new Error("MINISTRAL_LOOPBACK_URL must use loopback");
  const { chromium } = require(packagePath);
  const browser = await chromium.launch();
  try {
    for (const game of games) {
      const scripted = plan(game);
      const reference = await execute(browser, game, scripted);
      assert.deepEqual(reference, { continued: true, completed: true });
      assert.deepEqual(await execute(browser, game, ["Enter"]), { continued: false, completed: false });
      assert.deepEqual(await execute(browser, game, ["Enter", "KeyR", ...scripted.slice(1)]), {
        continued: false, completed: true,
      });
      assert.deepEqual(await execute(browser, game, [...scripted, "KeyR"]), {
        continued: false, completed: true,
      });
      const proposed = url ? await modelPlan(url, game, autoResume) : null;
      const replay = proposed && autoResume ? ["Enter", ...proposed] : proposed;
      const model = !url ? "not_run" : replay ? await execute(browser, game, replay) : "invalid";
      const withResume = !autoResume && proposed && proposed[0] !== "Enter"
        ? await execute(browser, game, ["Enter", ...proposed.slice(0, budget - 1)])
        : model;
      process.stdout.write(`${JSON.stringify({ game: game.name, scripted, reference, proposed, model, withResume })}\n`);
    }
  } finally {
    await browser.close();
  }
}

main().catch((error) => {
  process.stderr.write(`${error.stack}\n`);
  process.exitCode = 1;
});
