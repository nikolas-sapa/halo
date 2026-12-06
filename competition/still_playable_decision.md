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
Chromium traces across six option orders to check for position bias.
On two orders, Ministral chose the delivery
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

## Generated key sequences

`still_playable_sequence.cjs` drove Chromium with generated key
sequences on three authored browser fixtures: a parcel route, an airlock
with a prerequisite, and a lift with reversed controls. A breadth-first
planner with access to each fixture's transition table finished all three
original tasks. Closing the menu alone finished none. Restarting before
or after the goal failed every continuation check, even when the browser
recorded a completion.

Constrained local Ministral 3 8B Q4_K_M finished none of the original
tasks from the prose notes. Every output omitted the first Resume key.
Adding Resume deterministically within the key budget recovered one
task. The airlock sequence reached the goal then restarted. The lift
sequence never pressed the lock key. The planner reads the fixture
transition tables, while the model sees only the prose notes.

Stock Ministral passed all three on the same fixtures with `--auto-resume`.
This mode handles Resume in the harness, restricts output to each game's
legal keys, and shows a worked example with separate controls. The run
changed all three together, so it does not isolate which change accounts
for the gain. The restart controls still fail as expected.

Do not train on this pack. To test transfer, freeze this baseline and
replay independent games with distinct controls. Keep each game entirely
in one split and score completion and loss of progress separately.

## Offline scoring

For these reversible fixtures, continuation requires the game to
remain at the goal after the last tap. Each control that leaves or
undoes the goal records a completion and fails continuation.
The three saved `--auto-resume` proposals still pass. All three saved
strict proposals still fail without automatic Resume.

Set `STILL_PLAYABLE_PROPOSALS` to a JSONL file with one `game` and
`proposed` pair per fixture. Use the same `--auto-resume` setting as
the original run. Leave `MINISTRAL_LOOPBACK_URL` unset to score without
inference. Recorded verdicts in the input file are ignored.

## Longer plans

The frozen `--auto-resume --challenge` prompt passed two of three
additional authored fixtures with local Ministral 3 8B Q4_K_M. The
planner with structured rules passed all three. Each goal needs four
gameplay taps. Ministral retracted the bridge one tap early, so its
final movement was blocked. It completed the freight and brake tasks.
The browser rejected the menu-only, restart and undo controls. Controls
may exceed the model's tap budget to exercise the grader directly.

The single miss shows where to look next, but it does not establish a
training gap on independently built games.
