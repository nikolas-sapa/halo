# Regression witness pilot

Stock Ministral distinguished two of four deliberately changed landing
rules. The model proposed one input per description. The evaluator ran
the same input through the upstream and changed rules and required
different outcomes. It counted different crash reasons as different
outcomes even when both versions crashed.

| Changed rule | Stock result |
| --- | --- |
| Exclude the exact speed limit | Miss. It chose 46, above both limits. |
| Ignore excessive leftward drift | Pass. It chose negative drift beyond the limit. |
| Accept one foot on the pad | Miss. Both feet were on the pad, and both versions rejected the descent speed. |
| Report drift before speed | Pass. Both limits were exceeded. |

All four manually constructed witnesses distinguished their changes.
A normal landing distinguished none. Those are evaluator controls,
not competing baselines. All changes were made to in-memory copies of
the upstream JavaScript; no upstream source files changed.

Run the pinned GH Arcade development build used in
[Replay on Neon Crates](still_playable_crates.md), then run:

```bash
LANDER_WITNESS_ROOT=http://127.0.0.1:19835 \
MINISTRAL_LOOPBACK_URL=http://127.0.0.1:19833 \
node competition/lander_witness.cjs
```

The model was local Ministral 3 8B Q4_K_M with constrained JSON,
temperature zero and seed 42. Omit the model URL to run only the
controls.

This replaces keyboard planning with a narrower task: turn a suspected
behavior change into one executable regression test. Before training,
compare against a boundary and interaction heuristic on other upstream
rule families. These four authored changes belong to one function and
do not establish transfer or a gain over a script.
