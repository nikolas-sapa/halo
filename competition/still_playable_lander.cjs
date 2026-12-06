const assert = require("node:assert/strict");
const path = require("node:path");

const frameMs = 1000 / 60;
const maxBurn = 60;
const coastLimit = 180;
const checkpoints = [
  { name: "short_fast", remaining: 24, descentSpeed: 65 },
  { name: "middle", remaining: 42, descentSpeed: 55 },
  { name: "long_fast", remaining: 72, descentSpeed: 75 },
];

function snapshot() {
  const scene = window.game.scene.getScene("Game");
  return {
    paused: scene.pause.isPaused,
    state: scene.state,
    lives: scene.lives,
    landings: scene.landings,
    fuel: scene.fuel,
    lander: scene.lander,
    remaining: scene.stageData.pad.y - scene.lander.y - 12,
  };
}

async function prepare(browser, url, checkpoint = checkpoints[1]) {
  const page = await browser.newPage();
  try {
    const origin = new URL(url).origin;
    await page.route("**/*", (route) => (
      new URL(route.request().url()).origin === origin ? route.continue() : route.abort()
    ));
    await page.goto(url, { waitUntil: "domcontentloaded" });
    await page.waitForFunction(() => window.game?.scene?.isActive("Menu"));
    await page.keyboard.press("Enter", { delay: 80 });
    await page.waitForFunction(() => window.game.scene.isActive("Game")
      && window.game.scene.getScene("Game").pause);
    const telemetry = await page.evaluate(({ remaining, descentSpeed }) => {
      const game = window.game;
      const scene = game.scene.getScene("Game");
      game.loop.stop();
      window.replayTime = performance.now();
      const { pad, gravity, wind } = scene.stageData;
      // Keep the upstream scene and physics; fix only the midflight checkpoint.
      scene.lander = { x: (pad.x1 + pad.x2) / 2, y: pad.y - remaining - 12, vx: 0, vy: descentSpeed, angle: 0 };
      const event = new Event("gamepaddisconnected");
      Object.defineProperty(event, "gamepad", { value: { index: 0, connected: false } });
      window.dispatchEvent(event);
      return { gravity, wind, remaining, descentSpeed };
    }, checkpoint);
    assert.equal((await page.evaluate(snapshot)).paused, true);
    return { page, telemetry };
  } catch (error) {
    await page.close();
    throw error;
  }
}

async function advance(page, frames) {
  await page.evaluate(({ count, delta }) => {
    const game = window.game;
    for (let i = 0; i < count; i++) {
      const scene = game.scene.getScene("Game");
      if (scene.state !== "flying") return;
      window.replayTime += delta;
      game.step(window.replayTime, delta);
    }
  }, { count: frames, delta: frameMs });
}

async function replay(browser, url, burnFrames, checkpoint) {
  const { page, telemetry } = await prepare(browser, url, checkpoint);
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  try {
    const before = await page.evaluate(snapshot);
    await advance(page, 6);
    assert.deepEqual(await page.evaluate(snapshot), before);
    await page.keyboard.down("Escape");
    await advance(page, 1);
    await page.keyboard.up("Escape");
    const resumed = await page.evaluate(snapshot);
    assert.equal(resumed.paused, false);
    assert.deepEqual(resumed.lander, before.lander);
    let commandedBurn = 0;
    if (burnFrames === "feedback") {
      for (let frame = 0; frame < coastLimit; frame += 6) {
        const observation = await page.evaluate(snapshot);
        if (observation.state !== "flying") break;
        const burn = observation.lander.vy > 34 && commandedBurn < maxBurn;
        if (burn) {
          await page.keyboard.down("Space");
          commandedBurn += 6;
        }
        await advance(page, 6);
        if (burn) await page.keyboard.up("Space");
      }
    } else {
      if (burnFrames > 0) {
        await page.keyboard.down("Space");
        await advance(page, burnFrames);
        await page.keyboard.up("Space");
        commandedBurn = burnFrames;
      }
      await advance(page, coastLimit - burnFrames);
    }
    const after = await page.evaluate(snapshot);
    assert.deepEqual(errors, []);
    return {
      telemetry,
      burnFrames: commandedBurn,
      outcome: after.state,
      continued: after.landings === before.landings + 1 && after.lives === before.lives,
    };
  } finally {
    await page.close();
  }
}

async function plan(browser, url) {
  const { page } = await prepare(browser, url);
  try {
    return await page.evaluate(async ({ burnLimit, coastFrames, delta }) => {
      const { stepLander, touchdown } = await import("/GH-Arcade/games/lander/rules.ts");
      const { lander, fuel, stageData } = window.game.scene.getScene("Game");
      const feasible = [];
      for (let burn = 0; burn <= burnLimit; burn++) {
        let state = { lander, fuel };
        for (let frame = 0; frame < coastFrames; frame++) {
          state = stepLander(state.lander, { turn: 0, thrust: frame < burn }, stageData, state.fuel, delta);
          const outcome = touchdown(state.lander, stageData.ground, stageData.pad);
          if (outcome.kind === "landed") feasible.push(burn);
          if (outcome.kind !== "flying") break;
        }
      }
      if (!feasible.length) throw new Error("No landing within the hold and coast budget");
      return feasible[Math.floor(feasible.length / 2)];
    }, { burnLimit: maxBurn, coastFrames: coastLimit, delta: frameMs / 1000 });
  } finally {
    await page.close();
  }
}

async function main() {
  const pkg = process.env.PLAYWRIGHT_PACKAGE;
  if (!pkg || !path.isAbsolute(pkg)) throw new Error("Set PLAYWRIGHT_PACKAGE to an absolute path");
  const url = process.env.LANDER_LOOPBACK_URL;
  if (!url || !/^http:\/\/127\.0\.0\.1:\d+\/GH-Arcade\/games\/lander\/$/.test(url)) {
    throw new Error("Set LANDER_LOOPBACK_URL to the local GH Arcade Lander page");
  }
  const { chromium } = require(pkg);
  const browser = await chromium.launch();
  try {
    if (process.argv.includes("--feedback")) {
      for (const checkpoint of checkpoints) {
        const feedback = await replay(browser, url, "feedback", checkpoint);
        const fixed = await replay(browser, url, 30, checkpoint);
        const noThrust = await replay(browser, url, 0, checkpoint);
        assert.deepEqual(await replay(browser, url, "feedback", checkpoint), feedback);
        assert.equal(feedback.continued, true);
        assert.equal(noThrust.outcome, "crashed");
        assert.equal(noThrust.continued, false);
        process.stdout.write(`${JSON.stringify({ checkpoint: checkpoint.name, feedback, fixed, noThrust })}\n`);
      }
      return;
    }
    const planned = await plan(browser, url);
    const reference = await replay(browser, url, planned);
    const noThrust = await replay(browser, url, 0);
    assert.deepEqual(await replay(browser, url, planned), reference);
    assert.deepEqual(await replay(browser, url, 0), noThrust);
    assert.equal(reference.continued, true);
    assert.equal(noThrust.continued, false);
    assert.equal(noThrust.outcome, "crashed");
    const candidate = process.env.LANDER_BURN_FRAMES;
    const result = { reference, noThrust };
    if (candidate !== undefined) {
      if (!/^\d{1,2}$/.test(candidate) || Number(candidate) > maxBurn) {
        throw new Error(`LANDER_BURN_FRAMES must be an integer from 0 to ${maxBurn}`);
      }
      result.candidate = await replay(browser, url, Number(candidate));
    }
    process.stdout.write(`${JSON.stringify(result)}\n`);
  } finally {
    await browser.close();
  }
}

main().catch((error) => {
  process.stderr.write(`${error.stack}\n`);
  process.exitCode = 1;
});
