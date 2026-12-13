"""Build the second-run training files from the first run's scored samples."""

import argparse
import json
from pathlib import Path

MAX_SOLVES_PER_CASE = 4


def build_rft(rewards_path):
    rows = []
    for line in Path(rewards_path).read_text().splitlines():
        record = json.loads(line)
        seen = []
        for raw, reward in zip(record["raw_completions"], record["rewards"]):
            if reward == 1.0 and raw not in seen:
                seen.append(raw)
        for raw in seen[:MAX_SOLVES_PER_CASE]:
            rows.append({"messages": [{"role": "user", "content": record["prompt"]}, {"role": "assistant", "content": raw}]})
    return rows


def build_grpo_solve(train_path):
    rows = []
    for line in Path(train_path).read_text().splitlines():
        group = json.loads(line)
        if max(group["rewards"]) == 1.0:
            rows.append({**group, "rewards": [1.0 if r == 1.0 else 0.0 for r in group["rewards"]]})
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("rewards")
    parser.add_argument("train")
    parser.add_argument("out")
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    rft = build_rft(args.rewards)
    solve = build_grpo_solve(args.train)
    (out / "witness_rft.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rft))
    (out / "witness_rl_solve.jsonl").write_text("".join(json.dumps(r) + "\n" for r in solve))
    print(json.dumps({"rft_rows": len(rft), "rft_cases": len({r["messages"][0]["content"] for r in rft}), "grpo_solve_groups": len(solve)}))


if __name__ == "__main__":
    main()
