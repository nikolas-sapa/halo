import argparse
import csv
import io
import json
import re
import sys
from collections import Counter
from dataclasses import dataclass
from decimal import Decimal
from urllib.request import Request, urlopen


@dataclass(frozen=True)
class Case:
    note: str
    expected: tuple[int, ...] | None


@dataclass(frozen=True)
class Family:
    goal: str
    csv: str
    conversions: dict[str, tuple[int, int, int]]
    cases: tuple[Case, ...]


# Paired development fixtures, not real customer exports or a held-out benchmark.
MONEY_CASES = (
    Case("Amounts in this download are in major units. The archive used cents.", (1200, 700, -300)),
    Case("Amounts in this download are in cents. The archive used major units.", (12, 7, -3)),
    Case("The collector transmits the number of hundredths owed. Its display divides by 100.", (12, 7, -3)),
    Case(
        "For whole-dollar invoices, the export drops the trailing .00 from the billed dollar amount.",
        (1200, 700, -300),
    ),
    Case("This job divides the raw column by 100 before rendering invoices. Import the raw export.", (12, 7, -3)),
    Case("An old job divided this raw column by 100. The current job reads it as dollars.", (1200, 700, -300)),
    Case("The old export used dollars. The current file's unit is not listed.", None),
    Case(
        "Billing says the current export uses cents. Data operations says it uses dollars. Neither supersedes the other.",
        None,
    ),
)
TEMPERATURE_CASES = (
    Case(
        "The export job uses the metric setting. The dashboard still displays imperial readings.", (3200, 5000, 6800)
    ),
    Case("The export job uses the imperial setting. The dashboard still displays metric readings.", (0, 1000, 2000)),
    Case("The export request omits the units parameter. The dashboard uses metric.", (-24115, -22315, -20515)),
    Case("The job explicitly sets units=metric. An archived script omits the parameter.", (3200, 5000, 6800)),
    Case(
        "In the export's temperature scale, pure water freezes at thirty-two and boils at two hundred twelve.",
        (0, 1000, 2000),
    ),
    Case(
        "In the export's temperature scale, pure water freezes at zero and boils at one hundred.", (3200, 5000, 6800)
    ),
    Case("The dashboard shows imperial units. Nobody captured the export request.", None),
    Case("One report says the export requested metric; another says imperial. No raw request is available.", None),
)
FAMILIES = {
    "money": Family(
        "Convert amounts in USD to integer cents. DOLLARS means multiply by 100. CENTS means keep the amount.",
        "id,amount\n01,12\n02,7\n03,-3\n",
        {"DOLLARS": (100, 0, 1), "CENTS": (1, 0, 1)},
        MONEY_CASES,
    ),
    "temperature": Family(
        "Convert OpenWeather temperatures to hundredths of a degree Celsius. "
        "CELSIUS means metric, FAHRENHEIT means imperial, and KELVIN means standard. "
        "OpenWeather defaults to standard only if the export request omits the units parameter.",
        "id,temp\n01,32\n02,50\n03,68\n",
        {"CELSIUS": (100, 0, 1), "FAHRENHEIT": (500, -16000, 9), "KELVIN": (100, -27315, 1)},
        TEMPERATURE_CASES,
    ),
}


def apply_import(family, action):
    if action == "CLARIFY":
        return None
    if action not in family.conversions:
        raise ValueError(f"unknown import action {action!r}")
    scale, offset, divisor = family.conversions[action]
    rows = csv.reader(io.StringIO(family.csv))
    next(rows)
    values = tuple((Decimal(value) * scale + offset) / divisor for _, value in rows)
    if any(value != value.to_integral_value() for value in values):
        raise ValueError("fractional output requires an explicit rounding policy")
    return tuple(int(value) for value in values)


def grade(family, action, expected):
    try:
        actual = apply_import(family, action)
    except ValueError:
        return "invalid"
    if actual == expected:
        return "correct"
    return "unnecessary_clarification" if actual is None else "wrong_import"


def keyword_policy(name, note):
    labels = set()
    patterns = {
        "money": ((r"\b(?:dollars|major units)\b", "DOLLARS"), (r"\b(?:cents|hundredths)\b", "CENTS")),
        "temperature": (
            (r"\b(?:metric|celsius)\b", "CELSIUS"),
            (r"\b(?:imperial|fahrenheit)\b", "FAHRENHEIT"),
            (r"\b(?:kelvin|standard)\b", "KELVIN"),
        ),
    }
    for pattern, action in patterns[name]:
        if re.search(pattern, note, flags=re.I):
            labels.add(action)
    return labels.pop() if len(labels) == 1 else "CLARIFY"


def infer(url, family, note):
    allowed = ", ".join([*family.conversions, "CLARIFY"])
    selection = (
        f"{family.goal} CLARIFY means the current raw export's unit is unclear. Historical or display units "
        f"do not set the raw unit. Reply with exactly one of: {allowed}."
    )
    payload = {
        "messages": [{"role": "system", "content": selection}, {"role": "user", "content": f"{family.csv}\n{note}"}],
        "temperature": 0,
        "max_tokens": 16,
        "seed": 42,
    }
    request = Request(
        url + "/v1/chat/completions",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urlopen(request, timeout=30) as response:
        return json.load(response)["choices"][0]["message"]["content"].strip().upper()


def main():
    parser = argparse.ArgumentParser(description="Score a small same-header import development pilot.")
    parser.add_argument("--local-url")
    args = parser.parse_args()
    if args.local_url and not re.fullmatch(r"http://127\.0\.0\.1:\d+", args.local_url):
        parser.error("--local-url must be a loopback HTTP URL")
    money = FAMILIES["money"]
    controls = tuple(
        grade(money, action, money.cases[index].expected)
        for index, action in [(0, "CENTS"), (-1, "DOLLARS"), (1, "CLARIFY"), (1, "CENTS")]
    )
    if controls != ("wrong_import", "wrong_import", "unnecessary_clarification", "correct"):
        raise RuntimeError("import controls failed")
    for name, family in FAMILIES.items():
        methods = {
            "always_clarify": ["CLARIFY"] * len(family.cases),
            "keyword": [keyword_policy(name, case.note) for case in family.cases],
        }
        if args.local_url:
            methods["local_model"] = [infer(args.local_url, family, case.note) for case in family.cases]
        for method, actions in methods.items():
            counts = Counter(
                grade(family, action, case.expected) for action, case in zip(actions, family.cases, strict=True)
            )
            result = {"family": name, "method": method, "cases": len(family.cases), "counts": counts}
            sys.stdout.write(json.dumps(result, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
