# Package release witnesses with Ministral 3

Team lead: @nikolas-sapa

A release note can tell you what changed without giving you an input
that demonstrates it. I tested whether a small Halo LoRA adapter
helps Ministral 3 turn that description into a regression test input.
The model returns one literal input. It does not write or execute a test.

## Method

I trained `mistralai/Ministral-3-8B-Instruct-2512-BF16` on 12 examples
from earlier Python package changes. Each answer came from a positive
control run against both pinned releases. A neutral control checks
that the result is specific to the stated change. The final evaluation
uses ten cases from six packages absent from training. Its grader
requires the specified difference between releases.

## Results

The adapter solved 4 of 10 cases, compared with 1 of 10 for stock BF16.
It gained cases in `wheel`, `pathable` and `flit-core` and kept the one
case stock solved.

| Evaluation seed | Stock BF16 | LoRA adapter |
| --- | ---: | ---: |
| 42 | 1/10 | 4/10 |
| 43 | 1/10 | 4/10 |
| 44 | 1/10 | 4/10 |

For the `pathable` case, the harness takes one decimal digit as a leaf
value and compares it to a leaf with value `1`. Stock returned `0.5`,
which the harness rejected. The adapter returned `0`: the old release
reported equality, and the fixed release reported inequality.

Both arms used the same prompt, evaluator and greedy decoding.
Two earlier synthetic-data pilots fell short of the advancement rule.
The repeats produced identical verdicts on one checkpoint. They do not
measure variation across training runs or performance on other packages.
The [receipts](witness_receipts/) include the misses on every seed.

## Reproduction

`bash competition/witness_reproduce.sh --out /tmp/witness-reproduce`
runs on one H100 in the public vLLM 0.32.0 image without a token. It
fetches the pinned package wheels and a pinned Node.js wheel, checks the
ten controls, serves the base with the adapter and scores both arms at
seeds 42, 43 and 44. From a fresh clone it gave stock 1/10 and the
adapter 4/10 at every seed, with the same verdict on every case as the
original runs. The [receipts](witness_receipts/repro/) hold its output.

To retrain, export `witness_train.jsonl` as the
[pilot protocol](witness_sft_pilot.md#historical-pilot) describes and run
the manifest's `finetune.command`. A retrain from a fresh clone used the
same export (same SHA-256) and matched the first loss exactly. Later
losses differed in the third decimal and the adapter bytes differ, but it
scored the same 4/10 against 1/10, with the same three gains, at every
seed.

| Input or artifact | SHA-256 |
| --- | --- |
| `witness_train.jsonl` | `e77187271bdc36b0f0bb03ec58d2d8fb2da68c0da6a42abb54edb996ebb608f5` |
| `adapter_model.safetensors` | `695dffbb1c6be2561cdf2e24dedfbd65816fb71afa530294515c66c22c6f74a2` |

## Third-party materials

This work uses Halo for LoRA training, Mistral's Ministral 3 BF16 weights,
vLLM for serving and pinned upstream Python package releases as the
behavior reference. The training conversations are handwritten examples
verified against those releases.

## Platforms used

The workstation had no NVIDIA GPU, so I used Modal for 12 Halo LoRA
optimizer steps and the paired BF16 evaluations. Each job used one H100.
For each of three seeds, the base and adapter ran on the same ten cases
in the same job. The training job took 274.1 seconds, including an adapter
reload. The evaluation jobs took 231.7 seconds for seed 42 and 255.7 seconds
for seeds 43 and 44 combined, including server startup. The clean-clone
reproduction of all three seeds took 304 seconds of function time
(356 seconds wall). The clean retrain took 285 seconds.
