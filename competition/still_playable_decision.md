# Browser replay diagnostic

The pause menu closed on all three Chromium replays. Only one replay
continued the original task. The focus-only case received keyboard input
without delivering the parcel. The restart case delivered a parcel in a
new run. A menu-only check gave two false passes, and a delivery check
that ignored run identity gave one.

`still_playable_replay.cjs` repeats each case on a fresh page and compares
the event traces. The scripted check classified all three cases using
trusted input, a delivery event, and the original run identifier. The
disconnect event is synthetic. The fixture exercises the browser's
keyboard and focus handling; it does not test a physical controller.

```bash
PLAYWRIGHT_PACKAGE=/absolute/path/to/playwright node competition/still_playable_replay.cjs
```

Keep the scripted check as the grader. Give stock Ministral and a scripted
selector the same initial observations and a choice of one replay probe.
Measure whether the probe settles continuation, and count unnecessary
holds and unsupported passes separately. Use games with different task
mechanics before making a training decision. There is no model result yet.
