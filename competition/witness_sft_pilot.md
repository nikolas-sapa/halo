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
image. Verify that a saved adapter loads for inference. The recipe
has not been run on a GPU.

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

All ten control pairs pass on macOS. Linux wheels were not available
locally, so require a zero exit status on the worker before enabling
final scoring.

The cases and expected outcomes were frozen at `26e7b7e5` before
either BF16 arm ran. Add `--final` to the paired command to score
the preregistered 16-step checkpoint and base with the same
single-call trigger prompt. The command checks all controls before
requesting inference and reports every paired result.
For this pilot to advance, the adapter must solve at least two more
cases than the base, with gains in at least two packages. This is a
project decision rule for a small split, not a significance claim or
a contest requirement. Do not tune the adapter or prompt on this split.
