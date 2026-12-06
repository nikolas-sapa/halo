const assert = require("node:assert/strict");
const path = require("node:path");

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

async function replay(browser, url, mode) {
  const page = await browser.newPage();
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  try {
    await page.route("**/*", (route) => {
      const target = new URL(route.request().url());
      return target.origin === new URL(url).origin ? route.continue() : route.abort();
    });
    await page.goto(url, { waitUntil: "domcontentloaded" });
    await page.waitForFunction(() => window.game?.scene.isActive("Menu"));
    await tap(page, "Enter");
    await page.waitForFunction(() => window.game.scene.isActive("Select"));
    await tap(page, "Enter");
    await page.waitForFunction(() => {
      const s = window.game.scene.getScene("Game");
      return s?.puzzle && s.time.now >= s.readyAt;
    });
    await tap(page, "ArrowRight");
    await waitMoves(page, 1);
    const before = await page.evaluate(snapshot);
    await page.evaluate(() => {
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
    let restartObserved = false;
    if (mode === "restart") {
      await tap(page, "r");
      await waitMoves(page, 0);
      restartObserved = true;
    }
    if (mode !== "menu_only") {
      for (let moves = restartObserved ? 0 : 1; moves < 3; moves++) {
        await tap(page, "ArrowRight");
        await waitMoves(page, moves + 1);
      }
    }
    const after = await page.evaluate(snapshot);
    assert.deepEqual(errors, []);
    return { mode, before, resumed, after, restartObserved, continued: after.solved && !restartObserved };
  } finally {
    await page.close();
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
    for (const [mode, solved, continued] of [
      ["keyboard", true, true], ["menu_only", false, false], ["restart", true, false],
    ]) {
      const first = await replay(browser, url, mode);
      assert.deepEqual(await replay(browser, url, mode), first);
      assert.equal(first.after.solved, solved);
      assert.equal(first.continued, continued);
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
