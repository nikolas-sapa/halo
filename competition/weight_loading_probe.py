import argparse
import hashlib
import json
import platform
import re
import resource
import sys
import time
from pathlib import Path

import torch

from halo.distributed.parallelism_config import ParallelismConfig
from halo.model_loading.parallel.loader import load_distributed_model


def fingerprint(tensors):
    digest = hashlib.sha256()
    for name, tensor in sorted(tensors.items()):
        cpu = tensor.detach().cpu().contiguous()
        header = json.dumps([name, str(cpu.dtype), list(cpu.shape)], separators=(",", ":")).encode()
        digest.update(len(header).to_bytes(8, "big"))
        digest.update(header)
        digest.update(memoryview(cpu.reshape(-1).view(torch.uint8).numpy()))
    return digest.hexdigest()


def verify_fingerprint():
    base = torch.tensor([0, 1], dtype=torch.int32)
    changed = torch.tensor([0, 2], dtype=torch.int32)
    expected = fingerprint({"weight": base})
    if expected != fingerprint({"weight": base.clone()}):
        raise RuntimeError("identical checkpoint bytes did not match")
    if expected in (fingerprint({"weight": changed}), fingerprint({"weight": base.reshape(1, 2)})):
        raise RuntimeError("fingerprint failed to detect a value or shape change")


def main():
    parser = argparse.ArgumentParser(description="Measure a staged GPT-OSS 20B load in the Halo Hopper image.")
    parser.add_argument("snapshot", type=Path, help="Local Hub snapshot directory for openai/gpt-oss-20b")
    parser.add_argument("--cache-state", required=True, choices=("warm", "uncontrolled"))
    args = parser.parse_args()
    snapshot = args.snapshot.resolve()
    if not re.fullmatch(r"[0-9a-f]{40}", snapshot.name) or snapshot.parent.name != "snapshots":
        parser.error("pass a local Hub snapshot pinned to its 40-character revision")
    if snapshot.parent.parent.name != "models--openai--gpt-oss-20b":
        parser.error("expected the openai/gpt-oss-20b Hub cache namespace")
    if not (snapshot / "model.safetensors.index.json").is_file():
        parser.error("snapshot is missing the model shard index")
    if platform.system() != "Linux" or platform.machine() != "x86_64" or torch.cuda.device_count() != 1:
        parser.error("requires x86-64 Linux with one visible GPU")
    gpu = torch.cuda.get_device_name(0)
    if "H100" not in gpu:
        parser.error(f"expected an H100, found {gpu}")
    verify_fingerprint()
    pc = ParallelismConfig(world_size=1, gpus_per_node=1, nvlink_domain_size=1, use_grouped_gemm=False)
    torch.cuda.synchronize()
    torch.cuda.reset_peak_memory_stats()
    start = time.perf_counter()
    model, _ = load_distributed_model(
        str(snapshot),
        pc,
        dtype=torch.bfloat16,
        trust_remote_code=False,
        attn_implementation="eager",
        reset_sinks=True,
    )
    torch.cuda.synchronize()
    seconds = time.perf_counter() - start
    host_peak_bytes = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
    cuda_peak_bytes = torch.cuda.max_memory_allocated()
    with torch.inference_mode():
        tokens = torch.tensor([[1, 2, 3, 4]], device="cuda")
        logits = model.eval()(input_ids=tokens, use_cache=False).logits
        if not bool(torch.isfinite(logits).all()):
            raise RuntimeError("fixed forward produced nonfinite logits")
    state = model.state_dict()
    receipt = {
        "model": "openai/gpt-oss-20b",
        "revision": snapshot.name,
        "gpu": gpu,
        "cache_state": args.cache_state,
        "load_seconds": seconds,
        "process_peak_rss_bytes_at_load": host_peak_bytes,
        "cuda_peak_allocated_bytes_at_load": cuda_peak_bytes,
        "state_entries": len(state),
        "state_sha256": fingerprint(state),
        "logits_sha256": fingerprint({"logits": logits}),
    }
    sys.stdout.write(json.dumps(receipt, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
