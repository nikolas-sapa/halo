import argparse
import json
import re
import sys
from collections import Counter
from datetime import date

from amendment_cutover import iso, model_patch, shape

SOURCE = "https://www.ptc.gov.sg/media-centre/newsroom/fare-review-exercise-2025/"
NOTICE = (
    "No increase in fares for short-distance journeys (up to 3.2km) for about 2 million concession card holders; "
    "3-4 cents increase for journeys longer than 3.2 km. This is lower than last year's increase of 4 cents "
    "per journey. Adult commuters will pay 9-10 cents more per journey, lower than last year's increase of "
    "10 cents per journey. Express bus card fare differential over basic bus fares will increase by "
    "40 cents for adults and 20 cents for concession groups. All adjustments will take effect on 27 December 2025."
)
REFERENCE = {
    "cutover": "2025-12-27",
    "concession_unchanged_through_meters": 3200,
    "concession_long_min_cents": 3,
    "concession_long_max_cents": 4,
    "adult_min_cents": 9,
    "adult_max_cents": 10,
    "adult_express_differential_increase_cents": 40,
    "concession_express_differential_increase_cents": 20,
}
CASES = (
    ("2025-12-26", "adult", 3300, "base", None),
    ("2025-12-26", "concession", 3300, "express_differential", None),
    ("2025-12-27", "concession", 3100, "base", (0, 0)),
    ("2025-12-27", "concession", 3200, "base", (0, 0)),
    ("2025-12-27", "concession", 3300, "base", (3, 4)),
    ("2025-12-27", "adult", 3200, "base", (9, 10)),
    ("2025-12-27", "adult", 3300, "base", (9, 10)),
    ("2025-12-27", "adult", 3200, "express_differential", 40),
    ("2025-12-27", "concession", 3200, "express_differential", 20),
    ("2025-12-27", "concession", 3300, "express_differential", 20),
)


def fare_change(patch, trip):
    day, group, meters, field, _ = trip
    if date.fromisoformat(day) < iso(patch["cutover"]):
        return None
    if field == "express_differential":
        return patch[f"{group}_express_differential_increase_cents"]
    if group == "concession":
        if meters <= patch["concession_unchanged_through_meters"]:
            return (0, 0)
        return (patch["concession_long_min_cents"], patch["concession_long_max_cents"])
    return (patch["adult_min_cents"], patch["adult_max_cents"])


def grade(patch):
    if not shape(patch, REFERENCE):
        return ["invalid"] * len(CASES)
    try:
        return ["correct" if fare_change(patch, trip) == trip[-1] else "wrong" for trip in CASES]
    except ValueError:
        return ["invalid"] * len(CASES)


def main():
    parser = argparse.ArgumentParser(description="Check fare amendment scope against a published summary.")
    parser.add_argument("--local-url")
    args = parser.parse_args()
    if args.local_url and not re.fullmatch(r"http://127\.0\.0\.1:\d+", args.local_url):
        parser.error("--local-url must use loopback")
    controls = {
        "reference": (REFERENCE, set()),
        "exclusive_boundary": (REFERENCE | {"concession_unchanged_through_meters": 3199}, {3}),
        "same_surcharge_for_both_groups": (REFERENCE | {"concession_express_differential_increase_cents": 40}, {8, 9}),
        "early_launch": (REFERENCE | {"cutover": "2025-12-26"}, {0, 1}),
    }
    for method, (patch, expected_errors) in controls.items():
        outcomes = grade(patch)
        if {index for index, outcome in enumerate(outcomes) if outcome != "correct"} != expected_errors:
            raise RuntimeError(f"{method}: unexpected control outcomes: {outcomes}")
    methods = {name: patch for name, (patch, _) in controls.items()}
    if args.local_url:
        instructions = (
            "Extract the change, not the prior-year numbers or full fares. Outside the date, values are integers. "
            "Return the effective date as cutover. Express fields are the increases in the difference between "
            "express and base fares, not the full fare change. Convert the distance cutoff to meters. "
            f"Keys: {', '.join(REFERENCE)}."
        )
        methods["local_constrained"] = model_patch(args.local_url, NOTICE, instructions, REFERENCE, constrained=True)
    for method, patch in methods.items():
        outcomes = grade(patch)
        result = {"source": SOURCE, "method": method, "counts": dict(Counter(outcomes)), "outcomes": outcomes}
        sys.stdout.write(json.dumps(result) + "\n")


if __name__ == "__main__":
    main()
