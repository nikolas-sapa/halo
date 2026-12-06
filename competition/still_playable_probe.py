"""Score one observation choice against paired Chromium replay traces."""

import argparse
import itertools
import json
import re
import sys
from collections import Counter

from amendment_cutover import model_patch

VIEWS = (
    ("Resume audit", ("menuClosed",)),
    ("Delivery audit", ("delivered",)),
    ("Session receipt", ("delivered", "same_run")),
)
DESCRIPTIONS = {
    "menuClosed": "whether the resume menu closed",
    "delivered": "whether a trusted keyboard action delivered a parcel",
    "same_run": "whether that delivery belongs to the run active at disconnect",
}


def observations(row):
    lost = next(event for event in row["events"] if event["kind"] == "controller_lost")
    deliveries = [event for event in row["events"] if event["kind"] == "delivered" and event["trusted"]]
    return bool(deliveries), any(event["run"] == lost["run"] for event in deliveries)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("traces", type=argparse.FileType(encoding="utf-8"))
    parser.add_argument("--local-url")
    args = parser.parse_args()
    if args.local_url and not re.fullmatch(r"http://127\.0\.0\.1:\d+", args.local_url):
        parser.error("--local-url must use loopback")
    rows = [json.loads(line) for line in args.traces]
    if len(rows) != 3 or {row["fault"] for row in rows} != {"none", "focus_only", "restart"}:
        raise ValueError("expected the three replay controls once each")
    worlds = []
    for row in rows:
        delivered, same_run = observations(row)
        signals = {"menuClosed": row["menuClosed"], "delivered": delivered, "same_run": same_run}
        worlds.append((signals, row["continued"]))

    # A view settles a replay only when all compatible controls have the same answer.
    outcomes = {}
    for _, fields in VIEWS:
        buckets = {}
        for signals, continued in worlds:
            buckets.setdefault(tuple(signals[field] for field in fields), set()).add(continued)
        outcomes[fields] = sum(len(buckets[tuple(signals[field] for field in fields)]) == 1 for signals, _ in worlds)
    if tuple(outcomes.values()) != (0, 1, 3):
        raise AssertionError(f"replay controls do not separate the views: {outcomes}")

    totals = Counter()
    for order in itertools.permutations(VIEWS):
        choices = dict(zip("ABC", order, strict=True))
        scripted = next(key for key, (_, fields) in choices.items() if {"delivered", "same_run"} <= set(fields))
        totals["first_option"] += outcomes[choices["A"][1]]
        totals["typed_selector"] += outcomes[choices[scripted][1]]
        if args.local_url:
            options = "\n".join(
                f"{key}. {name}: reports " + " and ".join(DESCRIPTIONS[field] for field in fields)
                for key, (name, fields) in choices.items()
            )
            answer = model_patch(
                args.local_url,
                options,
                "Select one view that can establish whether keyboard input continued the original task after a "
                "disconnect. Return choice as an uppercase letter A, B, or C.",
                {"choice": ""},
                constrained=True,
            )
            selected = answer.get("choice") if isinstance(answer, dict) else None
            if not isinstance(selected, str) or selected not in choices:
                totals["invalid_model_choices"] += 1
            else:
                totals["local_constrained"] += outcomes[choices[selected][1]]
            sys.stdout.write(json.dumps({"order": [name for name, _ in order], "choice": selected}) + "\n")
            sys.stdout.flush()
    sys.stdout.write(json.dumps({"settled_replays": totals, "max": 18, "unique_replays": 3}) + "\n")


if __name__ == "__main__":
    main()
