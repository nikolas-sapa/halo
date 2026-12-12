# Witness SFT pilot

The generator emits 64 synthetic conversations across four rule
families: numeric boundaries, event order, combined filters and
conditional string handling. It checks each answer and neutral input
against simulated old and fixed behavior. It reads no package cases,
model proposals or evaluation files. The 64 rows vary four underlying
rule templates, so the row count does not imply 64 independent skills.

From the checkout inside the Halo image, set `HALO_SCRATCH` to a
verified, mounted scratch directory. Run from that directory so the
recipe's relative data and checkpoint paths stay outside the checkout:

```bash
checkout="$PWD"
(
  cd "${HALO_SCRATCH:?Set HALO_SCRATCH to the mounted scratch directory}" &&
  python "$checkout/competition/witness_sft_data.py" > witness_train.jsonl &&
  python "$checkout/scripts/training/sft.py" "$checkout/competition/witness_sft_pilot.yaml" \
    --model_revision="${BASE_REVISION:?Set BASE_REVISION to the base model commit}"
)
```

The draft recipe requests 16 optimizer steps with rank-16 LoRA on the
Ministral 3 8B text projections. Before the full pilot, check dataset
loading, response masking and trainable-module selection in the Halo
image. Verify that a saved adapter loads for inference.

The first Modal H100 smoke test used model revision
`fb3313d27dd71163eb24636a1845883489b542f2`. Halo rejected every
training row before the first optimizer step because the rendered
conversations exceeded 512 tokens. The revised recipe allows 768
tokens; the smoke log shows rendered rows up to 658 tokens.

The revised recipe completed 16 optimizer steps on one Modal H100
80 GB at that revision, with batch size one, four accumulation steps
and seed 42. The trainer reported mean training loss of 0.9788 and
652 unmasked output tokens. The saved `checkpoint-16` adapter
reloaded in PEFT against the pinned BF16 base. These checks establish
that training and adapter loading work. The frozen comparison below
measures task performance.

The [package split](package_witness.md#frozen-split-results) screens
for headroom. Its quantized stock results are not the BF16 baseline.
## Paired screening

On a prepared vLLM worker, serve the BF16 base and the saved LoRA
adapter from one loopback endpoint. Use the same base revision as
training and verify that `/v1/models` lists both names. For example,
start the server in the Halo vLLM image with:

```bash
base=mistralai/Ministral-3-8B-Instruct-2512-BF16
vllm serve "$base" --dtype bfloat16 --host 127.0.0.1 --port 19833 \
  --revision "$BASE_REVISION" --enable-lora --max-lora-rank 16 \
  --lora-modules "witness-pilot=$ADAPTER_DIR"
```

From an environment with Node.js, Python 3.12, the pinned wheel cache
and access to that loopback endpoint, run:

```bash
MINISTRAL_LOOPBACK_URL=http://127.0.0.1:19833 WITNESS_SEED=42 \
node competition/witness_pair.cjs python3.12 "$WHEEL_CACHE" \
  mistralai/Ministral-3-8B-Instruct-2512-BF16 witness-pilot
```

Both arms use the same single-call trigger prompt, JSON schema,
greedy decoding and deterministic grader. The receipt lists paired
gains and regressions alongside the totals. `WITNESS_SEED` sets the
request seed; with greedy decoding it is not a source of sampling
variance. This command scores the existing screening split. Reserve
new package families for the final comparison and keep the screening
packages out of training.

## Final split controls

Ten unscored cases span seven packages outside the screening split.
The `typing-extensions` cases cover sentinel representation and
identity after a pickle round trip. `importlib-resources` covers the
removal of a deprecated keyword. The time cases cover a `pytz` offset
update and two `python-dateutil` parsing changes. The NumPy cases
check the container returned by sparse `meshgrid` and a median
reduction that keeps an empty axis. `typing-inspection` tests nested
type aliases, and `filelock` tests registering the same receiver
and bound method twice without acquiring a lock. Run the controls
against the cached versions with:

```bash
node competition/package_witness.cjs python3.12 "$WHEEL_CACHE" --final-controls
```

This mode rejects inference and saved proposals. NumPy defaults to
CPython 3.12 macOS arm64 wheels. On Linux, set `WITNESS_NUMPY_WHEEL_TAGS`
to the two tag suffixes from the unpacked cache directory names, with
the tag for 2.4.6 first and the tag for 2.5.5 second. Separate them
with one comma. The runner checks that NumPy imports from the selected
directory before it scores behavior.

All ten control pairs passed on macOS arm64 and Linux x86_64. The
Linux run used CPython 3.12.10 and Node 18.20.4. Both Linux NumPy
wheels used the tag `cp312-cp312-manylinux_2_27_x86_64.manylinux_2_28_x86_64`.
Require the controls to pass on the inference worker before scoring.

The cases and expected outcomes were frozen at `26e7b7e5` before
either BF16 arm ran. Add `--final` to the paired command to score
the preregistered 16-step checkpoint and base with the same
single-call trigger prompt. The command checks all controls before
requesting inference and reports every paired result.
For this pilot to advance, the adapter must solve at least two more
cases than the base, with gains in at least two packages. This is a
project decision rule for a small split, not a significance claim or
a contest requirement. Do not tune the adapter or prompt on this split.

The one-seed pilot decides whether to proceed. The submission manifest
asks for an evaluation command that scores one model at a time and
three seeds for each arm. Keep those receipts separate and report all
of them. Under greedy decoding, three evaluations check repeatability;
they are not three independent training runs.

With the same worker settings, score one model by name and retain
the JSON Lines receipt:

```bash
MINISTRAL_LOOPBACK_URL=http://127.0.0.1:19833 \
WITNESS_MODEL="${MODEL_NAME:?Set the served model name}" \
WITNESS_SEED="${EVAL_SEED:?Set the evaluation seed}" \
node competition/package_witness.cjs python3.12 "$WHEEL_CACHE" \
  --score-final --vllm --check-trigger
```

## Frozen comparison result

The base solved 3 of 10 cases and the adapter solved 4 of 10 in one
paired run on a Modal H100. vLLM 0.32.0 served both from the same
pinned BF16 base with a 4096-token context limit. Both arms used
greedy decoding and seed 42. The Linux control preflight passed.

The adapter gained `sentinel_default_repr`, `casablanca_offset` and
`literal_alias_chain`. It lost `meshgrid_sparse_container` and
`median_empty_kept_axis`. The net gain of one fell below the two-case
threshold, so this checkpoint does not advance. No three-seed
submission evaluation was run. Do not use this split to choose a
replacement recipe.

## Second pilot

The second pilot uses `witness_sft_data_v2.py` to generate 128
conversations across eight synthetic rule families. It keeps the
original recipe and seed, with `--max_steps=32 --save_steps=32` so the
run covers one pass over the larger dataset and saves one checkpoint.
Run in a fresh scratch directory with the same pinned model revision.

The second pilot completed all 32 steps on one Modal H100 80 GB.
The trainer reported mean training loss of 0.7609 and 1,512 unmasked
output tokens. `checkpoint-32` reloaded in PEFT against the same
pinned BF16 base.

`--v2-controls` checks ten reserved cases from six packages absent
from the earlier splits. All ten control pairs passed on macOS.
For a live comparison, use `--v2` in place of `--final` in the paired
command. The runner checks all controls before requesting inference.
The comparison uses the same greedy single-call trigger prompt,
vLLM settings and seed as the first pilot. Advance only if the new
adapter solves at least two more cases than the BF16 base, with gains
in at least two packages. Do not use the first split to select the
checkpoint or the new split to change the recipe.

### Second comparison result

Stock BF16 and `checkpoint-32` each solved 2 of 10 cases in one
paired run on a Modal H100. vLLM 0.32.0 served both from the pinned
base with a 4096-token context limit, greedy decoding and seed 42.
All ten Linux control pairs passed.

The adapter solved `tomli_inline_table_comma`, which the base missed,
and lost `jsonpatch_pointer_equality`, which the base solved. Both
solved `jsonpatch_number_key_diff`. The adapter did not advance;
no three-seed submission evaluation was run.

The two pilots do not establish that synthetic examples improve
witness generation on real releases. The development export produces
12 conversations from verified historical controls, using the same
trigger prompt as the paired evaluations. It rejects any package
from the screening split or either scored holdout.

```bash
node competition/package_witness.cjs python3.12 "$WHEEL_CACHE" \
  --export-development-sft
```

## Historical pilot

The third holdout has ten cases across six packages absent from the
training export and the earlier splits. On macOS, every positive
control reproduced its release change and each neutral control
returned the same result on both releases.

Use the 12 exported conversations as `witness_train.jsonl` in a
fresh scratch directory. Start from the same pinned BF16 base, not
an earlier adapter. Run the same Halo recipe with
`--max_steps=12 --save_steps=12`. At batch size one with four
accumulation steps, that allows four passes over the 12 examples.
If any rows are dropped, stop before evaluating the checkpoint.
This tests the historical-data recipe as a whole; it does not
isolate the effect of changing the data.

To prepare the historical retrain from an exported JSONL, use the
launcher from the submission checkout:

```bash
python competition/witness_retrain.py "$HALO_CHECKOUT" \
  competition/witness_sft_pilot.yaml "$TRAINING_JSONL" "$HALO_SCRATCH" \
  --prepare-only
```

The launcher checks both input hashes and copies the recipe and data into
a new directory outside `HALO_CHECKOUT`. Pass the Halo 1.3.0 base checkout
or the submission checkout as `HALO_CHECKOUT`. Omit `--prepare-only` to
run training inside the Halo image. This command does not score the model.

The historical pilot completed all 12 optimizer steps on one Modal
H100 80 GB without dropping rows. The trainer reported mean loss
of 1.014 and 604 unmasked output tokens. The saved `checkpoint-12`
reloaded in PEFT against the pinned BF16 base. The checkpoint archive
has SHA-256 `54a79e38cb0e68806c749dbf602cf3eb243a5c414a90375ab10b1045b61c43ee`.

Use `--v3` in the paired command. Keep seed 42, the single-call
trigger prompt and the same vLLM settings. The evaluator checks
all Linux controls before inference. Advance only with at least
two net gains overall and gains in at least two packages. Do not
change the recipe or the decision rule after scoring the holdout.

### Historical comparison result

Stock BF16 solved 1 of 10 cases; `checkpoint-12` solved 4 of 10.
Both ran on one Modal H100 with vLLM 0.32.0, a 4096-token context,
greedy decoding and seed 42. All ten Linux control pairs passed.
The adapter gained `wheel_preserves_modern_metadata_version`,
`pathable_distinct_roots` and `flit_private_import_annotation`. It
lost none of the cases the base solved.

The checkpoint passed the project threshold at seed 42. The runs
at seeds 43 and 44 returned the same proposals and verdicts for
every case. Three greedy evaluations check repeatability on this
split; they do not measure variation across training runs.

For each submission evaluation, set `MODEL_NAME` to the served model
and `EVAL_SEED` to the requested seed. Use the single-model command
above with `--score-v3` in place of `--score-final`. Save the complete
receipt from each arm, including invalid outputs.

To prepare `WHEEL_CACHE` for v3, run:

```bash
WHEEL_CACHE=$(python competition/witness_v3_wheels.py "$HALO_SCRATCH")
```

The helper checks the archived wheel hashes before unpacking the pinned
releases into scratch. It installs nothing. To use local wheel archives
instead of downloading them, pass `--archives` with their directory.

## Recipe validation

Use `--validation-controls` to check the reserved package releases before
serving a model. For recipe selection, use the single-model command with
`--score-validation --vllm --check-trigger` instead of the v3 flags. It
uses only the reserved cases and one request per case. Compare recipes
with the same seed and serving settings. This split is not a submission
holdout; check any selected recipe on a fresh split before promotion.

On one H100 with vLLM 0.32.0 and seed 42, stock BF16 solved one of six
reserved cases. The historical adapter and challenger each solved two
and agreed on every verdict. Each kept the stock solve and added the
OpenTelemetry zero-timeout case. This comparison did not select a new
checkpoint for submission.

The `--export-hard-negative-sft` variant keeps the diverse export's 21
target answers and replaces the neutral example in six prompts with a
miss from earlier development runs. The exporter checks that both
releases accept each replacement, return the same result, and return a
different result from the original neutral. It reads no reserved
validation or scored holdout answers for training.

The hard-negative adapter completed 12 Halo steps on one H100. The
training export SHA-256 is
`b1eda123939f6a594ee93515ffb907028586f45ef0519610c249df9c37296603`.
The archive SHA-256 is
`c5cf360de3a352e9f1c65fe70613950ab75ffbc43f4d246be0ca17742a96e642`.
On the six reserved cases, stock solved one and the historical,
diverse and hard-negative adapters solved the same two. All four
ran on one H100 with seed 42 and the same one-call trigger prompt.
Replacing six negatives changed no verdict versus the diverse control,
so the new adapter did not advance to a fresh holdout.

The expanded export preserves all 21 diverse rows and adds four release
changes across aiofile, Narwhals and referencing. After 12 Halo steps,
the expanded adapter solved the same two reserved cases as the historical
adapter and diverse control. Stock BF16 solved one. All four models ran
on one H100 with seed 42 and the same one-call prompt. The expanded
adapter did not advance.

### One-call trigger explanation

`--explain-trigger` asks for trigger conditions before the literal input
in the same response. Only the input reaches the grader. The flag runs
only in development mode and leaves the submission prompt unchanged.

| Model | Trigger only | With explanation | Gains | Losses |
| --- | ---: | ---: | ---: | ---: |
| Stock Q4_K_M (llama-server) | 6/17 | 9/17 | 4 | 1 |
| Stock BF16 (vLLM) | 4/17 | 4/17 | 3 | 3 |
| Historical adapter, BF16 (vLLM) | 13/17 | 8/17 | 0 | 5 |

Both BF16 models ran on one Modal H100. All arms used seed 42 and the
same 17 development cases. The Q4 gain did not transfer to BF16, so
the explanation prompt did not advance to a holdout.

## Challenger experiment

Keep the submission candidate and its scored holdout unchanged. The
challenger export starts with the exact 12 historical training rows
and adds examples from verified development releases. Run it with
`--export-challenger-sft` in place of `--export-development-sft`.

Before training or live scoring, freeze ten new cases across at least
six packages. Exclude packages from all earlier scored splits and the
challenger training source. Compare stock BF16, the historical adapter,
and the challenger with the same pinned base, prompt, seed, one-input
budget and grader. Report all gains and losses versus the historical
adapter. Prefer the challenger only if it gains at least two cases
overall, gains in at least two packages and loses no cases the
historical adapter solves. If both adapters solve every case, use a
fresh, harder split to tell them apart.

The challenger pilot uses all 15 exported rows and starts from the
same BF16 revision. Its trainer arguments match the historical pilot,
including `--max_steps=12 --save_steps=12`. The `--v4-controls`
preflight checks the ten reserved cases before running any of the
three arms. For each arm use the single-model command with
`--score-v4`, seed 42 and the corresponding served model name.

### Challenger comparison result

The challenger solved 8 of 10 cases. Stock BF16 and the historical
adapter each solved the same 6 of 10. All three used one Modal H100
with vLLM 0.32.0, the same pinned base, a 4096-token context, greedy
decoding and seed 42. All ten Linux control pairs passed.

The challenger gained `beartype_unrestricted_generator_hint` and
`otel_truncated_bytes` without losing a case solved by the historical
adapter. It passed the challenger threshold at seed 42. Seeds 43 and
44 had the same solved cases for each arm. At seed 44, the challenger
ran in a separate allocation after the first worker ran out of time.
The image, checkpoints, prompt and scoring settings stayed the same.
It returned malformed nested JSON for `cyclopts_slice_token` and
copied the neutral attribute name for `pyproject_hooks_warning_export`.
Neither input distinguished the releases.

The challenger finished 12 training steps on an H100, retained all
15 examples, and reloaded in PEFT. The checkpoint archive has SHA-256
`40eb8213511d3449fad58de2b74f202cdafc692e2d1ba744c731ae0bf1c84cba`.
The three-repeat historical result remains the submission fallback.
Do not use the v4 cases to train a successor or to verify a change
in its prompt. Use development examples and a new package split.

## Successor experiment

The successor export adds two historical TOMLKit cases to the 15
challenger examples. It preserves all earlier rows. Use
`--export-successor-sft` and train from the same pinned BF16 base
with `--max_steps=12 --save_steps=12`.

The new holdout contains ten cases from six packages not scored or
trained on in the preceding experiments. All ten control pairs
passed locally. Run `--v5-controls` before inference, then use the
single-model command with `--score-v5` and seed 42 for stock BF16,
the challenger and the successor. Keep the decoding and input budget
fixed. Claim 10 of 10 only if the untouched holdout supports it.

### Successor comparison result

At seed 42, stock BF16 solved 2 of 10 cases. The challenger and
successor each solved the same 4 of 10, adding the unknown lexer and
zero preferred width cases. All ten Linux control pairs passed.
The successor did not improve on the challenger. The challenger's
8 of 10 on v4 remains valid for that split, not as an estimate for v5.

All three returned the neutral answer for the cloudpickle case and
failed to supply several exact names or flags. The successor also
returned valid JSON with the wrong element types in the pytest case.
Two extra structured training examples did not fix those failures.
Keep both scored splits unchanged. Test input-format and trigger
checks on development cases before spending on another training run.

### Input format check

An explicit input check raised stock BF16 from 4 to 8 solved cases
out of 17 on the development set. Both arms ran on one Modal H100
with vLLM, seed 42 and one call per case. The only change was a
prompt asking the model to keep the required input format, change
the neutral input and check any JSON encoded inside text.

The check added four solves across packaging, TOMLKit, Rich and
pathspec. It lost none. See the raw outputs in
[`witness_prompt_receipts`](witness_prompt_receipts/). These cases
were used for development, so this is not a held-out score.

The next holdout should test stock BF16 and the challenger under
both prompts. Compare the adapter to stock under the same prompt
to separate training gains from prompt gains. Keep the single-call
budget and all scored splits unchanged.

The v6 split fixes ten cases from six new target packages before
inference. Run `--v6-controls`, then score stock and the challenger
with `--score-v6 --vllm --check-trigger` at seed 42, each with and
without `--check-input`. Record all four arms. Advance the input check
only if it adds at least two challenger solves without losing one,
and the challenger still gains at least two cases in distinct
packages over stock under the same prompt.

### Held-out input format result

At seed 42 on v6, the input check raised stock BF16 from 3 of 10
to 5 of 10. The challenger solved the same 5 cases under both
prompts. The two added stock solves were the signed and unsigned
integer type names from mypy-extensions. The check did not meet
the advancement rule. All ten control pairs passed on the H100
worker before the four arms ran.

Four challenger misses needed an exact name. The fifth needed the
correct polynomial coefficients inside JSON. Keep v6 fixed.
On development cases, test whether a verifier-independent list of
API names or a callable signature from the pinned newer release
helps. Give stock and the adapter the same context and do not use
the old release, the controls or the expected outputs to select
names. Report this as a separate API-assisted task if it advances.

### API outline result

The API outline did not raise either model's development score.
Stock BF16 solved 8 of 17 with or without the outline, swapping
the pathspec solve for the platformdirs solve. The challenger
solved the same 13 cases under both conditions. The four arms used
one H100, seed 42 and the input-check prompt.

The outline extracts names and parameter names from the newer
wheel without importing modules. It ranks those strings against
the case description, without the neutral input or the verifier.
The [`witness_api_receipts`](witness_api_receipts/) contain the
exact outlines sent to the model. These cases informed training
or prompt development, so the scores do not measure generalization.
Keep API context off for held-out scoring.

### Nested JSON result

The challenger solved the same 13 of 17 development cases with
direct JSON and with JSON encoded as text. Both arms used one H100,
seed 42 and the input-check prompt. Direct JSON applied to three
cases; the remaining cases kept their original output format.

The boolean case passed both ways. For the two array cases, the
model returned a string, which was also an allowed type for the
neutral input. A schema that accepts both types can prevent broken
JSON, but it cannot choose the type that exercises the change.
The [`witness_native_receipts`](witness_native_receipts/) preserve
both arms. Keep the frozen scoring unchanged.

### Neutral-example explanations

`--export-contrast-sft` emits the 17 successor rows followed by
17 variants that explain why each neutral input misses the target
behavior. Both versions of a row have the same literal answer.
The exporter checks the positive and neutral controls and excludes
packages reserved by the scored splits.

`--export-contrast-control-sft` repeats the 17 unmodified rows in
the same order. This gives both training arms 34 rows with identical
assistant targets at each position. Keep the base revision, seed and
trainer settings fixed across arms. Freeze a fresh package split
before training and evaluate with the plain trigger prompt. The model
receives no neutral-example explanations at evaluation time.

The v7 holdout contains ten cases from six target packages and was
checked before either arm trained. Compare stock, the challenger
and both new adapters with `--score-v7 --vllm --check-trigger`.
Use one proposal per case. Advance a new adapter only if it beats
the challenger by at least two net solves and adds solves in at
least two packages without regressions. Attribute a gain to the
explanations only if that arm also beats the repetition control.
Repeat a qualifying comparison at seeds 43 and 44.

### Contrast training result

Neither 34-row recipe beat the challenger on v7. At seed 42,
stock BF16, the repetition adapter and the explanation adapter
solved the same 2 of 10 cases. The challenger solved 3 of 10.
All four arms ran on one H100 with the same trigger prompt and
one proposal per case. All ten control pairs passed before inference.
Neither new adapter qualified for a repeat.

Halo completed 12 finite steps for each recipe on an H100. Both
adapters reloaded against the pinned base. See
[`witness_v7_receipts`](witness_v7_receipts/) for the training and
scoring receipts. Keep the challenger and report the v7 result
alongside its earlier scores.

### Expanded training set

`--export-diverse-sft` retains the 17 successor rows and adds four
distinct release changes. The new cases cover instance introspection
in attrs, byte-order marks and inline comments in python-dotenv,
and the macOS fonts property in platformdirs. All four positive
inputs reproduce their stated changes on the pinned wheels, and
the neutral inputs return identical results in both releases.
No package used as a target in a scored split enters this export.

V8 contains ten cases across six target packages and was checked
before training. Compare stock, the challenger and the expanded-data
adapter with `--score-v8 --vllm --check-trigger` at seed 42. Keep
the one-proposal budget. Apply the v7 advancement rule and repeat
any qualifying comparison at seeds 43 and 44.

### Expanded training result

On v8, the expanded adapter solved 5 of 10 cases. The challenger
solved 4 and stock BF16 solved 2. The expanded adapter kept all
four challenger solves and added the HTTPX2 header-merge case.
The three arms ran on one H100 at seed 42 after all ten control
pairs passed. One additional solve did not meet the advancement
rule, so the challenger stays in place and no repeats ran.

Halo trained the expanded adapter for 12 finite steps on an H100.
The adapter reloaded against the pinned BF16 base. The
[`witness_v8_receipts`](witness_v8_receipts/) contain the training
receipt, controls and per-case scoring outputs.

### Planning call result

The checklist raised stock BF16 from 8 to 10 solves on the 17
development cases. It gained five cases and lost three. The
challenger solved the same 13 cases with or without the checklist.
Both comparisons used one H100, seed 42 and the input-check prompt.
The checklist adds an inference call but still submits one input.
Keep the held-out prompt unchanged. The four development outputs
are in [`witness_checklist_receipts`](witness_checklist_receipts/).

### Literal encoding result

Examples of JSON escaping left stock BF16 at 8 of 17 development
solves and the challenger at 13 of 17. Stock gained the document
append case and lost the pathspec case. The challenger solved
the same cases in both arms. All four arms used one H100, seed
42 and one inference call per case. `--literal-encoding` remains
development-only. See [`witness_literal_receipts`](witness_literal_receipts/).

### Encoding training set

`--export-encoding-sft` retains all 21 expanded training rows and
adds six simulated API changes. Three require exact control
characters. The other three require nested JSON with arrays,
booleans or nulls. The export verifies the expected old and new
results, checks that neutral inputs agree, and checks that the
outer response JSON preserves the literal input.

Compare the 27-row adapter against the 21-row adapter at the same
12 optimizer steps on the 17 development cases. The comparison
tests whether the extra rows help at a fixed step budget. A gain
on development data is not a held-out result.

The 27-row adapter and the 21-row adapter solved the same 13 of
17 development cases. Stock BF16 solved 8 of 17. All three
arms used one H100, seed 42 and the same one-call prompt.
The six simulated rows did not recover any of the persistent
misses, so the encoding adapter did not advance to held-out
scoring. See [`witness_encoding_receipts`](witness_encoding_receipts/).

### Candidate selection result

The challenger solved 12 of 17 development cases when it generated
up to three distinct inputs and picked one in a second call.
Taking the first input would have solved 13. Checking every input
afterward also found a working candidate on only 13 cases. The 47
distinct inputs, counted per case, did not recover any of the four
cases missed by the one-call challenger.

The diagnostic ran on one H100 at seed 42. The selector saw the
case description and candidates, but no evaluator results. The
[`witness_candidate_receipts`](witness_candidate_receipts/) record
the post-selection verdicts. Held-out scoring remains one call.

### Training budget comparison

Increasing the encoding recipe from 12 to 48 optimizer steps did
not recover any development misses. Both adapters solved the
same 13 of 17 cases. Five proposed inputs changed, but none
changed a verdict. Both adapters trained on the same 27 rows
and ran together on one H100 at seed 42 with the one-call prompt.
The longer recipe did not advance to held-out scoring. See
[`witness_budget_receipts`](witness_budget_receipts/).

### Preference training comparison

The preference adapter solved 12 of 17 development cases; the
matched supervised adapter solved 13. Preference training lost
the pathspec case and added no solves. Both adapters trained for
12 steps on an H100 and ran on the same pinned BF16 base at seed
42 with the one-call input check. Neither ran on a holdout.

`--export-preference` builds 18 pairs from development cases.
It skips controls that return an error or differ across releases.
The supervised arm uses the same prompt and chosen completion
without the rejected completion. The preference arm uses sigmoid
DPO with an SFT loss in [`witness_preference.yaml`](witness_preference.yaml).
See [`witness_preference_receipts`](witness_preference_receipts/).
