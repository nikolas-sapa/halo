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

## Probe selection

The scripted selector settled 18 of 18 replay comparisons. Local
Ministral 3 8B Q4_K_M with constrained JSON settled 14; choosing the
first option settled eight. The 18 comparisons reuse the same three
Chromium traces across six option orders. They are a position check,
not 18 independent cases. On two orders, Ministral chose the delivery
audit, which cannot tell an original delivery from one after a restart.

`still_playable_probe.py` compares observation views of captured traces.
It counts a view as decisive if the compatible fixture cases agree on
whether the original task continued. It does not test model-generated
input or run each view as a separate browser action.

Do not train a model to choose among these views. When an adapter
declares which view reports task progress and run identity, the scripted
selector can choose it directly. Reopen this candidate only for games
without that adapter, where the model must generate an input sequence
from game-specific instructions and the browser grades its execution.
