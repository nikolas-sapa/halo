# Submission

<!-- One page at most. This file says in words what submission.yaml says in fields, so keep the two in step:
update this file in the same commit as the manifest, and state no number here that the manifest does not hold. -->

## Track

- Track: `ft-mistral`
- Model: `mistralai/Ministral-3-8B-Instruct-2512-BF16`
- Category (optimization tracks): <!-- data-processing | tokenization | sft-step-time | async-rl | weight-sync | other -->
- Reference row (optimization tracks): <!-- the row ID, the same value as extra.reference_row in submission.yaml -->
- Best-use tracks: `modal`, `lovable`
- Team lead: @nikolas-sapa
- Branch of the public fork that holds the final code: `work`

## What changed and why

Release Witness reads a description of a behavior change between two pinned
Python package releases and emits one input that empirically distinguishes
them: the harness executes the input against both releases and checks that the
behavior changes as described. The submitted model is the pinned Ministral
base plus the witness-pilot-v3 LoRA plus a rejection fine-tuning (RFT) LoRA,
merged into one checkpoint. Its training data was built by mining API changes
across 65 packages, sampling 16 candidate answers per case from the pilot
model, and keeping only answers verified correct by executing both pinned
releases in Modal sandboxes — 59 verified answers from 54 cases. All scoring
is execution-based; cases whose controls fail are excluded and listed.

## Result

On m-holdout2 — 160 mined cases package-disjoint from all training data and
frozen before any model evaluation, 156 scored after control exclusions —
stock BF16 solved 11 and the submitted model solved 22, identically at
evaluation seeds 42, 43 and 44. On the v10 handwritten holdout (20 cases,
frozen before evaluation) the token-free reproduction measures the submitted
model at 9 against stock 9 at each seed (the Modal evaluation measured 10;
one borderline greedy generation flips with vLLM serving nondeterminism, and
the manifest conditions spell this out). On the pilot-era v3 split the
submitted model solves 5 of 10 against stock 1 of 10 at every seed, extending
the 4-of-10 improvement of the adapter it builds on by one more case. Both arms ran in the same job per
seed, on one Modal H100, vLLM 0.32.0, 4096-token context, greedy decoding.

## How to reproduce

```bash
bash competition/witness_reproduce_v2.sh --out /tmp/witness-reproduce
```

On one H100 in the public vLLM 0.32.0 image, the script needs no token.
It fetches the pinned wheels and a pinned Node.js wheel, checks the v3 and
v10 controls, serves the stock base and the public merged model
`niksapa/release-witness-ministral3-8b` one at a time, and scores both at
seeds 42, 43 and 44. The mined-holdout scoring path needs Halo's Modal
sandbox backend, so it is not part of the token-free rerun; its receipts,
per-case verdicts included, are committed under
[witness_rl_receipts/v2/](witness_rl_receipts/v2/) for seeds 42, 43 and 44,
and the earlier pipeline receipts under [witness_receipts/](witness_receipts/).

## What it builds on

Nothing.

## Limits

The gain concentrates on mined API-diff cases, which are narrower and more
formulaic than handwritten ones; on fresh handwritten holdouts the submitted
model is about even with stock. A pre-registered promotion rule requiring a
handwritten improvement of at least 3 cases was not met, and the model was
submitted anyway on the strength of the mined-holdout result; the writeup
discloses this. The repeats check one checkpoint at three evaluation seeds,
not variation across training runs.

## Acknowledgment

<!-- Filled once per participant, after reading the Competition Terms and the README of this branch. -->

- Rules read and accepted by: @nikolas-sapa, 2026-12-05
