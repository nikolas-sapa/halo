# Challenger release draft

Team lead: @nikolas-sapa

## Method

Ministral 3 proposes one literal input for a described change between
two Python package releases. The evaluator runs both pinned releases
and checks that the input produces the specified change. The Halo LoRA
adapter trains on 15 verified release changes from different packages.
It does not train on the scored cases.

## Results

On the v4 split, the challenger solved 8 of 10 cases. Stock BF16 and
the historical adapter each solved 6. Seeds 42, 43 and 44 returned the
same verdicts. They repeat one checkpoint, not independent training
runs. At seed 44 the challenger ran in a separate allocation. The
challenger solved 4 of 10 on v5, 5 of 10 on v6, 3 of 10 on v7 and
4 of 10 on v8. See the [experiment ledger](witness_sft_pilot.md) and
the [v4 receipts](witness_challenger_receipts/).

## Reproduction

Use Halo 1.3.0 and the pinned Ministral revision
`fb3313d27dd71163eb24636a1845883489b542f2`. With the pinned wheels
available, run `--export-challenger-sft` on `package_witness.cjs`.
Place the JSONL in scratch as `witness_train.jsonl`, then run the
[Halo recipe](witness_sft_pilot.yaml) for 12 steps with
`--max_steps=12 --save_steps=12`.

| Local artifact | SHA-256 |
|---|---|
| `witness_train.jsonl` | `99418ece8b03fcf7e3e901376658ab620512d2b2893aa5b557161ec379b71dc3` |
| `pilot-challenger-checkpoint-12.tar.gz` | `40eb8213511d3449fad58de2b74f202cdafc692e2d1ba744c731ae0bf1c84cba` |

After serving stock BF16 or the LoRA adapter through vLLM 0.32.0
on localhost port 19833, score one model with:

```bash
MINISTRAL_LOOPBACK_URL=http://127.0.0.1:19833 WITNESS_MODEL="$MODEL_NAME" \
  WITNESS_SEED="$EVAL_SEED" node competition/package_witness.cjs \
  python3.12 "$WHEEL_CACHE" --score-v4 --vllm --check-trigger
```

## Platforms used

Modal ran single-H100 LoRA training and paired BF16 inference.
The run receipts record individual allocations. The checkpoint
uses `mistralai/Ministral-3-8B-Instruct-2512-BF16`; the training
examples and evaluation derive from the pinned Python releases
listed in the case definitions.

## Release checks still open

- Run the public, token-free recipe from a clean checkout. If using
  v4 as the manifest result, rerun all three paired seeds in the
  same job before promotion.
- Publish the adapter and dataset with their cards, the writeup
  and the X post only after approval. Verify public access.
- Confirm the public fork and competition App, update the manifest
  and submission description together, and request final sign-off.
