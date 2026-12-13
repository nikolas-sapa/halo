# Verified-reward experiment plan

Fixed on 2026-12-12 before any mined case, sample or adapter in this
experiment existed. The submission candidate stays `witness-pilot-v3`
unless this experiment meets the promotion rule below.

## Question

Every earlier recipe trained on at most 27 handwritten rows. Can rewards
from executing both pinned releases replace handwritten answers, so the
model learns from many more verified cases than we can write by hand?

## Recipe

1. Case factory. Diff the public API of consecutive releases of Python
   packages that appear in no earlier training set, development set or
   scored split, and in no v9 package. Turn each removed or added name,
   and each added or removed parameter, into a case with a fixed harness
   (`hasattr` or `inspect.signature`), a positive input and a neutral
   input. Keep a case only if both controls pass on the pinned wheels.
   The rule text comes from a fixed template; no model writes it.
2. Sampling. Serve the pinned BF16 base with the `witness-pilot-v3`
   adapter on vLLM and draw 16 completions per case at temperature 1.0
   with the original trigger prompt.
3. Rewards. Execute every completion against both releases in Halo's
   Modal sandbox backend. Reward 1.0 when the input produces the
   specified old and new results, 0.1 when it runs on both releases
   without the change, 0.0 otherwise. Keep only groups with mixed rewards.
4. Training. Merge `witness-pilot-v3` into the base, then train a new
   LoRA on the merged weights with Halo offline GRPO (`loss_type: dapo`,
   `kl_beta: 0`) for one epoch over the kept groups.

## Evaluation

V9 holds 20 new handwritten cases from at least 10 packages absent from
every earlier split, every training export and the mined pool. Its
controls pass before any arm is scored. Three arms run in one H100 job
with vLLM 0.32.0, a 4096-token context, greedy decoding, seed 42, one
proposal per case and the original trigger prompt: stock BF16,
`witness-pilot-v3` and the RL adapter.

A second, larger holdout, m-holdout, comes from the same case factory
run on packages outside the training pool, v9 and every earlier split.
It is fixed before any model is scored on it and holds at least 150
cases from at least 30 packages. The same three arms score it in the
same job and settings. It measures the mined-case distribution at a
scale ten handwritten cases cannot; v9 measures transfer to handwritten
cases. Both are reported in full.

Linux controls, run before any model was scored on m-holdout, passed
153 of 158 cases. All five failures are `coolname` cases: both releases
raise `UnicodeDecodeError` on import under the container's C locale,
for the positive and the neutral input alike. As with every split, a
case whose controls fail is not scored, so m-holdout is scored on 153
cases from 49 packages.

Promote the RL adapter only if, at seed 42, it solves at least 3 more
v9 cases than `witness-pilot-v3`, with gains in at least 2 packages.
Losses are reported but do not veto on their own. A qualifying result
is repeated at seeds 43 and 44, and the RL adapter is then also scored
on the frozen v3 split for reporting only. Nothing in v3 to v9 is used
to train or tune this recipe.

## Result of the first run

At seed 42 on v9, stock solved 11 of 20, `witness-pilot-v3` 10 and the
RL adapter 2. On the 153 scored m-holdout cases, stock solved 11,
`witness-pilot-v3` 11 and the RL adapter 14. The RL adapter does not
meet the promotion rule. Its v9 inputs drifted to look-alike Unicode
characters (`۹۹۹۹` for `999999`). Only 54 of the 311 training groups held
a solved completion; the other 257 contrasted valid misses with errors,
with no positive target and no KL anchor.

## Second run

Fixed after the first result and before any fresh holdout exists. V9
and m-holdout are spent and select nothing below.

Arms, each a new LoRA on the merged `witness-pilot-v3` weights, trained
only on the 379 mined training cases and their existing samples:

- RFT: supervised training on verified solves, up to four distinct
  solved completions per case, Halo SFT with the pilot's LoRA settings,
  one epoch.
- GRPO-solve: offline GRPO on the 54 groups that hold a solve, rewards
  1.0 for a solve and 0.0 otherwise, `kl_beta: 0.05`,
  `learning_rate: 5.0e-06`, one epoch.

Fresh holdouts, frozen before any arm is scored: v10, 20 handwritten
cases from at least 10 packages absent from every earlier split,
training pool and holdout; m-holdout2, at least 150 mined cases from at
least 30 such packages. Arms scored together in one H100 job at seed 42
with the v9 settings: stock, `witness-pilot-v3`, RFT and GRPO-solve.

Promote an arm only if it solves at least 3 more v10 cases than
`witness-pilot-v3`, with gains in at least 2 packages, and solves at
least as many m-holdout2 cases. If both qualify, take the one with more
v10 solves. A promoted arm is repeated at seeds 43 and 44.
