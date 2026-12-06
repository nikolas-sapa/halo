# Replay on Neon Crates

Chromium completed the original Neon Crates level after a simulated
controller disconnect. Closing the pause menu alone did not finish the
level. Restarting and then solving it produced the same final board as
the successful replay, but the move count first returned to zero. The
checker rejected both controls.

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

The first level is a scripted control. It takes two Right taps after
the interruption. The upstream solver also handles harder boards given
the board state, so a model score on these puzzles alone would not
justify training. Use a different game mechanic to test whether prose
instructions and observable state leave a gap for the model.

[arcade]: https://github.com/TMHSDigital/GH-Arcade/tree/ef5c1bf377b7f4392a6d44e0c3350238815b27b0
