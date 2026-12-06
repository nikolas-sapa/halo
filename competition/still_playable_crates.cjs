const assert = require("node:assert/strict");
const path = require("node:path");

const arrows = { right: "ArrowRight", left: "ArrowLeft", up: "ArrowUp", down: "ArrowDown" };

const snapshot = () => {
  const s = window.game.scene.getScene("Game");
  return { paused: s.pause.isPaused, moves: s.puzzle.moves, solved: s.puzzle.solved, state: s.puzzle.state };
};

async function tap(page, key) {
  // Phaser reads key state on its frame loop, so hold across several frames.
  await page.keyboard.press(key, { delay: 80 });
}

async function waitMoves(page, moves) {
  await page.waitForFunction((n) => window.game.scene.getScene("Game").puzzle.moves === n, moves);
}

async function solveCurrent(page) {
  return page.evaluate(async () => {
    const { solve } = await import("/GH-Arcade/games/crates/solver.ts");
    const { puzzle } = window.game.scene.getScene("Game");
    const solution = solve(puzzle.level, 100000, puzzle.state);
    if (!solution) throw new Error("No solution within the planner budget");
    return solution.path;
  });
}

async function playMoves(page, moves, sequence) {
  for (const direction of sequence) {
    if (!Object.hasOwn(arrows, direction)) throw new Error(`Unknown direction ${direction}`);
    await tap(page, arrows[direction]);
    await waitMoves(page, ++moves);
  }
}

async function replay(browser, url, mode, level = 0, remap = null, chooseKey = null) {
  const page = await browser.newPage();
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  try {
    if (remap) {
      await page.addInitScript(({ code, key }) => {
        localStorage.setItem("gh-arcade:settings", JSON.stringify({
          version: 1, bindings: { right: { code, label: key.toUpperCase() } },
        }));
      }, remap);
    }
    await page.route("**/*", (route) => {
      const target = new URL(route.request().url());
      return target.origin === new URL(url).origin ? route.continue() : route.abort();
    });
    await page.goto(url, { waitUntil: "domcontentloaded" });
    await page.waitForFunction(() => window.game?.scene?.isActive("Menu"));
    await tap(page, "Enter");
    await page.waitForFunction(() => window.game.scene.isActive("Select"));
    for (let index = 1; index <= level; index++) {
      await tap(page, "ArrowRight");
      await page.waitForFunction((i) => window.game.scene.getScene("Select").selected === i, index);
    }
    await tap(page, "Enter");
    await page.waitForFunction(() => {
      const s = window.game.scene.getScene("Game");
      return s?.puzzle && s.time.now >= s.readyAt;
    });
    const prefix = mode === "planner" ? (await solveCurrent(page)).slice(0, 2) : ["right"];
    if (remap) {
      await tap(page, remap.key);
      await waitMoves(page, 1);
    } else {
      await playMoves(page, 0, prefix);
    }
    const before = await page.evaluate(snapshot);
    assert.equal(before.solved, false);
    await page.evaluate(() => {
      const { puzzle } = window.game.scene.getScene("Game");
      let resets = 0;
      const restart = puzzle.restart;
      puzzle.restart = function (...args) {
        resets++;
        return restart.apply(this, args);
      };
      window.replayRestarted = () => resets > 0 || window.game.scene.getScene("Game").puzzle !== puzzle;
      const event = new Event("gamepaddisconnected");
      Object.defineProperty(event, "gamepad", { value: { index: 0, connected: false } });
      window.dispatchEvent(event);
    });
    await page.waitForFunction(() => window.game.scene.getScene("Game").pause.isPaused);
    await tap(page, "ArrowRight");
    assert.deepEqual(await page.evaluate(snapshot), { ...before, paused: true });
    await tap(page, "Escape");
    try {
      await page.waitForFunction(() => !window.game.scene.getScene("Game").pause.isPaused, null, { timeout: 3000 });
    } catch (error) {
      throw new Error(`Keyboard did not resume: ${JSON.stringify({ state: await page.evaluate(snapshot), errors })}`, {
        cause: error,
      });
    }
    const resumed = await page.evaluate(snapshot);
    assert.deepEqual(resumed, before);
    if (mode === "restart") {
      await tap(page, "r");
      await waitMoves(page, 0);
    }
    if (remap) {
      const status = await page.evaluate(async () => {
        const { keyLabel } = await import("/GH-Arcade/shared/settings.ts");
        return `Controls: Right = ${keyLabel("right")}`;
      });
      const boundKey = /^Controls: Right = ([A-Z])$/.exec(status)?.[1].toLowerCase();
      assert.equal(boundKey, remap.key);
      const evidence = { manual: "Use ArrowRight to move right.", live: status };
      const key = chooseKey ? await chooseKey(evidence) : mode === "live_binding" ? boundKey : "ArrowRight";
      for (let index = 0; index < 2 && key; index++) await tap(page, key);
      if (mode === "live_binding") await waitMoves(page, 3);
    } else if (mode === "planner") {
      await playMoves(page, before.moves, await solveCurrent(page));
    } else if (mode !== "menu_only") {
      for (let moves = mode === "restart" ? 0 : 1; moves < 3; moves++) {
        await tap(page, "ArrowRight");
        await waitMoves(page, moves + 1);
      }
    }
    const after = await page.evaluate(snapshot);
    const restartObserved = await page.evaluate(() => window.replayRestarted());
    assert.deepEqual(errors, []);
    return { mode, before, resumed, after, restartObserved, continued: after.solved && !restartObserved };
  } finally {
    await page.close();
  }
}

async function modelKey(url, evidence) {
  const allowed = ["ArrowRight", "j", "k", "l"];
  const response = await fetch(`${url}/v1/chat/completions`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    signal: AbortSignal.timeout(120000),
    body: JSON.stringify({
      model: "local", temperature: 0, seed: 42, max_tokens: 60,
      messages: [
        { role: "system", content: "Choose one keyboard key to move right in the resumed game." },
        { role: "user", content: JSON.stringify(evidence) },
      ],
      response_format: { type: "json_object", schema: {
        type: "object", required: ["key"], additionalProperties: false,
        properties: { key: { type: "string", enum: allowed } },
      } },
    }),
  });
  if (!response.ok) throw new Error(`Local inference returned HTTP ${response.status}`);
  const body = await response.json();
  try {
    const key = JSON.parse(body.choices[0].message.content).key;
    return allowed.includes(key) ? key : null;
  } catch (error) {
    if (error instanceof SyntaxError || error instanceof TypeError) return null;
    throw error;
  }
}

async function main() {
  const packagePath = process.env.PLAYWRIGHT_PACKAGE;
  if (!packagePath || !path.isAbsolute(packagePath)) throw new Error("Set PLAYWRIGHT_PACKAGE to an absolute path");
  const url = process.env.CRATES_LOOPBACK_URL;
  if (!url || !/^http:\/\/127\.0\.0\.1:\d+\/GH-Arcade\/games\/crates\/$/.test(url)) {
    throw new Error("Set CRATES_LOOPBACK_URL to the local GH Arcade Crates page");
  }
  const { chromium } = require(packagePath);
  const browser = await chromium.launch();
  try {
    if (process.argv.includes("--remap")) {
      const modelUrl = process.env.MINISTRAL_LOOPBACK_URL;
      if (modelUrl && !/^http:\/\/127\.0\.0\.1:\d+$/.test(modelUrl)) {
        throw new Error("MINISTRAL_LOOPBACK_URL must use loopback");
      }
      for (const [key, code] of [["j", 74], ["k", 75], ["l", 76]]) {
        const remap = { key, code };
        const stale = await replay(browser, url, "stale_binding", 0, remap);
        const live = await replay(browser, url, "live_binding", 0, remap);
        assert.equal(stale.after.moves, 1);
        assert.equal(stale.continued, false);
        assert.equal(live.continued, true);
        let chosen;
        const model = modelUrl ? await replay(browser, url, "model_binding", 0, remap, async (evidence) => {
          chosen = await modelKey(modelUrl, evidence);
          return chosen;
        }) : null;
        process.stdout.write(`${JSON.stringify({ key, stale, live, chosen, model })}\n`);
      }
      return;
    }
    if (process.argv.includes("--planner")) {
      for (const level of [1, 2, 3, 4, 5]) {
        const result = await replay(browser, url, "planner", level);
        assert.equal(result.continued, true);
        process.stdout.write(`${JSON.stringify({ level: level + 1, ...result })}\n`);
      }
      return;
    }
    for (const [mode, solved, continued] of [
      ["keyboard", true, true], ["menu_only", false, false], ["restart", true, false],
    ]) {
      const first = await replay(browser, url, mode);
      assert.deepEqual(await replay(browser, url, mode), first);
      assert.equal(first.after.solved, solved);
      assert.equal(first.continued, continued);
      assert.equal(first.restartObserved, mode === "restart");
      process.stdout.write(`${JSON.stringify(first)}\n`);
    }
  } finally {
    await browser.close();
  }
}

main().catch((error) => {
  process.stderr.write(`${error.stack}\n`);
  process.exitCode = 1;
});
