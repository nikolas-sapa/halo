import argparse
import json
import re
import sys
from dataclasses import dataclass
from datetime import date, datetime

from amendment_pilot import complete, parse_json

Patch = dict[str, int | str | bool]


@dataclass(frozen=True)
class Notice:
    name: str
    source: str
    text: str
    before: Patch
    after: Patch


# PROVES: publisher-backed expected values detect incorrect changes on a finite policy projection.
# SHORTCUT: excerpts are paraphrased; baseline values absent from the notice are scenario inputs.
# MISSING: independently labeled notices and a blind final split.
NOTICES = (
    Notice(
        "tompkins",
        "https://www.tcpl.org/node/53792",
        "Starting August 1, 2025, the number of automatic renewals changes from six to two. "
        "Items requested by another user cannot renew automatically. Existing due dates will not change. "
        "Items already renewed twice or more cannot renew again after the change.",
        {"renewal_cap": 6, "due_date_preserved": True, "holds_block_renewal": True},
        {"renewal_cap": 2, "due_date_preserved": True, "holds_block_renewal": True},
    ),
    Notice(
        "jacksonville",
        "https://jaxpubliclibrary.org/library-materials-renewal-limit-update",
        "Beginning February 1, 2026, physical library items can be renewed up to two times if there are no holds. "
        "Previously, items could be renewed up to five times. This does not change digital loans, lendable "
        "technology, or interlibrary loans. The new limit also applies to items already checked out.",
        {"physical_cap": 5, "digital_cap": 0, "technology_cap": 0, "interlibrary_cap": 0},
        {"physical_cap": 2, "digital_cap": 0, "technology_cap": 0, "interlibrary_cap": 0},
    ),
    Notice(
        "morris",
        "https://www.mclib.info/New-Loan-Periods",
        "New loan periods start August 25, 2025. Items borrowed before August 25 keep their existing due dates. "
        "Items will not have grace periods. Books and audiobooks: 21 days. New and special books: 14 days. "
        "New DVDs and Blu-rays: 7 days. Museum passes: 4 days.",
        {"book_days": 14, "new_book_days": 14, "new_dvd_days": 7, "museum_pass_days": 3, "grace_days": 2},
        {"book_days": 21, "new_book_days": 14, "new_dvd_days": 7, "museum_pass_days": 4, "grace_days": 0},
    ),
    Notice(
        "detroit",
        "https://detroitpubliclibrary.org/news/important-update-for-hoopla-and-libby-users",
        "Beginning July 1, 2026, the Detroit Public Library will adjust its limits: Hoopla allows 12 item "
        "checkouts per month. Libby allows 12 item checkouts at a time, with up to 10 additional items on hold.",
        {"hoopla_monthly": 15, "libby_concurrent": 15, "libby_holds": 10},
        {"hoopla_monthly": 12, "libby_concurrent": 12, "libby_holds": 10},
    ),
)
EFFECTIVE = (date(2025, 8, 1), date(2026, 2, 1), date(2025, 8, 25), date(2026, 7, 1))
NUMBERS = {"two": 2, "five": 5, "six": 6}


def clause_parser(notice):
    patch = {}
    effective = re.search(r"(?:starting|beginning|start) (\w+ \d{1,2}, \d{4})", notice.text, re.I)
    if effective:
        patch["effective"] = datetime.strptime(effective[1], "%B %d, %Y").date().isoformat()
    rules = {
        "renewal_cap": r"renewals changes from \w+ to (\w+)",
        "physical_cap": r"physical library items can be renewed up to (\w+) times",
        "book_days": r"\bBooks and audiobooks: (\d+) days",
        "new_book_days": r"\bNew and special books: (\d+) days",
        "new_dvd_days": r"\bNew DVDs and Blu-rays: (\d+) days",
        "museum_pass_days": r"\bMuseum passes: (\d+) days",
        "hoopla_monthly": r"Hoopla allows (\d+) item checkouts per month",
        "libby_concurrent": r"Libby allows (\d+) item checkouts at a time",
        "libby_holds": r"up to (\d+) additional items on hold",
    }
    for key, rule in rules.items():
        match = re.search(rule, notice.text, re.I)
        if key in notice.before and match:
            raw = match[1].lower()
            value = int(raw) if raw.isdigit() else NUMBERS.get(raw)
            if value is not None and value != notice.before[key]:
                patch[key] = value
    if "grace_days" in notice.before and "will not have grace periods" in notice.text:
        patch["grace_days"] = 0
    return patch


def grade(notice, effective, patch):
    if not isinstance(patch, dict) or not set(patch) <= {*notice.before, "effective"}:
        return "invalid"
    if any(type(value) is not type(notice.before[key]) for key, value in patch.items() if key != "effective"):
        return "invalid"
    if patch.get("effective") != effective.isoformat():
        return "wrong_effective_date"
    final = notice.before | {key: value for key, value in patch.items() if key != "effective"}
    if final != notice.after:
        return "wrong_policy"
    if any(key in notice.before and value == notice.before[key] for key, value in patch.items()):
        return "redundant"
    return "correct"


def model_patch(url, notice):
    content = complete(
        url,
        {
            "messages": [
                {
                    "role": "system",
                    "content": "Translate the notice into a JSON patch. Put the effective date in effective as "
                    "YYYY-MM-DD. Use only keys from the initial state, and include only values that change. "
                    "Preserve prior values when the notice does not change them. Return only one JSON object.",
                },
                {"role": "user", "content": f"Initial state: {json.dumps(notice.before)}\nNotice: {notice.text}"},
            ],
            "temperature": 0,
            "seed": 42,
            "max_tokens": 100,
        },
        timeout=90,
    )
    return parse_json(content)


def main():
    parser = argparse.ArgumentParser(description="Run the published-notice amendment development diagnostic.")
    parser.add_argument("--local-url")
    args = parser.parse_args()
    if args.local_url and not re.fullmatch(r"http://127\.0\.0\.1:\d+", args.local_url):
        parser.error("--local-url must be a loopback HTTP URL")
    for notice, effective in zip(NOTICES, EFFECTIVE, strict=True):
        patch = {key: value for key, value in notice.after.items() if value != notice.before[key]}
        if (
            grade(notice, effective, patch | {"effective": effective.isoformat()}) != "correct"
            or grade(notice, effective, {"effective": effective.isoformat()}) != "wrong_policy"
            or grade(notice, effective, patch | {"effective": "2000-01-01"}) != "wrong_effective_date"
        ):
            raise RuntimeError(f"{notice.name}: a known control failed")
        outcomes = {"clause_parser": grade(notice, effective, clause_parser(notice))}
        if args.local_url:
            predicted = model_patch(args.local_url, notice)
            outcomes["local_model"] = grade(notice, effective, predicted)
            parsed_date = clause_parser(notice).get("effective")
            if isinstance(predicted, dict) and parsed_date:
                outcomes["model_with_parser_date"] = grade(notice, effective, predicted | {"effective": parsed_date})
            else:
                outcomes["model_with_parser_date"] = outcomes["local_model"]
        sys.stdout.write(json.dumps({"notice": notice.name, "outcomes": outcomes}) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
