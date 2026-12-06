import argparse
import json
import re
import sys
from collections import Counter
from datetime import date

from amendment_pilot import complete, parse_json

# PROVES: otherwise plausible patches can disagree on an actual boundary.
# SHORTCUT: source excerpts are fixed; this is development data.
# MISSING: unseen publishers and separate, independently reviewed labels.
ATM_SOURCE = "https://www.atm.cat/en/w/ndp_tarifes-2026-aprovades"
ATM_NOTICE = (
    "The fares approved this week will come into effect on 15 January 2026. "
    "Any ticket purchased during 2025 and before 15 January 2026 may be used until 28 February, "
    "except for the T-jove and the T-70/90 (quarterly passes), which will remain valid until 30 April."
)
CCRTA_SOURCE = "https://www.ccrta.org/special/2026fares"
CCRTA_NOTICE = (
    "The new prices take effect February 2, 2026. Passes already purchased on the GoPass app will still be valid. "
    "All GoPass passes expire two months after purchase. Paper passes will also remain valid. "
    "Base fares purchased through GoPass now include a two-hour transfer window at no extra cost. "
    "Transfers still cost $0.25 when activating a paper pass or buying a base fare on board."
)

ATM_CASES = (
    ("2025-01-01", "2026-02-28", "ordinary", True),
    ("2026-01-14", "2026-02-28", "ordinary", True),
    ("2026-01-14", "2026-03-01", "ordinary", False),
    ("2026-01-14", "2026-04-30", "T-jove", True),
    ("2026-01-14", "2026-05-01", "T-jove", False),
    ("2025-12-31", "2026-04-30", "T-70/90", True),
    ("2026-01-15", "2026-02-01", "ordinary", False),
    ("2024-12-31", "2026-02-01", "ordinary", False),
)
ATM_GOLD = {
    "first_purchase": "2025-01-01",
    "cutover": "2026-01-15",
    "standard_expiry": "2026-02-28",
    "exception_expiries": {"T-jove": "2026-04-30", "T-70/90": "2026-04-30"},
}
CCRTA_CASES = (
    ("2026-02-01", "app", "transfer_cents", "prior_policy"),
    ("2026-02-02", "app", "transfer_cents", 0),
    ("2026-02-02", "paper", "transfer_cents", 25),
    ("2026-02-02", "onboard", "transfer_cents", 25),
    ("2026-02-02", "app", "transfer_minutes", 120),
    ("2026-02-02", "app", "existing_pass", True),
    ("2026-02-02", "paper", "existing_pass", True),
    ("2026-02-02", "app", "pass_lifetime_months", 2),
)
CCRTA_GOLD = {
    "cutover": "2026-02-02",
    "app_transfer_cents": 0,
    "paper_transfer_cents": 25,
    "onboard_transfer_cents": 25,
    "app_transfer_minutes": 120,
    "app_existing_pass": True,
    "paper_existing_pass": True,
    "app_pass_lifetime_months": 2,
}


def iso(value):
    if not isinstance(value, str):
        raise ValueError("date must be a string")
    parsed = date.fromisoformat(value)
    if parsed.isoformat() != value:
        raise ValueError("expected YYYY-MM-DD")
    return parsed


def evaluate_atm(patch):
    first, cutover, ordinary = (iso(patch[key]) for key in ("first_purchase", "cutover", "standard_expiry"))
    raw_exceptions = patch["exception_expiries"]
    if not isinstance(raw_exceptions, dict) or not set(raw_exceptions) <= {"T-jove", "T-70/90"}:
        raise ValueError("invalid exception map")
    exceptions = {key: iso(value) for key, value in raw_exceptions.items()}
    return [
        first <= iso(purchase) < cutover and iso(ride) <= exceptions.get(kind, ordinary)
        for purchase, ride, kind, _ in ATM_CASES
    ]


def evaluate_ccrta(patch):
    cutover = iso(patch["cutover"])
    outcomes = []
    for day, channel, field, _ in CCRTA_CASES:
        if iso(day) < cutover:
            outcomes.append("prior_policy")
        else:
            outcomes.append(patch[f"{channel}_{field}"])
    return outcomes


def shape(patch, reference):
    return (
        isinstance(patch, dict)
        and set(patch) == set(reference)
        and all(type(value) is type(reference[key]) for key, value in patch.items())
    )


def evaluate(patch, reference, executor, cases):
    if not shape(patch, reference):
        return ["invalid"] * len(cases)
    try:
        outcomes = executor(patch)
    except (KeyError, ValueError):
        return ["invalid"] * len(cases)
    return [
        "correct" if type(actual) is type(case[-1]) and actual == case[-1] else "wrong"
        for actual, case in zip(outcomes, cases, strict=True)
    ]


def model_patch(url, notice, instructions, reference, *, constrained):
    response_format = {}
    if constrained:
        names = {str: "string", bool: "boolean", dict: "object", int: "integer"}
        properties = {key: {"type": names[type(value)]} for key, value in reference.items()}
        if "exception_expiries" in properties:
            properties["exception_expiries"]["additionalProperties"] = {"type": "string"}
        response_format["response_format"] = {
            "type": "json_object",
            "schema": {
                "type": "object",
                "properties": properties,
                "required": list(reference),
                "additionalProperties": False,
            },
        }
    return parse_json(
        complete(
            url,
            {
                "messages": [
                    {
                        "role": "system",
                        "content": "Return only a JSON object. Use ISO YYYY-MM-DD dates. " + instructions,
                    },
                    {"role": "user", "content": notice},
                ],
                "temperature": 0,
                "seed": 42,
                "max_tokens": 230,
                **response_format,
            },
            timeout=90,
        )
    )


def main():
    parser = argparse.ArgumentParser(description="Test two transit notice projections at actual cutover boundaries.")
    parser.add_argument("--local-url")
    parser.add_argument("--constrained", action="store_true")
    args = parser.parse_args()
    if args.local_url and not re.fullmatch(r"http://127\.0\.0\.1:\d+", args.local_url):
        parser.error("--local-url must use loopback")
    diagnostics = (
        (
            ATM_SOURCE,
            ATM_NOTICE,
            "Extract first_purchase (inclusive), cutover (first date of the new fare), standard_expiry "
            "(last date ordinary legacy tickets can be used), and exception_expiries (object keyed by pass name).",
            ATM_GOLD,
            evaluate_atm,
            ATM_CASES,
            # Frozen default: use the ordinary deadline for every pass.
            ATM_GOLD | {"exception_expiries": {}},
            {3, 5},
        ),
        (
            CCRTA_SOURCE,
            CCRTA_NOTICE,
            "Extract cutover, app_transfer_cents, paper_transfer_cents, onboard_transfer_cents, app_transfer_minutes, "
            "app_existing_pass and paper_existing_pass (booleans: old passes still valid), and app_pass_lifetime_months.",
            CCRTA_GOLD,
            evaluate_ccrta,
            CCRTA_CASES,
            # Frozen default: propagate the new transfer fee to every channel.
            CCRTA_GOLD | {"paper_transfer_cents": 0, "onboard_transfer_cents": 0},
            {2, 3},
        ),
    )
    for source, notice, instructions, reference, executor, cases, flat_control, wrong_indices in diagnostics:
        if evaluate(reference, reference, executor, cases) != ["correct"] * len(cases):
            raise RuntimeError(f"reference failed: {source}")
        flat = evaluate(flat_control, reference, executor, cases)
        if {index for index, result in enumerate(flat) if result == "wrong"} != wrong_indices:
            raise RuntimeError(f"flattening control failed: {source}")
        results = {"flat_scope_control": flat}
        if args.local_url:
            patch = model_patch(args.local_url, notice, instructions, reference, constrained=args.constrained)
            method = "local_constrained" if args.constrained else "local_model"
            results[method] = evaluate(patch, reference, executor, cases)
        for method, outcomes in results.items():
            receipt = {"source": source, "method": method, "counts": dict(Counter(outcomes)), "outcomes": outcomes}
            sys.stdout.write(json.dumps(receipt) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
