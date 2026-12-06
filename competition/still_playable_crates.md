# Replay on Neon Crates

Chromium completed the original Neon Crates level after a simulated
controller disconnect. Closing the pause menu alone did not finish the
level. Restarting and then solving it produced the same final board as
the successful replay, but the move count first returned to zero. The
checker rejected both controls.

The checker observes calls to the live puzzle's restart method and
detects replacement of the puzzle object. It does not infer a restart
from the selected test scenario.

The test uses the MIT-licensed [GH Arcade][arcade] checkout at
`ef5c1bf377b7f4392a6d44e0c3350238815b27b0`. It runs the upstream
game and reads its dev-mode scene state. No game code changed. Each
condition ran twice on fresh pages and produced matching snapshots.
Keyboard events came from Chromium; the disconnect event was synthetic.

Run the pinned checkout's `npm run dev` with dependencies from its lock
file, then from the Halo checkout run:

```bash
PLAYWRIGHT_PACKAGE=/absolute/path/to/playwright \
CRATES_LOOPBACK_URL=http://127.0.0.1:5173/GH-Arcade/games/crates/ \
node competition/still_playable_crates.cjs
```

To run both upstream checks from a clean pinned checkout with its
dependencies installed, use a free loopback port:

```bash
PLAYWRIGHT_PACKAGE=/absolute/path/to/playwright \
bash competition/still_playable_upstream.sh /path/to/GH-Arcade 19836
```

The runner verifies the upstream revision, starts and stops its own Vite
server, and writes Chromium receipts for Crates and Lander to stdout.
It does not run inference.

The first level is a scripted control. It takes two Right taps after
the interruption. Add `--planner` to the direct Crates command to test
levels 2 through 6. The harness takes two moves from the upstream
solution, interrupts play, then plans again from the live board after
Resume. All five completed in the original run, in 7, 7, 10, 14 and
14 total moves. These are checkpoints created from solvable prefixes.
They do not measure recovery from arbitrary player mistakes. The
planner reads the board state, so this experiment tests the keyboard
handoff and does not establish a model training gap.

## Remapped controls

Add `--remap` to replay three saved right-key bindings, J, K and L.
The default Right arrow made no progress in all three runs. Reading the
current label from the game's settings and tapping that key finished all
three original runs. This tests a real mismatch between default and
current controls. A script can resolve it when the game exposes the
current binding, so this case does not call for training.

With `MINISTRAL_LOOPBACK_URL` set, `--remap` also gives local stock
Ministral 3 8B Q4_K_M a default-control instruction that conflicts
with the current setting. It chose the live binding in all three
cases, and each choice finished the original run in Chromium. These
cases vary the key on the same board. Both the script and model solved
them, so keep this check as a regression test.

## Next game

Neon Lander uses held keys, timed thrust, fuel and velocity. The game
exposes a seeded daily stage and separate outcomes for landing and
crashing. Neon Echo is a weaker choice: if the input includes the
displayed pad sequence and position, a script can replay the suffix.

Before scoring a model on Lander, verify that a fixed-frame replay can
land from a pinned midflight state and that releasing the controls does
not also land. Keep the original attempt by checking the life count.
Use the same telemetry and held-key budget for both the model and a
scripted controller. No Lander result is recorded yet.

[arcade]: https://github.com/TMHSDigital/GH-Arcade/tree/ef5c1bf377b7f4392a6d44e0c3350238815b27b0
