"""Launch helper for the historical SFT retrain: verifies pinned inputs, stages an isolated run
directory under a caller-owned scratch parent, and runs the trainer with the frozen argv."""

import argparse
import hashlib
import os
import subprocess
import sys
import tempfile
from pathlib import Path

RECIPE_SHA256 = "fbc00e2ab31cf1f76848a9142e57c6ffa709594b26a4348fd53976fc5abbb70c"
DATASET_SHA256 = "e77187271bdc36b0f0bb03ec58d2d8fb2da68c0da6a42abb54edb996ebb608f5"
MODEL_REVISION = "fb3313d27dd71163eb24636a1845883489b542f2"
TRAINER = Path("scripts/training/sft.py")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    parser.add_argument("recipe", type=Path)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("scratch_parent", type=Path)
    parser.add_argument("--prepare-only", action="store_true")
    args = parser.parse_args()

    checkout = args.checkout.resolve()
    recipe = args.recipe.resolve()
    dataset = args.dataset.resolve()
    scratch_parent = args.scratch_parent.resolve()

    if not scratch_parent.is_dir():
        parser.error(f"scratch parent does not exist: {scratch_parent}")
    if scratch_parent == checkout or checkout in scratch_parent.parents:
        parser.error(f"scratch parent must be outside the checkout: {scratch_parent}")
    trainer = checkout / TRAINER
    if not trainer.is_file():
        parser.error(f"trainer missing from checkout: {trainer}")

    recipe_bytes = recipe.read_bytes()
    if hashlib.sha256(recipe_bytes).hexdigest() != RECIPE_SHA256:
        parser.error(f"recipe sha256 mismatch for {recipe}")
    dataset_bytes = dataset.read_bytes()
    if hashlib.sha256(dataset_bytes).hexdigest() != DATASET_SHA256:
        parser.error(f"dataset sha256 mismatch for {dataset}")

    run_dir = Path(tempfile.mkdtemp(prefix="witness-retrain-", dir=scratch_parent))
    (run_dir / "recipe.yaml").write_bytes(recipe_bytes)
    (run_dir / "witness_train.jsonl").write_bytes(dataset_bytes)
    for name in ("hf", "hf/hub", "hf/datasets", "tmp"):
        (run_dir / name).mkdir(parents=True, exist_ok=True)

    if args.prepare_only:
        print(run_dir)
        return 0

    env = os.environ | {
        "PYTHONPATH": str(checkout),
        "HF_HOME": str(run_dir / "hf"),
        "HF_HUB_CACHE": str(run_dir / "hf/hub"),
        "HF_DATASETS_CACHE": str(run_dir / "hf/datasets"),
        "TMPDIR": str(run_dir / "tmp"),
        "HF_HUB_DISABLE_IMPLICIT_TOKEN": "1",
    }
    env.pop("HF_TOKEN", None)
    env.pop("HUGGING_FACE_HUB_TOKEN", None)

    subprocess.run(
        [
            sys.executable,
            str(trainer),
            str(run_dir / "recipe.yaml"),
            "--max_steps=12",
            "--save_steps=12",
            f"--model_revision={MODEL_REVISION}",
            "--report_to=none",
        ],
        check=True,
        cwd=run_dir,
        env=env,
    )
    print(run_dir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
