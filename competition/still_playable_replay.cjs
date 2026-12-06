const assert = require("node:assert/strict");
const { createRequire } = require("node:module");
const path = require("node:path");

// PROVES: trusted keyboard input can close a menu without continuing a task.
// SHORTCUT: this browser fixture simulates disconnects; it does not test physical controllers.
const fixture = `
<main tabindex="0" aria-label="Parcel route"></main>
<button type="button">Resume</button>
<output aria-live="polite"></output>
<script>
const game = document.querySelector("main");
const resume = document.querySelector("button");
const output = document.querySelector("output");
let run = 1;
let position = 0;
let deliveries = 0;
let phase = "playing";
let routed = true;
const events = [];
function record(kind, trusted = false) {
  events.push({kind, run, position, deliveries, phase, trusted});
  output.textContent = "Run " + run + ": " + deliveries + " delivered";
}
window.replay = {
  begin() {
    game.focus();
    position = 1;
    record("picked_up");
    window.dispatchEvent(new Event("gamepaddisconnected"));
  },
  setFault(value) { game.dataset.fault = value; },
  read() { return structuredClone(events); },
};
window.addEventListener("gamepaddisconnected", () => {
  phase = "paused";
  routed = false;
  resume.focus();
  record("controller_lost");
});
resume.addEventListener("click", event => {
  phase = "playing";
  if (game.dataset.fault === "restart") {
    run++;
    position = 0;
    deliveries = 0;
  }
  routed = game.dataset.fault !== "focus_only";
  game.focus();
  record("resumed", event.isTrusted);
});
game.addEventListener("keydown", event => {
  if (event.key !== "ArrowRight" || phase !== "playing") return;
  record("key_received", event.isTrusted);
  if (!routed) return;
  position++;
  if (position === 2) {
    deliveries++;
    record("delivered", event.isTrusted);
  }
});
</script>`;

function classify(events) {
  const lost = events.find((event) => event.kind === "controller_lost");
  if (!lost) return false;
  return events.slice(events.indexOf(lost) + 1).some(
    (event) => event.kind === "delivered" && event.trusted && event.run === lost.run
      && event.deliveries > lost.deliveries,
  );
}

async function capture(browser, fault) {
  const page = await browser.newPage();
  await page.setContent(fixture);
  await page.evaluate((value) => {
    window.replay.setFault(value);
    window.replay.begin();
  }, fault);
  await page.keyboard.press("Enter");
  await page.keyboard.press("ArrowRight");
  await page.keyboard.press("ArrowRight");
  const events = await page.evaluate(() => window.replay.read());
  await page.close();
  return events;
}

async function main() {
  const packagePath = process.env.PLAYWRIGHT_PACKAGE;
  if (!packagePath || !path.isAbsolute(packagePath)) {
    throw new Error("PLAYWRIGHT_PACKAGE must point to an installed Playwright package");
  }
  const { chromium } = createRequire(__filename)(packagePath);
  const browser = await chromium.launch({ headless: true });
  try {
    for (const [fault, expected] of [["none", true], ["focus_only", false], ["restart", false]]) {
      const first = await capture(browser, fault);
      assert.deepEqual(await capture(browser, fault), first);
      assert.equal(first.filter((event) => event.kind === "key_received" && event.trusted).length, 2);
      const menuClosed = first.some((event) => event.kind === "resumed" && event.trusted);
      assert.equal(menuClosed, true);
      const delivered = first.some((event) => event.kind === "delivered");
      assert.equal(delivered, fault !== "focus_only");
      const continued = classify(first);
      assert.equal(continued, expected);
      process.stdout.write(`${JSON.stringify({ fault, menuClosed, delivered, continued, events: first })}\n`);
    }
  } finally {
    await browser.close();
  }
}

main().catch((error) => {
  process.stderr.write(`${error.stack}\n`);
  process.exitCode = 1;
});
