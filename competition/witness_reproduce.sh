#!/usr/bin/env bash
set -Eeuo pipefail

MODEL_ID="mistralai/Ministral-3-8B-Instruct-2512-BF16"
MODEL_REVISION="fb3313d27dd71163eb24636a1845883489b542f2"
ADAPTER_NAME="witness-pilot-v3"
DEFAULT_ADAPTER="nikolas-sapa/witness-pilot-v3"
LOOPBACK="http://127.0.0.1:19833"
PORT="19833"
SEEDS=(42 43 44)

usage() {
  cat >&2 <<'EOF'
Usage: bash competition/witness_reproduce.sh [--out DIR]

Runs the frozen v3 witness evaluation without an HF token. WITNESS_ADAPTER may
be a local adapter directory, a directory containing checkpoint-12, or a public
Hugging Face adapter repository. Default: nikolas-sapa/witness-pilot-v3.
EOF
}

out=""
while (($#)); do
  case "$1" in
    --out)
      (($# >= 2)) || { usage; exit 2; }
      out="$2"
      shift 2
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      usage
      exit 2
      ;;
  esac
done

repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
if [[ -z "$out" ]]; then
  out="$(mktemp -d "${TMPDIR:-/tmp}/witness-reproduce.XXXXXX")"
else
  mkdir -p "$out"
  out="$(cd "$out" && pwd -P)"
fi
if [[ "$out" == "$repo" || "$out" == "$repo"/* ]]; then
  echo "output directory must be outside the repository: $out" >&2
  exit 2
fi
mkdir -p "$out/tmp" "$out/hf" "$out/wheel-parent"

unset HF_TOKEN HUGGING_FACE_HUB_TOKEN
export HF_HUB_DISABLE_IMPLICIT_TOKEN=1
export HF_HOME="$out/hf"
export TMPDIR="$out/tmp"

for cmd in python3.12 vllm; do
  if ! command -v "$cmd" >/dev/null 2>&1; then
    echo "missing required command in the Halo/vLLM image: $cmd" >&2
    exit 127
  fi
done

cat > "$out/setup_node.py" <<'PY'
import hashlib
import json
import shutil
import stat
import sys
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath

PINNED_SHA256 = "4196a947bcc883f2003ab101762d729f3e99b5e86b75bd09151563403e2eceb8"
FILENAME = "nodejs_wheel_binaries-24.19.0-py2.py3-none-manylinux_2_28_x86_64.whl"
API = "https://pypi.org/pypi/nodejs_wheel_binaries/24.19.0/json"

dest = Path(sys.argv[1])
archive = dest / FILENAME
dest.mkdir(parents=True, exist_ok=True)
with urllib.request.urlopen(API, timeout=60) as response:
    metadata = json.load(response)
rows = [row for row in metadata["urls"] if row.get("filename") == FILENAME]
if len(rows) != 1:
    raise SystemExit(f"PyPI JSON does not list exactly one {FILENAME}")
row = rows[0]
if row["digests"]["sha256"] != PINNED_SHA256:
    raise SystemExit("PyPI JSON sha256 does not match the pin")
with urllib.request.urlopen(row["url"], timeout=300) as response:
    blob = response.read()
if hashlib.sha256(blob).hexdigest() != PINNED_SHA256:
    raise SystemExit("downloaded node wheel sha256 mismatch")
archive.write_bytes(blob)
node = dest / "nodejs_wheel/bin/node"
if node.exists():
    print(node.parent)
    raise SystemExit(0)
with zipfile.ZipFile(archive) as package:
    for info in package.infolist():
        name = info.filename
        if name.startswith("/") or "\\" in name or ".." in PurePosixPath(name).parts:
            raise SystemExit(f"refusing unsafe member path: {name!r}")
        mode = info.external_attr >> 16
        if stat.S_ISLNK(mode):
            raise SystemExit(f"refusing symlink member: {name!r}")
        if info.is_dir():
            continue
        target = dest / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with package.open(info) as src, open(target, "wb") as output:
            shutil.copyfileobj(src, output)
for relative in ("nodejs_wheel/bin/node", "nodejs_wheel/bin/npm", "nodejs_wheel/bin/npx", "nodejs_wheel/bin/corepack"):
    path = dest / relative
    if path.exists():
        path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
if not node.is_file():
    raise SystemExit("node wheel extraction did not produce nodejs_wheel/bin/node")
print(node.parent)
PY

if ! command -v node >/dev/null 2>&1; then
  echo "node not found; fetching pinned nodejs_wheel_binaries wheel"
  node_bin="$(python3.12 "$out/setup_node.py" "$out/node-runtime" | tail -n 1)"
  export PATH="$node_bin:$PATH"
fi
if ! command -v node >/dev/null 2>&1; then
  echo "missing required command after node wheel setup: node" >&2
  exit 127
fi

cat > "$out/download_adapter.py" <<'PY'
import json
import shutil
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path, PurePosixPath

repo, revision, dest = sys.argv[1:]
if repo.count("/") != 1 or repo.startswith("/") or repo.endswith("/"):
    raise SystemExit(f"not a Hugging Face repository id or local directory: {repo}")
root = Path(dest)
root.mkdir(parents=True, exist_ok=True)

def open_url(url):
    request = urllib.request.Request(url, headers={"User-Agent": "witness-reproduce"})
    return urllib.request.urlopen(request, timeout=120)

quoted_revision = urllib.parse.quote(revision, safe="")
api = f"https://huggingface.co/api/models/{repo}?revision={quoted_revision}"
try:
    with open_url(api) as response:
        metadata = json.load(response)
except urllib.error.HTTPError as error:
    raise SystemExit(
        f"cannot access adapter repository {repo} at {revision} without a token: HTTP {error.code}"
    ) from error
files = [row.get("rfilename", "") for row in metadata.get("siblings", [])]
files = [name for name in files if name]
if not files:
    raise SystemExit(f"adapter repository {repo} at {revision} lists no files")
for name in files:
    pure = PurePosixPath(name)
    if pure.is_absolute() or ".." in pure.parts or "\\" in name:
        raise SystemExit(f"refusing unsafe repository path: {name!r}")
    target = root / pure
    target.parent.mkdir(parents=True, exist_ok=True)
    url = f"https://huggingface.co/{repo}/resolve/{quoted_revision}/{urllib.parse.quote(name, safe='/')}"
    try:
        with open_url(url) as response, target.open("wb") as output:
            shutil.copyfileobj(response, output)
    except urllib.error.HTTPError as error:
        raise SystemExit(f"cannot download {name} without a token: HTTP {error.code}") from error
print(root)
PY

cat > "$out/wait_for_models.py" <<'PY'
import json
import sys
import urllib.request

base, adapter = sys.argv[1:]
try:
    with urllib.request.urlopen("http://127.0.0.1:19833/v1/models", timeout=5) as response:
        names = {row.get("id") for row in json.load(response).get("data", [])}
except Exception:
    raise SystemExit(1)
raise SystemExit(0 if {base, adapter} <= names else 1)
PY

cat > "$out/summarize_repro.py" <<'PY'
import json
import subprocess
import sys
from pathlib import Path

out = Path(sys.argv[1])
model_id, revision, adapter_name, adapter_source, adapter_dir, adapter_sha256, wheel_cache, node_version = sys.argv[2:]

def read_jsonl(path):
    return [json.loads(line) for line in path.read_text().split("\n") if line.strip()]

def command_version(argv):
    proc = subprocess.run(argv, text=True, capture_output=True)
    return {"argv": argv, "rc": proc.returncode, "output": (proc.stdout + proc.stderr).strip().splitlines()[:2]}

seeds = {}
verdict_counts = {"gain": 0, "regression": 0, "both-pass": 0, "both-miss": 0}
lines = []
lines.append("seed  case                                      stock   adapter  verdict")
for seed in ("42", "43", "44"):
    stock = read_jsonl(out / f"seed{seed}_stock.jsonl")
    adapter = read_jsonl(out / f"seed{seed}_adapter.jsonl")
    if [row["id"] for row in stock] != [row["id"] for row in adapter]:
        raise SystemExit(f"stock and adapter case order differ at seed {seed}")
    rows = []
    gains = []
    regressions = []
    for before, after in zip(stock, adapter):
        stock_detects = bool(before.get("model", {}).get("detects"))
        adapter_detects = bool(after.get("model", {}).get("detects"))
        if stock_detects and adapter_detects:
            verdict = "both-pass"
        elif adapter_detects:
            verdict = "gain"
            gains.append(before["id"])
        elif stock_detects:
            verdict = "regression"
            regressions.append(before["id"])
        else:
            verdict = "both-miss"
        rows.append({
            "id": before["id"],
            "package": before.get("package"),
            "verdict": verdict,
            "stock": {
                "detects": stock_detects,
                "valid": before.get("model", {}).get("valid"),
                "input": before.get("input"),
            },
            "adapter": {
                "detects": adapter_detects,
                "valid": after.get("model", {}).get("valid"),
                "input": after.get("input"),
            },
        })
        lines.append(f"{seed:<5} {before['id']:<41} {str(stock_detects).lower():<7} {str(adapter_detects).lower():<8} {verdict}")
    stock_passed = sum(row["stock"]["detects"] for row in rows)
    adapter_passed = sum(row["adapter"]["detects"] for row in rows)
    seeds[seed] = {
        "cases": len(rows),
        "stock_passed": stock_passed,
        "adapter_passed": adapter_passed,
        "gains": gains,
        "regressions": regressions,
        "rows": rows,
    }

lines.append("")
lines.append("seed  stock  adapter  gains  regressions")
for seed, result in seeds.items():
    lines.append(
        f"{seed:<5} {result['stock_passed']}/{result['cases']}    {result['adapter_passed']}/{result['cases']}      "
        f"{len(result['gains'])}      {len(result['regressions'])}"
    )

receipt = {
    "model": model_id,
    "model_revision": revision,
    "adapter_name": adapter_name,
    "adapter_source": adapter_source,
    "adapter_dir": adapter_dir,
    "adapter_sha256": adapter_sha256,
    "wheel_cache": wheel_cache,
    "node_version": node_version,
    "token_free": True,
    "prompt": "original trigger prompt (--check-trigger only)",
    "decoding": {"temperature": 0, "seed_per_eval": [42, 43, 44]},
    "context_tokens": 4096,
    "versions": {
        "node": command_version(["node", "--version"]),
        "python3.12": command_version(["python3.12", "--version"]),
        "vllm": command_version(["vllm", "--version"]),
    },
    "seeds": seeds,
    "files": sorted(path.name for path in out.iterdir() if path.is_file()),
}
(out / "summary.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
text = "\n".join(lines) + "\n"
(out / "summary.txt").write_text(text)
print(text, end="")
PY

echo "output: $out"
echo "fetching pinned v3 wheels"
wheel_cache="$(python3.12 "$repo/competition/witness_v3_wheels.py" "$out/wheel-parent" | tail -n 1)"
printf '%s\n' "$wheel_cache" > "$out/wheel_cache.path"

echo "running v3 Linux controls"
if ! node "$repo/competition/package_witness.cjs" python3.12 "$wheel_cache" --v3-controls \
    > "$out/controls.jsonl" 2> "$out/controls.stderr.log"; then
  echo "v3 controls failed; see $out/controls.stderr.log" >&2
  exit 1
fi
control_rows="$(wc -l < "$out/controls.jsonl" | tr -d ' ')"
if [[ "$control_rows" != "10" ]]; then
  echo "expected 10 v3 control rows, got $control_rows" >&2
  exit 1
fi

adapter_source="${WITNESS_ADAPTER:-$DEFAULT_ADAPTER}"
adapter_revision="${WITNESS_ADAPTER_REVISION:-main}"
if [[ -d "$adapter_source" ]]; then
  adapter_input="$(cd "$adapter_source" && pwd -P)"
else
  echo "downloading adapter repository $adapter_source at $adapter_revision without a token"
  adapter_input="$(python3.12 "$out/download_adapter.py" "$adapter_source" "$adapter_revision" "$out/hf-adapter")"
fi
if [[ -f "$adapter_input/adapter_config.json" && -f "$adapter_input/adapter_model.safetensors" ]]; then
  adapter_dir="$adapter_input"
elif [[ -f "$adapter_input/checkpoint-12/adapter_config.json" && -f "$adapter_input/checkpoint-12/adapter_model.safetensors" ]]; then
  adapter_dir="$adapter_input/checkpoint-12"
else
  echo "adapter directory lacks adapter_config.json and adapter_model.safetensors: $adapter_input" >&2
  exit 1
fi
adapter_sha256="$(sha256sum "$adapter_dir/adapter_model.safetensors" | awk '{print $1}')"
printf '%s\n' "$adapter_dir" > "$out/adapter_dir.path"
printf '%s\n' "$adapter_sha256" > "$out/adapter_model.sha256"

server_log="$out/vllm_server.log"
echo "starting vLLM: $MODEL_ID @ $MODEL_REVISION with LoRA $ADAPTER_NAME"
vllm serve "$MODEL_ID" \
  --revision "$MODEL_REVISION" \
  --dtype bfloat16 \
  --enable-lora \
  --max-lora-rank 16 \
  --lora-modules "$ADAPTER_NAME=$adapter_dir" \
  --host 127.0.0.1 \
  --port "$PORT" \
  --max-model-len 4096 \
  > "$server_log" 2>&1 &
server_pid=$!

cleanup() {
  if kill -0 "$server_pid" 2>/dev/null; then
    kill "$server_pid" 2>/dev/null || true
    for _ in 1 2 3 4 5 6 7 8 9 10; do
      kill -0 "$server_pid" 2>/dev/null || break
      sleep 1
    done
    kill -9 "$server_pid" 2>/dev/null || true
  fi
}
trap cleanup EXIT

ready=0
for _ in $(seq 1 120); do
  if ! kill -0 "$server_pid" 2>/dev/null; then
    break
  fi
  if python3.12 "$out/wait_for_models.py" "$MODEL_ID" "$ADAPTER_NAME" >/dev/null 2>&1; then
    ready=1
    break
  fi
  sleep 5
done
if [[ "$ready" != "1" ]]; then
  echo "vLLM did not serve both model names; server log tail:" >&2
  tail -80 "$server_log" >&2 || true
  exit 1
fi
echo "vLLM is ready"

node_version="$(node --version 2>&1 | head -n 1)"
for seed in "${SEEDS[@]}"; do
  for arm in stock adapter; do
    if [[ "$arm" == stock ]]; then
      served_model="$MODEL_ID"
    else
      served_model="$ADAPTER_NAME"
    fi
    echo "scoring seed $seed: $arm ($served_model)"
    if ! MINISTRAL_LOOPBACK_URL="$LOOPBACK" WITNESS_MODEL="$served_model" WITNESS_SEED="$seed" \
        node "$repo/competition/package_witness.cjs" python3.12 "$wheel_cache" \
        --score-v3 --vllm --check-trigger \
        > "$out/seed${seed}_${arm}.jsonl" 2> "$out/seed${seed}_${arm}.stderr.log"; then
      echo "scoring failed for seed $seed $arm; see $out/seed${seed}_${arm}.stderr.log" >&2
      exit 1
    fi
  done
done

python3.12 "$out/summarize_repro.py" "$out" "$MODEL_ID" "$MODEL_REVISION" "$ADAPTER_NAME" \
  "$adapter_source" "$adapter_dir" "$adapter_sha256" "$wheel_cache" "$node_version"
echo "receipts: $out"
