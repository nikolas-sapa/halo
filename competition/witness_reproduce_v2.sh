#!/usr/bin/env bash
set -Eeuo pipefail

MODEL_ID="mistralai/Ministral-3-8B-Instruct-2512-BF16"
MODEL_REVISION="fb3313d27dd71163eb24636a1845883489b542f2"
RFT_MODEL="niksapa/release-witness-ministral3-8b"
RFT_REVISION="${WITNESS_RFT_REVISION:-e88ab3c24fad78f9977fd54c75c12dc117591752}"
LOOPBACK="http://127.0.0.1:19833"
PORT="19833"
SEEDS=(42 43 44)

usage() {
  cat >&2 <<'EOF'
Usage: bash competition/witness_reproduce_v2.sh [--out DIR]

Runs the frozen v3 and v10 witness evaluations for the submitted Release
Witness model without an HF token. Compares the stock Ministral base with the
merged RFT model niksapa/release-witness-ministral3-8b (WITNESS_RFT_MODEL and
WITNESS_RFT_REVISION override). The two models are served one at a time on the
same GPU, stock first.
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
mkdir -p "$out/tmp" "$out/hf" "$out/wheel-parent" "$out/wheel-parent-v10"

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

cat > "$out/wait_for_model.py" <<'PY'
import json
import sys
import urllib.request

served = sys.argv[1]
try:
    with urllib.request.urlopen("http://127.0.0.1:19833/v1/models", timeout=5) as response:
        names = {row.get("id") for row in json.load(response).get("data", [])}
except Exception:
    raise SystemExit(1)
raise SystemExit(0 if served in names else 1)
PY

echo "output: $out"
echo "fetching pinned v3 wheels"
wheel_cache="$(python3.12 "$repo/competition/witness_v3_wheels.py" "$out/wheel-parent" | tail -n 1)"
printf '%s\n' "$wheel_cache" > "$out/wheel_cache.path"
echo "fetching pinned v10 wheels"
v10_wheel_cache="$(python3.12 "$repo/competition/witness_v10_wheels.py" "$out/wheel-parent-v10" | tail -n 1)"
printf '%s\n' "$v10_wheel_cache" > "$out/v10_wheel_cache.path"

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

echo "running v10 Linux controls"
if ! node "$repo/competition/package_witness.cjs" python3.12 "$v10_wheel_cache" --v10-controls \
    > "$out/controls_v10.jsonl" 2> "$out/controls_v10.stderr.log"; then
  echo "v10 controls failed; see $out/controls_v10.stderr.log" >&2
  exit 1
fi
control_rows="$(wc -l < "$out/controls_v10.jsonl" | tr -d ' ')"
if [[ "$control_rows" != "20" ]]; then
  echo "expected 20 v10 control rows, got $control_rows" >&2
  exit 1
fi

rft_model="${WITNESS_RFT_MODEL:-$RFT_MODEL}"
printf '%s\n' "$rft_model" > "$out/rft_model.txt"
printf '%s\n' "$RFT_REVISION" > "$out/rft_revision.txt"

server_pid=""
start_server() {
  local served="$1" revision="$2" log="$3"
  vllm serve "$served" \
    --revision "$revision" \
    --dtype bfloat16 \
    --host 127.0.0.1 \
    --port "$PORT" \
    --max-model-len 4096 \
    > "$log" 2>&1 &
  server_pid=$!
}

stop_server() {
  if [[ -n "$server_pid" ]] && kill -0 "$server_pid" 2>/dev/null; then
    kill "$server_pid" 2>/dev/null || true
    for _ in 1 2 3 4 5 6 7 8 9 10; do
      kill -0 "$server_pid" 2>/dev/null || break
      sleep 1
    done
    kill -9 "$server_pid" 2>/dev/null || true
    wait "$server_pid" 2>/dev/null || true
  fi
  server_pid=""
}
trap stop_server EXIT

score_split() {
  local arm="$1" served="$2" split="$3" cache="$4"
  for seed in "${SEEDS[@]}"; do
    echo "scoring $split seed $seed: $arm ($served)"
    if ! MINISTRAL_LOOPBACK_URL="$LOOPBACK" WITNESS_MODEL="$served" WITNESS_SEED="$seed" \
        node "$repo/competition/package_witness.cjs" python3.12 "$cache" \
        "--score-$split" --vllm --check-trigger \
        > "$out/seed${seed}_${split}_${arm}.jsonl" 2> "$out/seed${seed}_${split}_${arm}.stderr.log"; then
      echo "scoring failed for $split seed $seed $arm; see $out/seed${seed}_${split}_${arm}.stderr.log" >&2
      exit 1
    fi
  done
}

node_version="$(node --version 2>&1 | head -n 1)"

for arm in stock rft; do
  if [[ "$arm" == stock ]]; then
    served="$MODEL_ID"; revision="$MODEL_REVISION"
  else
    served="$rft_model"; revision="$RFT_REVISION"
  fi
  echo "starting vLLM: $served @ $revision"
  start_server "$served" "$revision" "$out/vllm_server_${arm}.log"
  ready=0
  for _ in $(seq 1 120); do
    if ! kill -0 "$server_pid" 2>/dev/null; then
      break
    fi
    if python3.12 "$out/wait_for_model.py" "$served" >/dev/null 2>&1; then
      ready=1
      break
    fi
    sleep 5
  done
  if [[ "$ready" != "1" ]]; then
    echo "vLLM did not serve $served; server log tail:" >&2
    tail -80 "$out/vllm_server_${arm}.log" >&2 || true
    exit 1
  fi
  echo "vLLM is ready for $arm"
  score_split "$arm" "$served" v3 "$wheel_cache"
  score_split "$arm" "$served" v10 "$v10_wheel_cache"
  stop_server
done
trap - EXIT

cat > "$out/summarize_repro.py" <<'PY'
import json
import subprocess
import sys
from pathlib import Path

out = Path(sys.argv[1])
model_id, revision, rft_model, rft_revision, wheel_cache, v10_wheel_cache, node_version = sys.argv[2:]

def read_jsonl(path):
    return [json.loads(line) for line in path.read_text().split("\n") if line.strip()]

def command_version(argv):
    proc = subprocess.run(argv, text=True, capture_output=True)
    return {"argv": argv, "rc": proc.returncode, "output": (proc.stdout + proc.stderr).strip().splitlines()[:2]}

lines = []
lines.append("split seed  case                                      stock   rft      verdict")
splits = {}
for split in ("v3", "v10"):
    seeds = {}
    for seed in ("42", "43", "44"):
        stock = read_jsonl(out / f"seed{seed}_{split}_stock.jsonl")
        rft = read_jsonl(out / f"seed{seed}_{split}_rft.jsonl")
        if [row["id"] for row in stock] != [row["id"] for row in rft]:
            raise SystemExit(f"stock and rft case order differ at {split} seed {seed}")
        rows = []
        gains = []
        regressions = []
        for before, after in zip(stock, rft):
            stock_detects = bool(before.get("model", {}).get("detects"))
            rft_detects = bool(after.get("model", {}).get("detects"))
            if stock_detects and rft_detects:
                verdict = "both-pass"
            elif rft_detects:
                verdict = "gain"
                gains.append(before["id"])
            elif stock_detects:
                verdict = "regression"
                regressions.append(before["id"])
            else:
                verdict = "both-miss"
            rows.append({"id": before["id"], "verdict": verdict,
                         "stock": {"detects": stock_detects, "input": before.get("input")},
                         "rft": {"detects": rft_detects, "input": after.get("input")}})
            lines.append(f"{split:<5} {seed:<5} {before['id']:<41} {str(stock_detects).lower():<7} {str(rft_detects).lower():<8} {verdict}")
        seeds[seed] = {
            "cases": len(rows),
            "stock_passed": sum(r["stock"]["detects"] for r in rows),
            "rft_passed": sum(r["rft"]["detects"] for r in rows),
            "gains": gains,
            "regressions": regressions,
            "rows": rows,
        }
    splits[split] = seeds

lines.append("")
lines.append("split seed  stock  rft    gains  regressions")
for split, seeds in splits.items():
    for seed, result in seeds.items():
        lines.append(
            f"{split:<5} {seed:<5} {result['stock_passed']}/{result['cases']}    {result['rft_passed']}/{result['cases']}    "
            f"{len(result['gains'])}      {len(result['regressions'])}"
        )

receipt = {
    "model": model_id,
    "model_revision": revision,
    "rft_model": rft_model,
    "rft_revision": rft_revision,
    "wheel_cache": wheel_cache,
    "v10_wheel_cache": v10_wheel_cache,
    "node_version": node_version,
    "token_free": True,
    "decoding": {"temperature": 0, "seed_per_eval": [42, 43, 44]},
    "context_tokens": 4096,
    "versions": {
        "node": command_version(["node", "--version"]),
        "python3.12": command_version(["python3.12", "--version"]),
        "vllm": command_version(["vllm", "--version"]),
    },
    "splits": splits,
    "files": sorted(path.name for path in out.iterdir() if path.is_file()),
}
(out / "summary.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
text = "\n".join(lines) + "\n"
(out / "summary.txt").write_text(text)
print(text, end="")
PY

python3.12 "$out/summarize_repro.py" "$out" "$MODEL_ID" "$MODEL_REVISION" "$rft_model" \
  "$RFT_REVISION" "$wheel_cache" "$v10_wheel_cache" "$node_version"
echo "receipts: $out"
