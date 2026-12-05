import argparse
import csv
import io
import itertools
import json
import pathlib
import statistics
import subprocess
import sys


def strict_batches() -> bool:
    try:
        list(itertools.batched([1, 2, 3], 2, strict=True))
    except ValueError:
        return True
    return False


def nullable_csv() -> bool:
    output = io.StringIO(newline="")
    csv.writer(output, quoting=csv.QUOTE_NOTNULL, lineterminator="\n").writerow([None, ""])
    return output.getvalue() == ',""\n'


def match_recursive_path() -> bool:
    pattern = "docs/**/*.md"
    return pathlib.PurePosixPath("docs/api/v2/guide.md").full_match(pattern) and not pathlib.PurePosixPath(
        "src/api/v2/guide.md"
    ).full_match(pattern)


def kernel_density() -> bool:
    density = statistics.kde([-1, 0, 1], h=1)
    return density(0) > density(10)


CHECKS = {
    "reject_incomplete_batch": strict_batches,
    "distinguish_null_from_empty_csv_field": nullable_csv,
    "match_full_path_recursively": match_recursive_path,
    "estimate_kernel_density": kernel_density,
}

# Expectations come from the Python release boundaries, not the subprocess results.
EXPECTED = {
    "3.11": (False, False, False, False),
    "3.12": (False, True, False, False),
    "3.13": (True, True, True, True),
}


def observe() -> dict:
    outcomes = {}
    for name, check in CHECKS.items():
        try:
            outcomes[name] = check()
        except (AttributeError, TypeError) as error:
            outcomes[name] = type(error).__name__
    return {"version": sys.version.split()[0], "outcomes": outcomes}


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify compatibility cases on actual Python interpreters.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--observe", action="store_true")
    group.add_argument("--python", nargs="+", metavar="EXECUTABLE")
    args = parser.parse_args()
    if args.observe:
        sys.stdout.write(json.dumps(observe(), sort_keys=True) + "\n")
        return

    receipts = {}
    for executable in args.python:
        result = subprocess.run(
            [executable, "-I", "-B", __file__, "--observe"], capture_output=True, check=True, text=True, timeout=15
        )
        receipt = json.loads(result.stdout)
        version = ".".join(receipt["version"].split(".")[:2])
        if version in receipts:
            parser.error(f"duplicate interpreter family: {version}")
        receipts[version] = receipt
    if set(receipts) != set(EXPECTED):
        parser.error("supply one interpreter each for Python 3.11, 3.12 and 3.13")
    failures = []
    for version, receipt in sorted(receipts.items()):
        observed = receipt["outcomes"]
        for name, expected in zip(CHECKS, EXPECTED[version], strict=True):
            value = observed[name]
            if (value is True) != expected or (not expected and value not in {"AttributeError", "TypeError"}):
                failures.append(f"{version} {name}: expected support={expected}; observed {value!r}")
        sys.stdout.write(json.dumps(receipt, sort_keys=True) + "\n")
    if failures:
        raise SystemExit("\n".join(failures))
    sys.stdout.write(f"Verified {len(receipts) * len(CHECKS)} runtime compatibility expectations\n")


if __name__ == "__main__":
    main()
