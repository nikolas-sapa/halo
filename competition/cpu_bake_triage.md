# CPU bake triage

[A public Halo entry](https://huggingface.co/spaces/1-ARIjitS/halo-preprocessing/raw/main/index.html)
reports 4.503x for the official Qwen3 4B data processing row and 3.832x for
the GPT-OSS 20B row. These are entrant-reported results; Qwen3 is the
submitted row and GPT-OSS is a transfer result. They set a bar for a
candidate based on the same workload.

The entry's Qwen3 base stage medians are 20.89 seconds for tokenization,
4.82 for filtering, 2.55 for loading, 0.97 for packing and 0.32 for
writing. As a rough bound using their sum, removing all packing and
writing would improve throughput by about 1.05x. Stage medians need not
sum to one launch. This bound applies to the published Qwen3 profile,
not to our checkout or another model.

Skip a packing-only or write-only patch for this row. Reopen CPU
preparation only for a new mechanism with measurable savings in
tokenization or filtering. Keep the official ordered output digest as
the acceptance check. No new benchmark ran for this triage.
