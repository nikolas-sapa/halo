import json
import sys
from datetime import date

# Published rules for ordinary items only. Jacksonville's technology, digital,
# and interlibrary-loan policies are outside this check.
NOTICES = {
    "tompkins": ("https://www.tcpl.org/node/53792", date(2025, 8, 1), 6),
    "jacksonville": ("https://jaxpubliclibrary.org/library-materials-renewal-limit-update", date(2026, 2, 1), 5),
}

# Expected outcomes are transcribed independently of the policy function.
CASES = (
    ("tompkins", "2025-07-31", 2, False, True),
    ("tompkins", "2025-08-01", 2, False, False),
    ("tompkins", "2025-08-01", 1, False, True),
    ("tompkins", "2025-08-01", 1, True, False),
    ("jacksonville", "2026-01-31", 2, False, True),
    ("jacksonville", "2026-02-01", 2, False, False),
    ("jacksonville", "2026-02-01", 1, False, True),
    ("jacksonville", "2026-02-01", 1, True, False),
)


def eligible(branch, day, prior_renewals, has_hold, *, keep_old_cap=False):
    _, effective, old_cap = NOTICES[branch]
    cap = old_cap if day < effective or keep_old_cap else 2
    return not has_hold and prior_renewals < cap


def score(*, keep_old_cap=False):
    return sum(
        eligible(branch, date.fromisoformat(day), prior, hold, keep_old_cap=keep_old_cap) is expected
        for branch, day, prior, hold, expected in CASES
    )


def main():
    actual = {"reference": score(), "stale_cap_control": score(keep_old_cap=True), "cases": len(CASES)}
    if actual != {"reference": 8, "stale_cap_control": 6, "cases": 8}:
        raise RuntimeError(actual)
    sys.stdout.write(json.dumps(actual, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
