"""Check documented application-fee refund defaults without calling payment APIs."""

import argparse
import json
import re
import sys
from collections import Counter
from dataclasses import dataclass

from amendment_cutover import model_patch, shape

SQUARE = "https://developer.squareup.com/docs/payments-api/collect-fees/payment-with-app-fee-refund"
STRIPE = "https://docs.stripe.com/connect/marketplace/tasks/refunds-disputes"
STRIPE_API = "https://docs.stripe.com/api/refunds/create"
SCHEMA = {"application_fee_mode": ""}
INSTRUCTIONS = (
    "Classify only the platform application fee contribution to the buyer refund, not the processing fee or "
    "the buyer's total refund. Return application_fee_mode: 'none', 'proportional', or 'explicit'. Use 'none' "
    "if zero is contributed, 'proportional' if the full or partial fee follows the share of the sale refunded, "
    "and 'explicit' if a positive amount is supplied directly."
)


@dataclass(frozen=True)
class Case:
    name: str
    request: str
    buyer_refund_cents: int
    expected: tuple[str, int]
    explicit_cents: int = 0


def typed_mode(provider, *, square_amount=None, reverse_transfer=False, refund_application_fee=False):
    if provider == "square":
        if square_amount is None:
            return "proportional"
        return "explicit" if square_amount > 0 else "none"
    if provider == "stripe":
        return "proportional" if reverse_transfer and refund_application_fee else "none"
    raise ValueError("unknown processor")


# PROVES: documented defaults disagree with both fixed fee-refund baselines.
# SHORTCUT: two processor families and one original payment; no rounding claims.
FAMILIES = (
    (
        (SQUARE,),
        "Square Refunds API: Square keeps its processing fee. By default, application fees are returned in "
        "proportion to the buyer refund. An app can override its contribution with app_fee_money, including zero.",
        (
            Case("square_default", "Refund 1500 cents; omit app_fee_money.", 1500, ("proportional", 150)),
            Case("square_zero", "Refund 1500 cents; app_fee_money is 0 cents.", 1500, ("none", 0)),
            Case("square_explicit", "Refund 1500 cents; app_fee_money is 75 cents.", 1500, ("explicit", 75), 75),
        ),
    ),
    (
        (STRIPE, STRIPE_API),
        "Stripe destination charges: creating a buyer refund does not return an application fee by default. "
        "With reverse_transfer=true and refund_application_fee=true, the fee returns in proportion to the "
        "charge refund; a full charge refund returns the entire application fee.",
        (
            Case("stripe_default", "Refund 1500 cents; omit both flags.", 1500, ("none", 0)),
            Case(
                "stripe_transfer_only", "Refund 1500 cents; reverse_transfer=true; omit fee flag.", 1500, ("none", 0)
            ),
            Case("stripe_partial", "Refund 1500 cents; set both flags true.", 1500, ("proportional", 150)),
            Case("stripe_full", "Refund all 2000 cents; set both flags true.", 2000, ("proportional", 200)),
        ),
    ),
)


def grade(patch, case):
    if not shape(patch, SCHEMA):
        return "invalid"
    mode = patch["application_fee_mode"]
    if mode not in {"none", "proportional", "explicit"}:
        return "invalid"
    proportional, remainder = divmod(200 * case.buyer_refund_cents, 2000)
    if remainder:
        raise ValueError("diagnostic intentionally excludes fractional-cent results")
    contribution = {"none": 0, "proportional": proportional, "explicit": case.explicit_cents}[mode]
    return "correct" if (mode, contribution) == case.expected else "wrong"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local-url")
    args = parser.parse_args()
    if args.local_url and not re.fullmatch(r"http://127\.0\.0\.1:\d+", args.local_url):
        parser.error("--local-url must use loopback")
    totals = {name: Counter() for name in ("retain_all", "return_proportionally", "typed_processor_rule")}
    if args.local_url:
        totals["local_constrained"] = Counter()
    for sources, policy, cases in FAMILIES:
        for case in cases:
            reference = {"application_fee_mode": case.expected[0]}
            mutant = {"application_fee_mode": "none" if case.expected[1] else "proportional"}
            if grade(reference, case) != "correct" or grade(mutant, case) != "wrong":
                raise RuntimeError(f"reference or mutation check failed: {case.name}")
            patches = {
                "retain_all": {"application_fee_mode": "none"},
                "return_proportionally": {"application_fee_mode": "proportional"},
            }
            if sources == (SQUARE,):
                amount = re.search(r"app_fee_money is (\d+) cents", case.request)
                mode = typed_mode("square", square_amount=int(amount[1]) if amount else None)
            else:
                both = "set both flags true" in case.request
                mode = typed_mode(
                    "stripe",
                    reverse_transfer=both or "reverse_transfer=true" in case.request,
                    refund_application_fee=both,
                )
            patches["typed_processor_rule"] = {"application_fee_mode": mode}
            if args.local_url:
                notice = f"{policy}\nOriginal payment: 2000 cents, application fee: 200 cents.\n{case.request}"
                patches["local_constrained"] = model_patch(
                    args.local_url, notice, INSTRUCTIONS, SCHEMA, constrained=True
                )
            outcomes = {method: grade(patch, case) for method, patch in patches.items()}
            for method, outcome in outcomes.items():
                totals[method][outcome] += 1
            sys.stdout.write(json.dumps({"case": case.name, "sources": sources, "outcomes": outcomes}) + "\n")
            sys.stdout.flush()
    sys.stdout.write(json.dumps({"totals": totals}) + "\n")


if __name__ == "__main__":
    main()
