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

The two synthetic-data pilots fell short of the advancement threshold.
The [historical-data pilot](witness_sft_pilot.md#historical-comparison-result)
passed it. The submission evaluation is pending.

## How to reproduce

```bash
# the one command from run.command in submission.yaml
```

<!-- GPUs it needs, the GPU type you measured on, and how many minutes it takes. -->

## What it builds on

<!-- Anyone else's published work you reused, with links, or "nothing". The same entries as builds_on. -->

## Limits

The candidate uses 12 training examples and a small holdout of non-security
package changes. One paired run does not establish a general training gain.

## Acknowledgment

<!-- Filled once per participant, after reading the Competition Terms and the README of this branch. -->

- Rules read and accepted by: @nikolas-sapa, 2026-12-05
