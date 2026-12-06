# Regression witnesses in Neon Echo

Stock Ministral exposed one of four deliberate changes to the Neon
Echo state machine. A fixed smoke trace exposed three. The trace
pressed a pad during playback, entered input, made a correct press
and a mistake, then cleared the round on retry. It used the same
seven-action limit as the model and was identical for every change.
It was written with knowledge of this game and these cases.

| Changed rule | Stock | Fixed trace |
| --- | --- | --- |
| Accept a press during playback | Miss | Pass |
| Clear one press early | Pass | Pass |
| Continue after the last life | Miss | Miss |
| Give clean credit after a miss | Miss | Pass |

The model repeatedly cleared the round before issuing the actions
that had to create a miss. The checker ran both versions and compared
the reported outcome and state after every action. All four targeted
controls revealed a change; starting input alone revealed none.

This result and the [Lander pilot](lander_witness.md) expose real
planning errors on authored mutations. Echo does not justify a
training run: its game-specific smoke test beats stock, and separate
upstream projects and real historical regressions have not been tested.

Use the [pinned GH Arcade checkout](still_playable_crates.md) and run:

```bash
ECHO_WITNESS_ROOT=http://127.0.0.1:19835 \
MINISTRAL_LOOPBACK_URL=http://127.0.0.1:19833 \
node competition/echo_witness.cjs
```

The model was local Ministral 3 8B Q4_K_M, temperature zero, seed 42,
with constrained JSON. Without the model URL the script runs the
controls and fixed trace only.
