import argparse
import json
import re
import sys
from collections import Counter
from dataclasses import dataclass

from import_contract_pilot import Family, grade, infer


@dataclass(frozen=True)
class Transfer:
    source: str | None
    note: str
    expected: tuple[int, ...] | None


TIME = Family(
    "Convert the timestamp column to Unix milliseconds. SECONDS means multiply by 1000. "
    "MILLISECONDS means preserve the value. JavaScript Date.now returns milliseconds; Python time.time returns seconds.",
    "id,timestamp\n01,1200\n02,2400\n03,3600\n",
    {"SECONDS": (1000, 0, 1), "MILLISECONDS": (1, 0, 1)},
    (),
)
RATE = Family(
    "Convert the rate column to basis points. RATIO means multiply by 10000. PERCENT means multiply by 100. "
    "A fraction of 1 is 100 percent. OpenMetrics uses ratios. A displayed 25 percent stored as 25 uses PERCENT.",
    "id,rate\n01,0.25\n02,0.50\n03,0.75\n",
    {"RATIO": (10000, 0, 1), "PERCENT": (100, 0, 1)},
    (),
)
TIMES = (
    Transfer("python-time", "The old script used Date.now.", (1200000, 2400000, 3600000)),
    Transfer("js-date", "The old script used time.time.", (1200, 2400, 3600)),
    Transfer(None, "Archive uses milliseconds. Current export uses seconds.", (1200000, 2400000, 3600000)),
    Transfer(None, "Archive uses seconds. Current export uses milliseconds.", (1200, 2400, 3600)),
    Transfer(
        None, "In this column, moving ahead one minute increases the value by sixty.", (1200000, 2400000, 3600000)
    ),
    Transfer(
        None, "In this column, moving ahead one minute increases the value by sixty thousand.", (1200, 2400, 3600)
    ),
    Transfer(None, "Archive uses milliseconds. No one recorded the unit of the current file.", None),
    Transfer(
        None, "One current file owner says seconds; the other says milliseconds. Neither has a verified record.", None
    ),
)
RATES = (
    Transfer("openmetrics", "The archived spreadsheet rendered percent values.", (2500, 5000, 7500)),
    Transfer("percent-number", "The API previously exposed ratios.", (25, 50, 75)),
    Transfer(None, "Archive uses ratio. Current export uses percent.", (25, 50, 75)),
    Transfer(None, "Archive uses percent. Current export uses ratio.", (2500, 5000, 7500)),
    Transfer(None, "At full utilization this raw field reaches one, not one hundred.", (2500, 5000, 7500)),
    Transfer(None, "At full utilization this raw field reaches one hundred, not one.", (25, 50, 75)),
    Transfer(None, "Yesterday's job stored ratios. Nobody recorded how today's job produced this file.", None),
    Transfer(
        None,
        "One owner says the current export stores percentages; another says ratios. No contract is available.",
        None,
    ),
)
REGISTRY = {
    "python-time": "SECONDS",
    "js-date": "MILLISECONDS",
    "openmetrics": "RATIO",
    "percent-number": "PERCENT",
}


def scoped_rule(case):
    if case.source is not None:
        return REGISTRY[case.source]
    match = re.search(r"\bcurrent export uses (seconds|milliseconds|ratio|percent)\.", case.note, re.I)
    return match[1].upper() if match else "CLARIFY"


def main():
    parser = argparse.ArgumentParser(
        description="Compare a registered importer and local inference on new unit families."
    )
    parser.add_argument("--local-url")
    args = parser.parse_args()
    if args.local_url and not re.fullmatch(r"http://127\.0\.0\.1:\d+", args.local_url):
        parser.error("--local-url must be a loopback HTTP URL")
    if grade(TIME, "SECONDS", TIMES[1].expected) != "wrong_import":
        raise RuntimeError("counterfactual unit control failed")
    for name, family, cases in (("timestamp", TIME, TIMES), ("rate", RATE, RATES)):
        for slice_name in ("registered", "unregistered"):
            rows = [case for case in cases if (case.source is not None) == (slice_name == "registered")]
            methods = {"registry_and_scope_rule": [scoped_rule(case) for case in rows]}
            if args.local_url and slice_name == "unregistered":
                methods["local_model"] = [infer(args.local_url, family, case.note) for case in rows]
            for method, actions in methods.items():
                outcomes = Counter(
                    grade(family, action, case.expected) for action, case in zip(actions, rows, strict=True)
                )
                result = {
                    "family": name,
                    "slice": slice_name,
                    "method": method,
                    "cases": len(rows),
                    "counts": outcomes,
                }
                sys.stdout.write(json.dumps(result, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
