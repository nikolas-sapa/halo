# Release Witness: execution-verified release regression inputs with Ministral 3

Team lead: @nikolas-sapa

A release note can tell you what changed without giving you an input that
demonstrates it. Release Witness turns a description of a behavior change
between two pinned Python package releases into one literal input that
empirically distinguishes them. The harness executes the input against both
releases and checks that the behavior changes as described. The model never
writes or executes a test itself; it answers with a single literal.

The submitted model is the pinned Ministral 3 base plus the witness-pilot-v3
LoRA plus a rejection fine-tuning (RFT) LoRA, merged into one checkpoint:
[niksapa/release-witness-ministral3-8b](https://huggingface.co/niksapa/release-witness-ministral3-8b).
All data is at
[niksapa/release-witness-data](https://huggingface.co/datasets/niksapa/release-witness-data),
and the showcase writeup is at
[release-witness-lab.lovable.app](https://release-witness-lab.lovable.app).

## Method

The bottleneck in this task is verified training data: an answer only counts
if executing it against both pinned releases proves the described difference.
I built a case factory that diffs the public API of consecutive PyPI releases,
turns each added or removed name or parameter into a case, and keeps a case
only if its controls pass when run against both wheels. It produced 379
execution-checked training cases from 65 packages (snapshot SHA-256
`bc91da3593e974bbcf08899fd6a9144f967732ec47cf0533607fd8a77ccd2d26`).

The pilot model (a 12-example handwritten LoRA) sampled 16 candidate answers
per case at temperature 1.0 on vLLM: 6,064 answers. Halo's Modal sandbox
backend executed every answer against both pinned releases, alongside 758
positive and neutral controls, all of which scored as expected. 199 answers
were verified correct. Rejection fine-tuning trained on the 59 verified
answers from the 54 cases that had at least one solve: one epoch of Halo LoRA
SFT (rank 16, alpha 32) on top of the merged pilot weights, 15 optimizer
steps. The RFT LoRA was then merged into the checkpoint that is submitted.

## Results

m-holdout2 is 160 mined cases from 45 packages, package-disjoint from all
training data and frozen before any model evaluation. Four `pydicom` cases
are excluded because their controls fail at scoring time; 156 cases are
scored. The results were identical at evaluation seeds 42, 43 and 44:

| Arm | m-holdout2 (156 mined) | v10 (20 handwritten) | v3 (10 pilot-era) |
| --- | ---: | ---: | ---: |
| Stock BF16 | 11 | 9 | 1 |
| witness-pilot-v3 (adapter) | 12 | 10 | 4 |
| **Release Witness (RFT, submitted)** | **22** | **9-10** | **5** |

v10 is a second frozen holdout of 20 handwritten cases from 11 fresh
packages. On it the submitted model is even with stock: the token-free
reproduction measures 9 of 20 at every seed, and the Modal evaluation
measured 10 of 20 at every seed. The difference is one borderline greedy
generation — a 10-digit versus 20-digit integer literal on
texttable_integer_string_precision — that flips with vLLM serving
nondeterminism between the two serving setups; every other verdict is
identical. On the pilot-era v3 split the submitted model solves 5 of 10 at
every seed, one case more than the pilot adapter it builds on, with no
losses. The v9 handwritten holdout tells the same story for the
pilot adapter (stock 11, pilot 10 of 20).

The honest reading: execution-verified rejection training doubled solves on
unseen mined cases of the same kind it trained on, without degrading
handwritten-case performance — but it did not improve handwritten-case
performance either. Mined cases are narrower and more formulaic than
handwritten ones, and the writeup does not claim otherwise.

## The rule we overrode, disclosed

Before the second training run we fixed a promotion rule in
[witness_rl_plan.md](witness_rl_plan.md): a new model replaces the pilot
adapter only if it solves at least 3 more cases than the pilot on the fresh
handwritten holdout. The RFT model did not meet that rule — it tied the pilot
on v10. We submitted it anyway, because it more than doubled stock
performance on a larger, frozen, package-disjoint holdout while tying on
handwritten cases, and the alternative submission (the pilot adapter) shows
no gain over stock on any fresh split. This override is a judgment call made
after seeing the results, and judges should weight it as they see fit.

## What did not work

A first verified-reward run trained offline GRPO on all 311 mixed-reward
groups with no KL anchor. It collapsed: on v9 it solved 2 of 20 against 10
for the pilot it started from, and its inputs drifted to look-alike Unicode
characters. Only 54 of the 311 groups contained any correct answer, which is
the likely cause, but we did not isolate it. That model was not promoted.
A second GRPO arm restricted to groups containing a solve, with a KL anchor,
scored 14 of 156 on m-holdout2 and 9 of 20 on v10, and was not promoted
either. The pilot adapter's original 4-of-10 against 1-of-10 on its own v3
split (three seeds, token-free reproduced) did not generalize to fresh
handwritten splits. Every one of these results is in the receipts.

## Reproduction

```bash
bash competition/witness_reproduce_v2.sh --out /tmp/witness-reproduce
```

On one H100 in the public vLLM 0.32.0 image, token-free: the script fetches
the pinned package wheels and a pinned Node.js wheel, checks the v3 and v10
controls, serves the stock base and the public merged model one at a time,
and scores both at seeds 42, 43 and 44. A fresh-clone run of exactly this
command on the unmodified public image finished in 513 seconds of function
time and produced the v3 and v10 numbers above; its output is in
[witness_receipts/repro/v2_rft/](witness_receipts/repro/v2_rft/). The mined-holdout scoring path needs
Halo's Modal sandbox backend and credentials, so it cannot be part of the
token-free rerun; its per-case receipts for all three seeds are committed
under [witness_rl_receipts/v2/](witness_rl_receipts/v2/), and earlier
pipeline receipts under [witness_receipts/](witness_receipts/).

## Third-party materials

This work uses Halo for training, Mistral's Ministral 3 BF16 weights, vLLM
for serving, and pinned upstream Python package releases as the behavior
reference. The mined cases derive from public PyPI release artifacts of the
65 training packages and the holdout packages. No other published work is
reused.

## Platforms used

Modal ran every GPU job and every execution check, one H100 per job: Halo
LoRA SFT for the pilot (12 steps, 274 s), vLLM sampling of 6,064 candidate
answers, reward verification of all 6,822 control and completion evaluations
inside Modal sandboxes, offline GRPO (622 steps), the RFT run (15 steps,
69 s of training) and the GRPO-solve run (108 steps), and all holdout
scoring, likewise sandboxed. Two Modal workspaces were used (niksapa150 and
nikolas-sapalidis) because the first hit its spend limit in the middle of
the second run. Lovable hosts the public writeup and results showcase at
[release-witness-lab.lovable.app](https://release-witness-lab.lovable.app),
built and iterated through the Lovable MCP.

## Limits

Repeats check one checkpoint at three evaluation seeds, not variation across
training runs. The mined cases are API-diff-shaped: naming an added function,
passing a removed parameter. Real release notes describe subtler behavior,
and the handwritten splits — closer to that distribution — show no gain. The
task itself is narrow by design: one literal input, no multi-step programs,
Python packages only.
