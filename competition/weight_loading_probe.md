# GPT-OSS weight loading probe

The amendment experiments do not yet justify a fine-tune. Keep the manifest
on `ft-mistral` until a different track has a result worth entering.

GPT-OSS release checkpoints store experts in MXFP4. On a whole-model load,
Halo delegates decoding to Transformers. The existing lazy EP and pipeline
loaders decode one expert at a time. Halo already measured the EP8
improvement, so reproducing it is not a new optimization. The open question
is whether reusing bounded decoding in the ordinary, unsharded load helps
on one GPU with the same placement, dtype, checkpoint, and sink policy.
See [GPT-OSS loading](../agent-docs/models/gpt-oss.md) and the
[whole-model loader](../halo/model_loading/parallel/whole_model.py).

First measure stock `openai/gpt-oss-20b` on one H100 in the pinned Halo
Hopper image. Stage one public checkpoint revision before timing. Time the
complete local load through Halo, synchronize CUDA at the boundary, and
measure peak host and CUDA memory separately. Collect a phase trace outside
the timed run to see whether decoding, reads, or copies dominate. Use fresh
processes and document page-cache state. No patch if the profile shows
little decoding headroom.

From the checkout root inside the image, run
`HF_HUB_OFFLINE=1 python -m competition.weight_loading_probe "$SNAPSHOT" --cache-state uncontrolled`.
The snapshot must already be staged. The probe times Halo's loader, then
hashes model state and a fixed forward pass outside the timer. Mark the cache
warm only after deliberately reading the shard files on that worker. The
receipt reports peak host memory for this process and peak CUDA allocator
memory for PyTorch.

The Modal runner stages the pinned public snapshot and runs the probe once
on H100, with no retries and a 20-minute execution timeout. Before calling
it, verify at least $5 of applicable credits and a $0 net spend limit in
the target workspace's Usage & Billing page. The flag records that check;
it cannot query or change the workspace's limit.

```bash
MODAL_PROFILE="$PROFILE" "$HOME/scratch/modal-halo-venv/bin/python" \
  competition/modal_weight_loading_probe.py --credit-guard-confirmed
```

If the baseline supports a patch, compare it against stock in the same job,
with at least three repeats per side. Check the same parameter names, shapes,
dtypes and bytes, then verify a fixed forward pass and saved checkpoint
reload. Hash outside the timed interval. A deliberate tensor change must
fail the parity check. Include every measured point, even a slowdown. Ask
the organizers how this custom weight-loading result maps to the category
before declaring a track. These are proposed checks, not run results.

The shared loader is an approval-gated path. A possible change would route
only supported whole-model GPT-OSS MXFP4 loads to bounded decoding. Preserve
the existing path for other models and layouts. Before any change, obtain
specific approval and check against the existing EP, pipeline, and
FSDP2 checkpoint tests. An in-image change with no new dependency should
not need a lockfile update or image rebuild.

## Stock result

Stock GPT-OSS 20B loaded in 3.879 seconds on one Modal H100 80 GB HBM3
using the Hopper 1.3.0 image. This was one run with uncontrolled page
cache. Peak process RSS was 18.62 GiB, and peak PyTorch CUDA allocation was
42.75 GiB. The probe hashed 411 state entries and checked that the fixed
forward pass returned finite logits. The timer excludes model staging,
image startup, the forward pass, and hashing.

The absolute load time on this configuration is small. The run did not
isolate decode time, so there is no measured basis for a loader patch or a
track switch. Stop after this baseline. The Modal app stopped with zero
active tasks, and the workspace billing summary showed $0.00 billed at
the post-run check.
