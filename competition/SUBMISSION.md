# Submission

<!-- One page at most. This file says in words what submission.yaml says in fields, so keep the two in step:
update this file in the same commit as the manifest, and state no number here that the manifest does not hold. -->

## Track

- Track: `ft-mistral`
- Model: `mistralai/Ministral-3-8B-Instruct-2512-BF16`
- Category (optimization tracks): <!-- data-processing | tokenization | sft-step-time | async-rl | weight-sync | other -->
- Reference row (optimization tracks): <!-- the row ID, the same value as extra.reference_row in submission.yaml -->
- Best-use tracks: `modal`
- Team lead: @nikolas-sapa
- Branch of the public fork that holds the final code: <!-- for example work -->

## What changed and why

Given a described change between two Python package releases, Ministral 3 proposes
one literal input. The evaluator passes that input to both pinned releases and
checks for the specified behavior change. The candidate Halo LoRA adapter
trains on verified historical changes from development packages. The
evaluation uses different packages.

## Result

Stock BF16 solved 1 of 10 held-out cases and the historical-data adapter
solved 4 of 10 on each of three evaluation seeds: 42, 43 and 44.
Both arms ran together for each seed, on one Modal H100 per job. They used
vLLM 0.32.0, a 4096-token context and greedy decoding.
The [pilot results](witness_sft_pilot.md#historical-comparison-result)
include the two earlier synthetic-data runs.

## How to reproduce

```bash
bash competition/witness_reproduce.sh --out /tmp/witness-reproduce
```

On one H100 in the public vLLM 0.32.0 image, the script needs no token.
It fetches the pinned wheels and a pinned Node.js wheel, checks the
controls, serves the base with the adapter and scores both arms at
seeds 42, 43 and 44. `WITNESS_ADAPTER` names the adapter repository
or a local directory. Run from a fresh clone, it matched every frozen
verdict. To retrain, run the `finetune.command` in the manifest on the
`witness_train.jsonl` export described in the
[pilot protocol](witness_sft_pilot.md#historical-pilot). An adapter
retrained from a fresh clone gave the same scores. The
[receipts](witness_receipts/) record every proposal and verdict.

## What it builds on

<!-- Anyone else's published work you reused, with links, or "nothing". The same entries as builds_on. -->

## Limits

The candidate uses 12 training examples and a small holdout of non-security
package changes. The repeats check one checkpoint, not variation across
training runs or other packages.

## Acknowledgment

<!-- Filled once per participant, after reading the Competition Terms and the README of this branch. -->

- Rules read and accepted by: @nikolas-sapa, 2026-12-05
