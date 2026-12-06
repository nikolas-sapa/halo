# Main and partner entry gates

The current artifact reproduces the stock model's three successful fixture
replays without inference. It is a rehearsal for a judge rerun, not a
post-training result.

```bash
STILL_PLAYABLE_PROPOSALS=competition/still_playable_stock_proposals.jsonl \
  node competition/still_playable_sequence.cjs --auto-resume
```

Set `PLAYWRIGHT_PACKAGE` to an absolute path to an installed Playwright
package with Chromium. The command uses saved local Ministral 3 8B Q4_K_M
outputs from the run recorded in `still_playable_decision.md`.

## Main track

Use independently built games with pinned revisions and documented licenses.
Split by game before training. Compare the exact BF16 stock checkpoint,
a script with the same task description and controls, and the tuned model.
Keep the prompt, menu handling, action budget and evaluator fixed between
model runs. Report per-game continuation, invalid plans, and loss of
progress. Require a gain over both baselines on held-out games without
more false passes on broken fallback controls. Publish the adapter,
datasets, one-command evaluator and negative controls with the writeup.

## Partner tracks

| Partner | Contribution | Evidence needed |
| --- | --- | --- |
| Modal | Reproduce the BF16 comparison on a fresh worker without cached outputs | Pinned image, model and data revisions, paired outputs, runtime and billing receipt |
| Lovable | Let a judge compare traces and inspect why completion after restart fails | Live replay tied to public receipts, including a deliberately failing trace |
| White Circle | Test a training reward for preserving progress | Compare with and without the reward on the same held-out games; keep Chromium as the independent grader |

Only list partners that ran and have evidence in the manifest and writeup.
Spend no credits on a reward comparison until the main task has a measured gap.

The saved participant guide says December 13 at 11:59 p.m. Pacific.
The checked-out manifest says December 10 at 11:59 p.m. CET.
Verify the current organizer rules before relying on the later cutoff.
