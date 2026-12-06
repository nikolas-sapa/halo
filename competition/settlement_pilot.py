"""Check whether settlement prose maps to executable accounting rules."""

import argparse
import json
import re
import sys
from collections import Counter

from amendment_cutover import model_patch, shape

# PROVES: boundary receipts distinguish plausible formula choices.
# SHORTCUT: authored diagnostic; no source-disjoint or training split yet.
SCHEMA = {"basis": "", "round_stage": "", "cap_stage": ""}
CASES = (
    (
        "line_rounding",
        "Calculate the commission on the amount retained after returns. Each line's commission posts as a ledger "
        "entry in whole cents. Sum those entries, but charge no more than the limit for the settlement.",
        ((5, 0), (5, 0), (10, 5)),
        10,
        ("net", "line", "order"),
        3,
    ),
    (
        "aggregate_rounding",
        "Subtract refunds from sales. Commission accrues in fractional cents until payout; the statement shows "
        "a single whole-cent charge. The commission limit applies to the statement total.",
        ((5, 0), (5, 0), (10, 5)),
        10,
        ("net", "order", "order"),
        2,
    ),
    (
        "refund_paid_elsewhere",
        "The return affects the seller's proceeds through a separate adjustment. Our commission stays earned on "
        "the original sales amount. Round once on the statement and apply one statement-wide limit.",
        ((20, 20), (5, 0)),
        10,
        ("gross", "order", "order"),
        3,
    ),
    (
        "refund_reduces_charge",
        "The original sales amount is shown for reference. Reversed amounts do not earn commission. Round once "
        "on the statement and apply one statement-wide limit.",
        ((20, 20), (5, 0)),
        10,
        ("net", "order", "order"),
        1,
    ),
    (
        "independent_caps",
        "The commission is based on what remains after refunds. Each item can incur at most the stated limit. "
        "Keep fractional cents until the single statement charge is posted.",
        ((45, 0), (15, 0), (5, 5)),
        2,
        ("net", "order", "line"),
        4,
    ),
    (
        "shared_cap",
        "The commission is based on what remains after refunds. Items have no individual ceiling; the stated "
        "limit is the most that can be withheld in total. Keep fractional cents until the statement posts.",
        ((45, 0), (15, 0), (5, 5)),
        2,
        ("net", "order", "order"),
        2,
    ),
)


def settle(patch, lines, limit):
    # Integer tenths of a cent preserve exact half-up rounding at a 10% rate.
    raw = [sold - refunded if patch["basis"] == "net" else sold for sold, refunded in lines]
    if patch["cap_stage"] == "line":
        raw = [min(value, 10 * limit) for value in raw]
    if patch["round_stage"] == "line":
        raw = [10 * ((value + 5) // 10) for value in raw]
    amount = sum(raw)
    if patch["cap_stage"] == "order":
        amount = min(amount, 10 * limit)
    return (amount + 5) // 10


def grade(patch, lines, limit, expected):
    if not shape(patch, SCHEMA) or patch["basis"] not in {"net", "gross"}:
        return "invalid"
    if any(patch[key] not in {"line", "order"} for key in ("round_stage", "cap_stage")):
        return "invalid"
    return "correct" if settle(patch, lines, limit) == expected else "wrong"


def rule_baseline(notice):
    return {
        "basis": "gross" if "original sales amount" in notice else "net",
        "round_stage": "line" if "whole cents" in notice else "order",
        "cap_stage": "line" if "each item" in notice.lower() else "order",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local-url")
    args = parser.parse_args()
    if args.local_url and not re.fullmatch(r"http://127\.0\.0\.1:\d+", args.local_url):
        parser.error("--local-url must use loopback")
    instructions = (
        "Extract the commission rule. basis is 'net' (after refunds) or 'gross' (before refunds). "
        "round_stage and cap_stage are each 'line' (per item) or 'order' (once for the statement)."
    )
    totals = {}
    for index, (name, notice, lines, limit, fields, expected) in enumerate(CASES):
        gold = dict(zip(SCHEMA, fields, strict=True))
        mutant = dict(zip(SCHEMA, CASES[index ^ 1][4], strict=True))
        if grade(gold, lines, limit, expected) != "correct" or grade(mutant, lines, limit, expected) != "wrong":
            raise RuntimeError(f"reference or paired control failed: {name}")
        methods = {
            "always_aggregate_net": {"basis": "net", "round_stage": "order", "cap_stage": "order"},
            "keyword_rule": rule_baseline(notice),
        }
        if args.local_url:
            methods["local_constrained"] = model_patch(args.local_url, notice, instructions, SCHEMA, constrained=True)
        outcomes = {}
        for method, patch in methods.items():
            executable = grade(patch, lines, limit, expected)
            exact = patch == gold
            totals.setdefault(method, Counter())[executable] += 1
            totals[method]["exact_rule"] += exact
            outcomes[method] = {"receipt": executable, "exact_rule": exact}
        sys.stdout.write(json.dumps({"case": name, "outcomes": outcomes}, sort_keys=True) + "\n")
        sys.stdout.flush()
    sys.stdout.write(json.dumps({"totals": totals}, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
