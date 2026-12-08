# Submission

<!-- One page at most. This file says in words what submission.yaml says in fields, so keep the two in step:
update this file in the same commit as the manifest, and state no number here that the manifest does not hold. -->

## Track

- Track: `ft-mistral`
- Model: `mistralai/Ministral-3-8B-Instruct-2512-BF16`
- Category (optimization tracks): <!-- data-processing | tokenization | sft-step-time | async-rl | weight-sync | other -->
- Reference row (optimization tracks): <!-- the row ID, the same value as extra.reference_row in submission.yaml -->
- Best-use tracks: <!-- modal, baseten, nebius, openrouter, firecrawl, lovable, white-circle, or none -->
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
Both arms ran on one Modal H100 with vLLM 0.32.0, a 4096-token context
and greedy decoding. The [pilot results](witness_sft_pilot.md#historical-comparison-result)
include the two earlier synthetic-data runs.

## How to reproduce

```bash
python /workspace/scripts/training/sft.py /workspace/competition/witness_sft_pilot.yaml \
  --max_steps=12 --save_steps=12 --model_revision=fb3313d27dd71163eb24636a1845883489b542f2
```

Run training in a scratch directory containing `witness_train.jsonl`.
The [pilot protocol](witness_sft_pilot.md#historical-pilot) shows how to
export that file and score the base and adapter separately. The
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
