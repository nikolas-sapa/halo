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
  python "$checkout/scripts/training/sft.py" "$checkout/competition/witness_sft_pilot.yaml"
)
```

The draft recipe requests 16 optimizer steps with rank-16 LoRA on the
Ministral 3 8B text projections. Before the full pilot, check dataset
loading, response masking and trainable-module selection in the Halo
image. Verify that a saved adapter loads for inference. The recipe
has not been run on a GPU.

The [package split](package_witness.md#frozen-split-results) screens
for headroom. Its quantized stock results are not the BF16 baseline.
Score BF16 base and adapter with the same prompt, decoding and grader.
Reserve new package families for the final comparison and keep the
screening cases out of training.
