# Replay on Neon Lander

Stock local Ministral 3 8B Q4_K_M chose a 30-frame thrust and landed on
the original attempt in Chromium. A planner using the game's physics
selected a 45-frame hold and also landed.
Coasting without thrust crashed. The positive and negative scripted
controls each reproduced on a fresh page.

The MIT-licensed [GH Arcade][arcade] dev build runs its own physics and
keyboard handling. The harness pins an upright state over the pad,
dispatches a synthetic controller-disconnect event and steps Chromium
at 60 simulation frames per second. It checks that the paused state is
unchanged and counts a landing only if no life was lost.

The model saw the 42-pixel altitude, 55-pixel-per-second descent,
28-pixel-per-second-squared gravity, 85-pixel-per-second-squared upward
thrust, and 45-pixel-per-second limit at contact. It returned one hold
duration in the range 0 to 60 frames, followed by coasting. The run
used temperature zero, seed 42 and constrained JSON.

```bash
PLAYWRIGHT_PACKAGE=/absolute/path/to/playwright \
LANDER_LOOPBACK_URL=http://127.0.0.1:5173/GH-Arcade/games/lander/ \
LANDER_BURN_FRAMES=30 node competition/still_playable_lander.cjs
```

The planner searches all 61 allowed hold durations in the upstream
physics before replaying its choice with the keyboard. It reads the
full terrain and is an oracle for this action space. This one checkpoint
has no wind or lateral motion. Stock passed and the oracle found a legal
solution, so do not train on this Lander setup.

[arcade]: https://github.com/TMHSDigital/GH-Arcade/tree/ef5c1bf377b7f4392a6d44e0c3350238815b27b0
