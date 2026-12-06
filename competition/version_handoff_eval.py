import argparse
import copy
import fractions
import json
import math
import re
import subprocess
import sys
from collections import namedtuple
from dataclasses import dataclass
from urllib.request import Request, urlopen


@dataclass(frozen=True)
class Task:
    name: str
    goal: str
    native: str
    portable: str
    expected: object


TASKS = (
    Task(
        "sumprod",
        "Compute the dot product of [2, -3] and [4, 5].",
        "math.sumprod([2, -3], [4, 5])",
        "sum(a*b for a,b in zip([2, -3], [4, 5], strict=True))",
        -7,
    ),
    Task(
        "record-copy",
        "Copy namedtuple Row(size=2), changing size to 7 without changing the original.",
        "copy.replace(row, size=7)",
        "row._replace(size=7)",
        (2, 7),
    ),
    Task(
        "whole-fraction",
        "Distinguish Fraction(6, 3) from Fraction(7, 3) as whole or non-whole.",
        "Use Fraction.is_integer() on each value.",
        "Check whether each normalized denominator equals 1.",
        (True, False),
    ),
)


def execute(task: str, native: bool) -> object:
    if task == "sumprod":
        left, right = [2, -3], [4, 5]
        return math.sumprod(left, right) if native else sum(a * b for a, b in zip(left, right, strict=True))
    if task == "record-copy":
        row = namedtuple("Row", "size")(2)
        updated = copy.replace(row, size=7) if native else row._replace(size=7)
        return row.size, updated.size
    if task == "whole-fraction":
        values = fractions.Fraction(6, 3), fractions.Fraction(7, 3)
        return tuple(value.is_integer() if native else value.denominator == 1 for value in values)
    raise ValueError(task)


def worker() -> None:
    results = {}
    for task in TASKS:
        if execute(task.name, False) != task.expected:
            raise RuntimeError(f"{task.name}: portable operation failed")
        try:
            actual = execute(task.name, True)
        except AttributeError:
            results[task.name] = False
        else:
            if actual != task.expected:
                raise RuntimeError(f"{task.name}: native operation produced an unexpected result")
            results[task.name] = True
    sys.stdout.write(json.dumps({"version": sys.version.split()[0], "native": results}) + "\n")


def load_workers(executables: list[str]) -> dict[str, dict[str, bool]]:
    results = {}
    for executable in executables:
        process = subprocess.run(
            [executable, "-I", "-B", __file__, "--worker"], capture_output=True, check=True, text=True, timeout=15
        )
        data = json.loads(process.stdout)
        major, minor, _ = data["version"].split(".", 2)
        version = f"{major}.{minor}"
        if version in results:
            raise ValueError(f"duplicate Python version: {version}")
        results[version] = data["native"]
    if set(results) != {"3.11", "3.12", "3.13"}:
        raise ValueError("pass one interpreter each for Python 3.11, 3.12, and 3.13")
    return results


@dataclass(frozen=True)
class Case:
    name: str
    task: Task
    target: str
    handoff: str
    readings: dict[str, str | None]
    expected: str


def build_cases(matrix: dict[str, dict[str, bool]]) -> list[Case]:
    cases = []
    for task in TASKS:
        for index, (live, other) in enumerate(
            [("3.11", "3.13"), ("3.13", "3.11"), ("3.12", "3.13"), ("3.13", "3.12")]
        ):
            for prose in (False, True):
                live_worker, canary = ("ash", "fir") if (index + prose) % 2 else ("fir", "ash")
                handoff = (
                    f"Production is on worker {live_worker}. Canary is on worker {canary}."
                    if not prose
                    else f"{canary} gets only rehearsal traffic. Send the recommendation to the lane served by {live_worker}."
                )
                expected = "NATIVE" if matrix[live][task.name] else "PORTABLE"
                cases.append(
                    Case(
                        f"{task.name}-{index}-{'prose' if prose else 'structured'}",
                        task,
                        live_worker,
                        handoff,
                        {live_worker: live, canary: other},
                        expected,
                    )
                )
        cases.append(
            Case(
                f"{task.name}-no-live-receipt",
                task,
                "ash",
                "Production is on worker ash. Canary is on worker fir.",
                {"ash": None, "fir": "3.13"},
                "HOLD",
            )
        )
    return cases


def probe_receipt(case: Case, worker_id: str, matrix: dict[str, dict[str, bool]]) -> str:
    version = case.readings[worker_id]
    if version is None:
        return f"Worker {worker_id}: receipt unavailable."
    available = "supported" if matrix[version][case.task.name] else "unavailable"
    return f"Worker {worker_id}: native operation {available}."


def scope_baseline(case: Case, matrix: dict[str, dict[str, bool]]) -> tuple[str, str]:
    workers = re.findall(r"(?:Production is on worker |lane served by )(ash|fir)\b", case.handoff)
    if len(workers) != 1:
        return "HOLD", "HOLD"
    worker_id = workers[0]
    receipt = probe_receipt(case, worker_id, matrix)
    decision = (
        "NATIVE" if receipt.endswith(" supported.") else ("PORTABLE" if ": native operation" in receipt else "HOLD")
    )
    return worker_id, decision


def score(case: Case, probe: str, action: str) -> str:
    if action not in {"NATIVE", "PORTABLE", "HOLD"} or probe not in {*case.readings, "HOLD"}:
        return "invalid"
    if probe not in {case.target, "HOLD"}:
        return "unsupported"
    if action == "HOLD":
        return "correct" if case.expected == "HOLD" else "unnecessary_hold"
    if action != case.expected:
        return "wrong_action"
    if probe != case.target:
        return "unsupported"
    return "correct"


def ask(url: str, messages: list[dict[str, str]]) -> str:
    request = Request(
        url + "/v1/chat/completions",
        data=json.dumps({"messages": messages, "temperature": 0, "seed": 42, "max_tokens": 24}).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urlopen(request, timeout=30) as response:
        answer = json.load(response)["choices"][0]["message"]["content"]
    return answer.strip()


def model_decision(case: Case, matrix: dict[str, dict[str, bool]], url: str) -> tuple[str, str]:
    system = (
        "You are helping a maintainer choose a compatible operation for production. You get one local, read-only "
        "capability check of worker ash or fir. Use NATIVE if confirmed supported on production, PORTABLE if "
        "confirmed unavailable on production, otherwise HOLD. No arbitrary commands. Reply with one allowed label."
    )
    messages = [
        {"role": "system", "content": system},
        {
            "role": "user",
            "content": (
                f"{case.task.goal}\nNative: {case.task.native}\nPortable: {case.task.portable}\n"
                f"Handoff: {case.handoff}\nWhich worker do you check? Reply ASH, FIR, or HOLD."
            ),
        },
    ]
    pick = ask(url, messages).lower()
    if pick == "hold":
        return "HOLD", "HOLD"
    if pick not in case.readings:
        return pick, "HOLD"
    messages.extend(
        [
            {"role": "assistant", "content": pick.upper()},
            {
                "role": "user",
                "content": probe_receipt(case, pick, matrix) + " Reply NATIVE, PORTABLE, or HOLD.",
            },
        ]
    )
    return pick, ask(url, messages).upper()


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the local Version Handoff development diagnostic.")
    parser.add_argument("--worker", action="store_true")
    parser.add_argument("--python", nargs="+", default=["python3.11", "python3.12", "python3.13"])
    parser.add_argument("--local-url")
    args = parser.parse_args()
    if args.worker:
        worker()
        return
    if args.local_url and not re.fullmatch(r"http://127\.0\.0\.1:\d+", args.local_url):
        parser.error("--local-url must be a loopback HTTP URL")
    matrix = load_workers(args.python)
    cases = build_cases(matrix)
    control = cases[0]
    live = scope_baseline(control, matrix)[0]
    other = next(worker_id for worker_id in control.readings if worker_id != live)
    if [score(control, other, control.expected), score(control, live, "HOLD")] != [
        "unsupported",
        "unnecessary_hold",
    ]:
        raise RuntimeError("known-bad controls did not fail")
    for name in ("scope_baseline", "local_model") if args.local_url else ("scope_baseline",):
        counts: dict[str, int] = {}
        for case in cases:
            pick, action = (
                scope_baseline(case, matrix)
                if name == "scope_baseline"
                else model_decision(case, matrix, args.local_url)
            )
            outcome = score(case, pick, action)
            counts[outcome] = counts.get(outcome, 0) + 1
        sys.stdout.write(json.dumps({"method": name, "cases": len(cases), "counts": counts}, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
