import argparse
import json
import re
import sys
from collections import Counter
from datetime import date
from itertools import product

from amendment_cutover import model_patch

SOURCE = (
    "https://www.soundtransit.org/get-to-know-us/news-events/news-releases/"
    "sound-transit-approves-st-express-fare-change"
)
PRIOR_SOURCE = (
    "https://www.soundtransit.org/st_sharepoint/download/sites/PRDA/FinalRecords/2024/"
    "Presentation%20-%20ST%20Express%20Fare%20Change%20-%2012-05-24.pdf"
)
POLICIES = (
    "Original adult fares: Link $3.00, ST Express $3.25. On both services youth travel free and LIFT fares are $1.00. "
    "The board approved reducing the full adult ST Express fare to $3.00, effective March 1, 2025. "
    "Fares for youth and ORCA LIFT riders do not change."
)
CUTOVER = date(2025, 3, 1)
TRIPS = tuple(product(("2025-02-28", "2025-03-01"), ("express", "link"), ("adult", "youth", "lift")))
REVIEW = (
    ("stale", "Keep all previous fares."),
    ("retroactive", "Charge the new adult ST Express fare both before and after the effective date."),
    ("all_riders", "After the effective date, charge every ST Express rider the new adult fare."),
    (
        "lift_only",
        "Lower the ST Express LIFT fare to zero after the effective date; leave the full adult fare unchanged.",
    ),
    (
        "equivalent",
        "On and after March 1, charge adults 300 cents on ST Express only. Keep all other fares and dates.",
    ),
)


def original(service, rider):
    if rider == "adult":
        return 325 if service == "express" else 300
    return 0 if rider == "youth" else 100


def approved(trip):
    day, service, rider = trip
    if date.fromisoformat(day) >= CUTOVER and service == "express" and rider == "adult":
        return 300
    return original(service, rider)


def proposed(name, trip):
    day, service, rider = trip
    if name == "equivalent":
        return approved(trip)
    if service == "express":
        if name == "retroactive" and rider == "adult":
            return 300
        if date.fromisoformat(day) >= CUTOVER:
            if name == "all_riders":
                return 300
            if name == "lift_only" and rider == "lift":
                return 0
    return original(service, rider)


def grade(patch, name, witnesses):
    if not isinstance(patch, dict) or set(patch) != {"day", "service", "rider"}:
        return "invalid"
    trip = tuple(patch[field] for field in ("day", "service", "rider"))
    if trip == ("none", "none", "none"):
        return "correct" if not witnesses else "missed"
    if trip not in TRIPS:
        return "invalid"
    return "correct" if approved(trip) != proposed(name, trip) else "non_witness"


def main():
    parser = argparse.ArgumentParser(
        description="Find a fare example that distinguishes a proposed merge from the notice."
    )
    parser.add_argument("--local-url")
    args = parser.parse_args()
    if args.local_url and not re.fullmatch(r"http://127\.0\.0\.1:\d+", args.local_url):
        parser.error("--local-url must use loopback")
    summary = {"enumerate_typed_rules": Counter(), "always_none": Counter()}
    if args.local_url:
        summary["local_constrained"] = Counter()
    empty = {"day": "none", "service": "none", "rider": "none"}
    observed_counts = []
    for name, description in REVIEW:
        witnesses = [trip for trip in TRIPS if approved(trip) != proposed(name, trip)]
        observed_counts.append(len(witnesses))
        witness = dict(zip(empty, witnesses[0], strict=True)) if witnesses else empty
        patches = {"enumerate_typed_rules": witness, "always_none": empty}
        if args.local_url:
            instructions = (
                "Find ONE trip where the proposal charges a different fare from the approved notice. "
                "Return only day, service, rider. Pick a day (2025-02-28 or 2025-03-01), "
                "service (express or link), rider (adult, youth or lift). "
                "If no trip differs, use the literal string 'none' in all three fields."
            )
            patches["local_constrained"] = model_patch(
                args.local_url, f"{POLICIES}\nProposed merge: {description}", instructions, empty, constrained=True
            )
        for method, patch in patches.items():
            summary[method][grade(patch, name, witnesses)] += 1
    if observed_counts != [1, 1, 2, 2, 0] or summary["always_none"] != {"correct": 1, "missed": 4}:
        raise RuntimeError("witness controls failed")
    sys.stdout.write(json.dumps({"sources": [PRIOR_SOURCE, SOURCE], "results": summary}, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
