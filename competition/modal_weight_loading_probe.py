import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

import modal

ROOT = Path(__file__).resolve().parents[1]
REVISION = "6cee5e81ee83917806bbde320786a8fb61efebee"
SNAPSHOT_FILES = (
    "chat_template.jinja",
    "config.json",
    "generation_config.json",
    "model-00000-of-00002.safetensors",
    "model-00001-of-00002.safetensors",
    "model-00002-of-00002.safetensors",
    "model.safetensors.index.json",
    "special_tokens_map.json",
    "tokenizer.json",
    "tokenizer_config.json",
)
REMOTE_ROOT = "/probe"
TIMEOUT = 1200
app = modal.App("halo-gpt-oss-stock-probe")
image = (
    modal.Image.from_registry("public.ecr.aws/whitecircle/halo:hopper-1.3.0")
    .add_local_dir(ROOT / "halo", remote_path=f"{REMOTE_ROOT}/halo", ignore=["**/__pycache__/**", "**/*.pyc"])
    .add_local_file(ROOT / "competition/weight_loading_probe.py", remote_path=f"{REMOTE_ROOT}/weight_loading_probe.py")
)


@app.function(
    image=image,
    gpu="H100",
    cpu=4,
    memory=65536,
    timeout=TIMEOUT,
    startup_timeout=300,
    retries=0,
    max_containers=1,
    scaledown_window=2,
)
def probe():
    if shutil.disk_usage("/tmp").free < 16 * 1024**3:
        raise RuntimeError("need at least 16 GiB of free staging space")
    env = os.environ | {"HF_HOME": "/tmp/halo-hf", "HF_HUB_DISABLE_IMPLICIT_TOKEN": "1", "PYTHONPATH": REMOTE_ROOT}
    subprocess.run(
        [sys.executable, f"{REMOTE_ROOT}/weight_loading_probe.py", "--help"],
        env=env,
        check=True,
        timeout=45,
        stdout=subprocess.DEVNULL,
    )
    snapshot = subprocess.check_output(
        [
            sys.executable,
            "-c",
            "from huggingface_hub import snapshot_download; import sys; "
            "print(snapshot_download('openai/gpt-oss-20b', revision=sys.argv[1], "
            "allow_patterns=sys.argv[2:]))",
            REVISION,
            *SNAPSHOT_FILES,
        ],
        env=env,
        text=True,
        timeout=600,
    ).strip()
    subprocess.run(
        [sys.executable, f"{REMOTE_ROOT}/weight_loading_probe.py", snapshot, "--cache-state", "uncontrolled"],
        env=env | {"HF_HUB_OFFLINE": "1"},
        check=True,
        timeout=540,
    )


def main():
    parser = argparse.ArgumentParser(description="Run one stock GPT-OSS load on Modal.")
    parser.add_argument("--credit-guard-confirmed", action="store_true")
    if not parser.parse_args().credit_guard_confirmed:
        parser.error("confirm sufficient credits and a $0 net spend limit before running")
    with modal.enable_output(), app.run(environment_name="main"):
        probe.remote()


if __name__ == "__main__":
    main()
